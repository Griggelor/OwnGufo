"""Alternate G83/G84 translator calls on synthetic bodies. Linux, no model."""
import ctypes
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
import bridge
from lab87.medium import compare, fixture
import transport80


def main(baseline):
    if Path(baseline).resolve() == Path(transport80.__file__).resolve():
        raise ValueError("Provide the original G83 transport80.py")
    spec = importlib.util.spec_from_file_location("prior_transport", baseline)
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    old.WireInfo.skip84 = None
    cases = {"mixed": (64, 80, 96, 112, 256, 384, 600),
             "control": (64,) + (220,)*7,
             "below": (127,)*12}
    print("case input output before after before_ms after_ms before_peak_MiB after_peak_MiB")
    snippet = (root / "host.cpp").read_text().split("// @span84 begin")[1].split("// @span84 end")[0]
    with tempfile.TemporaryDirectory() as work:
        lib = Path(work) / "scan.so"
        subprocess.run(["g++", "-x", "c++", "-std=c++17", "-O2", "-msse2", "-fPIC",
                        "-shared", "-", "-o", lib], input=snippet, text=True, check=True, timeout=60)
        for label, fn in (("python", None), ("sse2", transport80._bind84(ctypes.CDLL(str(lib))))):
            old._SCAN84 = transport80._SCAN84 = fn
            for key, sizes in cases.items():
                compare(bridge, old, transport80, label+"_"+key, fixture(sizes=sizes))


if __name__ == "__main__":
    main(sys.argv[1])
