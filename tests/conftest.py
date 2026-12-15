import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Tests never use development key files or real configuration.
os.environ.setdefault("PREVENTVITAL_ENV", "testing")
for _var in ("DATABASE_URL", "PREVENTVITAL_DATABASE_URL", "PREVENTVITAL_DATA_KEYS"):
    os.environ.pop(_var, None)
