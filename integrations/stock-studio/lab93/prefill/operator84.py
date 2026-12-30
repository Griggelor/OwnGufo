"""Replay the G84 dense scorer against the Lab 82 independent CPU oracle."""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lab82 import prefill
from native84.prefill import dense

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: operator84.py CLEAN_GUFO")
    transform = prefill.app.transform
    with patch.object(prefill.app, "transform", lambda name, src: dense(transform(name, src))):
        prefill.main()
