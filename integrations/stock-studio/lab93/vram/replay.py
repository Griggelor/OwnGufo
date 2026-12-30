"""Summarize only the memory scenario. Never emit file names or chat data."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from budget67 import vram_checkpoint84
from checks.field64 import summarize


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Pass one Studio log")
    with Path(sys.argv[1]).open(encoding="utf-8-sig", errors="replace") as stream:
        result = summarize(stream)
    scenario = vram_checkpoint84(result)
    print(json.dumps(scenario, indent=2))
    if scenario is None or scenario["status"] != "estimate":
        raise SystemExit(1)
