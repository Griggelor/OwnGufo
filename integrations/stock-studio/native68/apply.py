"""Apply to a disposable gufo-org/gufo db9b741ccb37098e477e6093410e9ef6f51df41e checkout."""
import argparse
import hashlib
from pathlib import Path

HEADER = "src/runtime/hip/strict_vram.hpp"
MANAGED = "src/runtime/hip/managed_alloc.hpp"
# SHA-256 over upstream LF contents. Bounds include direct HIP calls.
FILES = {
    "src/families/qwen/qwen4exp_engine/continuation_adapter.cpp":
        ("e2f650ca4dfde751c5960c2882e10eef53ae3a633cebb652942eddf94eaba7dc", 1, 0),
    "src/families/qwen/qwen4exp_engine/dflash2.cpp":
        ("1d77755554d1007fb11ddfbc253d7334d8f97df9a309293d8a7aee2ee41b4d79", 2, 0),
    "src/families/qwen/qwen4exp_engine/rocm/device_model.cpp":
        ("90b5ad74c7906090e590a301a6a5ebcc88f9baa6322174c9c1e17e2965268631", 6, 0),
    "src/families/qwen/qwen4exp_engine/rocm/executor.cpp":
        ("3e95e7ea65bd312f316fde1b18e8496e04b336f0338413b33e667078c69173f6", 3, 0),
    "src/families/qwen/qwen4exp_engine/rocm/executor_internal.hpp":
        ("95235e8dea1688c030ca1ed3905a889b97ed286a2921c24e0e3b6518478dfcae", 0, 0),
    "src/families/qwen/qwen4exp_engine/rocm/executor_passes.cpp":
        ("120a582721ff3aed01fc5fb9a0ddf915bd101d003c4bcbc90a69289ee4a53095", 1, 0),
    "src/models/nemochonk_nano/nemochonk_coupled.cpp":
        ("af146ba1ea2a3edd228a7e233a0474988cff749263aaee9a09bba8831b710fe4", 1, 0),
    "src/models/nemochonk_nano/nemochonk_engine.cpp":
        ("dc2ef39986906a7e67494cc7fd9775209179274cf7996b9134c62baf744eee28", 3, 0),
    "src/models/nemochonk_nano/nemochonk_speculative.cpp":
        ("35441e168b4e6e673288d0886e5a22c086043789b179d23337c80ba3d355bd3d", 1, 0),
    "src/runtime/hip/expert_stream/store.cpp":
        ("ef6c0302be650f7952b978e9b2e2fd44a121d82b08834dcdbccb8e216067ec91", 6, 1),
    "src/runtime/hip/managed_alloc.hpp":
        ("7e1707653556a42224fb2cda17e3bc1241ba028a72d2a8aca1119c029bb1d2ff", 1, 0),
    "src/runtime/hip/scratch_arena.cpp":
        ("f4daf54f3bba22f21a3a4750b5de15fec4435543a4a0846fbfedb4e9484ee4e0", 0, 1),
    "src/runtime/hip/state_page_pool.cpp":
        ("919cc7275a15ac7bae56e48cf1ad2e332c6658a1bd5f249047009f606ee22c67", 0, 2),
    "src/runtime/hip/state_region.cpp":
        ("9749c2f6f1ba5800091f8c089461eca32fcb44d34a380b23f10372e1aac50462", 1, 0),
}


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Unexpected match count for {old!r}")
    return source.replace(old, new)


def transform(name, src):
    include = f'#include "{HEADER}"\n'
    if name == MANAGED:
        src = once(src, "namespace gufo::hip {", include + "\nnamespace gufo::hip {")
        for fn in ("AllocateManaged", "AllocateDeviceOrManaged", "AllocateDevice"):
            start = src.index("{", src.index(f"hipError_t {fn}(void**")) + 1
            src = (src[:start] + '\n  if (strict68::Enabled())\n'
                   f'    return strict68::Device(pointer, bytes, "{fn}");' + src[start:])
        src = once(src, ": placement_(Decide(total_weight_bytes)) {}",
                   """: admitted_(strict68::WeightsFit(total_weight_bytes)),
        placement_(strict68::Enabled() ? Placement::kMalloc : Decide(total_weight_bytes)) {}""")
        src = once(src, "    if (placement_ == Placement::kMalloc)",
                   """    if (!admitted_) return hipErrorOutOfMemory;
    if (strict68::Enabled()) return strict68::Device(pointer, bytes, "weights");
    if (placement_ == Placement::kMalloc)""")
        return once(src, "  Placement placement_;", "  bool admitted_;\n  Placement placement_;")
    if name.endswith("/nemochonk_engine.cpp"):
        src = once(src, "    WeightLoader L(*e->reader_, e->stream_);",
                   """    if (::gufo::hip::strict68::Enabled() && stream)
      throw std::runtime_error("Strict VRAM requires resident Nano experts");
    WeightLoader L(*e->reader_, e->stream_);""")
        src = once(src, "      M.Finish();", r'''      M.Finish();
      if (::gufo::hip::strict68::Enabled()) {
        std::fprintf(stderr, "event=nano_upload allocator=device stream=0 trunk_bytes=%llu mtp_bytes=%llu\n",
                     static_cast<unsigned long long>(e->weight_bytes_),
                     static_cast<unsigned long long>(e->mtp_bytes_));
      }''')
    _, mallocs, creates = FILES[name]
    if src.count("hipMalloc(") != mallocs or src.count("hipMemCreate(") != creates:
        raise ValueError(name)
    if name.endswith("executor_internal.hpp"):
        src = once(src, "hipMallocFromPoolAsync(&data, bytes, pool_, stream_)",
                   """::gufo::hip::strict68::Checked("snapshot", bytes, false, [&] {
                  return hipMallocFromPoolAsync(&data, bytes, pool_, stream_);
                })""")
    else:
        pos = src.index("\n", src.index("#include ")) + 1
        src = src[:pos] + include + src[pos:]
    if name.endswith("/scratch_arena.cpp"):
        src += "\n" + Path(__file__).with_name("gate.inc").read_text(encoding="utf-8")
    context = "true" if name.endswith("/state_page_pool.cpp") else "false"
    return (src.replace("hipMalloc(", "::gufo::hip::strict68::Device(")
               .replace("hipMemCreate(", f"::gufo::hip::strict68::Pages<{context}>("))


def apply(root):
    root = root.resolve(strict=True)
    target = root / HEADER
    if target.exists() or target.is_symlink() or target.resolve() != target:
        raise ValueError("Overlay target is not fresh")
    updates = {}
    for name, (digest, _, _) in FILES.items():
        path = root / name
        raw = path.read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        if path.resolve() != path or hashlib.sha256(lf).hexdigest() != digest:
            raise ValueError(f"Upstream mismatch at {name}")
        data = transform(name, lf.decode()).encode()
        updates[path] = data if raw == lf else data.replace(b"\n", b"\r\n")
    header = Path(__file__).with_name("strict_vram.hpp").read_bytes()
    with target.open("xb") as stream:
        stream.write(header)
    for path, data in updates.items():
        path.write_bytes(data)
    print(f"G68 OWNGUFO_STRICT_VRAM installed in {len(updates)} upstream files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    apply(parser.parse_args().root)
