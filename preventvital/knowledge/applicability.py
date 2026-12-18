"""
Phase 18B (I04): population applicability of evidence.

A source's applicability profile is read from its register metadata only (population and geography tags, audience,
content kind and the condition scope recorded at acquisition). Nothing is inferred from the text: a source tagged
`general` says nothing about pregnancy, children or kidney impairment, so those dimensions stay **unknown**.

`assess(profile, context, consented=...)` compares a source with a person's context, dimension by dimension:

  compatible     the source states it covers the person's group
  incompatible   the source states it is limited to a group the person is not in (e.g. pregnancy-only guidance for
                 a person recorded as not pregnant; paediatric guidance for an adult)
  unknown        the source does not say, or the person's characteristic is not recorded

Personal context is used only when the caller confirms an authorised, consented purpose (`consented=True`);
otherwise the result is `not_assessed`. Missing characteristics are never filled in: no age from a name, no sex from a
pronoun, no pregnancy from sex. The overall verdict is `incompatible` if any dimension is incompatible, `compatible`
only if every assessed dimension is compatible, else `unknown`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

DIMENSIONS = ("geography", "age_group", "sex", "pregnancy", "comorbidity", "renal_function", "hepatic_function",
              "care_setting")
AGE_GROUPS = ("children", "adolescents", "adults", "older_adults")
SOUTH_ASIA = {"india", "south_asia", "sri_lanka", "bangladesh", "pakistan", "nepal", "bhutan", "maldives"}
# care setting only where the source type itself states it (ICMR STWs are written per health-system level)
_SETTINGS = {"standard_treatment_workflow": "primary_and_secondary_care",
             "national_programme_training_manual": "primary_care_programme"}


@dataclass
class Profile:
    source_id: str
    geography: list[str]
    age_groups: list[str] | None          # None = not stated
    sex: list[str] | None
    pregnancy: str | None                  # "pregnancy_only" | None
    comorbidities: list[str] | None
    renal: str | None
    hepatic: str | None
    care_setting: str | None
    notes: list[str] = field(default_factory=list)


def profile_from_metadata(source_id: str, extra: dict, *, content_kind: str | None = None) -> Profile:
    pop = set(extra.get("population") or [])
    ages = sorted(pop & set(AGE_GROUPS)) or None
    sex = sorted({"female" for p in pop if p in ("women", "pregnancy")} | {"male" for p in pop if p == "men"}) or None
    scope = extra.get("condition_scope") or []
    comorb = sorted({c for c in scope if c in ("diabetes", "ckd", "hypertension", "heart_failure")}) or None
    return Profile(
        source_id=source_id, geography=sorted(extra.get("geography") or []), age_groups=ages, sex=sex,
        pregnancy="pregnancy_only" if pop == {"pregnancy"} or pop == {"pregnancy", "women"} else None,
        comorbidities=comorb, renal="ckd_population" if "ckd" in (comorb or []) else None, hepatic=None,
        care_setting=_SETTINGS.get(content_kind or ""),
        notes=["'general' population tag: special populations not stated"] if "general" in pop else [])


def _geo(profile: Profile, country: str | None) -> tuple[str, str]:
    if not country:
        return "unknown", "country not recorded"
    geos = set(profile.geography)
    c = country.lower()
    if c in geos:
        return "compatible", f"source covers {c}"
    if "global" in geos:
        return "compatible", "international source"
    if c in SOUTH_ASIA and geos & SOUTH_ASIA:
        return "compatible", "South Asian source"
    if geos:
        # a source for another country is not 'incompatible' medically; it is of uncertain local applicability
        return "unknown", f"source is for {', '.join(sorted(geos))}; local applicability not established"
    return "unknown", "geography not stated"


def assess(profile: Profile, context: dict | None, *, consented: bool) -> dict:
    if not consented or context is None:
        return {"verdict": "not_assessed", "reason": "personal context not authorised for this use",
                "dimensions": {}}
    dims: dict[str, dict] = {}

    def put(dim, status, why):
        dims[dim] = {"status": status, "basis": why}

    put("geography", *_geo(profile, context.get("country")))
    age = context.get("age_group")
    if age is None:
        put("age_group", "unknown", "age group not recorded")
    elif profile.age_groups is None:
        put("age_group", "unknown", "source does not state an age group")
    else:
        put("age_group", "compatible" if age in profile.age_groups else "incompatible",
            f"source limited to {', '.join(profile.age_groups)}")
    sex = context.get("sex")
    if sex is None or profile.sex is None:
        put("sex", "unknown", "sex not recorded" if sex is None else "source does not state a sex")
    else:
        put("sex", "compatible" if sex in profile.sex else "incompatible", f"source limited to {profile.sex}")
    preg = context.get("pregnant")  # True / False / None (unknown); never derived from sex
    if profile.pregnancy == "pregnancy_only":
        if preg is None:
            put("pregnancy", "unknown", "pregnancy status not recorded")
        else:
            put("pregnancy", "compatible" if preg else "incompatible", "source is pregnancy-specific")
    else:
        put("pregnancy", "unknown", "source does not address pregnancy" if preg else "not pregnancy-specific")
    for dim, key, prof in (("renal_function", "renal_impairment", profile.renal),
                           ("hepatic_function", "hepatic_impairment", profile.hepatic)):
        val = context.get(key)
        if val is None:
            put(dim, "unknown", f"{key.replace('_', ' ')} not recorded")
        elif prof is None:
            put(dim, "unknown", "source does not address this")
        else:
            put(dim, "compatible" if val else "unknown", f"source addresses {prof}")
    comorb = context.get("conditions")
    if comorb is None or profile.comorbidities is None:
        put("comorbidity", "unknown", "not recorded" if comorb is None else "source does not address comorbidity")
    else:
        put("comorbidity", "compatible" if set(comorb) & set(profile.comorbidities) else "unknown",
            f"source addresses {profile.comorbidities}")
    setting = context.get("care_setting")
    put("care_setting", "unknown" if not setting or not profile.care_setting else
        ("compatible" if setting in profile.care_setting else "unknown"), "care setting comparison")
    statuses = {d["status"] for d in dims.values()}
    verdict = "incompatible" if "incompatible" in statuses else (
        "compatible" if statuses == {"compatible"} else "unknown")
    return {"verdict": verdict, "dimensions": dims, "profile": asdict(profile)}


def coverage_summary(profiles: list[Profile]) -> dict:
    """How many sources state anything about each dimension (denominator: all profiles)."""
    n = len(profiles)
    stated = {
        "geography": sum(1 for p in profiles if p.geography),
        "india_or_south_asia": sum(1 for p in profiles if set(p.geography) & SOUTH_ASIA),
        "international": sum(1 for p in profiles if "global" in p.geography),
        "age_group": sum(1 for p in profiles if p.age_groups),
        "children": sum(1 for p in profiles if p.age_groups and "children" in p.age_groups),
        "older_adults": sum(1 for p in profiles if p.age_groups and "older_adults" in p.age_groups),
        "sex": sum(1 for p in profiles if p.sex),
        "pregnancy": sum(1 for p in profiles if p.pregnancy),
        "comorbidity": sum(1 for p in profiles if p.comorbidities),
        "renal_function": sum(1 for p in profiles if p.renal),
        "hepatic_function": sum(1 for p in profiles if p.hepatic),
        "care_setting": sum(1 for p in profiles if p.care_setting),
    }
    return {"sources": n, "stated": stated, "unknown": {k: n - v for k, v in stated.items()}}
