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

RELEASES = {
    "G89": ("565b9bbc0b58986ec7078bdfa460adc3a8df46c3", 539,
            "593e932b033eeff8540ae5a25ddaeb498057a9b6fca23b8659a3a2d375bcec01"),
    "G88": ("607a54d62a43579a6aa81b2cfc94e0f3c49e631b", 530,
            "ebdf9e9f637c7f0bda600f3046b0cd865acd2719440325ca8992a61fdb9bf895"),
    "G87": ("f17b5a2b36645fdfffdd810c3e04b49aea147e9d", 510,
            "7e4b9d13a5b854a283eb0105800c5d728c603e872903883d11651141435c4eb2"),
    "G86": ("88faed85ed95ad1050b46e87cf4f10951a2841dd", 502,
            "deccbdc43dcc507c4b61f3ed139d8df5094a2b6e2908262d8c7f2ffc14b1d011"),
    "G85": ("8d15ecd0da8ab27cc0c42eee2579aabbfd79d92d", 500,
            "904c950f56940f607dda9911a383d89b41e11f1f684d7f931859c1f6ef151cc3"),

    "G84": ("8d95393c11adcce3bb4160d562c0e4ea872995eb", 497,
            "7eec7940febddf20a7e5f49add56043aced5625286a7e8840cc93f5abce38001"),

    "G83": ("a0b48b1983a25134f6a4b8839adddf9166abbe40", 497,
            "cfe0fa4a00bfb0fe849f693fceab89a97384992db631a2a1da4e29171989df83"),

    "G82R3": ("8b54110b6a8db590b19751c3c6d5960623368d4f", 494,
              "8973f87146649b74793b3d83109de97949cd09672ed10492cb1ef0d154ec69d4"),

    "G82R2": ("43ac5a5f741bc1b706c01f8bbe3167d02489b8ce", 491,
              "e1442ea5cb414396b60a776e3270f90c092364efcec6c543dadd4446088b9b44"),

    "G82R1": ("eb91a3c223c985bf787fd6b4a648eab193d9e823", 486,
              "3d75306e12e14fdb020aeabb0b052033fd3da4255ae61cb4a96ae55d293a5f3e"),

    "G82": ("41587873003a7d030a7d9b4801c94ed83d7364da", 486,
            "a31bb9a320b2c445bfeea02d0e6c20fafb1132b6c88ddbd68f919a6d2b209a34"),

    "G81R5": ("27b956d1a042d91e177641ff0a519cff49c493a1", 486,
              "dcb65926c942006d6734a95cc6e8843d0fd67b2951b4fea1b5a612dd85f91e0f"),

    "G81R4": ("806761f1cf87722996cb0c143ba984ad83650097", 483,
              "e29a8b6037769d576b7731480579e1d556193a1b02a69bc990daf0505b4e690c"),
    "G81R2": ("1de482aad87feeff56039cfac241ea41778b9bfd", 477,
              "0f2d1e7bf8434e20e2d65e3f201d66cea83c4f2ccdf783a7c40e305ba1b7c043"),
    "G81R3": ("dfd62c6e1b2a3f7f9fa60aa3e04aee0c53aab328", 480,
              "f24cb03d2768c79c3b5a4a7ec65cae1e8bac152086aa631fa2da667ed2cb021d"),
}


def reproduce(root):
    path = root/"manifest.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("manifest")
    meta = json.loads(path.read_bytes())
    files = [p for p in root.rglob("*") if p.is_file()]
    entries = {p.relative_to(root).as_posix():p for p in files if p != path}
    release = meta.get("package_version",meta["adapter"])
    if release not in RELEASES:
        raise ValueError("release")
    source, count, expected = RELEASES[release]
    if (meta["source"] != source
            or any(p.is_symlink() for p in files) or set(entries) != set(meta["sha256"])
            or len(entries) != count):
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
    if actual != expected:
        raise ValueError("ZIP mismatch: "+actual)
    print(release, "binary reproduction PASS",actual)


if __name__=="__main__":
    reproduce(Path(sys.argv[1]))
