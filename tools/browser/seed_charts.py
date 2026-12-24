"""Synthetic patient with chart cases and the source register for corrections_check.js (PO-01, PO-05): prints shell exports. Test server on this machine only.

    docker exec -i pv python - < tools/browser/seed_charts.py > charts.sh
"""
import os
import secrets
import shlex
import sys
from datetime import date
from urllib.parse import urlsplit

sys.path.insert(0, os.getcwd())
if urlsplit(os.environ.get("PREVENTVITAL_PUBLIC_BASE_URL", "")).hostname not in ("localhost", "127.0.0.1"):
    raise SystemExit("refused: this server has a public address")

from app import create_app  # noqa: E402
from preventvital.consent import service as consent  # noqa: E402
from preventvital.consent.purposes import PURPOSES  # noqa: E402
from preventvital.core.db import transaction, utcnow  # noqa: E402
from preventvital.knowledge.corpus_import import sync_register  # noqa: E402
from preventvital.labs.catalogue import get_catalogue  # noqa: E402
from preventvital.labs.models import LabObservation, LabReport  # noqa: E402
from preventvital.models import User  # noqa: E402

# test -> (value, unit, range as printed, laboratory). Invented numbers; ranges chosen to test drawing, not medicine.
CASES = {
    "ldl_cholesterol": [("98", "mg/dL", "< 130"), ("130", "mg/dL", "< 130"), ("210", "mg/dL", "< 130")],
    "triglycerides": [("120", "mg/dL", "<= 150"), ("150", "mg/dL", "<= 150"), ("151", "mg/dL", "<= 150")],
    "hdl_cholesterol": [("35", "mg/dL", "> 40"), ("40", "mg/dL", "> 40"), ("62", "mg/dL", "> 40")],
    "vitamin_d_25oh": [("29.9", "ng/mL", ">= 30"), ("30", "ng/mL", ">= 30"), ("41", "ng/mL", ">= 30")],
    "hemoglobin": [("13.1", "g/dL", "12 - 16"), ("135", "g/L", "120 - 160")],     # exact conversion: both are drawn
    "hba1c": [("3.9", "%", "4.0 - 5.6"), ("4.0", "%", "4.0 - 5.6"), ("5.6", "%", "4.0 - 5.6"), ("9.8", "%", "4.0 - 5.6")],
    "creatinine": [("0.8", "mg/dL", None), ("0.9", "mg/dL", None)],
    "glucose_fasting": [("95", "mg/dL", "70 - 100"), ("5.5", "mmol/L", "3.9 - 5.6")],   # no exact conversion: one is drawn
    "tsh": [("2.1", "µIU/mL", "0.4 - 4.0"), ("4.2", "µIU/mL", "0.5 - 5.0", "Second Synthetic Lab")],
    "alt": [("900", "U/L", "< 40"), ("1200", "U/L", "< 40")],
    "ast": [("2", "U/L", "100 - 200"), ("3", "U/L", "100 - 200")],
    "vitamin_b12": [("250", "pg/mL", "Male: 200 - 900"), ("300", "pg/mL", "Male: 200 - 900")],
}
app = create_app()
with app.app_context(), transaction() as s:
    sync_register(s)   # the list of investigated sources, for the counts of the staff page (PO-05)
    email, password = f"charts-{secrets.token_hex(4)}@example.test", secrets.token_urlsafe(18)
    u = User(email=email, password_hash=app.extensions["preventvital"].passwords.hash(password))
    s.add(u)
    s.flush()
    for key in ("health_data_storage", "lab_report_processing", "personalized_ai"):
        consent.grant(s, u.id, key, PURPOSES[key].version, True)
        s.flush()
    cat = get_catalogue()
    for i in range(max(map(len, CASES.values()))):
        for lab in ("Synthetic Lab", "Second Synthetic Lab"):
            rows = [(t, v[i]) for t, v in CASES.items() if len(v) > i and (v[i][3] if len(v[i]) > 3 else "Synthetic Lab") == lab]
            if not rows:
                continue
            day = date(2026, 1 + 2 * i, 5).isoformat()
            meta = {"lab_name": lab, "sample_date": day}
            rep = LabReport(user_id=u.id, status="confirmed", original_filename="synthetic.pdf", content_type="application/pdf",
                            file_kind="pdf", size_bytes=1, metadata_raw=meta, metadata_confirmed=meta, confirmed_at=utcnow())
            s.add(rep)
            s.flush()
            for pos, (t, row) in enumerate(rows):
                name, (value, unit, text) = cat.tests[t].name, row[:3]
                s.add(LabObservation(
                    user_id=u.id, report_id=rep.id, position=pos, status="confirmed", scorable=True, confirmed_at=utcnow(),
                    raw={"printed_name": name, "value_text": value, "unit_text": unit, "reference_range_text": text, "page": 1,
                         "source": "synthetic"},
                    evidence={"method": {"text": "Direct", "source": "extracted"}, "specimen": {"text": "Serum", "source": "extracted"}},
                    normalized={"test_id": t, "test_name": name, "value": value, "unit": unit, "comparator": None},
                    confirmed={"test_id": t, "test_name": name, "value": value, "unit": unit, "comparator": None,
                               "canonical_value": value, "canonical_unit": unit, "reference_range_text": text,
                               "sample_date": day, "scorable": True, "printed_flag": None, "loinc": None}))
    print(f"export CHARTS={email} CHARTS_PW={shlex.quote(password)}")
