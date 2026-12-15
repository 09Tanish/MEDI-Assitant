"""
Vital Score configuration schema (PR 5).

A scoring configuration describes ONE version of ONE scoring formula: its domains,
which laboratory parameters feed each domain, weights, how a measured value is
normalised to a score, how missing and old data are handled, how confidence is
reported, its clinical references and limitations.

**No production configuration ships with this repository.** Domain lists, weights,
normalisation points and recency windows must come from an approved clinical
methodology. This module only validates structure. The proposed domain ids below
are names, not approved categories.

Like PR 4 clinical rules, a configuration never carries its own approval: approval
fields are written only by the clinician review workflow, and importing a config
that contains them is refused. Synthetic configurations (`synthetic: true`, id
prefix `synthetic-`) exist for development and tests only and never produce a
score in production.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..clinical.schema import Population, SourceReference, decimal_text
from ..labs.catalogue import get_catalogue

# Proposed domain ids (PR 5 brief). Names only: not clinically approved categories, and a configuration
# may use any subset or other ids.
PROPOSED_DOMAINS = {
    "metabolic": "Metabolic health",
    "heart": "Heart health",
    "liver_kidney": "Liver and kidney health",
    "nutrition": "Nutrition",
    "lifestyle": "Lifestyle",
}
REVIEW_STATUSES = ("draft", "approved", "retired", "rejected", "demo_active")
FORBIDDEN_KEYS = {"review_status", "status", "approver", "approved_by", "approver_name", "approval_date",
                  "reviewer", "approved", "approving_clinician"}

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
_FORMULA_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{2,79}$")
_ITEM_ID = re.compile(r"^[a-z][a-z0-9_]{1,39}$")


def _positive(v: str) -> str:
    decimal_text(v)
    if Decimal(v) <= 0:
        raise ValueError("weights must be greater than zero")
    return v


def _fraction(v: str) -> str:
    decimal_text(v)
    if not Decimal(0) <= Decimal(v) <= Decimal(1):
        raise ValueError("must be between 0 and 1")
    return v


class Scale(BaseModel):
    model_config = _STRICT
    min: str = "0"
    max: str = "100"
    decimal_places: int = Field(default=1, ge=0, le=3)

    @field_validator("min", "max")
    @classmethod
    def _dec(cls, v):
        return decimal_text(v)

    @model_validator(mode="after")
    def _order(self):
        if Decimal(self.min) >= Decimal(self.max):
            raise ValueError("scale min must be below max")
        return self


class NormBand(BaseModel):
    model_config = _STRICT
    low: str | None = None
    high: str | None = None
    low_inclusive: bool = True
    high_inclusive: bool = False
    score: str

    @field_validator("low", "high", "score")
    @classmethod
    def _dec(cls, v):
        return decimal_text(v)

    @model_validator(mode="after")
    def _bounds(self):
        if self.low is None and self.high is None:
            raise ValueError("a band needs a low or a high bound")
        if self.low is not None and self.high is not None and Decimal(self.low) >= Decimal(self.high):
            raise ValueError("band low must be below high")
        return self


class Normalization(BaseModel):
    """How a measured value becomes a parameter score on the configured scale.

    piecewise_linear: straight lines between (value, score) points; `outside_range` says what happens beyond
    the first/last point ("exclude": the parameter is reported as not scorable; "clamp": the end score is used).
    bands: the score of the band containing the value; a value in no band is not scorable.
    """

    model_config = _STRICT
    method: Literal["piecewise_linear", "bands"]
    points: list[tuple[str, str]] = Field(default_factory=list, max_length=50)
    outside_range: Literal["exclude", "clamp"] = "exclude"
    bands: list[NormBand] = Field(default_factory=list, max_length=20)

    @field_validator("points")
    @classmethod
    def _points(cls, v):
        for x, y in v:
            decimal_text(x)
            decimal_text(y)
        xs = [Decimal(x) for x, _ in v]
        if any(b <= a for a, b in zip(xs, xs[1:], strict=False)):
            raise ValueError("normalization points must have strictly increasing values")
        return v

    @model_validator(mode="after")
    def _shape(self):
        if self.method == "piecewise_linear" and (len(self.points) < 2 or self.bands):
            raise ValueError("piecewise_linear needs at least two points and no bands")
        if self.method == "bands" and (not self.bands or self.points):
            raise ValueError("bands normalization needs bands and no points")
        return self


class Domain(BaseModel):
    model_config = _STRICT
    id: str
    label: str = Field(min_length=2, max_length=80)
    weight: str

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        if not _ITEM_ID.match(v):
            raise ValueError("domain id must be lowercase letters, digits and _")
        return v

    @field_validator("weight")
    @classmethod
    def _w(cls, v):
        return _positive(v)


class Parameter(BaseModel):
    model_config = _STRICT
    id: str
    domain: str
    source: Literal["lab"] = "lab"  # only confirmed laboratory results exist as inputs in this phase
    test_id: str
    unit: str
    weight: str
    normalization: Normalization
    label: str | None = Field(default=None, max_length=80)

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        if not _ITEM_ID.match(v):
            raise ValueError("parameter id must be lowercase letters, digits and _")
        return v

    @field_validator("weight")
    @classmethod
    def _w(cls, v):
        return _positive(v)


class MissingData(BaseModel):
    """Missing inputs are excluded and the remaining weights renormalised. They are never scored as poor."""

    model_config = _STRICT
    policy: Literal["exclude_and_renormalize"] = "exclude_and_renormalize"
    min_domain_coverage: str          # share of a domain's parameter weight that must be present
    min_overall_coverage: str         # weighted share of all inputs that must be present for an overall score
    min_scored_domains: int = Field(ge=1, le=10)

    @field_validator("min_domain_coverage", "min_overall_coverage")
    @classmethod
    def _f(cls, v):
        return _fraction(v)


class Recency(BaseModel):
    model_config = _STRICT
    policy: Literal["latest_within_window"] = "latest_within_window"
    max_age_days: int = Field(ge=1, le=3650)


class ConfidenceBand(BaseModel):
    model_config = _STRICT
    min_coverage: str
    label: str = Field(min_length=2, max_length=60)

    @field_validator("min_coverage")
    @classmethod
    def _f(cls, v):
        return _fraction(v)


class Confidence(BaseModel):
    """Confidence is reported as weighted input coverage; optional labels must come from the methodology."""

    model_config = _STRICT
    method: Literal["weighted_input_coverage"] = "weighted_input_coverage"
    bands: list[ConfidenceBand] = Field(default_factory=list, max_length=6)


class ScoringConfig(BaseModel):
    model_config = _STRICT
    formula_id: str
    version: int = Field(ge=1)
    title: str = Field(min_length=3, max_length=200)
    synthetic: bool = False
    population: Population
    scale: Scale = Field(default_factory=Scale)
    domains: list[Domain] = Field(min_length=1, max_length=10)
    parameters: list[Parameter] = Field(min_length=1, max_length=60)
    missing_data: MissingData
    recency: Recency
    confidence: Confidence = Field(default_factory=Confidence)
    clinical_references: list[SourceReference] = Field(min_length=1, max_length=30)
    limitations: list[str] = Field(min_length=1, max_length=30)
    effective_date: date
    expiry_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("formula_id")
    @classmethod
    def _fid(cls, v):
        if not _FORMULA_ID.match(v):
            raise ValueError("formula_id must be 3-80 characters: lowercase letters, digits, . _ -")
        return v

    @field_validator("limitations")
    @classmethod
    def _lims(cls, v):
        for item in v:
            if not 3 <= len(item) <= 500:
                raise ValueError("each limitation must be 3-500 characters")
        return v

    @model_validator(mode="after")
    def _consistent(self):
        if self.synthetic != self.formula_id.startswith("synthetic-"):
            raise ValueError("synthetic configurations (and only they) must use a formula_id starting 'synthetic-'")
        if self.expiry_date is not None and self.expiry_date <= self.effective_date:
            raise ValueError("expiry_date must be after effective_date")
        dom_ids = [d.id for d in self.domains]
        if len(set(dom_ids)) != len(dom_ids):
            raise ValueError("domain ids must be unique")
        par_ids = [p.id for p in self.parameters]
        if len(set(par_ids)) != len(par_ids):
            raise ValueError("parameter ids must be unique")
        empty = set(dom_ids) - {p.domain for p in self.parameters}
        if empty:
            raise ValueError(f"every domain needs at least one parameter (none for: {', '.join(sorted(empty))})")
        if self.missing_data.min_scored_domains > len(self.domains):
            raise ValueError("min_scored_domains is larger than the number of domains")
        lo, hi = Decimal(self.scale.min), Decimal(self.scale.max)
        cat = get_catalogue()
        for p in self.parameters:
            if p.domain not in dom_ids:
                raise ValueError(f"parameter {p.id}: unknown domain {p.domain}")
            test = cat.tests.get(p.test_id)
            if test is None:
                raise ValueError(f"parameter {p.id}: test_id is not in the lab catalogue")
            if p.unit != test.canonical_unit and p.unit not in test.units:
                raise ValueError(f"parameter {p.id}: unit must be the test's canonical unit or a catalogue unit")
            scores = [Decimal(y) for _, y in p.normalization.points] + [Decimal(b.score)
                                                                         for b in p.normalization.bands]
            if any(not lo <= sc <= hi for sc in scores):
                raise ValueError(f"parameter {p.id}: normalization scores must lie within the scale")
        return self


def parse_config(data: dict) -> ScoringConfig:
    """Validate an imported configuration. Approval information can never be imported."""
    if not isinstance(data, dict):
        raise ValueError("configuration must be a JSON object")
    bad = FORBIDDEN_KEYS & set(data)
    if bad:
        raise ValueError(f"approval fields cannot be imported ({', '.join(sorted(bad))}); approval is recorded "
                         "only by the clinician review workflow")
    return ScoringConfig.model_validate(data)
