"""Start simulator and digital-twin localhost apps as separate processes."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
STARTUP_TIMEOUT_S = 30
POLL_INTERVAL_S = 0.25


def wait_http(url: str, proc: subprocess.Popen, timeout: float = STARTUP_TIMEOUT_S):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Server exited before startup: {url}")
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status < 500:
                    return
        except Exception:
            time.sleep(POLL_INTERVAL_S)
    raise TimeoutError(f"Timed out waiting for {url}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--sim-port", type=int, default=8001)
    parser.add_argument("--twin-port", type=int, default=8002)
    parser.add_argument("--source", default=None)
    args = parser.parse_args()
    source = args.source or f"ws://{args.host}:{args.sim_port}/stream"
    env = os.environ.copy(); env["TWIN_SOURCE"] = source
    commands = [
        [sys.executable, str(ROOT / "scripts/run_simulator_app.py"), "--host", args.host, "--port", str(args.sim_port)],
        [sys.executable, str(ROOT / "scripts/run_twin_app.py"), "--host", args.host, "--port", str(args.twin_port), "--source", source],
    ]
    procs = []
    try:
        for command in commands:
            procs.append(subprocess.Popen(command, cwd=ROOT, env=env))
        wait_http(f"http://{args.host}:{args.sim_port}/state", procs[0])
        wait_http(f"http://{args.host}:{args.twin_port}/status", procs[1])
        print(f"Physical AI Simulator: http://{args.host}:{args.sim_port}", flush=True)
        print(f"Digital Twin Monitor:   http://{args.host}:{args.twin_port}", flush=True)
        while all(proc.poll() is None for proc in procs):
            time.sleep(0.25)
    except KeyboardInterrupt:
        print("Stopping localhost apps…", flush=True)
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
        for proc in procs:
            if proc.poll() is None:
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
