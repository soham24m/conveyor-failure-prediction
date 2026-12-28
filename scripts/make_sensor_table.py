"""Generate docs/SENSORS.md from the SIMULATED YAML catalogue."""
from pathlib import Path
import yaml


def main():
    rows = yaml.safe_load(open("config/sensors.yaml", encoding="utf-8"))["sensors"]
    lines = ["# Sensor catalogue", "", "SIMULATED. Values are assumed typical values, not manufacturer specifications.", "",
             "| Component | Sensor | Quantity | Rate | Unit | Location |", "|---|---|---|---:|---|---|"]
    lines += [f"| {r['component_id']} | {r['sensor_id']} ({r['type']}) | {r['quantity']} | {r['fs']} Hz | {r['unit']} | {r['location']} |" for r in rows]
    Path("docs").mkdir(exist_ok=True); Path("docs/SENSORS.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print("Wrote docs/SENSORS.md from SIMULATED assumed catalogue")


if __name__ == "__main__": main()
