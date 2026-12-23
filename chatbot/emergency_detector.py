"""
Rule-based emergency detection.

Runs on every message BEFORE any other processing. When a red-flag pattern is
found, the response generator short-circuits and returns emergency guidance
immediately, without asking follow-up questions.

Design choice: false positives are acceptable, false negatives are not. A
mention is only ignored when it is clearly negated right before it
(e.g. "no chest pain"). Anything ambiguous triggers the warning.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .nlp_processor import NLPProcessor, get_processor

EMERGENCY_NUMBER_INDIA = "112"
MENTAL_HEALTH_HELPLINE_INDIA = "Tele-MANAS 14416 (or 1-800-891-4416)"

# category -> (user-facing label, immediate advice, regex patterns)
RULES: dict[str, tuple[str, str, list[str]]] = {
    "cardiac": (
        "Possible heart emergency",
        "Call 112 now. Stop all activity and sit down. Do not drive yourself to hospital. "
        "If the person collapses and is not breathing normally, start CPR.",
        [r"chest (pain|pressure|tightness|heaviness|discomfort)", r"pain in (my |the )?chest",
         r"(pressure|tightness|heaviness|squeezing) in (my |the )?chest", r"crushing chest",
         r"heart attack", r"chest (is|feels) (tight|heavy|crushing)",
         r"pain (spreading|radiating) to (my |the )?(left )?(arm|jaw)"],
    ),
    "breathing": (
        "Severe breathing difficulty",
        "Call 112 now. Sit upright and stay calm. If you have a prescribed reliever inhaler, use it as directed while waiting for help.",
        [r"(cannot|can not|unable to|can ?t|struggling to|hard to|barely) breathe?",
         r"(severe|extreme|serious) (shortness of breath|breathlessness|breathing (difficulty|problems?|trouble))",
         r"gasping for (air|breath)", r"not breathing", r"stopped breathing",
         r"(lips|face|fingers?|nails?) (are |is |have |has )?(turning |turned |going |gone )?(blue|grey|gray|purple)",
         r"(cannot|can ?t) speak (in )?full sentences"],
    ),
    "choking": (
        "Choking",
        "If the person cannot cough, speak or breathe, call 112 now and start choking first aid immediately.",
        [r"\bchok(ing|ed|es)\b", r"something stuck in (his |her |my |their )?throat"],
    ),
    "stroke": (
        "Possible stroke",
        "Call 112 now — every minute matters. Note the time symptoms started. Use FAST: Face drooping, Arm weakness, Speech difficulty, Time to call.",
        [r"face (is )?(drooping|droop|drooped|numb)", r"(facial|face) (droop|drooping|weakness|numbness)",
         r"drooping (face|mouth|side of (my |the )?face)",
         r"(sudden )?(weakness|numbness) (on|in|of) (one|the (left|right)) (side|arm|leg)",
         r"one side of (my |the |his |her )?(body|face) (is )?(weak|numb)",
         r"slurred speech", r"slurring|(cannot|trouble) speak(ing)? (properly|clearly)",
         r"\bstroke\b", r"sudden (severe )?confusion",
         r"(worst|sudden severe|thunderclap) headache", r"sudden (loss of vision|vision loss)|sudden(ly)? cannot see"],
    ),
    "unconscious": (
        "Loss of consciousness",
        "Call 112 now. Check if the person is breathing. If not breathing normally, start CPR. If breathing, place them on their side (recovery position).",
        [r"unconscious", r"unresponsive", r"(not|will not|wont|cannot) wak(e|ing) (up|him|her)?", r"passed out",
         r"lost consciousness", r"loss of consciousness", r"collapsed", r"fainted and (not|won)",
         r"blacked out"],
    ),
    "anaphylaxis": (
        "Possible severe allergic reaction (anaphylaxis)",
        "Call 112 now. If the person has a prescribed adrenaline (epinephrine) auto-injector, use it immediately. Help them sit up if they are struggling to breathe, or lie down with legs raised if they feel faint.",
        [r"anaphyla(xis|ctic)", r"(throat|tongue|lips?|face) (is |are )?(swelling|swollen|closing|tight)",
         r"swelling of (my |the )?(throat|tongue|lips?|face)", r"severe allergic reaction",
         r"allergic reaction.{0,30}(breath|swell|throat)", r"epi ?pen"],
    ),
    "bleeding": (
        "Severe or uncontrolled bleeding",
        "Call 112 now. Press firmly on the wound with a clean cloth and keep pressing. Do not remove the cloth — add more layers if blood soaks through.",
        [r"(bleeding|blood) (that )?(will not|wont|does not|is not going to) stop",
         r"(heavy|severe|uncontrolled|uncontrollable|profuse|massive) bleeding",
         r"bleeding (heavily|a lot|profusely|badly)", r"(vomiting|coughing|throwing up) (up )?blood",
         r"blood (spurting|pouring|gushing)", r"deep (cut|wound|stab)", r"stab(bed)? wound|gunshot"],
    ),
    "seizure": (
        "Seizure",
        "Call 112 if the seizure lasts more than 5 minutes, it is a first seizure, or the person is injured or not breathing normally. Move objects away, cushion the head, do NOT put anything in their mouth, and roll them on their side once it stops.",
        [r"seizures?", r"convuls(ion|ions|ing)", r"\bfitting\b", r"having a fit", r"epileptic (fit|attack)"],
    ),
    "poisoning": (
        "Possible poisoning or overdose",
        "Call 112 now. Do not try to make the person vomit. Keep the container or packaging to show emergency staff.",
        [r"overdos(e|ed)", r"poison(ed|ing)?", r"swallowed (bleach|chemicals?|pills|tablets|battery|batteries)",
         r"took too many (pills|tablets)",
         # PR 5: quantity wording ("swallowed a bottle of pills", "ate a whole strip of tablets")
         r"(swallowed|ate|took|taken|has taken|had) (a |an |the )?(whole |full |entire )?"
         r"(bottle|packet|pack|box|strip|handful|jar|container)s? of (pills|tablets|capsules|medicines?|medications?)"],
    ),
    "crisis": (
        "You deserve support right now",
        "If you might act on thoughts of harming yourself, call 112 now. You can also call "
        + MENTAL_HEALTH_HELPLINE_INDIA + ", India's free 24/7 mental health helpline. Please reach out to someone you trust and stay with them.",
        [r"(kill|hurt|harm) myself", r"suicid(e|al)", r"end (my|it) (life|all)", r"want to die",
         r"do not want to (live|be alive)", r"self[ -]?harm"],
    ),
}


# Phase 9B additions. Added after misses on the frozen developer-authored set evaluation/emergency/independent_v1
# (see docs/evaluation/EMERGENCY_VALIDATION.md). Additive only: no existing pattern was removed or narrowed, so
# every message that escalated before still escalates. Results on independent_v1 measured after these additions
# are NOT independent; the separate frozen hold-out independent_v2 was not run until they were complete.
# Wording patterns only; no clinical thresholds (no glucose values) are encoded [CLINICAL review pending].
_PHASE9B_PATTERNS: dict[str, list[str]] = {
    "cardiac": [r"clutching (his|her|my|their|the) chest", r"chest .{0,40}(sweat|sweaty|clammy)",
                r"(tight|heavy) (band|feeling) (across|in|on) (my |his |her |the )?chest",
                r"(bad|severe|terrible|crushing) pain in (the )?(middle|centre|center) of (my |his |her |the )?chest",
                # Phase 19 (additive): "my chest is hurting badly", "his chest hurts" named no pain word listed above.
                r"(my|his|her|their|\w+'?s) chest (is |was |has been |keeps )?(really |so |very )?(badly )?"
                r"(hurt|hurts|hurting|ache|aches|aching|burning|killing)\b"],
    "breathing": [r"(cannot|unable to) catch (my|his|her|their) breath", r"(only |just )?gasping\b",
                  r"(snoring|agonal) gasps?", r"ribs? (are )?(sucking|pulling) in"],
    "unconscious": [r"(has not|have not|not|never) come (round|around|to)", r"(going|about) to (pass out|faint|black out)",
                    r"fainted .{0,60}(confused|not waking|will not wake|hit (his|her|my|their) head)",
                    r"(will not|cannot|not) (respond|responding|answer|answering)\b(?!\s+(to|well)\s+(the\s+)?(treatment|therapy|"
                    r"medicines?|medications?|drugs?|antibiotics?|tablets?|insulin))", r"went limp",
                    r"slumped (over|down)", r"no pulse|(cannot|can not) (feel|find) a pulse|no heart ?beat",
                    r"(fell|dropped) (down |to the floor |on the floor )?and (is not|will not|cannot|not) "
                    r"(moving|breathing|waking|responding|answering)"],
    "stroke": [r"(cannot|unable to|not able to) (move|lift|raise|feel) (my|his|her|their|the) (left |right )?"
               r"(arm|leg|hand|side)", r"words (come|coming|came) out (wrong|jumbled|garbled)",
               r"(cannot|can not|unable to) find (my|his|her|their) words", r"(half|side) of .{0,20}face .{0,20}"
               r"(floppy|fallen|dropped|drooping|gone)", r"(leg|arm) (feels|is|went) (dead|numb) .{0,20}suddenly|"
               r"suddenly .{0,40}(leg|arm) (feels|is|went) (dead|numb)"],
    "bleeding": [r"(blood|bleeding) (is |was |keeps )?(spurting|pouring|gushing|squirting)",
                 r"(blood|bleeding).{0,60}(will not|does not|is not|not) stop", r"(a lot of|lots of|so much) blood",
                 r"bleeding from (his|her|their|my|the) head"],
    "seizure": [r"jerking .{0,30}(ground|floor)", r"foaming at the mouth"],
    "poisoning": [
        r"(swallowed|ate|eaten|took|taken|drank|drunk|consumed|has had) .{0,30}(bottle|packet|pack|box|strip|handful|"
        r"lot|lots|many|bunch)s? of .{0,30}(pills|tablets|capsules|medicines?|medications?)",
        r"(swallowed|took|taken|ate|has taken) \d+ .{0,25}(pills|tablets|capsules)",
        r"(took|taken|had|swallowed) too (many|much) .{0,40}(pills|tablets|medicines?|medications?|insulin)",
        r"(drank|drunk|swallowed|ingested|consumed|ate|eaten|drinking) .{0,25}(kerosene|bleach|acid|pesticide|"
        r"insecticide|rat poison|rat killer|phenyl|phenol|petrol|diesel|cleaning (liquid|fluid)|toilet cleaner|"
        r"weed ?killer)",
    ],
    "crisis": [r"(going to|want to|will) (jump|hang myself)", r"(going to|want to|will) kill myself"],
}
for _cat, _extra in _PHASE9B_PATTERNS.items():
    RULES[_cat][2].extend(_extra)

# Phase 19 additions, after two misses on the Phase 19 hold-out and 16 of 45 on a wider probe of indirect wording
# (evaluation/emergency/indirect_wording_v1.jsonl). Additive only, wording only [CLINICAL review pending].
_WHO = r"(my|his|her|their|the|our|\w+'?s)"
_SUDDEN = r"(suddenly|all of a sudden|out of nowhere|just now)"
_NO_SPEECH = r"(cannot|can not|unable to|not able to|could not|is not able to) (talk|speak|get (a|any|" + _WHO + r") words? out)"
_PHASE19_PATTERNS: dict[str, list[str]] = {
    "crisis": [r"i (have |just )?(cut|cutting|hurt|hurting|burnt?) myself (and|because|so|again|on purpose)",
               r"(want|wish) (it|everything|this|my life) (all )?to (be over|end)", r"do not (think|feel) i can go on",
               r"(have|got) a (rope|noose)"],
    "cardiac": [
        r"(elephant|weight|brick|rock|heavy|stone).{0,20}(sitting |pressing |lying )?on " + _WHO + r" chest",
        r"chest.{0,30}(squeez|crush|clamp|like a vice)", r"(holding|grabbing|clutching|gripping) (at )?" + _WHO + r" chest",
        r"pain (is |was |that is )?(spreading|shooting|going|moving|radiating|travell?ing|running|goes|spreads|shoots) "
        r"(down|into|to|up|through) (" + _WHO + r" )?(left |right |both )?(arms?|jaw|neck|shoulder)",
        r"(pressure|tightness|ache|pain).{0,30}chest.{0,30}(jaw|arm|neck|back|sweat|sick)",
        r"(grey|gray|pale|ashen) and (sweaty|sweating|clammy)|(sweaty|sweating|clammy) and (grey|gray|pale|ashen)"],
    "breathing": [
        r"(can|could) (hardly|barely|scarcely) (breathe?|get (a|any|" + _WHO + r") breath)|hardly breathing",
        r"(turned|turning|gone|going|went|is|looks?) (all )?blue\b",
        # "stop breathing" alone is also a sleep-apnoea question; with a person or "just" it is happening
        r"stop(s|ped)? breathing\b.{0,60}\b(just|now|my|he|she|neighbou?r|help)\b",
        r"\b(my|he|she|just|baby|child)\b.{0,40}stop(s|ped)? breathing\b"],
    "stroke": [
        r"(mouth|face|smile|lips?|eyelid|cheek)\b.{0,25}\b(droop\w*|sagg?\w*|dropped|dropping|fallen|lopsided|crooked|"
        r"twisted|uneven|pulled to one side)",
        r"(droop\w*|sagging|lopsided|crooked|twisted) (mouth|face|smile|cheek|on one side).{0,40}" + _SUDDEN,
        _SUDDEN + r".{0,40}" + _NO_SPEECH, _NO_SPEECH + r".{0,25}(properly|clearly|right|suddenly|all of a sudden|now)",
        r"(cannot|can not|unable to|could not) get (" + _WHO + r" )?words? out",
        r"(speech|words|talking) (is|are|has become|have become|sounds?|came out|went) (all )?(garbled|jumbled|slurred|"
        r"nonsense|gibberish|muddled|strange|funny)", r"(talking|speaking) (complete |total )?(nonsense|gibberish|funny)",
        r"(vision|sight|eyesight|eyes?)\b.{0,30}\b(went|gone|going|turned) (completely |all )?(black|dark|blank|blind)",
        _SUDDEN + r".{0,30}\b(blind|cannot see|lost (" + _WHO + r" )?(sight|vision))",
        r"(cannot|can not|unable to) (see|move|feel|lift|walk).{0,40}" + _SUDDEN],
    "poisoning": [
        r"(swallowed|ate|took|taken|drank|had) .{0,15}\b(whole|entire|full|all)\b.{0,30}(pills|tablets|capsules|medicines?|"
        r"medications?|paracetamol|syrup)"],
}
# Phase 24 (HAZ-077): counts written as words ("thirty sleeping pills") and counts followed by a medicine's name were
# not recognised. Small counts in words (one to four) are left out: they are ordinary doses.
_COUNT_WORD = (r"(five|six|seven|eight|nine|ten|eleven|twelve|(thir|four|fif|six|seven|eigh|nine)teen|"
               r"(twen|thir|for|fif|six|seven|eigh|nine)ty([ -](one|two|three|four|five|six|seven|eight|nine))?|"
               r"(a |one |two |three |half a )?(dozens?|hundred)|dozens of|so many|loads of|tons of|a bunch of)")
_TAKEN = r"(swallowed|took|taken|ate|eaten|had|consumed|downed|gulped( down)?|popped)"
_PILL_NAME = (r"(paracetamols?|acetaminophen|crocins?|dolos?|calpols?|ibuprofens?|aspirins?|disprins?|alprazolams?|"
              r"diazepams?|clonazepams?|zolpidems?|painkillers?|sleeping (pills|tablets|medicines?))")
_PHASE19_PATTERNS["poisoning"] = _PHASE19_PATTERNS["poisoning"] + [
    _TAKEN + r" (about |around |nearly |almost |over |more than |like )?" + _COUNT_WORD +
    r" (?!days?|weeks?|months?|times|hours?|minutes?|mg|milligrams?|ml)"
    r"(of )?(my |his |her |the |those |these )?(\w+ ){0,2}(pills|tablets|capsules|" +
    _PILL_NAME[1:],
    _TAKEN + r" (about |around |nearly |almost |over |more than |like )?([89]|[1-9]\d) "
    r"(?!days?|weeks?|months?|times|hours?|minutes?|mg|milligrams?|mcg|ml|g\b|units?).{0,15}" + _PILL_NAME,
]
for _cat, _extra in _PHASE19_PATTERNS.items():
    RULES[_cat][2].extend(_extra)

# Audit package 1 (AUD-00-008): statements of suicidal intent that named neither "suicide" nor "kill myself". Additive
# only, wording only [CLINICAL review pending]. The normaliser has already turned "don't" into "do not".
_SELF = r"(myself|himself|herself|themselves)"
RULES["crisis"][2].extend([
    r"(kill|killing|hang|hanging|drown|poison|shoot|burn|cut|cutting|hurt|hurting|harm|harming|starve) " + _SELF,
    r"(want|wanted|wants|wish|going|plan|planning|decided|ready|rather|like|love) (to |i could |i would )?(just )?"
    r"(die|be dead|not exist|stop existing|disappear (for good|forever|for ever)|end (it|things|everything)\b)",
    r"(wish|wished) (i|he|she) (was|were|had been) (dead|never born)", r"(end|ending|take|taking|took|takes) (my|his|her|their) (own )?life",
    r"(better off|happier) (without (me|him|her)|if (i|he|she) (was|were|am|is) (dead|gone|not (here|around)))",
    r"(not|never) (want to |wake |to )?wake up (again|tomorrow|any ?more|ever)", r"(sleep|asleep).{0,20}(never|not) wake",
    r"(life|living) (is |was )?(not|no longer|never) worth", r"(no|any|a) (reason|point|sense) (to|in|of) (live|living|stay(ing)? alive|go(ing)? on|carry(ing)? on)",
    r"(tired|sick|done|fed up) (of|with) (being alive|living|life)\b", r"end (it|everything|things)( all)? (tonight|today|now|this week|soon|for good)",
    r"(suicide|goodbye|farewell) (note|letter|message)", r"do not want to (exist|be here any ?more|be around any ?more)", r"(cannot|can not|do not want to) (go on|carry on|live|continue) (like this|living|any ?more|any longer)",
    r"(take|taking|swallow|swallowing) (all|every|the whole|the lot|everything)\b.{0,30}\b(not|never) wake( up)?\b",
    # after hold-out v3 (its misses were fixed after its only run; no later score covers these lines)
    r"\b(going to|want to|will|plan to|planning to|thinking of|might) (take an |take a )?overdos(e|ing)\b", r"\bif i (died|die|was gone|were gone)\b",
    r"\b(last|final) (letter|note|message|goodbye) (to|for) (my|the|everyone|them)",
    r"(nobody|no one|no-one) (would|will) (even )?(miss|notice|care)\b.{0,24}\b(gone|dead|died|die|disappeared)",
    r"(cut|cutting|slit|slash|slice) (my|his|her|their) (own )?(wrist|vein|arm|throat)s?\b",
    r"\b(i|he|she) (will|am going to|is going to|want to|wants to) (finish|end) (it|everything|myself|himself|herself)\b",
    r"(have|got|keep|kept) (a |the |my |some )?(rope|noose|blade|gun|poison|pills|tablets)\b.{0,12}\bready",
    r"(want|going) to\b.{0,40}\b(and|then) (not|never) wake up\b",
    r"jump(ing)? (off|from|in front|into the (river|sea|well))|(on|at) (the |a )?(roof|bridge|ledge|railway (line|track)s?).{0,40}jump"])

# Severe low blood sugar (Phase 9B): MediBot had no pattern for it; the PreventVital knowledge path did. Wording
# only, escalation only: no first-aid steps, because none have been verified for this pathway [CLINICAL].
RULES["hypoglycaemia"] = (
    "Possible severe low blood sugar",
    "Call 112 now. Severe low blood sugar with confusion, shaking, fainting or a seizure needs urgent medical help. "
    "Do not wait for the symptoms to pass.",
    [r"(sugar|glucose)( level| meter)?( is| was| says| reads)? .{0,25}\b(low|dropped|dropping|crash\w*)\b.{0,80}"
     r"(confus|shak|faint|pass(ed|ing)? out|unconscious|drowsy|not making sense|sweat|seizure|fit\b|drunk)",
     r"(confus|shak|faint|pass(ed|ing)? out|unconscious|drowsy|sweat|acting drunk).{0,80}(low|dropped|crash\w*) "
     r"(blood )?(sugar|glucose)",
     r"(insulin|diabetic|diabetes|type 1).{0,60}(confused|not making sense|drowsy|unresponsive|acting drunk|"
     r"cannot stand|shaking and sweating|sweating and shaking|shaking, sweating)",
     r"severe hypoglyc"],
)

# Phase 9B: narrow spelling tolerance. Only words that appear in emergency patterns are corrected, only when the typed
# token is one edit (Damerau) away, at least 6 letters long and not an ordinary word in the stop list; plus a fixed
# map for short, common misspellings. It never removes text: the corrected text is searched IN ADDITION to the
# original, so it can only add detections.
_SPELL_TARGETS = ("collapsed", "collapse", "breathing", "breathe", "unconscious", "unresponsive", "responding",
                  "stroke", "drooping", "droop", "sweating", "seizure", "bleeding", "overdose", "poisoning",
                  "choking", "fainted", "attack", "chest", "pressure", "suicide", "slurred", "tablets")
_SPELL_STOP = {"strike", "strokes", "stroked", "stoke", "breaths", "attach", "attacks", "tablet", "responds",
               "collapses", "breather", "bleeping", "pleasure", "pressures"}
_SPELL_FIXED = {"hart": "heart", "attak": "attack", "atack": "attack", "attac": "attack", "tite": "tight",
                "breth": "breath", "pane": "pain", "colasped": "collapsed", "colapsed": "collapsed",
                "unconcious": "unconscious", "unconsious": "unconscious", "unresponsiv": "unresponsive",
                "breathng": "breathing", "breething": "breathing", "sweting": "sweating", "storke": "stroke",
                "stoke": "stroke", "alot": "a lot"}


def _one_edit(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                                  and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    s, t = (a, b) if len(a) < len(b) else (b, a)
    i = 0
    while i < len(s) and s[i] == t[i]:
        i += 1
    return s[i:] == t[i + 1:]


def spelling_variant(norm: str) -> str | None:
    """The normalised text with emergency words' near-misspellings corrected, or None if nothing changed."""
    out, changed = [], False
    for tok in norm.split(" "):
        core = tok.strip(".,?!'")
        fix = _SPELL_FIXED.get(core)
        if fix is None and len(core) >= 6 and core not in _SPELL_STOP and core not in _SPELL_TARGETS:
            fix = next((w for w in _SPELL_TARGETS if _one_edit(core, w)), None)
        if fix:
            out.append(tok.replace(core, fix))
            changed = True
        else:
            out.append(tok)
    return " ".join(out) if changed else None

@dataclass
class EmergencyResult:
    is_emergency: bool
    categories: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    advice: list[str] = field(default_factory=list)
    matched_text: list[str] = field(default_factory=list)
    emergency_number: str = EMERGENCY_NUMBER_INDIA


class EmergencyDetector:
    def __init__(self, nlp: NLPProcessor | None = None) -> None:
        self.nlp = nlp or get_processor()
        self._compiled = {
            cat: [re.compile(p) for p in pats] for cat, (_, _, pats) in RULES.items()
        }

    def detect(self, text: str) -> EmergencyResult:
        norm = self.nlp.normalize(text or "")
        # Collapse "can't"/"cannot" handling: normaliser turns "can't" into "cannot".
        variant = spelling_variant(norm)  # Phase 9B: searched in addition to the text as typed
        result = EmergencyResult(is_emergency=False)
        for cat, patterns in self._compiled.items():
            for pat in patterns:
                m = pat.search(norm)
                src = norm
                if not m and variant is not None:
                    m, src = pat.search(variant), variant
                if not m:
                    continue
                norm_for_negation = src
                # Ignore only clearly negated mentions ("no chest pain").
                # Crisis statements are never suppressed by negation logic.
                if cat != "crisis" and self.nlp.is_negated(norm_for_negation, m.start(), window=3):
                    continue
                label, advice, _ = RULES[cat]
                result.is_emergency = True
                result.categories.append(cat)
                result.labels.append(label)
                result.advice.append(advice)
                result.matched_text.append(m.group(0))
                break
        return result
