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
         r"(lips|face|fingers?|nails?) (are |is )?(turning |turned |going )?(blue|grey|gray)",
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
        result = EmergencyResult(is_emergency=False)
        for cat, patterns in self._compiled.items():
            for pat in patterns:
                m = pat.search(norm)
                if not m:
                    continue
                # Ignore only clearly negated mentions ("no chest pain").
                # Crisis statements are never suppressed by negation logic.
                if cat != "crisis" and self.nlp.is_negated(norm, m.start(), window=3):
                    continue
                label, advice, _ = RULES[cat]
                result.is_emergency = True
                result.categories.append(cat)
                result.labels.append(label)
                result.advice.append(advice)
                result.matched_text.append(m.group(0))
                break
        return result
