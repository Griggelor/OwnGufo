"""Run with the patched G88 source root. No GPU or model required."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def extract(src, start, end):
    a = src.index(start)
    return src[a:src.index(end, a)]


def shapes(base, cpp, kh, kernels):
    mega = (base / "hip/nemochonk_mega_misc.hip").read_text(encoding="utf-8")
    gemv = extract(kernels, "void GemvQ8(hipStream_t", "void VerifyHead87(")
    gemv = gemv.replace("kernel<<<grid, kGemvWaves * kWave, 0, s>>>(", "cells = grid.y; kernel(")
    paths = (extract(mega, "bool AttentionSplitCombine(hipStream_t", "void ResetAttentionCounters(")
             + extract(kernels, "bool IndexerTopKDecodeFiltered(", "void RouterSelect(hipStream_t"))
    paths, count = re.subn(r"<<<[^;]+?>>>", "", paths)
    assert count == 7
    constants = []
    for src, names in [(kernels, ["kMaxKeys", "kIdxTileKeys", "kDecodeFilterSplits"]),
                       (mega, ["kMaxRows", "kSplitKeys", "kSplits"])]:
        for name in names:
            constants.append(re.search(rf"constexpr int {name} = [0-9]+;", src).group())
    return "\n".join([
        (HERE / "dispatch.cpp").read_text(encoding="utf-8"),
        extract(kh, "struct Q8Matrix {", "/// Rows [row0"),
        extract(kh, "enum class Epilogue", "void VerifyHead87("),
        extract(cpp, "constexpr bool FilterDecode(", "/// Rows row0.."),
        *constants, gemv, paths, (HERE / "dispatch_cases.cpp").read_text(encoding="utf-8"),
    ])


def fixture(root):
    base = root / "src/models/nemochonk_nano"
    cpp = (base / "nemochonk_engine.cpp").read_text(encoding="utf-8")
    h = (base / "nemochonk_engine.hpp").read_text(encoding="utf-8")
    kernels = (base / "hip/nemochonk_kernels.hip").read_text(encoding="utf-8")
    kh = (base / "hip/nemochonk_kernels.hpp").read_text(encoding="utf-8")
    impl = extract(kernels, "template<bool Once, class T>", "/// grid (rows), 256 threads: row t's combine")
    impl = impl.replace('asm("" : "+s"(m));', "")
    dispatch = extract(kernels, "void MoeUp(hipStream_t", "void MoeCombineNorm(")
    dispatch, count = re.subn(r"<<<[^;]+?>>>", "", dispatch)
    assert count == 10
    spies = (HERE / "spies.cpp").read_text(encoding="utf-8")
    tests = (HERE / "cases.cpp").read_text(encoding="utf-8")
    # Keep the translated loader, layouts, actual selection, both nested dispatchers
    # and all MX template instantiations. No claim about parallel GPU arithmetic.
    return "\n".join((
        spies,
        extract(kh, "inline constexpr std::size_t kMxfp4PlanePad", "/// A dense float matrix"),
        impl, dispatch,
        "struct Engine {", extract(h, "  struct Gpu88 {", "  hipEvent_t cancel_ev_"),
        "hipEvent_t profile87_[3]{}; };",
        extract(cpp, "void Engine::Gpu88::Mark(", "void Engine::Mark87("),
        "void init(Engine* e) {", extract(cpp, '    if (::gufo::hip::strict68::Enabled()) {\n      if (const char* mask',
                                         '    for (auto& ev : e->cancel_ev_)'), "}",
        "struct Block { Mxfp4Experts up_exps, down_exps; };",
        "void run(Engine::Gpu88& gpu88_, Block b, int rows) {",
        extract(cpp, "  auto up88 = b.up_exps;", "  gpu88_.Mark(Gpu88::Up, side_);"),
        tests, shapes(base, cpp, kh, kernels), (HERE / "groups.cpp").read_text(encoding="utf-8"),
    ))


def validate(root):
    sys.path.insert(0, str(HERE.parents[1]))
    from gpu88parse import add, parse
    import runpy
    runpy.run_path(str(HERE / "router.py"))["validate"](root)
    runpy.run_path(str(HERE / "index.py"))["validate"]()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "host.cpp"
        path.write_text(fixture(root), encoding="utf-8")
        binary = Path(temp) / "host"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-Wno-unknown-pragmas",
                        "-Wno-unused-parameter", "-O0", str(path), "-o", str(binary)], check=True, timeout=90)
        result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=30)
        if result.returncode:
            raise RuntimeError(result.stderr)
    lines = result.stderr.splitlines()
    events = [parse("pid=10 " + row + "\r\n") for row in lines]
    assert len(events) == 7
    runpy.run_path(str(HERE / "pairs.py"))["validate"](events[4])
    assert [row["valid"] for row in events] == [1, 1, 1, 1, 1, 0, 0]
    assert [row["used"] for row in events[:3]] == [51, 60, 0]
    assert events[0]["up_us"] == 100 and events[0]["down_us"] == 200
    assert events[0]["side_us"] == 500 and events[0]["fork_us"] == 600
    assert events[0]["wait_us"] == 50 and events[0]["block_us"] == 800
    assert events[1]["index_us"] == 75 and events[1]["iwait_us"] == 25
    assert events[1]["select_us"] == 50 and events[1]["attn_us"] == 100
    assert events[2]["wait_us"] == -1 and events[2]["dsa"] == "dense"
    assert events[5]["up_us"] == -1 and events[6]["side_us"] == 650
    summary = {}
    for event in events:
        add(summary, event)
    assert (summary["events"], summary["valid"], summary["invalid"]) == (7, 5, 2)
    assert summary["trunk_us"] == 5000 and summary["head_us"] == 500
    assert summary["mx"] == {"63.51": {"n": 1}, "63.60": {"n": 1}, "63.0": {"n": 3}}
    assert sum(x["n"] for x in summary["gdp"].values()) == 3
    assert summary["attention"]["lt128000.r3.filtered.idx1.splits32"]["iwait_us"] == 25
    assert "iwait_us" not in summary["attention"]["dense.r2.dense.idx0.splits32"]
    assert summary["transitions"]["ge128000.r8.p7.k5.replay0.settled5"]["n"] == 1
    assert "pos" not in str(summary) and "65536" not in str(summary)
    assert parse("event=nano_gpu880 rows=1") is None
    # Routed GDP and MQA share the same main-stream fork boundaries.
    # Independent rounding is expected, and invalid samples remain countable.
    for row in lines[:2]:
        for delta in (-2, 0, 2):
            assert parse(row.replace("fork_us=600", f"fork_us={600+delta}"))["valid"]
        assert not parse(row.replace("fork_us=600", "fork_us=501")
                            .replace("valid=1", "valid=0"))["valid"]
    tests = [lines[0] + " path=private", "event=other " + lines[0], lines[1] + " rows=3",
             lines[1][:-1], lines[2] + "\n\n", lines[0].replace("used=51", "used=50")]
    for index, old, new in [
        (0, "rows=1", "rows=01"), (0, "prev=7", "prev=1"), (0, "replay=5", "replay=7"),
        (0, "keep=5", "keep=0"), (0, "up_us=100", "up_us=-1"), (0, "hold=1", "hold=2"),
        (1, "pos=65536", "pos=65535"), (1, "splits=32", "splits=64"),
        (1, "rows=3", "rows=2"), (2, "pos=2046", "pos=2047"), (2, "used=0", "used=32"),
        (2, "e2=0", "e2=1"), (2, "idx=0", "idx=1"), (2, "mixer=mqa", "mixer=mega"),
        (3, "mixer=fused", "mixer=mega"), (3, "mixer=fused", "mixer=all"),
        (4, "block_us=800", "block_us=811"), (5, "valid=0", "valid=1"),
        (6, "valid=0", "valid=1"),
        (0, "fork_us=600", "fork_us=501"), (1, "fork_us=600", "fork_us=698"),
        (0, "read_us=50", "read_us=103"), (1, "tail_us=100", "tail_us=153"),
    ]:
        assert old in lines[index]
        tests.append(lines[index].replace(old, new))
    for bad in tests:
        try:
            parse(bad)
        except ValueError:
            continue
        raise AssertionError("malformed GPU88 event accepted")
    print(f"GPU88 host: 1024 resident + 512 raw dispatches, {len(events)} event fixtures, "
          f"{len(tests)} rejected mutations, 3009 ordered slot lists, 144 attention and 80 Q8 shapes")


if __name__ == "__main__":
    validate(Path(sys.argv[1]))
