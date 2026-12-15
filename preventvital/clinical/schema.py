"""
Clinical rule configuration schema.

A configuration file describes ONE version of ONE rule: which test and unit it
applies to, for which population, its thresholds, its sources and its
limitations. It never carries a review state, an approver or an approval date:
those are recorded only by the review workflow (a clinician account approving a
specific version), so an approval identity can never be imported or invented.

No rule is shipped with this repository. Thresholds must come from an approved
clinical source and be entered by the organisation; this code only validates
structure and applies what has been approved.

Synthetic configurations (`synthetic: true`, id prefix `synthetic-`) exist for
software tests. They are refused in production at creation, at approval and at
use.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..labs.catalogue import get_catalogue

RULE_KINDS = ("critical_value", "borderline")
REVIEW_STATUSES = ("draft", "approved", "retired", "rejected")
_RULE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{2,79}$")
_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)


def decimal_text(v: str | None) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str):
        raise ValueError('thresholds are written as decimal strings, e.g. "5.5"')
    try:
        d = Decimal(v)
    except InvalidOperation as exc:
        raise ValueError("not a decimal number") from exc
    if not d.is_finite():
        raise ValueError("not a finite number")
    return v


class SourceReference(BaseModel):
    model_config = _STRICT
    title: str = Field(min_length=3, max_length=300)
    organization: str = Field(min_length=2, max_length=120)
    url: str | None = Field(default=None, max_length=500)
    section: str | None = Field(default=None, max_length=200)  # section, table or page of the source
    publication_date: str | None = Field(default=None, max_length=32)
    version: str | None = Field(default=None, max_length=64)

    @field_validator("url")
    @classmethod
    def _url(cls, v):
        if v is not None and not re.match(r"^https?://", v):
            raise ValueError("source URL must start with http:// or https://")
        return v


class Population(BaseModel):
    model_config = _STRICT
    description: str = Field(min_length=3, max_length=300)  # as stated by the source, e.g. "non-pregnant adults"
    sex: Literal["any", "male", "female"] = "any"
    age_min_years: int | None = Field(default=None, ge=0, le=130)
    age_max_years: int | None = Field(default=None, ge=0, le=130)
    pregnancy: Literal["any", "pregnant_only", "not_pregnant"] = "any"

    @model_validator(mode="after")
    def _ages(self):
        if (
            self.age_min_years is not None
            and self.age_max_years is not None
            and self.age_min_years > self.age_max_years
        ):
            raise ValueError("age_min_years is greater than age_max_years")
        return self


class Band(BaseModel):
    """An interval [low, high) by default; at least one bound."""

    model_config = _STRICT
    label: str = Field(min_length=2, max_length=80)  # e.g. "borderline high", as the source words it
    low: str | None = None
    high: str | None = None
    low_inclusive: bool = True
    high_inclusive: bool = False

    @field_validator("low", "high")
    @classmethod
    def _decimals(cls, v):
        return decimal_text(v)

    @model_validator(mode="after")
    def _bounds(self):
        if self.low is None and self.high is None:
            raise ValueError("a band needs a low or a high bound")
        if self.low is not None and self.high is not None and Decimal(self.low) >= Decimal(self.high):
            raise ValueError("band low must be below high")
        return self


class ClinicalRuleConfig(BaseModel):
    model_config = _STRICT
    rule_id: str
    version: int = Field(ge=1)
    kind: Literal["critical_value", "borderline"]
    test_id: str
    unit: str
    method: str | None = Field(default=None, max_length=120)  # assay method the source restricts to, if any
    population: Population
    # critical_value: a result at/below critical_low or at/above critical_high (inclusive flags configurable)
    critical_low: str | None = None
    critical_low_inclusive: bool = True
    critical_high: str | None = None
    critical_high_inclusive: bool = True
    # borderline: one or more bands
    bands: list[Band] = Field(default_factory=list, max_length=10)
    source_references: list[SourceReference] = Field(min_length=1, max_length=20)
    limitations: list[str] = Field(min_length=1, max_length=20)
    effective_date: date
    synthetic: bool = False
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("critical_low", "critical_high")
    @classmethod
    def _thresholds(cls, v):
        return decimal_text(v)

    @field_validator("rule_id")
    @classmethod
    def _rule_id(cls, v):
        if not _RULE_ID.match(v):
            raise ValueError("rule_id: lowercase letters, digits, '.', '_' or '-', 3-80 characters")
        return v

    @field_validator("limitations")
    @classmethod
    def _limitations(cls, v):
        if any(not isinstance(x, str) or not 3 <= len(x.strip()) <= 500 for x in v):
            raise ValueError("each limitation must be 3-500 characters")
        return [x.strip() for x in v]

    @model_validator(mode="after")
    def _consistency(self):
        if self.synthetic != self.rule_id.startswith("synthetic-"):
            raise ValueError("synthetic rules must have ids starting with 'synthetic-' (and only they may)")
        cat = get_catalogue()
        test = cat.tests.get(self.test_id)
        if test is None:
            raise ValueError(f"unknown test_id '{self.test_id}'")
        if self.unit != test.canonical_unit and self.unit not in test.units:
            raise ValueError(f"unit '{self.unit}' is not a catalogue unit of {self.test_id}")
        if self.kind == "critical_value":
            if self.bands:
                raise ValueError("critical_value rules use critical_low / critical_high, not bands")
            if self.critical_low is None and self.critical_high is None:
                raise ValueError("a critical_value rule needs critical_low or critical_high")
            if (
                self.critical_low is not None
                and self.critical_high is not None
                and Decimal(self.critical_low) >= Decimal(self.critical_high)
            ):
                raise ValueError("critical_low must be below critical_high")
        else:
            if not self.bands:
                raise ValueError("a borderline rule needs at least one band")
            if self.critical_low is not None or self.critical_high is not None:
                raise ValueError("borderline rules use bands, not critical thresholds")
        return self


def parse_config(data: dict) -> ClinicalRuleConfig:
    if not isinstance(data, dict):
        raise ValueError("configuration must be a JSON object")
    forbidden = {
        "review_status",
        "status",
        "approver",
        "approved_by",
        "approver_name",
        "approval_date",
        "reviewer",
        "approved",
    } & set(data)
    if forbidden:
        raise ValueError(
            "review state and approver identity cannot be supplied in a configuration; "
            "they are recorded by the clinician review workflow: " + ", ".join(sorted(forbidden))
        )
    return ClinicalRuleConfig.model_validate(data)
