"""Reproduce the Windows ZIP envelope from an independently assembled Linux tree.

Only the build host's ordering, line endings and ZIP creator field are adjusted.
No file or metadata is borrowed from the Windows artifact. Check its SHA last.
"""
import hashlib
import json
from pathlib import Path, PureWindowsPath
import shutil
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

EXPECTED = "0f2d1e7bf8434e20e2d65e3f201d66cea83c4f2ccdf783a7c40e305ba1b7c043"


def reproduce(root):
    path = root/"manifest.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("manifest")
    meta = json.loads(path.read_bytes())
    files = [p for p in root.rglob("*") if p.is_file()]
    entries = {p.relative_to(root).as_posix():p for p in files if p != path}
    if (meta["adapter"] != "G81R2" or meta["source"] != "1de482aad87feeff56039cfac241ea41778b9bfd"
            or any(p.is_symlink() for p in files) or set(entries) != set(meta["sha256"])
            or len(entries) != 477):
        raise ValueError("input drift")
    hashes = {}
    for key in sorted(entries, key=PureWindowsPath):
        with entries[key].open("rb") as source:
            hashes[key] = hashlib.file_digest(source,"sha256").hexdigest()
    if meta["sha256"] != hashes:
        raise ValueError("payload")
    meta["sha256"] = hashes
    manifest = json.dumps(meta, indent=2).replace("\n","\r\n").encode()
    with tempfile.TemporaryFile() as output:
        with ZipFile(output, "w", ZIP_DEFLATED) as z:
            for name in sorted([*entries, "manifest.json"]):
                zi = ZipInfo(name, (2026,12,25,0,0,0))
                zi.compress_type = ZIP_DEFLATED
                zi.create_system = 0
                with z.open(zi, "w") as dst:
                    if name == "manifest.json":
                        dst.write(manifest)
                    else:
                        with entries[name].open("rb") as src:
                            shutil.copyfileobj(src,dst,length=1<<20)
        output.seek(0)
        actual = hashlib.file_digest(output,"sha256").hexdigest()
    if actual != EXPECTED:
        raise ValueError("ZIP mismatch: "+actual)
    print("G81R2 binary reproduction PASS",actual)


if __name__=="__main__":
    reproduce(Path(sys.argv[1]))
