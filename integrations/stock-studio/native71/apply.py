"""Pin gufo 3eeeacf6. Reuse its new model walks and gate the first upload."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("allocator68", HERE.parent / "native68/apply.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
FILES = base.FILES = json.loads((HERE / "blobs.json").read_text())
HEADER, MANAGED, once = base.HEADER, base.MANAGED, base.once
original = base.transform
NANO = "src/models/nemochonk_nano/nemochonk_engine.cpp"
RUNNER = "src/models/nemochonk_nano/nemochonk_runner.cpp"
ENGINE = "src/families/qwen/qwen4exp_engine/engine.cpp"
DFLASH = "src/families/qwen/qwen4exp_engine/dflash2.cpp"
EXPERT_STORE = "src/runtime/hip/expert_stream/store.cpp"
CACHE = "src/runtime/hip/component_cache_resources.cpp"
BACKING = "src/runtime/hip/committed_backing.cpp"
# The four launch files from gufo-org/gufo#2615, 327b40ef. The cache
# check below is local and deliberately excludes future page-file growth.
LOAD_FIX = json.loads((HERE / "load2615.json").read_text())


def include(name):
    return (HERE / name).read_text(encoding="utf-8").replace("#pragma once\n", "")


def nano(src):
    # #2597 now opens, binds and plans the MTP reader itself. There is only
    # one walk, and the same loaders transfer both arenas after admission.
    src = once(src, f'#include "{HEADER}"', include("../native70/plan.hpp"))
    src = once(src, "  // ---- planning ----", """  static constexpr std::size_t UploadBytes() {
    return kStaging + sizeof(int);
  }
  // ---- planning ----""")
    src = once(src, "    const hip::WeightAllocator alloc(L.total());", """    const bool strict = ::gufo::hip::strict68::Enabled();
    if (strict && !announce)
      throw std::runtime_error("Strict Nano requires the serving memory plan");
    const auto planned_mtp = mtp_loader ? mtp_loader->total() : 0;
    ::gufo::hip::strict70::Admit(L.total(), planned_mtp,
                                streaming.other_resident_bytes,
                                WeightLoader::UploadBytes());
    const hip::WeightAllocator alloc(L.total());""")
    src = once(src, "      const hip::WeightAllocator mtp_alloc(M.total());", """      if (strict && M.total() != planned_mtp)
        throw std::runtime_error("Nano MTP plan changed before upload");
      const hip::WeightAllocator mtp_alloc(M.total());""")
    # The unmodified load predicts a managed MTP allocation. The strict
    # allocator never takes it. Count the device heap's actual granularity.
    return once(src, "      mtp_weights != 0 &&", """      !::gufo::hip::strict68::Enabled() && mtp_weights != 0 &&""")


def runner(src):
    src = once(src, "  hip::CountingSink runner;", """  using ::gufo::hip::strict71::Add;
  using ::gufo::hip::strict71::Multiply;
  hip::CountingSink runner;""")
    start = src.index("  return {.weight_bytes = engine.weight_bytes +")
    end = src.index("          // A load that streams", start)
    src = once(src, src[start:end], """  const auto transfers = Multiply(
      gufo::hip::PlanComponentTransfers(sessions).native_streams,
      gufo::hip::kTransferStreamBytes);
  return {.weight_bytes = Add(engine.weight_bytes, vision ? vision->HeapBytes() : 0),
          .managed_bytes = engine.managed_bytes,
          .buffer_bytes = Add(Add(engine.buffer_bytes, runner.bytes()),
                              Add(kRuntimeBytes, transfers)),
          .state_bytes = Multiply(sessions, engine.session_bytes),
          .host_bytes = Add(engine.host_bytes, runner.host_bytes()),
          .growth_bytes = Multiply(sessions, engine.session_growth_bytes),
""")
    return once(src, """      ext::AnnounceNeed(ModelNeed(engine, vision.get(), !mtp_path.empty(),
                                  options.session_count));""", r"""      try {
        const auto need = ModelNeed(engine, vision.get(), !mtp_path.empty(),
                                    options.session_count);
        ::gufo::hip::strict71::Require(need, true);
        ext::AnnounceNeed(need);
      } catch (const ::gufo::hip::strict71::Refusal& ex) {
        std::fprintf(stderr, "event=capacity_plan profile=nano result=deny reason=%s\n",
                     ex.what());
        throw;
      }""")


def qwen(src):
    src = once(src, "  m->device_ = rocm::DeviceModel::Upload(",
               "  try {\n    m->device_ = rocm::DeviceModel::Upload(")
    src = once(src, "m->Announce(planned, vocab); });", r"""m->Announce(planned, vocab); });
  } catch (const hip::strict71::Refusal& ex) {
    std::fprintf(stderr, "event=capacity_plan profile=qwen result=deny reason=%s\n", ex.what());
    std::fprintf(stderr, "event=qwen_plan result=deny reason=%s\n", ex.what());
    AssignError(error_msg, "Strict VRAM refused Qwen memory plan");
    return nullptr;
  }""")
    src = once(src, "    if (counted == nullptr)\n      return;  // the load fails with the reason",
               """    if (counted == nullptr) {
      if (hip::strict68::Enabled()) throw hip::strict71::Refusal("drafter_size");
      return;
    }
    if (hip::strict68::Enabled() && (!drafter.bytes() || !counted->StateBytes()))
      throw hip::strict71::Refusal("drafter_size");""")
    start = src.index("  ext::MemoryNeed announced{")
    end = src.index("  // The upload allocates", start)
    src = once(src, src[start:end], """  using hip::strict71::Add;
  using hip::strict71::Multiply;
  const auto table = hip::strict68::Enabled() && drafter.bytes()
                         ? Multiply(Dflash2::kTableRows, sizeof(std::int32_t))
                         : 0;
  ext::MemoryNeed announced{
      .weight_bytes = Add(Add(planned.held_bytes(), drafter.bytes()), vision_bytes),
      .managed_bytes = planned.planned_managed_bytes(),
      .buffer_bytes = Add(need.buffer_bytes, kRuntimeBytes),
      .state_bytes = Multiply(sessions, Add(need.session_bytes, drafter_state.bytes())),
      .host_bytes = Add(Add(need.host_bytes, drafter.host_bytes()),
                        Multiply(sessions, Add(need.session_host_bytes, table))),
      .growth_bytes = Multiply(sessions, Add(need.session_growth_bytes,
                                            VisionStateBytes(options_.max_context)))};
""")
    return once(src, "  ext::AnnounceNeed(announced);",
                "  hip::strict71::Require(announced, false);\n  ext::AnnounceNeed(announced);")


def transform(name, src):
    if name in LOAD_FIX:
        for old, new in LOAD_FIX[name]["hunks"]:
            src = once(src, old, new)
        raw = src.encode()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw)
        if blob.hexdigest() != LOAD_FIX[name]["after"]:
            raise ValueError(f"Launcher output differs from #2615: {name}")
        return src
    if name in (CACHE, BACKING):
        extra = include("cache.hpp")
        if name == BACKING:
            extra += include("host.hpp")
        src = once(src, "namespace gufo::hip {", extra + "\nnamespace gufo::hip {")
        if name == BACKING:
            # Last check under the same lock as other host pins. This also
            # covers a returning segment and the non-segmented constructor.
            return once(src, "  void* data = platform::CommitZeroedPages(bytes);",
                        """  std::unique_lock<std::mutex> guard(strict71::HostLock(), std::defer_lock);
  if (strict68::Enabled()) guard.lock();
  if (strict71::CacheLimit(bytes)) return {};
  void* data = platform::CommitZeroedPages(bytes);""")
        src = once(src, "              // Pinned host pages beside state pages:",
                   """              if (const auto* reason = strict71::CacheLimit(bytes))
                return refuse(reason,
                              "segment_bytes=" + std::to_string(bytes));
              // Pinned host pages beside state pages:""")
        return once(src, "              if (!loaded &&",
                    """              if (const auto* reason = strict71::CacheLimit(bytes)) {
                remember(reason);
                return false;
              }
              if (!loaded &&""")
    if name == "src/platform/os/os_info.cpp":
        return once(src, "std::optional<HostMemory> QueryHostMemory() {", """// Private to OwnGufo. A failed query must not admit a strict load.
std::uint64_t LiveCommitBytes() {
#if defined(_WIN32)
  MEMORYSTATUSEX status{};
  status.dwLength = sizeof(status);
  return GlobalMemoryStatusEx(&status) ? status.ullAvailPageFile : 0;
#else
  return UINT64_MAX;
#endif
}

std::uint64_t StrictAvailableBytes() {
#if defined(_WIN32)
  MEMORYSTATUSEX status{};
  status.dwLength = sizeof(status);
  if (!GlobalMemoryStatusEx(&status)) return 0;
  return status.ullAvailPhys < status.ullAvailPageFile
             ? status.ullAvailPhys : status.ullAvailPageFile;
#else
  return AvailableMemoryBytes();
#endif
}

std::optional<HostMemory> QueryHostMemory() {""")
    if name == "src/runtime/hip/host_allocations.cpp":
        src = once(src, "namespace gufo::hip {", include("host.hpp") + "\nnamespace gufo::hip {")
        src = once(src, "    const auto status = hipHostMalloc(&data, bytes, flags);",
                   """    if (!strict71::HostFits(bytes, "pin_host")) return hipErrorOutOfMemory;
    const auto status = hipHostMalloc(&data, bytes, flags);""")
        return once(src, "  void* data = platform::CommitZeroedPages(bytes);",
                    """  std::unique_lock<std::mutex> guard(strict71::HostLock(), std::defer_lock);
  if (strict68::Enabled()) guard.lock();
  if (!strict71::HostFits(bytes, "pin_host")) return hipErrorOutOfMemory;
  void* data = platform::CommitZeroedPages(bytes);""")
    src = original(name, src)
    if name in (DFLASH, EXPERT_STORE):
        if src.count("hipHostMalloc(") != (3 if name == DFLASH else 5):
            raise ValueError(f"Unexpected direct pins in {name}")
        return once(src.replace("hipHostMalloc(", "::gufo::hip::strict71::Pin("),
                    f'#include "{HEADER}"', include("host.hpp"))
    if name == NANO:
        return nano(src)
    if name in (RUNNER, ENGINE):
        src = once(src, f'#include "{HEADER}"', include("host.hpp") + include("capacity.hpp"))
        return runner(src) if name == RUNNER else qwen(src)
    return src


base.transform = transform


def apply(root):
    base.apply(root)
    # Keep G68–70 unchanged. Guard the driver's rounded heap cost both
    # at the first check and on every use of a cached allocation credit.
    path = root / HEADER
    header = path.read_text(encoding="utf-8")
    header = once(header, "  if (!gate.Check(phase, bytes, page, false))",
                  """  const auto charged = page ? bytes : DeviceHeapBytes(bytes);
  if (charged < bytes) return hipErrorOutOfMemory;
  if (!gate.Check(phase, charged, page, false))""")
    path.write_text(header, encoding="utf-8")
    print("G71 counted capacity and strict pinned-host checks installed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    apply(cli.parse_args().root)
