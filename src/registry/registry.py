"""Component registry with SQLite state, event, and sensor-quality history."""
from __future__ import annotations
import csv
import sqlite3
from pathlib import Path


class Registry:
    """Register component/twin links and route sensor messages to twins."""
    def __init__(self, db_path="results/registry/registry.sqlite"):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_path = str(db_path); self.components = {}; self.sensor_to_component = {}
        self.sensor_times = {}; self.twin_by_component = {}
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS state_changes(time REAL, component TEXT, from_state TEXT, to_state TEXT, reason TEXT, label TEXT);
            CREATE TABLE IF NOT EXISTS events(start REAL, end REAL, kind TEXT, component TEXT, severity REAL, source TEXT, sensors TEXT, features TEXT, label TEXT);
            CREATE TABLE IF NOT EXISTS sensor_health(time REAL, sensor TEXT, completeness REAL, issues TEXT, label TEXT);
            """)

    def db(self):
        return sqlite3.connect(self.db_path)

    def register(self, component_id, component_type, parent=None, sensor_ids=(), failure_modes=(), twin=None):
        self.components[component_id] = {"component": component_id, "type": component_type,
            "parent": parent, "sensor_ids": list(sensor_ids), "failure_modes": list(failure_modes),
            "twin": twin, "state": "healthy", "health_index": None, "last_time": None,
            "completeness": 1.0, "active_event": "", "label": "SIMULATED", "sensor_history": []}
        if twin is not None: self.twin_by_component[component_id] = twin
        for sid in sensor_ids: self.sensor_to_component.setdefault(sid, component_id)

    def route(self, message):
        """Route by sensor id, update state history and return twin output."""
        cid = self.sensor_to_component.get(message.sensor_id)
        if cid is None: raise KeyError(f"No registered sensor {message.sensor_id}")
        twin = self.twin_by_component.get(cid)
        if twin is None: return None
        if hasattr(message, "samples"):
            result = twin.ingest({"t": message.t_start, "rpm": 2000.0, "load": 1.0,
                                  "samples": message.samples})
        else:
            result = twin.ingest_features(message)
        entry = self.components[cid]; old = entry["state"]
        entry.update(state=result.get("state", old), health_index=result.get("health_index"),
                     last_time=message.t_start)
        if entry["state"] != old:
            with self.db() as db:
                db.execute("INSERT INTO state_changes VALUES(?,?,?,?,?,?)",
                           (message.t_start, cid, old, entry["state"], result.get("reason", ""), "SIMULATED"))
            if entry["state"] in {"healthy", "recovered"}: entry["active_event"] = ""
            if entry["state"] in {"transient_event", "progressive_degradation"}:
                names = ["rms", "peak", "kurtosis", "crest_factor", "skewness", "envelope_energy"]
                self.record_event(message.t_start, None, entry["state"], cid,
                                  float(result.get("health_index") or 0.0), "detected",
                                  [message.sensor_id], names)
        return result

    def record_health(self, timestamp, sensor_id, completeness, issues):
        cid = self.sensor_to_component.get(sensor_id)
        if cid in self.components:
            self.components[cid]["sensor_history"].append((float(timestamp), float(completeness)))
            cutoff = timestamp - 300
            recent = [value for when, value in self.components[cid]["sensor_history"] if when >= cutoff]
            self.components[cid]["completeness"] = sum(recent)/len(recent) if recent else 0.0
        with self.db() as db:
            db.execute("INSERT INTO sensor_health VALUES(?,?,?,?,?)",
                       (timestamp, sensor_id, completeness, ",".join(issues), "SIMULATED"))

    def record_event(self, start, end, kind, component, severity, source, sensors, features):
        with self.db() as db:
            db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?)",
                       (start, end, kind, component, severity, source, ",".join(sensors), ",".join(features), "SIMULATED"))
        if component in self.components:
            self.components[component]["active_event"] = kind if end is None else ""

    def status(self):
        rows = []
        for entry in self.components.values():
            row = {key:value for key,value in entry.items() if key not in {"sensor_history", "twin"}}
            row["twin"] = type(entry["twin"]).__name__ if entry["twin"] is not None else ""
            rows.append(row)
        return rows

    def history(self, component_id):
        with self.db() as db:
            return db.execute("SELECT * FROM state_changes WHERE component=? ORDER BY time", (component_id,)).fetchall()

    def export_csv(self, directory="results/registry"):
        Path(directory).mkdir(parents=True, exist_ok=True)
        for table in ("state_changes", "events", "sensor_health"):
            with self.db() as db:
                cur = db.execute(f"SELECT * FROM {table}"); rows = cur.fetchall(); headers = [c[0] for c in cur.description]
            with open(Path(directory)/(table+".csv"), "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, lineterminator="\n"); writer.writerow(headers); writer.writerows(rows)
