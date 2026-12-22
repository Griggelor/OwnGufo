"""Ship only changed runtime scripts against a previously published full package."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODULES = ("bridge.py", "gufo_model.py", "vision.py", "win_guard.py")


def select(changes):
    found = []
    for path in changes:
        if path in {"integrations/stock-studio/" + name for name in MODULES}:
            found.append(Path(path).name)
        elif (path.endswith(".md") or path.startswith("integrations/stock-studio/checks/")
              or path.startswith("integrations/stock-studio/test_")
              or path in (".github/workflows/studio-adapter.yml",
                          "integrations/stock-studio/adapter-base.txt",
                          "integrations/stock-studio/pack_adapter.py")):
            continue
        else:
            raise ValueError("Full package required for " + path)
    if not found:
        raise ValueError("No changed adapter scripts")
    return sorted(found)


def create(base, destination):
    if not re.fullmatch("[a-f0-9]{40}", base):
        raise ValueError("Expected an exact full-package commit")
    subprocess.run(["git", "merge-base", "--is-ancestor", base, "HEAD"], cwd=ROOT, check=True)
    changes = subprocess.check_output(["git", "diff", "--name-only", "--no-renames", base, "HEAD"],
                                      cwd=ROOT, text=True).splitlines()
    names = select(changes)
    print("Requires full OwnGufo package from", base)
    with zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED) as z:
        for name in names:
            blob = subprocess.check_output(["git", "show", "HEAD:integrations/stock-studio/" + name], cwd=ROOT)
            compile(blob, name, "exec")
            z.writestr("hip/runtime/" + name, blob)
            print(hashlib.sha256(blob).hexdigest(), name)
    with zipfile.ZipFile(destination) as z:
        if z.testzip() or z.namelist() != ["hip/runtime/" + n for n in names]:
            raise RuntimeError("Adapter archive mismatch")
    print("Adapter SHA-256", hashlib.sha256(destination.read_bytes()).hexdigest())


if __name__ == "__main__":
    create((HERE / "adapter-base.txt").read_text(encoding="ascii").strip(), Path(sys.argv[1]))
