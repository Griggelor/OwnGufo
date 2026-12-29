"""CPU-only integration probe of Gufo #2652 and the OwnGufo G81 suffix filter."""
import argparse
import ast
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[1]
MODEL = Path("src/models/nemochonk_nano")
PINS = {
    "nemochonk_coupled.cpp": "8601e3b63ac0540551ec5bb2410382f0917cd212547c732874133615057e4bf2",
    "nemochonk_coupled.hpp": "f5213f6d7afc6ddbfd7cc901e0b0fd6f92babefbae7e3d39fdc7dab5d9d0ad16",
    "tests/nemochonk_coupled_test.cpp": "25a7cacaeed6150ba52014ef3d2988356560d5df825095ae8aa7abe32e2bfbc8",
    "nemochonk_engine.cpp": "ed6b8739e30f5fefc0815aaf6e62f53fcf20ced8412466de67d5a1c3c75d82c8",
    "nemochonk_engine.hpp": "b9adfdd610a3fc07b46e64f2052afde54e953847933a215ec9a718f3d8172a32",
    "nemochonk_speculative.cpp": "de4e7ffe53bb9e4ab1dede977ce5e0c738e752853c90207abe5d1d526b30d449",
    "hip/nemochonk_kernels.hpp": "4b82027e6406ab4c775da343cba0684984de90b7b096a6dd78994c108cdca41a",
}


def read(path, pin):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError(f"source differs: {path.name}")
    return raw.decode("utf-8")


def lines(source, first, last):
    return "".join(source.splitlines(True)[first - 1:last])


def generate(tmp, clean, new):
    # Extract the pinned generator in isolation. No HIP or preceding overlays required.
    baseline = read(clean / MODEL / "nemochonk_speculative.cpp",
                    "5bf57e0b78e0e79be64bd60554b69f6081fd03544dbc65bbcd71827ddf10ad57")
    read(STUDIO / "native73/lookup.inc",
         "d2408081fe0a8f4c3f0392f12d2da48bba56bce4ce6f1ca6dcc75b7d08440bc7")
    src = read(STUDIO / "native81/apply.py",
               "09614453d6dccfc5af182fae2721dd250753fb7d4df59ffce963b33d23a6fbf3")
    func, = (f for f in ast.parse(src).body if isinstance(f, ast.FunctionDef) and f.name == "lookup")
    scope = {"HERE": STUDIO / "native81"}
    exec(compile(ast.Module([func], []), "native81/apply.py", "exec"), scope)
    lookup = scope["lookup"]()
    # Relax G81's gap guard by exactly the pending token. The longest-match
    # search always uses distance >= 1, even for a 15-token continuation.
    search = lookup[:lookup.index("std::vector<sampling::TokenId> LookupDrafts")]
    search = search.replace("template <std::size_t Limit81>",
                            "template <std::size_t kLookupMinMatch, std::size_t Limit81>")
    search = search.replace("history.size() - depth < kLookupMinMatch",
                            "history.size() - depth + 1 < kLookupMinMatch")
    files = {f: read(new / MODEL / f, pin) for f, pin in PINS.items()}
    h, c = files["nemochonk_coupled.hpp"], files["nemochonk_coupled.cpp"]
    eh = files["nemochonk_engine.hpp"]
    inc = {
        "search": lines(baseline, 515, 519) + "namespace old81 {\n" + lookup + "}\n" + search,
        "types": lines(h, 221, 227) + lines(h, 259, 293) + lines(h, 355, 383) + lines(h, 398, 407),
        "limits": lines(eh, 277, 289) + lines(eh, 449, 449),
        "replay": lines(files["hip/nemochonk_kernels.hpp"], 164, 171).replace("__host__ __device__ ", ""),
        "tree": (lines(files["nemochonk_engine.cpp"], 144, 146) + lines(c, 541, 594)
                 + lines(c, 763, 767).split("{")[0] + ";\n" + lines(c, 648, 658) + lines(c, 662, 712)
                 + lines(c, 763, 767) + lines(c, 775, 785) + lines(c, 894, 1055)),
        "entry": lines(files["nemochonk_speculative.cpp"], 525, 537),
        "cases": lines(files["tests/nemochonk_coupled_test.cpp"], 699, 727),
    }
    for key, value in inc.items():
        (tmp / (key + ".inc")).write_text(value, encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clean", type=Path, help="Gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518")
    cli.add_argument("new", type=Path, help="Gufo 07845ea9b080a8cc385db3e0661faa05cd445d28")
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--bench", action="store_true")
    group.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        generate(tmp, args.clean, args.new)
        flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                 if args.sanitize else ["-O3"])
        for scalar in (False, True):
            exe = tmp / ("scalar.exe" if scalar else "sse2.exe")
            cmd = [os.getenv("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                   *flags, "-I", str(tmp), str(HERE / "probe.cpp"), "-o", str(exe)]
            if scalar:
                cmd.append("-DLAB_SCALAR")
            subprocess.run(cmd, check=True, timeout=90)
            subprocess.run([exe, *(["bench"] if args.bench and not scalar else [])],
                           check=True, timeout=90)


if __name__ == "__main__":
    main()
