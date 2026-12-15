"""
Health risk rule configuration schema (PR 6).

A risk rule is ONE version of ONE declarative rule for ONE supported category. It names the
observations it reads (catalogue test, unit, recency, optional method / terminology
requirements), a population, and a condition tree built only from the node types below.
No expressions, no code, no eval: the engine walks this validated tree.

Condition nodes (JSON):
  {"all": [node, ...]}                         every child true
  {"any": [node, ...]}                         at least one child true
  {"compare": {"obs": ref, "op": "lt|le|gt|ge|eq", "value": "5.7"}}
  {"between": {"obs": ref, "low": "a", "high": "b", "low_inclusive": true, "high_inclusive": false}}
  {"interpretation": {"obs": ref, "states": ["above_reference_range", ...]}}
        the PR 4 deterministic interpretation state of that observation
  {"repeated": {"obs": ref, "op": "ge", "value": "x", "min_count": 2, "within_days": 365}}
        at least min_count confirmed results within the window satisfy the comparison
        (only where a rule explicitly needs history)

Supported categories are names only. No rule ships with this software; every threshold,
operator and window must come from an approved, cited clinical source. Synthetic rules
(`synthetic: true`, id prefix `synthetic-`) exist for development and tests only.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..clinical.schema import Population, SourceReference, decimal_text
from ..interpretation.engine import RESULT_STATES
from ..labs.catalogue import get_catalogue

# Supported categories (PR 6 brief). Names only: they are not diagnoses and carry no criteria.
RISK_CATEGORIES = {
    "prediabetes_indicators": "Prediabetes risk indicators",
    "dyslipidemia": "Dyslipidemia",
    "fatty_liver_pattern": "Fatty liver patterns",
    "anemia_indicators": "Anemia indicators",
    "vitamin_d_deficiency": "Vitamin D deficiency",
    "vitamin_b12_deficiency": "Vitamin B12 deficiency",
    "kidney_function_change": "Kidney function changes",
    "thyroid_imbalance": "Thyroid imbalance",
}

# Catalogue tests that exist today per category, and observations commonly discussed for the category that the
# catalogue does NOT contain. The second list is a gap inventory for the clinical team, not a requirement:
# whether any of them is needed depends on the approved rule. No LOINC codes or units are assumed for them.
CATEGORY_COVERAGE = {
    "prediabetes_indicators": {"available": ["hba1c", "glucose_fasting"],
                               "not_in_catalogue": ["oral glucose tolerance test (2-hour glucose)"]},
    "dyslipidemia": {"available": ["cholesterol_total", "ldl_cholesterol", "hdl_cholesterol", "triglycerides"],
                     "not_in_catalogue": ["non-HDL cholesterol", "apolipoprotein B", "lipoprotein(a)",
                                          "LDL method (direct vs calculated) is not recorded"]},
    "fatty_liver_pattern": {"available": ["alt", "ast"],
                            "not_in_catalogue": ["GGT", "platelet count", "albumin", "imaging findings",
                                                 "BMI / waist circumference", "alcohol intake"]},
    "anemia_indicators": {"available": ["hemoglobin"],
                          "not_in_catalogue": ["MCV / red-cell indices", "ferritin", "transferrin saturation",
                                               "reticulocyte count", "pregnancy status"]},
    "vitamin_d_deficiency": {"available": ["vitamin_d_25oh"], "not_in_catalogue": []},
    "vitamin_b12_deficiency": {"available": ["vitamin_b12"],
                               "not_in_catalogue": ["folate", "methylmalonic acid", "homocysteine"]},
    "kidney_function_change": {"available": ["creatinine"],
                               "not_in_catalogue": ["eGFR (needs an approved equation)", "urine albumin-creatinine "
                                                    "ratio", "urea / BUN", "cystatin C"]},
    "thyroid_imbalance": {"available": ["tsh"], "not_in_catalogue": ["free T4", "free T3", "thyroid antibodies"]},
}

FORBIDDEN_KEYS = {"review_status", "status", "approver", "approved_by", "approver_name", "approval_date",
                  "reviewer", "approved", "approving_clinician", "checksum"}
OPS = ("lt", "le", "gt", "ge", "eq")
MAX_DEPTH = 6
MAX_LEAVES = 40

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
_RULE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{2,79}$")
_REF = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
# Wording a rule's own label must not use: a flag is a pattern for follow-up, never a diagnosis.
_DIAGNOSTIC_WORDING = re.compile(r"\b(diagnos\w*|you have|confirmed|definitely|disease present)\b", re.I)


def _dec(v):
    return decimal_text(v)


class ObservationSpec(BaseModel):
    model_config = _STRICT
    ref: str
    test_id: str
    unit: str
    required: bool = True
    max_age_days: int = Field(ge=1, le=3650)
    method: str | None = Field(default=None, max_length=80)   # required laboratory method, if the source needs one
    loinc: str | None = Field(default=None, max_length=20)    # if set, the observation's LOINC must equal it
    require_verified_terminology: bool = False                # catalogue mapping must be terminology-approved

    @field_validator("ref")
    @classmethod
    def _ref(cls, v):
        if not _REF.match(v):
            raise ValueError("observation ref must be lowercase letters, digits and _")
        return v

    @model_validator(mode="after")
    def _catalogue(self):
        test = get_catalogue().tests.get(self.test_id)
        if test is None:
            raise ValueError(f"observation {self.ref}: test_id is not in the lab catalogue")
        if self.unit != test.canonical_unit and self.unit not in test.units:
            raise ValueError(f"observation {self.ref}: unit must be the test's canonical unit or a catalogue unit")
        return self


class Compare(BaseModel):
    model_config = _STRICT
    obs: str
    op: Literal["lt", "le", "gt", "ge", "eq"]
    value: str

    @field_validator("value")
    @classmethod
    def _value(cls, v):
        return _dec(v)


class Between(BaseModel):
    model_config = _STRICT
    obs: str
    low: str
    high: str
    low_inclusive: bool
    high_inclusive: bool

    @field_validator("low", "high")
    @classmethod
    def _bounds(cls, v):
        return _dec(v)

    @model_validator(mode="after")
    def _order(self):
        if Decimal(self.low) >= Decimal(self.high):
            raise ValueError("between: low must be below high")
        return self


class Interp(BaseModel):
    model_config = _STRICT
    obs: str
    states: list[str] = Field(min_length=1, max_length=len(RESULT_STATES))

    @field_validator("states")
    @classmethod
    def _states(cls, v):
        bad = set(v) - set(RESULT_STATES)
        if bad:
            raise ValueError(f"unknown interpretation states: {', '.join(sorted(bad))}")
        return v


class Repeated(BaseModel):
    model_config = _STRICT
    obs: str
    op: Literal["lt", "le", "gt", "ge", "eq"]
    value: str
    min_count: int = Field(ge=2, le=10)
    within_days: int = Field(ge=1, le=3650)

    @field_validator("value")
    @classmethod
    def _value(cls, v):
        return _dec(v)


class Node(BaseModel):
    """Exactly one key per node."""

    model_config = _STRICT
    all: list[Node] | None = Field(default=None, min_length=1, max_length=20)
    any: list[Node] | None = Field(default=None, min_length=1, max_length=20)
    compare: Compare | None = None
    between: Between | None = None
    interpretation: Interp | None = None
    repeated: Repeated | None = None

    @model_validator(mode="after")
    def _one(self):
        present = [k for k in ("all", "any", "compare", "between", "interpretation", "repeated")
                   if getattr(self, k) is not None]
        if len(present) != 1:
            raise ValueError("each condition node must have exactly one of all, any, compare, between, "
                             "interpretation, repeated")
        return self

    def kind(self) -> str:
        return next(k for k in ("all", "any", "compare", "between", "interpretation", "repeated")
                    if getattr(self, k) is not None)


Node.model_rebuild()


def _walk(node: Node, depth: int = 1):
    if depth > MAX_DEPTH:
        raise ValueError(f"conditions are nested more than {MAX_DEPTH} levels deep")
    k = node.kind()
    if k in ("all", "any"):
        for child in getattr(node, k):
            yield from _walk(child, depth + 1)
    else:
        yield getattr(node, k)


class MissingData(BaseModel):
    """`required_present`: any unusable REQUIRED observation makes the result insufficient_data, whatever the logic.
    `three_valued`: unknown inputs propagate (all: false wins; any: true wins); an unknown result is
    insufficient_data. In both, missing data is never treated as normal and never yields rule_not_matched
    on its own."""

    model_config = _STRICT
    policy: Literal["required_present", "three_valued"] = "required_present"


class RiskRuleConfig(BaseModel):
    model_config = _STRICT
    rule_id: str
    version: int = Field(ge=1)
    category: Literal[tuple(RISK_CATEGORIES)]  # type: ignore[valid-type]
    title: str = Field(min_length=3, max_length=200)
    flag_label: str = Field(min_length=3, max_length=160)   # shown when matched, e.g. "Pattern for follow-up: ..."
    synthetic: bool = False
    population: Population
    observations: list[ObservationSpec] = Field(min_length=1, max_length=20)
    condition: Node
    missing_data: MissingData = Field(default_factory=MissingData)
    clinical_references: list[SourceReference] = Field(min_length=1, max_length=30)
    limitations: list[str] = Field(min_length=1, max_length=30)
    follow_up_guidance: list[str] = Field(default_factory=list, max_length=10)  # approved text only; may be empty
    effective_date: date
    expiry_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("rule_id")
    @classmethod
    def _rid(cls, v):
        if not _RULE_ID.match(v):
            raise ValueError("rule_id must be 3-80 characters: lowercase letters, digits, . _ -")
        return v

    @field_validator("flag_label")
    @classmethod
    def _label(cls, v):
        if _DIAGNOSTIC_WORDING.search(v):
            raise ValueError("flag_label must not use diagnostic wording (a risk flag is not a diagnosis)")
        return v

    @field_validator("limitations", "follow_up_guidance")
    @classmethod
    def _texts(cls, v):
        for item in v:
            if not 3 <= len(item) <= 600:
                raise ValueError("each text must be 3-600 characters")
        return v

    @model_validator(mode="after")
    def _consistent(self):
        if self.synthetic != self.rule_id.startswith("synthetic-"):
            raise ValueError("synthetic rules (and only they) must use a rule_id starting 'synthetic-'")
        if self.expiry_date is not None and self.expiry_date <= self.effective_date:
            raise ValueError("expiry_date must be after effective_date")
        refs = [o.ref for o in self.observations]
        if len(set(refs)) != len(refs):
            raise ValueError("observation refs must be unique")
        leaves = list(_walk(self.condition))
        if len(leaves) > MAX_LEAVES:
            raise ValueError(f"at most {MAX_LEAVES} comparisons per rule")
        used = {leaf.obs for leaf in leaves}
        unknown = used - set(refs)
        if unknown:
            raise ValueError(f"conditions reference undeclared observations: {', '.join(sorted(unknown))}")
        unused = set(refs) - used
        if unused:
            raise ValueError(f"declared observations are not used by any condition: {', '.join(sorted(unused))}")
        if not any(o.required for o in self.observations):
            raise ValueError("a rule needs at least one required observation")
        return self


def parse_config(data: dict) -> RiskRuleConfig:
    """Validate an imported rule. Approval information can never be imported."""
    if not isinstance(data, dict):
        raise ValueError("configuration must be a JSON object")
    bad = FORBIDDEN_KEYS & set(data)
    if bad:
        raise ValueError(f"approval fields cannot be imported ({', '.join(sorted(bad))}); approval is recorded "
                         "only by the clinician review workflow")
    return RiskRuleConfig.model_validate(data)


__all__ = ["RISK_CATEGORIES", "CATEGORY_COVERAGE", "RiskRuleConfig", "Node", "parse_config", "OPS"]
