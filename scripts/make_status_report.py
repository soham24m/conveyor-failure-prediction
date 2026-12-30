"""Create a self-contained serif HTML snapshot of the latest machine demo."""
from __future__ import annotations

from html import escape
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
COMPONENT_ROWS = (("motor_state", "Motor"), ("gearbox_state", "Gearbox"),
                  ("bearing_state", "Driven bearing"), ("machine_state", "Machine"))
STATE_COLORS = {"healthy": "#27805a", "recovered": "#4d9b73", "transient_event": "#e5a13b",
                "progressive_degradation": "#c4493b", "data_gap": "#788392", "inconclusive": "#7355a5"}
SVG_WIDTH = 1080
ROW_HEIGHT = 18
SCENARIO_HEIGHT = 105
TIME_STRIDE_S = 30


def main():
    result_dir = ROOT / "results/machine"
    strips = pd.read_csv(result_dir / "component_strips.csv")
    events = pd.read_csv(result_dir / "event_log.csv")
    trials = pd.read_csv(result_dir / "scenarios.csv")
    scenarios = list(dict.fromkeys(strips["scenario"].tolist()))
    height = 28 + len(scenarios) * SCENARIO_HEIGHT
    drawings = [f'<svg viewBox="0 0 {SVG_WIDTH} {height}" role="img" aria-label="component state strips and throughput">']
    x0 = 175; chart_w = 860
    for scenario_index, scenario in enumerate(scenarios):
        group = strips[strips["scenario"] == scenario].sort_values("time")
        top = 24 + scenario_index * SCENARIO_HEIGHT
        drawings.append(f'<text x="8" y="{top + 14}" font-weight="bold">{escape(scenario.replace("_", " "))}</text>')
        sampled = group[group["time"] % TIME_STRIDE_S == 0]
        for row_index, (column, label) in enumerate(COMPONENT_ROWS):
            y = top + row_index * ROW_HEIGHT
            drawings.append(f'<text x="{x0 - 8}" y="{y + 13}" text-anchor="end">{label}</text>')
            for record in sampled.to_dict("records"):
                x = x0 + chart_w * float(record["time"]) / max(float(group["time"].max()), 1.0)
                color = STATE_COLORS.get(str(record[column]), "#788392")
                drawings.append(f'<rect x="{x:.1f}" y="{y}" width="7" height="13" fill="{color}"/>')
        points = []
        for record in sampled.to_dict("records"):
            x = x0 + chart_w * float(record["time"]) / max(float(group["time"].max()), 1.0)
            y = top + 4 * ROW_HEIGHT + (1 - float(record["throughput"])) * 30
            points.append(f"{x:.1f},{y:.1f}")
        drawings.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="#17221d" stroke-width="2"/>')
    drawings.append("</svg>")
    aggregate = trials.groupby("scenario").agg(first_candidate_rate=("first_correct", "mean"),
                  chain_rate=("chain_correct", "mean"), false_alarms_hr=("false_alarms_per_healthy_hour", "mean"))
    summary_rows = "".join(f"<tr><td>{escape(str(index))}</td><td>{row.first_candidate_rate:.0%}</td>"
                           f"<td>{row.chain_rate:.0%}</td><td>{row.false_alarms_hr:.2f}</td></tr>"
                           for index, row in aggregate.iterrows())
    event_rows = "".join(f"<tr><td>{escape(str(row['scenario']))}</td><td>{row['time']}</td>"
                         f"<td>{escape(str(row['event']))}</td><td>{escape(str(row['label']))}</td></tr>"
                         for row in events.to_dict("records"))
    html = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Machine twin status report</title><style>body{{font:16px/1.5 Georgia,serif;max-width:1200px;margin:32px auto;padding:0 20px;color:#18242c}}h1,h2{{font-weight:normal}}table{{border-collapse:collapse;width:100%;margin:14px 0 28px}}td,th{{border-bottom:1px solid #ccd4dc;padding:8px;text-align:left}}svg{{width:100%;height:auto;border:1px solid #ccd4dc;background:#fff}}.legend{{color:#596579}}code{{font-family:Georgia,serif}}</style>
<h1>Machine twin status</h1><p>All scenarios and component states below are <strong>SIMULATED</strong>. Dependency gains, delays, throughput, and fault patterns are assumptions. Root-cause outputs are CANDIDATE.</p>
<h2>Component states and throughput</h2>{''.join(drawings)}<p class="legend">Green healthy · amber transient · red progressive degradation · gray data gap · purple inconclusive. Black curve is throughput estimate.</p>
<h2>Scenario batch (20 seeds each)</h2><table><thead><tr><th>Scenario</th><th>First candidate or inconclusive</th><th>Root-cause chain</th><th>False alarms / healthy hour</th></tr></thead><tbody>{summary_rows}</tbody></table>
<h2>Event log</h2><table><thead><tr><th>Scenario</th><th>Time (s)</th><th>Event / chain</th><th>Label</th></tr></thead><tbody>{event_rows}</tbody></table>
<p>Generated from <code>results/machine/</code>. One scenario seed is drawn in the strips; batch rates summarize 20 seeds.</p></html>'''
    destination = ROOT / "reports/machine_status.html"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
