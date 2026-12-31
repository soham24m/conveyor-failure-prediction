"""Start the physical simulator server (default 127.0.0.1:8001)."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import sys
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if __name__ == "__main__":
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    uvicorn.run("src.gui.simulator_app.main:app", host=args.host, port=args.port, log_level="info")
