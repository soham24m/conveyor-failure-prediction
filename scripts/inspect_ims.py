"""Inspect all IMS test runs and report timestamp/file integrity."""
from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data.loader import inspect_run

def main():
    base = ROOT / "data/ims"
    report = {name: inspect_run(base/name) for name in ("1st_test", "2nd_test", "4th_test") if (base/name).exists()}
    if not report:
        raise FileNotFoundError(f"IMS test folders not found under {base}; place extracted folders there")
    out = ROOT / "results/real"; out.mkdir(parents=True, exist_ok=True)
    (out/"data_inventory.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))

if __name__ == "__main__": main()
