"""
Preventive health program configuration schemas (PR 7).

Two governed configuration kinds, both versioned, checksummed and approved only by a clinician
through the shared registry (clinical/governance.Registry):

ProgramConfig            one version of one educational program: content (goals, activities, duration,
                         follow-up guidance, references, limitations), the population it is written for,
                         the user interest topics it covers and, OPTIONALLY, eligibility criteria.
                         A program without `eligibility` is a general educational program: it can be
                         browsed and joined, but never produces a personalised eligibility claim.
PrioritizationPolicy     one version of an explicit, ordered list of programs / categories used to select at
                         most ONE primary recommendation among programs the user is eligible for. No scores,
                         no weights: position in the list is the only ordering; ties are broken by program id.

Eligibility criteria are declarative trees, reusing the PR 6 risk rule node types (compare, between,
interpretation, repeated) for confirmed lab observations, plus two leaves:
  {"risk_flag": {"ref": r}}                    an approved PR 6 risk rule's state for this user
                                               (true: rule_matched; false: rule_not_matched / not_applicable;
                                               unknown otherwise)
  {"vital_score": {"op": "lt", "value": "x"}}  the user's Vital Score, ONLY when its methodology is approved
                                               (demonstration programs may read a demonstration score)
No expressions, no code, no eval.

Nothing here contains clinical criteria. Categories are names; every threshold, population, duration,
interval and follow-up text must come from an approved, cited source. Synthetic configurations
(`synthetic: true`, id prefix `synthetic-`) exist for development and tests only.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..clinical.schema import Population, SourceReference, decimal_text
from ..risk.config import FORBIDDEN_KEYS, Between, Compare, Interp, MissingData, ObservationSpec, Repeated

# Categories named in the PR 7 brief. More can be added by configuration (a validated slug and label).
PROGRAM_CATEGORIES = {
    "diabetes_prevention": "Diabetes prevention",
    "heart_health": "Heart health",
    "nutrition_improvement": "Nutrition improvement",
    "weight_management": "Weight management",
    "vitamin_deficiency_education": "Vitamin deficiency education",
}

ACTIVITY_KINDS = {
    "general_health_education": "General health education",
    "nutrition_awareness": "Nutrition awareness",
    "physical_activity_education": "Physical activity education",
    "health_monitoring_reminder": "Health monitoring reminder",
    "follow_up_lab_test_reminder": "Follow-up laboratory test reminder",
    "goal_check_in": "Health goal check-in",
}
# Reminder intervals of these kinds are clinical follow-up intervals: they need an approved source.
CLINICAL_INTERVAL_KINDS = ("health_monitoring_reminder", "follow_up_lab_test_reminder")

MAX_DEPTH = 6
MAX_LEAVES = 40
_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{2,79}$")
_SLUG = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
# Content must not promise outcomes or make diagnoses. A guard against obvious wording, not a review substitute.
_FORBIDDEN_WORDING = re.compile(
    r"\b(guarantee\w*|cures?|cured|reverses?|reversed|will prevent|diagnos\w*|you have|risk[- ]free)\b|\b100 ?%",
    re.I)


def _texts(items: list[str], lo: int = 3, hi: int = 600) -> list[str]:
    for item in items:
        if not lo <= len(item) <= hi:
            raise ValueError(f"each text must be {lo}-{hi} characters")
        if _FORBIDDEN_WORDING.search(item):
            raise ValueError("program text must not promise outcomes or use diagnostic wording")
    return items


class RiskEvidence(BaseModel):
    """A PR 6 risk rule whose state the eligibility criteria read."""

    model_config = _STRICT
    ref: str
    rule_id: str
    version: int | None = Field(default=None, ge=1)  # pin a version; None accepts the active version
    required: bool = True

    @field_validator("ref")
    @classmethod
    def _ref(cls, v):
        if not _SLUG.match(v):
            raise ValueError("ref must be lowercase letters, digits and _")
        return v


class VitalScoreEvidence(BaseModel):
    model_config = _STRICT
    required: bool = True


class RiskFlagLeaf(BaseModel):
    model_config = _STRICT
    ref: str


class VitalScoreLeaf(BaseModel):
    model_config = _STRICT
    op: Literal["lt", "le", "gt", "ge", "eq"]
    value: str

    @field_validator("value")
    @classmethod
    def _value(cls, v):
        return decimal_text(v)


_NODE_KEYS = ("all", "any", "compare", "between", "interpretation", "repeated", "risk_flag", "vital_score")


class ProgramNode(BaseModel):
    """Exactly one key per node."""

    model_config = _STRICT
    all: list[ProgramNode] | None = Field(default=None, min_length=1, max_length=20)
    any: list[ProgramNode] | None = Field(default=None, min_length=1, max_length=20)
    compare: Compare | None = None
    between: Between | None = None
    interpretation: Interp | None = None
    repeated: Repeated | None = None
    risk_flag: RiskFlagLeaf | None = None
    vital_score: VitalScoreLeaf | None = None

    @model_validator(mode="after")
    def _one(self):
        present = [k for k in _NODE_KEYS if getattr(self, k) is not None]
        if len(present) != 1:
            raise ValueError(f"each condition node must have exactly one of {', '.join(_NODE_KEYS)}")
        return self

    def kind(self) -> str:
        return next(k for k in _NODE_KEYS if getattr(self, k) is not None)


ProgramNode.model_rebuild()


def _walk(node: ProgramNode, depth: int = 1):
    if depth > MAX_DEPTH:
        raise ValueError(f"conditions are nested more than {MAX_DEPTH} levels deep")
    k = node.kind()
    if k in ("all", "any"):
        for child in getattr(node, k):
            yield from _walk(child, depth + 1)
    else:
        yield k, getattr(node, k)


class Eligibility(BaseModel):
    """Clinical eligibility criteria. Their declared evidence is the program's required evidence."""

    model_config = _STRICT
    observations: list[ObservationSpec] = Field(default_factory=list, max_length=20)
    risk_rules: list[RiskEvidence] = Field(default_factory=list, max_length=20)
    vital_score: VitalScoreEvidence | None = None
    criteria: ProgramNode
    exclusions: ProgramNode | None = None   # matched exclusions make the user not eligible
    missing_data: MissingData = Field(default_factory=MissingData)

    @model_validator(mode="after")
    def _consistent(self):
        obs_refs = [o.ref for o in self.observations]
        risk_refs = [r.ref for r in self.risk_rules]
        if len(set(obs_refs + risk_refs)) != len(obs_refs) + len(risk_refs):
            raise ValueError("evidence refs must be unique across observations and risk rules")
        leaves = list(_walk(self.criteria)) + (list(_walk(self.exclusions)) if self.exclusions else [])
        if len(leaves) > MAX_LEAVES:
            raise ValueError(f"at most {MAX_LEAVES} conditions per program")
        used_obs = {leaf.obs for kind, leaf in leaves if kind in ("compare", "between", "interpretation", "repeated")}
        used_risk = {leaf.ref for kind, leaf in leaves if kind == "risk_flag"}
        uses_score = any(kind == "vital_score" for kind, _ in leaves)
        for used, declared, what in ((used_obs, set(obs_refs), "observations"), (used_risk, set(risk_refs),
                                                                                  "risk rules")):
            if used - declared:
                raise ValueError(f"conditions reference undeclared {what}: {', '.join(sorted(used - declared))}")
            if declared - used:
                raise ValueError(f"declared {what} are not used by any condition: "
                                 f"{', '.join(sorted(declared - used))}")
        if uses_score != (self.vital_score is not None):
            raise ValueError("declare vital_score evidence exactly when a condition uses the vital_score leaf")
        required = [o for o in self.observations if o.required] + [r for r in self.risk_rules if r.required]
        if not required and not (self.vital_score and self.vital_score.required):
            raise ValueError("eligibility criteria need at least one required piece of evidence")
        return self


class Activity(BaseModel):
    model_config = _STRICT
    activity_id: str
    kind: Literal[tuple(ACTIVITY_KINDS)]  # type: ignore[valid-type]
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=3, max_length=1500)
    repeat_interval_days: int | None = Field(default=None, ge=1, le=730)
    interval_source: SourceReference | None = None   # required for clinical reminder intervals
    content_sources: list[SourceReference] = Field(default_factory=list, max_length=10)

    @field_validator("activity_id")
    @classmethod
    def _aid(cls, v):
        if not _SLUG.match(v):
            raise ValueError("activity_id must be lowercase letters, digits and _")
        return v

    @model_validator(mode="after")
    def _interval(self):
        _texts([self.title, self.description], 3, 1500)
        if self.kind in CLINICAL_INTERVAL_KINDS and self.repeat_interval_days and self.interval_source is None:
            raise ValueError(f"activity {self.activity_id}: a {self.kind.replace('_', ' ')} interval needs an "
                             "approved interval_source")
        if self.interval_source is not None and self.repeat_interval_days is None:
            raise ValueError(f"activity {self.activity_id}: interval_source given without repeat_interval_days")
        return self


class Duration(BaseModel):
    """Only when an approved source specifies it."""

    model_config = _STRICT
    weeks: int = Field(ge=1, le=104)
    source: SourceReference


class ProgramConfig(BaseModel):
    model_config = _STRICT
    program_id: str
    version: int = Field(ge=1)
    category: str
    category_label: str | None = Field(default=None, min_length=3, max_length=80)  # required for new categories
    name: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=2000)
    synthetic: bool = False
    educational_goals: list[str] = Field(min_length=1, max_length=10)
    population: Population
    interest_topics: list[str] = Field(default_factory=list, max_length=10)
    eligibility: Eligibility | None = None
    activities: list[Activity] = Field(min_length=1, max_length=30)
    duration: Duration | None = None
    follow_up_guidance: list[str] = Field(default_factory=list, max_length=10)  # approved text, shown when eligible
    clinical_references: list[SourceReference] = Field(min_length=1, max_length=30)
    limitations: list[str] = Field(min_length=1, max_length=30)
    effective_date: date
    expiry_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("program_id")
    @classmethod
    def _pid(cls, v):
        if not _ID.match(v):
            raise ValueError("program_id must be 3-80 characters: lowercase letters, digits, . _ -")
        return v

    @field_validator("category")
    @classmethod
    def _cat(cls, v):
        if not _SLUG.match(v):
            raise ValueError("category must be a lowercase slug (letters, digits, _)")
        return v

    @field_validator("interest_topics")
    @classmethod
    def _topics(cls, v):
        if len(set(v)) != len(v) or not all(_SLUG.match(t) for t in v):
            raise ValueError("interest_topics must be unique lowercase slugs")
        return v

    @field_validator("educational_goals", "follow_up_guidance", "limitations")
    @classmethod
    def _text_lists(cls, v):
        return _texts(v)

    @model_validator(mode="after")
    def _consistent(self):
        _texts([self.name, self.description], 3, 2000)
        if self.synthetic != self.program_id.startswith("synthetic-"):
            raise ValueError("synthetic programs (and only they) must use a program_id starting 'synthetic-'")
        if self.category not in PROGRAM_CATEGORIES and not self.category_label:
            raise ValueError("a new category needs a category_label")
        if self.expiry_date is not None and self.expiry_date <= self.effective_date:
            raise ValueError("expiry_date must be after effective_date")
        ids = [a.activity_id for a in self.activities]
        if len(set(ids)) != len(ids):
            raise ValueError("activity ids must be unique")
        if self.follow_up_guidance and self.eligibility is None:
            raise ValueError("follow_up_guidance is shown only with approved eligibility criteria")
        return self

    def label(self) -> str:
        return self.category_label or PROGRAM_CATEGORIES.get(self.category, self.category)


class PolicyEntry(BaseModel):
    model_config = _STRICT
    program_id: str | None = None
    category: str | None = None

    @model_validator(mode="after")
    def _one(self):
        if (self.program_id is None) == (self.category is None):
            raise ValueError("each order entry names exactly one of program_id or category")
        return self

    def key(self) -> tuple[str, str]:
        return ("program_id", self.program_id) if self.program_id else ("category", self.category)


class PrioritizationPolicy(BaseModel):
    model_config = _STRICT
    policy_id: str
    version: int = Field(ge=1)
    title: str = Field(min_length=3, max_length=160)
    synthetic: bool = False
    rationale: str = Field(min_length=10, max_length=2000)   # why this order, as approved
    order: list[PolicyEntry] = Field(min_length=1, max_length=50)
    tie_break: Literal["program_id_then_version"] = "program_id_then_version"
    clinical_references: list[SourceReference] = Field(min_length=1, max_length=30)
    limitations: list[str] = Field(min_length=1, max_length=30)
    effective_date: date
    expiry_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("policy_id")
    @classmethod
    def _pid(cls, v):
        if not _ID.match(v):
            raise ValueError("policy_id must be 3-80 characters: lowercase letters, digits, . _ -")
        return v

    @field_validator("limitations")
    @classmethod
    def _lim(cls, v):
        return _texts(v)

    @model_validator(mode="after")
    def _consistent(self):
        if self.synthetic != self.policy_id.startswith("synthetic-"):
            raise ValueError("synthetic policies (and only they) must use a policy_id starting 'synthetic-'")
        if self.expiry_date is not None and self.expiry_date <= self.effective_date:
            raise ValueError("expiry_date must be after effective_date")
        keys = [e.key() for e in self.order]
        if len(set(keys)) != len(keys):
            raise ValueError("order entries must be unique")
        return self


def _no_approval_fields(data) -> dict:
    if not isinstance(data, dict):
        raise ValueError("configuration must be a JSON object")
    bad = FORBIDDEN_KEYS & set(data)
    if bad:
        raise ValueError(f"approval fields cannot be imported ({', '.join(sorted(bad))}); approval is recorded "
                         "only by the clinician review workflow")
    return data


def parse_program(data: dict) -> ProgramConfig:
    return ProgramConfig.model_validate(_no_approval_fields(data))


def parse_policy(data: dict) -> PrioritizationPolicy:
    return PrioritizationPolicy.model_validate(_no_approval_fields(data))
