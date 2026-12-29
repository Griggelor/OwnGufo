"""Private-state transport test against Gufo 4da5cd87, no HIP or model load."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def read(path, digest):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{path.name} source drift")
    return raw.decode("utf-8")


def part(src, start, stop):
    i = src.index(start)
    return src[i:src.index(stop, i)]


def generate(root):
    q = root / "src/families/qwen/qwen4exp_engine"
    n = root / "src/models/nemochonk_nano"
    a = read(q/"continuation_adapter.cpp", "e2f650ca4dfde751c5960c2882e10eef53ae3a633cebb652942eddf94eaba7dc")
    b = read(q/"continuation_layout.hpp", "aa7b4eb6a6743c80b858ffc3d3ccfeac9d674a0255b7d827e5367bd953a3efca")
    h = read(q/"dflash2.hpp", "4f4ad353c3ab91e3cc49355cf46f201e622d6335dd29c255d35044347e6b5c07")
    d = read(q/"dflash2.cpp", "e8dcf7c33f66d0ac04a1710a260b6b297232cd684146145b12872f249cc83216")
    nano = read(n/"nemochonk_cache_adapter.cpp", "3f3a854046b29792efcd69cd276d8af476654bd6dc2ce8abd6e4f0e5f2b6f78f")
    meta = read(n/"nemochonk_state_layout.hpp", "964f82fab597f9cd3efee6e1f634629045d3e8888fa6dd3c00c9b30bbeb7c4ab")
    cfg = read(n/"nemochonk_config.hpp", "4a41e0065a8aec9f98868ae17f6984d83bd3099e6739e0733ed9cf159f3f663a")
    # Inline the methods in small stand-in classes. Instrument each CPU
    # access. Parenthesize relative indices before pointer arithmetic:
    # standalone subspans need not have backing past the end of the piece.
    methods = part(a, "ContinuationAdapter::Region ContinuationAdapter::PrivateRegion(",
                   "cache::Completion ContinuationAdapter::CopyRowsOut(")
    methods = methods.replace("ContinuationAdapter::", "").replace("std::fill(", "Zero(")
    for off in ("offset", "piece.offset"):
        methods = methods.replace("+ first - "+off, "+ (first - "+off+")")
    cap = part(nano, "void NemoChonkCacheAdapter::CapturePrivateInto(",
               "cache::Completion NemoChonkCacheAdapter::CopyRowsOut(")
    load = part(nano, "cache::Completion NemoChonkCacheAdapter::LoadPrivate(",
                "bool NemoChonkCacheAdapter::Validate(")
    parts = {
        "Q_PART": part(b, "enum class ContinuationPart", "// Backing classes"),
        "Q_META": part(a, "struct Metadata {", "}  // namespace"),
        "D_HEADER": part(h, "class Dflash2 {", "  /// What a target feature") +
                    part(h, "  struct State {", "  /// A proposal request") +
                    part(h, "  [[nodiscard]] std::size_t WindowRowBytes()", "  [[nodiscard]] std::size_t WeightBytes()"),
        "D_FUNCTIONS": part(d, "Dflash2::Window Dflash2::LiveWindow(", "void Dflash2::StoreContext("),
        "Q_REGION": part(a, "struct ContinuationAdapter::Region {", "ContinuationAdapter::ContinuationAdapter(").replace("ContinuationAdapter::", ""),
        "Q_DRAFT": part(a, "bool Draft(", "bool RotatedKeys("),
        "Q_METHODS": methods.replace("std::memcpy(", "Cpu("),
        "Q_PENDING": part(a, "  session.d2_.first = session.d2_.valid = metadata.target;", "  session.draft_length_ = policy;"),
        "N_CONFIG": part(cfg, "enum class Mixer", "/// Reads"),
        "N_META": part(meta, "inline constexpr std::uint32_t kStateLayoutVersion", "class StateLayout {"),
        "N_METHODS": (cap+load).replace("NemoChonkCacheAdapter::", "").replace("std::memcpy(", "Cpu(").replace("std::memset(", "ZeroNano("),
    }
    source = (HERE / "private.cpp.in").read_text(encoding="utf-8")
    for key, body in parts.items():
        marker = "@"+key+"@"
        if source.count(marker) != 1:
            raise ValueError(key)
        source = source.replace(marker, body)
    return source


def run(root):
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "probe"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O1",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all",
                        "-x", "c++", "-", "-o", exe], input=generate(root),
                       text=True, timeout=90, check=True)
        subprocess.run([exe], timeout=30, check=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
