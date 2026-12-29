"""Generate the alias guard directly from the production overlay for this Windows build."""
from pathlib import Path
import runpy
import sys

here = Path(__file__).resolve().parent
code = runpy.run_path(str(here.parents[1] / "native82/registration3.py"))
dest = Path(sys.argv[1]) / "registration90.inc"
dest.write_text(code["LEAF"] + code["UNREGISTER"], encoding="ascii")
