"""K07/K10/R05. Compile G88 host functions against local, deterministic API doubles."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def part(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def ordered(text, *tokens):
    cursor = 0
    for token in tokens:
        cursor = text.index(token, cursor) + len(token)


def make(root):
    src = root / "src"
    nano = src / "models/nemochonk_nano"

    def read(path):
        return path.read_text(encoding="utf-8")

    engine = read(nano / "nemochonk_engine.cpp")
    speculative = read(nano / "nemochonk_speculative.cpp")
    prefetch = read(nano / "hip/nemochonk_prefetch.hip")
    graph = read(src / "runtime/hip/detail/hip_graph_decode_executor.hpp")
    q8 = read(src / "platform/npu/q8_gemm.cpp")
    q8h = read(src / "platform/npu/q8_gemm.hpp")
    # Pin the conclusions to source order, including both joins on stream_.
    ordered(engine, "hipStreamCreateWithFlags(&e->stream_", "hipStreamCreateWithFlags(&e->side_",
            "e->side_concurrent_ = hipk::StreamsConcurrent", "hipStreamCreateWithFlags(&e->idx_side_")
    ordered(engine, "Engine::~Engine()", "hipStreamSynchronize(stream_)", "hipStreamSynchronize(side_)",
            "decode_scratch_.reset()", "hipFree(arena_)", "hipStreamDestroy(side_)")
    ordered(engine, "bool Engine::QueueExperts(", "hipEventRecord(fork_ev_, stream_)",
            "hipStreamWaitEvent(side_, fork_ev_", "Route(b, sc, rows, xs, side_)",
            "b.latent_down", "void Engine::RunExperts(", "hipk::MoeUp(side_", "hipk::MoeDown(side_",
            "hipEventRecord(lat_ev_, side_)", "void Engine::MoeFfn(", "hipStreamWaitEvent(st, lat_ev_")
    ordered(engine, "void Engine::MqaMixer(", "hipEventRecord(fork_ev_, st)",
            "hipStreamWaitEvent(idx_side_, fork_ev_", "hipk::GemvDense(idx_side_",
            "hipEventRecord(idx_ev_, idx_side_)", "hipStreamWaitEvent(st, idx_ev_",
            "gpu88_.Mark(Gpu88::Keys", "hipStreamWaitEvent(side_, fork_ev_", "RunExperts(",
            "hipk::Attention(st")
    ordered(engine, "void Engine::MtpDraftBatch(", "prev = draft_rows_", "s.BackMtpRows(",
            "hipk::MtpInput(", "Mm(sc, mtp_eh_proj_", "hipk::RmsNorm(", "QueueExperts(",
            "BatchMixer(", "MoeFfn(", "hipk::MtpOutput(", "void Engine::MtpDraftLanes(",
            "MtpDraftBatch(", "hipk::TopRowMapSmall(", 'Synchronize("draft pick")',
            "solo79_->carry87 = 1", "std::copy_n(host_out_->lane_ids")
    ordered(speculative, "std::exchange(cost87->carry87, 0)", "pending_ || !shared_->pending_.empty()",
            "shared_->SettleAll()", "cost87->saved87 = 1", "e.MtpDraftLanes(", "row.Draw(")
    assert "hipExtStreamCreateWithCUMask" not in engine and "hipStreamBeginCapture" not in engine
    assert "hipk::Prefetch(" not in part(engine, "void Engine::MtpDraftLanes(", "void Engine::ArgmaxHost(")
    assert '"nextn.eh_proj.weight"), kQ8, {2 * C::kEmbd, C::kEmbd}' in read(nano / "nemochonk_weights.cpp")
    assert "constexpr int kLdHid = hipk::ActStride(Config::kDenseFf);" in engine
    assert "constexpr int kLdU = kLdE;" in engine and "kLdE = hipk::ActStride(Config::kEmbd)" in engine
    machine = read(src / "cli/src/diagnose/machine.rs")
    assert 'check.number("computeUnits", machine.compute_units)' in machine and "opens through XRT" in machine
    ordered(q8, "void Run(std::span<const Call>", "Pack(j,", "a.ToDevice(",
            "program.Start(ins, {&a, &arena, &c}).Wait();", "c.FromDevice(", "std::memcpy(", "Unpack(j,")
    check = part(prefetch, "bool StreamsConcurrent(", "}  // namespace gufo::models::nemochonk::hipk")
    check, rewrites = re.subn(r"<<<1, 32, 0, (producer|consumer)>>>\(", r"(\1, ", check)
    assert rewrites == 4
    chunks = {
        "CARRY": part(speculative, "  const bool ready87 = cost87 &&", "  Session& s = session();"),
        "STRIDE": part(read(nano / "hip/nemochonk_prefill.hpp"), "[[nodiscard]] constexpr int ActStride",
                       "/// Writes w.d"),
        "PROBE": part(prefetch, "constexpr int kProbeSpins", "__global__") + check,
        "GRAPH": graph[graph.index("namespace gufo::hip::detail {"):graph.rindex("#endif")],
        "RECORDS": part(q8, "constexpr int kStreams", "}  // namespace"),
        "CALL": part(q8h, "struct Call {", "  /// The largest weight arena"),
        "UPLOAD": part(q8, "  int Upload(", "  const Instructions& Stream("),
        "PACK": part(q8, "  void Pack(", "  // Output column col"),
    }
    text = read(HERE / "host.cpp")
    for marker, body in chunks.items():
        assert text.count("// " + marker) == 1
        text = text.replace("// " + marker, body)
    return text


def validate(root):
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp) / "host.cpp"
        exe = cpp.with_suffix("")
        cpp.write_text(make(root), encoding="utf-8")
        subprocess.run(["g++", "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-I", str(root), str(cpp), "-o", str(exe)], timeout=90, check=True)
        subprocess.run([str(exe)], timeout=30, check=True)


if __name__ == "__main__":
    validate(Path(sys.argv[1]).resolve())
