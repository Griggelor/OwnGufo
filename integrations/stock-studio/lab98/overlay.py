"""Exercise actual Linux and Windows layouts plus a single changed input byte."""
import json
from pathlib import Path
import tempfile
import sys
import hashlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native88"))
import apply

def check(root):
    pins = json.loads((apply.HERE / "sources.json").read_bytes())
    for layout in ("lf", "crlf", "mixed", "corrupt"):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            originals = {}
            for name in pins:
                p = work / apply.BASE / name
                p.parent.mkdir(parents=True, exist_ok=True)
                b = (root / apply.BASE / name).read_bytes().replace(b"\r\n", b"\n")
                if layout == "crlf" or layout == "mixed" and name.startswith("hip/"):
                    b = b.replace(b"\n", b"\r\n")
                if layout == "corrupt" and name == sorted(pins)[-1]:
                    b += b"x"
                p.write_bytes(b)
                originals[p] = b
            try:
                apply.apply(work)
            except ValueError as exc:
                if layout != "corrupt" or "wrong G87 input" not in str(exc):
                    raise
                assert all(p.read_bytes() == b for p,b in originals.items())
            else:
                assert layout != "corrupt"
                for name, pair in pins.items():
                    assert hashlib.sha256((work / apply.BASE / name).read_bytes()).hexdigest() == pair[1]
    print("G88 LF, CRLF, mixed, corrupt PASS")

if __name__ == "__main__":
    check(Path(sys.argv[1]))
