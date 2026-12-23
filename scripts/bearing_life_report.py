"""Report observed revolutions and optional ISO 281 L10 bearing life."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rul.bearing_life import DEFAULT_ROLLER_EXPONENT, l10_hours, l10_million_revs  # noqa: E402

SNAPSHOT_MINUTES = 10  # IMS 2nd_test snapshots are separated by ten minutes.
DEFAULT_RPM = 2000.0  # Shaft speed from the IMS experiment setup.


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--C", type=float, help="Dynamic load rating in the same force units as P")
    parser.add_argument("--P", type=float, help="Equivalent bearing load in the same force units as C")
    parser.add_argument("--rpm", type=float, default=DEFAULT_RPM, help="Shaft speed in rpm (default: 2000)")
    parser.add_argument("--p", type=float, default=DEFAULT_ROLLER_EXPONENT,
                        help="Life exponent (default: 10/3 for roller bearings)")
    args = parser.parse_args()
    config = json.loads((ROOT / "results/ims_config.json").read_text())
    count = int(config["valid_files"])
    revolutions = count * SNAPSHOT_MINUTES * args.rpm
    print(f"Valid snapshots: {count}")
    print(f"Observed revolutions in record: {revolutions:.0f} ({revolutions / 1e6:.3f} million)")
    if args.C is None or args.P is None:
        print("C and P not provided: L10 not computed")
        return
    print(f"L10: {l10_million_revs(args.C, args.P, args.p):.6g} million revolutions")
    print(f"L10 life: {l10_hours(args.C, args.P, args.rpm, args.p):.6g} hours")


if __name__ == "__main__":
    main()
