"""
Strict Pydantic models for laboratory extraction.

Three separate layers, never merged in place:
  RawObservation         exactly what was read from the report (with provenance)
  NormalizedObservation  machine mapping: catalogue test, parsed value, unit conversion
  ConfirmedObservation   the values the user reviewed and confirmed
User corrections are a fourth, separate record (`ObservationCorrection`); the
raw layer is never overwritten.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

STRICT = ConfigDict(strict=True, extra="forbid", frozen=True)
USER_ENTERED = "user_entered"   # typed by the person from the report (audit package 3), never read by the software
Source = Literal["pdf_text", "pdf_table", "ocr", "user_entered"]
Flag = Literal["high", "low", "abnormal", "marked"]


class RawObservation(BaseModel):
    model_config = STRICT
    printed_name: str = Field(max_length=200)
    value_text: str | None = Field(default=None, max_length=60)
    unit_text: str | None = Field(default=None, max_length=40)
    reference_range_text: str | None = Field(default=None, max_length=120)
    flag_text: str | None = Field(default=None, max_length=20)
    page: int = Field(ge=1)
    source: Source
    source_text: str = Field(max_length=400)          # provenance: the line the values came from
    line_confidence: float = Field(ge=0, le=1)        # OCR line confidence, or 0.97 for native text


class ReferenceRange(BaseModel):
    model_config = STRICT
    text: str
    low: str | None = None                            # Decimal as string, report units
    high: str | None = None
    low_inclusive: bool = True
    high_inclusive: bool = True


class NormalizedObservation(BaseModel):
    model_config = STRICT
    test_id: str | None                               # None = unmapped (never scored)
    test_name: str | None
    loinc: str | None
    mapping_method: Literal["exact", "ocr_variant", "words", "fuzzy", "user", "none"]
    mapping_confidence: float = Field(ge=0, le=1)
    value: str | None                                 # Decimal as string, as printed
    comparator: Literal["<", "<=", ">", ">="] | None = None
    unit: str | None                                  # recognised unit symbol, as printed
    reference_range: ReferenceRange | None = None
    printed_flag: Flag | None = None                  # the LAB's own printed flag, transcribed only
    canonical_value: str | None = None                # converted to the catalogue's canonical unit
    canonical_unit: str | None = None
    canonical_reference_range: ReferenceRange | None = None
    conversion_basis: str | None = None


class ConfirmedObservation(BaseModel):
    model_config = STRICT
    test_id: str | None
    test_name: str
    loinc: str | None
    value: str
    comparator: Literal["<", "<=", ">", ">="] | None = None
    unit: str | None
    reference_range_text: str | None = None
    printed_flag: Flag | None = None
    canonical_value: str | None = None
    canonical_unit: str | None = None
    sample_date: date
    scorable: bool                    # mapped + numeric + canonical unit; still needs an approved engine


class ReportMetadata(BaseModel):
    model_config = STRICT
    lab_name: str | None = Field(default=None, max_length=200)
    patient_name: str | None = Field(default=None, max_length=200)
    patient_age: int | None = Field(default=None, ge=0, le=130)
    patient_sex: Literal["male", "female", "other"] | None = None
    sample_date: date | None = None
    sample_date_text: str | None = Field(default=None, max_length=80)
    sample_date_assumed_day_first: bool = False
    patient_names_differ: bool = False  # Phase 9B: more than one distinct patient name in the file


# ------------------------------------------------------------- API inputs
class ObservationCorrection(BaseModel):
    """Fields a user may correct. Omitted fields are unchanged. test_id null = "not a catalogue test"."""
    model_config = ConfigDict(strict=True, extra="forbid")
    test_id: str | None = Field(default=None, max_length=64)
    printed_name: str | None = Field(default=None, max_length=200)
    value: str | None = Field(default=None, max_length=60)
    unit: str | None = Field(default=None, max_length=40)
    reference_range: str | None = Field(default=None, max_length=120)
    reason: str | None = Field(default=None, max_length=200)
    # Phase 21: fields the user explicitly checked against the source region and found correct as extracted
    verified_fields: list[Literal["value", "unit", "reference_range", "test", "row"]] | None = Field(
        default=None, max_length=5)

    @field_validator("printed_name", "value", "unit", "reference_range", "reason")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class ObservationAddition(BaseModel):
    """A result the reader missed, typed by the person from the report (audit package 3, AUD-03-001)."""
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    printed_name: str = Field(min_length=2, max_length=200)
    value: str = Field(min_length=1, max_length=60)
    unit: str | None = Field(default=None, max_length=40)
    reference_range: str | None = Field(default=None, max_length=120)
    line_id: str | None = Field(default=None, max_length=8)      # the unread line it was typed from, if any
    page: int | None = Field(default=None, ge=1, le=500)


class UnreadLinesCheck(BaseModel):
    """Unread lines the person compared with the report and found to hold no result."""
    model_config = ConfigDict(strict=True, extra="forbid")
    line_ids: list[str] = Field(default_factory=list, max_length=200)
    all: bool = False


class MetadataCorrection(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    sample_date: str | None = Field(default=None, max_length=10)   # YYYY-MM-DD
    lab_name: str | None = Field(default=None, max_length=200)


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    exclude: list[str] = Field(default_factory=list, max_length=500)   # observation ids the user rejects
