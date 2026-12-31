"""Start the digital twin monitor server (default 127.0.0.1:8002)."""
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
    parser.add_argument("--port", type=int, default=8002)
    parser.add_argument("--source", default="ws://127.0.0.1:8001/stream")
    args = parser.parse_args()
    os.environ["TWIN_SOURCE"] = args.source
    uvicorn.run("src.gui.twin_app.main:app", host=args.host, port=args.port, log_level="info")
