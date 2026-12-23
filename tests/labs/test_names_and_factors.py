"""Audit package 3: printed test names (AUD-03-003) and the single source of conversion factors (AUD-04-006)."""
from __future__ import annotations

import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from preventvital.dataquality import analyte, constants
from preventvital.labs import catalogue as C
from preventvital.labs.docintel.identity import classify
from preventvital.labs.normalize import normalize
from preventvital.labs.schemas import RawObservation

ROOT = Path(C.__file__).resolve().parents[1]


def found(name: str) -> str | None:
    return classify(name, C.get_catalogue().lookup(name))["test_id"]


@pytest.mark.parametrize("name,test", [
    ("Glycosylated Haemoglobin (HbA1c)", "hba1c"), ("HBA1C (GLYCOSYLATED HEMOGLOBIN), WHOLE BLOOD EDTA", "hba1c"),
    ("25-OH Vitamin D (Total)", "vitamin_d_25oh"), ("Vitamin D, 25-Hydroxy, Serum", "vitamin_d_25oh"),
    ("Vitamin D Total (D2 + D3)", "vitamin_d_25oh"), ("25(OH)D", "vitamin_d_25oh"),
    ("Thyroid Stimulating Hormone (TSH) - Ultra Sensitive (CLIA)", "tsh"), ("LDL Chol. (Calculated)", "ldl_cholesterol"),
    ("Cholesterol, HDL - Direct", "hdl_cholesterol"), ("Cholesterol - Total", "cholesterol_total"),
    ("Alanine Amino Transferase (ALT/SGPT)", "alt"), ("Serum Glutamic Pyruvic Transaminase (SGPT)", "alt"),
    ("SGOT / AST", "ast"), ("Haemoglobin (Hb), EDTA Blood", "hemoglobin"), ("Creatinine, Serum (Jaffe's)", "creatinine"),
    ("Glucose, Fasting, Plasma", "glucose_fasting"), ("S. Triglyceride (GPO-PAP)", "triglycerides"),
    ("VITAMIN B 12", "vitamin_b12")])
def test_common_printed_names_are_recognised(name, test):
    assert found(name) == test


@pytest.mark.parametrize("name", [
    "VLDL Cholesterol", "Non-HDL Cholesterol", "IDL Cholesterol", "HDL2 Cholesterol", "Total Cholesterol / HDL Ratio",
    "Cholesterol Total / HDL", "LDL / HDL", "Glucose", "Blood Sugar", "Glucose (PP)", "Glucose Fasting & PP",
    "Glucose Fasting Urine", "Impaired Fasting Glucose", "Urine Creatinine", "Creatinine Clearance", "Serum Creatine",
    "Creatine Kinase", "1,25 Dihydroxy Vitamin D", "25-OH Vitamin D3", "Vitamin D2", "Vitamin B1", "Vitamin B6",
    "Active Vitamin B12", "Folate and Vitamin B12", "Haemoglobin A1", "Hemoglobin A2", "Haemoglobin F", "Haemoglobin S",
    "Hemoglobin Electrophoresis", "Plasma Haemoglobin", "Methaemoglobin", "Mean Corpuscular Haemoglobin", "SGOT/SGPT Ratio",
    "TSH Receptor Antibody", "Neonatal TSH", "Thyroglobulin (TG)", "Estimated Average Glucose (eAG)", "Free T4"])
def test_a_different_test_is_never_matched(name):
    """Before this package "Haemoglobin F", "Haemoglobin S", "Vitamin B1", "Serum Creatine" and "HDL2 Cholesterol" were
    matched to a supported test by close spelling (flagged for review)."""
    assert found(name) is None


def test_match_by_words_needs_no_review_and_keeps_the_note():
    m = C.get_catalogue().lookup("Glycosylated Haemoglobin (HbA1c)")
    assert (m.method, m.confidence) == ("words", 1.0)
    bare = C.get_catalogue().lookup("Vitamin D (CLIA)")
    assert bare.confidence == 0.85 and "confirm on the report" in bare.note
    r = normalize(RawObservation(printed_name="Glycosylated Haemoglobin (HbA1c)", value_text="6.8", unit_text="%",
                                 reference_range_text="4.0 - 5.6", page=1, source="pdf_text", source_text="x",
                                 line_confidence=0.97))
    assert r.normalized.test_id == "hba1c" and r.normalized.mapping_method == "words" and r.warnings == []


def test_misspelt_name_is_still_a_candidate_for_review():
    cat = C.get_catalogue()
    m = cat.lookup("Haemoglobln")
    assert m.test.id == "hemoglobin" and m.method in ("ocr_variant", "fuzzy")
    m = cat.lookup("Fastimg Blood Sugar")
    assert m.test.id == "glucose_fasting" and m.method == "fuzzy"


# ------------------------------------------------------------------ one source per conversion factor
def test_no_factor_is_stored_in_the_catalogue():
    data = json.loads(C.CATALOGUE_PATH.read_text(encoding="utf-8"))
    for t in data["tests"]:
        for unit, spec in t["units"].items():
            assert spec.get("factor") == 1 or set(spec) == {"from"}, (t["id"], unit)


def test_factors_come_from_the_registries():
    cat = C.get_catalogue()
    for t in cat.tests.values():
        e = analyte.entry(t.id)
        for unit, conv in t.units.items():
            if e and e["kind"] == "molar_mass" and unit == e["substance_unit"]:
                there = analyte.convert(t.id, "1000", unit, t.canonical_unit)
                if there.unrounded:     # performed by the data-quality service: both give the same number
                    assert Decimal(there.unrounded) == conv.apply(Decimal(1000)), (t.id, unit)
                assert e["evidence"]["molar_mass_g_per_mol"] in conv.basis
    assert cat.tests["glucose_fasting"].units["mmol/L"].factor == Decimal("18.0156")
    assert cat.tests["hemoglobin"].units["g/L"].factor == Decimal("0.1")
    assert cat.tests["alt"].units["µkat/L"].factor == 60
    eq = cat.tests["hba1c"].units["mmol/mol"]
    assert (eq.factor, eq.offset) == (Decimal("0.09148"), Decimal("2.152"))


def test_no_second_copy_of_a_factor_in_the_code():
    """The numbers of the former second copies, and the molar masses themselves, exist in one file only."""
    numbers = re.compile(r"(?<![\d.])(18\.016|18\.0156|180\.156|38\.67|38\.6664|386\.664|88\.57|88\.5453|885\.453|0\.011312|88\.4|"
                         r"113\.12|0\.4006(?:47)?|400\.647|2\.496|1\.3554|1\.355388|1355\.388|0\.09148)(?!\d)")
    hits = [str(p.relative_to(ROOT)) for ext in ("*.py", "*.json") for p in ROOT.rglob(ext)
            if "knowledge" not in p.parts and numbers.search(p.read_text(encoding="utf-8"))]
    assert hits == ["dataquality/analyte_conversions.json"]


def test_unknown_sources_and_units_are_refused():
    for args in (("glucose_fasting", "mmol/L", "mg/dL", "memory"), ("glucose_fasting", "g/L", "mg/dL", "molar_mass"),
                 ("tsh", "mmol/L", "mg/dL", "molar_mass"), ("hba1c", "%", "mmol/mol", "equation"),
                 ("glucose_fasting", "mmol/L", "mg/dL", "unit_registry"), ("alt", "furlong", "U/L", "unit_registry")):
        with pytest.raises(constants.ConstantError):
            constants.factor(*args)
    with pytest.raises(ValueError):
        C._conversion("x", "mmol/L", "mg/dL", {"factor": 18.016})
