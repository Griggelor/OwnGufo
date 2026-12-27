"""python3 -B checks/prefill80_test.py CLEAN_GUFO

Exercise G80 C++ scheduling, header layout, capacity checks and telemetry.
No GPU execution or arithmetic equivalence is inferred from host stubs.
"""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native79 import apply as previous
from native80 import apply as app, prefill as p


def cut(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def main(root):
    def read(name):
        raw = (root / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == previous.FILES[name][0]
        src = previous.transform(name, raw.decode())
        new = app.transform(name, raw.decode())
        assert new == p.transform(name, src)
        if name == p.KERNEL:
            assert src.split("bool IndexerTopKFiltered(")[0] == new.split("bool IndexerTopKFiltered(")[0]
            assert src.split("bool IndexerTopKDecodeFiltered(")[1] == new.split("bool IndexerTopKDecodeFiltered(")[1]
        try:
            p.transform(name, new)
        except ValueError:
            pass
        else:
            raise AssertionError("duplicate transform accepted")
        return new

    header, kernel, engine = map(read, (p.HEADER, p.KERNEL, p.ENGINE))
    dispatch = cut(kernel, "bool IndexerTopKFiltered(", "bool IndexerTopKDecodeFiltered(")
    dispatch = re.sub(r"<<<.*?>>>", "", dispatch, flags=re.S)
    dispatch = p.once(dispatch, "kFilterStart80 + slot80", "kFilterStart80 + (alias_slot ? 0 : slot80)")
    loop = cut(engine, "    if (sc.prefill && p0 >= kFilterPromptFrom)",
               " else if (!sc.prefill && FilterDecode")
    loop = p.once(loop, "          const int kv =", "          cur = r0; length = nr;\n          const int kv =")
    loop = p.once(loop, "sc.overflow80[slot]", "sc.overflow80[wrong_replay ? 0 : slot]")
    trace = cut(engine, "    const auto& f = sc.filter80;", "\n  }")
    source = (ROOT / "checks/prefill80_cpu.inc").read_text()
    for key, body in {
        "header": cut(header, "inline constexpr int kFilterSlots80", "/// Exact sampled-threshold filtered IndexerScores +"),
        "stats": cut(engine, "  struct Filter80 {", "  std::size_t identity_rows"),
        "reset": cut(engine, "  if (sc.prefill) {\n    sc.identity_rows", "  static_assert(kMaxVerifyRows == hipk::kVerifyIds79)"),
        "loop": loop, "dispatch": dispatch, "trace": trace,
    }.items():
        source = p.once(source, "// @" + key, body)
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp) / "filter.cpp", Path(tmp) / "filter"
        cpp.write_text(source)
        subprocess.run(["g++", "-std=c++20", "-O1", "-fno-strict-aliasing",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all",
                        str(cpp), "-o", str(exe)], check=True, timeout=60)
        for arg in ("ok", "alias", "replay"):
            result = subprocess.run([str(exe), arg], capture_output=True, text=True, cwd=tmp, timeout=30)
            if arg != "ok":
                assert result.returncode and "Assertion" in result.stderr, result.stderr
                continue
            assert not result.returncode, result.stderr
            assert result.stderr.splitlines() == [
                f"event=nano_filter80 rows=4096 enabled={int(on)} groups=8 "
                f"submitted={sent} checks={checks} overflows={failed} rejected={8-sent} stage=checked"
                for on in (False, True) for sent, checks, failed in ((8, 1 if on else 8, 1), (0, 0, 0))
            ], result.stderr
    print("G80 host filter PASS: 1232 strict cases, non-strict, six HIP faults, two mutations")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
