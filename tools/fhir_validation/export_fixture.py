"""Write the SYNTHETIC FHIR prototype bundles (tests/dataquality/test_fhir.py FIXTURE) for the HL7 validator run."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "dataquality"))
from test_fhir import FIXTURE  # noqa: E402

from preventvital.dataquality import fhir  # noqa: E402


def main(out: str) -> None:
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    for shape in fhir.SHAPES:
        b = fhir.build_bundle(FIXTURE, shape)
        (d / f"{shape}.json").write_text(fhir.exchange_json(b), encoding="utf-8")
        if shape == "abdm_shape":
            for i, e in enumerate(b["entry"]):
                r = e["resource"]
                (d / f"abdm_{i:02d}_{r['resourceType']}.json").write_text(fhir.exchange_json(r), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
