"""Independent baseline/R2 probes. Paths are read-only. No model or HIP calls."""
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
Q = "src/families/qwen/qwen4exp_engine/"
H = "src/runtime/hip/"
SPEC = importlib.util.spec_from_file_location("r2", HERE.parent.parent/"native82/revision2.py")
overlay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(overlay)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def part(src, start, stop):
    i = src.index(start)
    return src[i:src.index(stop, i)]


def probe(root, fixed, work):
    lookup = root/"src/runtime/speculative/prompt_lookup.hpp"
    require(hashlib.sha256(lookup.read_bytes().replace(b"\r\n",b"\n")).hexdigest() ==
            "8e752b5f9ed641f894c00d868fc98977fd58bdf405e70d80d7a9b7dd0dbdfd6b", "lookup")
    test = work/"lookup"
    subprocess.run(["g++", "-std=c++20", "-I", root, "-Wall", "-Wextra", "-Werror",
                    "-O1", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    f"-DFIXED={int(fixed)}", HERE/"lookup.cpp", "-o", test], check=True, timeout=60)
    subprocess.run([test], check=True, timeout=10)

    for name, pin in {
        H+"heap_placement.hpp": "f66094e302b7227ddbafa83ab815ca2c5f215c3411aca2887429ccf4a0911aa9",
        H+"buffer_sink.hpp": "56a16767392adf38c74686cf2252f75ec92eb8ae5a5f1492c58ae0c6afbdba95",
        Q+"runner.cpp": "94eb5f2c117a2a248f96aae8161943d674f8ff3925bfa98b4375d32e9b5bbe87",
    }.items():
        require(hashlib.sha256((root/name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()==pin, name)
    engine = (root/overlay.QWEN).read_text(encoding="utf-8")
    d2 = (root/overlay.DFLASH).read_text(encoding="utf-8")
    sink = (root/H/"buffer_sink.hpp").read_text(encoding="utf-8")
    runner = (root/Q/"runner.cpp").read_text(encoding="utf-8")
    parts = {
        "STATE": part(d2, "std::size_t Dflash2::StateBytes()", "bool Dflash2::HasSubset()"),
        "SESSION": part(engine, "std::size_t Model::SessionBytes(", "std::size_t Model::DemandMappedBytes("),
        "PLACE": part(runner, "    const auto mode = use_mtp || use_dflash", "\n  }\n  const auto& runner_ids"),
        "ANNOUNCE": part(engine, "    (void)drafter_state.Take<std::byte>", "\n  }"),
        "SINK": part(sink, "class BufferSink {", "/// The allocator."),
        "COUNT": part(sink, "class CountingSink final", "\n};")+"\n};",
        "ALLOC": part(d2, "  template<class T>\n  T* Alloc(", "  /// y[i]"),
    }
    code = (HERE/"probe.cpp.in").read_text(encoding="utf-8")
    for key, body in parts.items():
        code = code.replace("@"+key+"@", body)
    exe = work/"check"
    subprocess.run(["g++", "-std=c++20", "-I", root, "-Wall", "-Wextra", "-Werror",
                    "-O1", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    "-x", "c++", "-", "-o", exe], input=code, text=True, timeout=60,
                   check=True, cwd=work)
    result = subprocess.run([exe], capture_output=True, text=True, timeout=10)
    expected = ("crlf=1\nundercount=0\noutstanding=0\n" if fixed else
                "crlf=0\nundercount=1503232\noutstanding=1\n")
    events = ("event=qwen_view82 crlf=1\nevent=qwen_dflash82 state_bytes=27856896 heap_bytes=29360128\n"
              if fixed else "")
    require(result.returncode == 0 and result.stdout == expected and result.stderr == events,
            f"unexpected native result {result}")
    print("G82R2" if fixed else "G82", *result.stdout.splitlines())


def must_reject(target, culprit):
    before = {p:(target/p).read_bytes() for p in overlay.PINS}
    try:
        overlay.apply(target)
    except ValueError as exc:
        require("input mismatch" in str(exc) and culprit in str(exc), exc)
    else:
        raise ValueError("unexpected acceptance")
    require(before=={p:(target/p).read_bytes() for p in overlay.PINS}, "changed after rejection")


def main(base, r2):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for ending in (b"\n", b"\r\n"):
            target = work/"overlay"
            for name in overlay.PINS:
                out = target/name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes((base/name).read_bytes().replace(b"\r\n",b"\n").replace(b"\n",ending))
            # Damage only the last input. A partial write to a valid earlier
            # input would survive this failure and poison the next build.
            last = target/overlay.DFLASH
            original = last.read_bytes()
            last.write_bytes(original+b"// mutation"+ending)
            must_reject(target, overlay.DFLASH)
            last.write_bytes(original)
            overlay.apply(target)
            for name in overlay.PINS:
                expected = (r2/name).read_bytes().replace(b"\r\n",b"\n").replace(b"\n",ending)
                require((target/name).read_bytes()==expected, f"overlay mismatch {name}")
            must_reject(target, overlay.LINES)
        # A quoted include in a stdin translation unit searches the process
        # directory before -I. Reject accidental use of the enclosing fork.
        for rel in (H+"heap_placement.hpp", overlay.LINES):
            decoy = work/rel
            decoy.parent.mkdir(parents=True, exist_ok=True)
            decoy.write_text("#error unpinned header selected\n", encoding="ascii")
        probe(base, False, work)
        probe(r2, True, work)


if __name__ == "__main__":
    main(*(Path(x).resolve(strict=True) for x in sys.argv[1:]))
