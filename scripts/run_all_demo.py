"""Run the current gearbox, motor, machine demos and assemble a numeric summary."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEMO_SCRIPTS = ("run_gearbox_real.py", "run_gearbox_twin_real.py", "run_motor_twin.py",
                "run_machine_scenarios.py", "make_status_report.py")


def main():
    for script in DEMO_SCRIPTS:
        subprocess.run([sys.executable, str(ROOT / "scripts" / script)], cwd=ROOT, check=True)
    summary = []
    summary += ["# Demo summary", "", "All source labels are reported as stored in the output CSVs.", "",
                "## Gearbox real data", "", "Real gearbox metrics are not run because the Kaggle files and verified metadata manifest are absent.",
                "See `docs/KAGGLE_SETUP.md`.", "", "## Motor twin (SIMULATED)", ""]
    fit = pd.read_csv(ROOT / "results/motor/fit.csv").iloc[0]
    summary.append(f"Held-out thermal RMSE: {fit['heldout_rmse_c']:.4f} degC across {int(fit['train_recordings'])} training recordings.")
    motor = pd.read_csv(ROOT / "results/motor/metrics.csv")
    summary += ["", "| Fault | Severity | Detection | Delay (s) | False alarms/hr | Correct label |", "|---|---:|---:|---:|---:|---:|"]
    for row in motor.to_dict("records"):
        summary.append(f"| {row['fault']} | {row['severity']:.1f} | {row['detection_rate']:.0%} | {row['mean_delay_s']:.2f} | {row['false_alarms_per_healthy_hour']:.2f} | {row['correct_label_rate']:.0%} |")
    machine = pd.read_csv(ROOT / "results/machine/scenarios.csv")
    grouped = machine.groupby("scenario").agg(first=("first_correct", "mean"), chain=("chain_correct", "mean"), false_hr=("false_alarms_per_healthy_hour", "mean"))
    summary += ["", "## Machine scenarios (SIMULATED)", "", "| Scenario | Candidate/inconclusive correct | Chain correct | False alarms/hr |", "|---|---:|---:|---:|"]
    for name, row in grouped.iterrows():
        summary.append(f"| {name} | {row['first']:.0%} | {row['chain']:.0%} | {row['false_hr']:.2f} |")
    summary += ["", "## Limitations", "", "- The gearbox real-data path is skipped until dataset documentation is transcribed into the local manifest.",
                "- Motor profiles and all machine scenarios are SIMULATED; fit and scenario rates do not validate a physical asset.",
                "- Machine graph and throughput are assumptions; root cause is a CANDIDATE.", ""]
    destination = ROOT / "results/DEMO_SUMMARY.md"
    destination.write_text("\n".join(summary), encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
