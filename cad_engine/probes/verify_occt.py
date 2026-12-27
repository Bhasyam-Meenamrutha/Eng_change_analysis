import hashlib
import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cad_engine.engine import CadEngine  # noqa: E402


def main() -> None:
    engine = CadEngine()
    baseline = engine.run_baseline_summary()
    canonical = json.dumps(baseline, sort_keys=True, separators=(",", ":"))
    checksum = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    payload = {
        "engine_backend": engine.backend_name,
        "checksum": checksum,
        "summary": baseline,
    }
    print(json.dumps(payload, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
