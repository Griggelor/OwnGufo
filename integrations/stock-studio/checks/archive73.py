"""Read-only comparison of final ZIP against the independently pinned native artifact and adapter sources."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adapter_config import INDEXED, STRICT88, marker_offsets
from assemble67 import UPSTREAM73
from build65 import HOSTS, LAUNCHERS, MODULES, PY_SHA, digest


def require(ok, label):
    if not ok:
        raise ValueError(label)


def index(z):
    files = {}
    seen = set()
    for entry in z.infolist():
        path = entry.filename.replace("\\", "/")
        if entry.is_dir():
            continue
        require(not any(c in ("", ".", "..") or ":" in c for c in path.split("/")), "path")
        require(path.casefold() not in seen, "case-duplicate")
        seen.add(path.casefold())
        with z.open(entry) as part:
            files[path] = hashlib.file_digest(part, "sha256").hexdigest()
    return files


def audit(bundle, native, source, pin):
    require(re.fullmatch(r"[a-f0-9]{40}", source), "source")
    generation = pin["generation"]
    require(type(generation) is int and generation in (73, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88)
            and pin["native"] is True and digest(native) == pin["sha256"], "native")
    with ZipFile(native) as upstream:
        original = index(upstream)
        roots = [s for s in original if s.split("/")[-1] == "gufo.exe"]
        require(len(roots) == 1, "native root")
        prefix = roots[0][:-len("gufo.exe")]
        require(all(path.startswith(prefix) for path in original), "native tree")
        original = {key[len(prefix):]:v for key,v in original.items()}
    manifest = original.pop("bundle-manifest.txt")
    wanted = {"gufo/" + k:v for k,v in original.items() if not k.startswith("tests/") and
              k != "gufo.lib" and not ("/" not in k and k.endswith(".exe") and k != "gufo.exe")}
    with ZipFile(bundle) as z:
        files = index(z)
        files.pop("manifest.json")
        info = json.loads(z.read("manifest.json"))
        require(info["sha256"] == files and files["upstream-input-manifest.txt"] == manifest, "manifest")
        require(wanted == {k:v for k,v in files.items() if k.startswith("gufo/")}, "native drift")
        require(info["adapter"] == "G88" and info["package_version"] == "G89" and info["source"] == source and info["runtime_sha256"] == PY_SHA
                and info["native_overlay"] == pin["source"] and info["engine_zip_sha256"] == pin["sha256"]
                and type(info["native_generation"]) is int and info["native_generation"] == generation
                and info["engine"] == "gufo-org/gufo CI "+UPSTREAM73,
                "provenance")
        rt = "Adapter/runtime/"
        exe = files["gufo/gufo.exe"]
        require(exe == info["engine_exe_sha256"] == z.read(rt+"native68.sha256").decode(), "exe")
        require(files["gufo/amdhip64_7.dll"] == info["hip_runtime_sha256"] == pin["hip_sha256"]
                == z.read(rt+"hip71.sha256").decode(), "hip")
        expected_index = rt+f"native{generation}.index"
        indexes = [k for k in files if re.fullmatch(rt+r"native[0-9]+[.]index", k, re.I)]
        binary = z.read("gufo/gufo.exe")
        require(indexes == [expected_index] and
                z.read(expected_index).decode() == marker_offsets(binary, generation), "index")
        require(not any(key in binary for key in STRICT88[len(INDEXED[generation]):]),
                "newer generation markers")
        require(len({files["Adapter/"+h] for h in HOSTS}) == 1, "host")
        if generation >= 79:
            require(exe == pin["exe_sha256"], "pinned executable")
            require(files["reference/amdhip64_7.dll"]
                    == info["hip_reference_sha256"] == pin["reference_sha256"] != pin["hip_sha256"],
                    "control DLL")
            require([k for k in files if k.startswith("reference/")] == ["reference/amdhip64_7.dll"],
                    "unexpected reference payload")
        if generation >= 81:
            require({k:v for k,v in files.items() if k.startswith("lab82/")} ==
                    {"lab82/prefill82.exe":pin["lab82_exe_sha256"]} and
                    all(info.get(k)==pin[k] for k in ("lab82_source", "lab82_zip_sha256", "lab82_exe_sha256")),
                    "operator drift")
            require({k:v for k,v in files.items() if k.startswith("lab83/")} ==
                    {"lab83/"+n+".exe":pin[n+"_exe_sha256"] for n in ("mtp83", "compact83")} and
                    all(info.get(k)==pin[k] for k in ("lab83_source", "lab83_zip_sha256",
                                                     "mtp83_exe_sha256", "compact83_exe_sha256")),
                    "lab83 drift")
            require({k:v for k,v in files.items() if k.startswith("lab84/")} ==
                    {"lab84/reuse84.exe":pin["reuse84_exe_sha256"]} and
                    all(info.get(k)==pin[k] for k in ("lab84_source", "lab84_zip_sha256", "reuse84_exe_sha256")),
                    "lab84 drift")
            require({k:v for k,v in files.items() if k.startswith("lab85/")} ==
                    {"lab85/held85.exe":pin["held85_exe_sha256"]} and
                    all(info.get(k)==pin[k] for k in ("lab85_source", "lab85_zip_sha256", "held85_exe_sha256")),
                    "lab85 drift")
            require({k:v for k,v in files.items() if k.startswith("lab86/")} ==
                    {"lab86/short86.exe":pin["short86_exe_sha256"]} and
                    all(info.get(k)==pin[k] for k in ("lab86_source", "lab86_zip_sha256", "short86_exe_sha256")),
                    "lab86 drift")
            require({k:v for k,v in files.items() if k.startswith("lab88/")} ==
                    {"lab88/vram88.exe":pin["vram88_exe_sha256"]} and
                    all(info.get(k)==pin[k] for k in ("lab88_source", "lab88_zip_sha256", "vram88_exe_sha256")),
                    "lab88 drift")
            require({k:v for k,v in files.items() if k.startswith("lab90/")} ==
                    {"lab90/paths90.exe":pin["paths90_exe_sha256"]} and
                    all(info.get(k)==pin[k] for k in ("lab90_source", "lab90_zip_sha256", "paths90_exe_sha256")),
                    "lab90 drift")
            require({k:v for k,v in files.items() if k.startswith("lab92/")} ==
                    {"lab92/qwen92.exe":pin["qwen92_exe_sha256"]} and
                    all(info.get(k)==pin[k] for k in ("lab92_source", "lab92_zip_sha256", "qwen92_exe_sha256")),
                    "lab92 drift")
            if generation >= 87:
                require({k:v for k,v in files.items() if k.startswith("lab96/")} ==
                        {"lab96/head96.exe":pin["head96_exe_sha256"]} and
                        all(info.get(k)==pin[k] for k in ("lab96_source", "lab96_zip_sha256", "head96_exe_sha256")),
                        "lab96 drift")
        for name in (*MODULES, *LAUNCHERS, "README.md", "host.cpp"):
            key = (rt if name in MODULES else "Adapter/") + name
            require(z.read(key).replace(b"\r\n", b"\n") == (ROOT/name).read_bytes().replace(b"\r\n", b"\n"), name)
        require(z.read("Adapter/diagnose.py").replace(b"\r\n", b"\n")
                == (ROOT/"checks/field64.py").read_bytes().replace(b"\r\n", b"\n"), "diagnostics")
        require(not any(s.endswith((".gguf", ".log", ".pyc")) or "fake_backend" in s for s in files), "extras")
        print(json.dumps(dict(files=len(files)+1, native_files=len(wanted), modules=len(MODULES),
                              launchers=len(LAUNCHERS), bytes=bundle.stat().st_size, sha256=digest(bundle),
                              exe=exe, hip=pin["hip_sha256"], source=source), indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle", type=Path)
    cli.add_argument("native", type=Path)
    cli.add_argument("adapter_commit")
    args = cli.parse_args()
    audit(args.bundle, args.native, args.adapter_commit, json.loads((ROOT/"engine67.json").read_bytes()))
