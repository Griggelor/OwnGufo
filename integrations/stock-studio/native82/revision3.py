"""Apply to a disposable, pinned build checkout after the G82 and R2 overlays."""
from pathlib import Path
import runpy
import sys


def apply(root):
    for name in ("registration3", "vision3", "rows3", "verify3"):
        runpy.run_path(str(Path(__file__).with_name(name + ".py")))["apply"](root)
    print("G82R3 registration, image staging, paired rows and DFlash2 counters applied")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
