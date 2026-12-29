"""Compile Gufo 4da5cd87 layout code without HIP. No GGUF or device required."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile


def fragment(path, digest, start, end):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{path.name} drift")
    src = raw.decode("utf-8")
    a = src.index(start)
    return src[a:src.index(end, a)]


def check(root):
    nano = root / "src/models/nemochonk_nano"
    qwen = root / "src/families/qwen/qwen4exp_engine"
    code = Path(__file__).with_name("layout.cpp.in").read_text(encoding="utf-8")
    parts = {
        "N_CONFIG": fragment(nano / "nemochonk_config.hpp",
            "4a41e0065a8aec9f98868ae17f6984d83bd3099e6739e0733ed9cf159f3f663a", "enum class Mixer", "/// Reads"),
        "N_HEADER": fragment(nano / "nemochonk_state_layout.hpp",
            "964f82fab597f9cd3efee6e1f634629045d3e8888fa6dd3c00c9b30bbeb7c4ab",
            "inline constexpr std::uint32_t kStateLayoutVersion", "/// The only code"),
        "N_SOURCE": fragment(nano / "nemochonk_state_layout.cpp",
            "3bfa34fe7b1040f27818b2e4f642b3aa78a9585bde0d391cae09fb5e25887df2",
            "StateLayout::StateLayout(", "// ---"),
        "Q_CONFIG": fragment(qwen.parent / "qwen4exp_model/config.hpp",
            "76b7191b915071c7d03681cd3dbadffddecefec2e33ca0e8f783ed7ec2e0975b",
            "struct Geometry {", "/// uint32 words"),
        "Q_HEADER": fragment(qwen / "continuation_layout.hpp",
            "aa7b4eb6a6743c80b858ffc3d3ccfeac9d674a0255b7d827e5367bd953a3efca",
            "enum class ContinuationPart", "}  // namespace gufo"),
        "Q_SOURCE": fragment(qwen / "continuation_layout.cpp",
            "0e5dbed876ebfe24a0954ca71edab87ef9b7b862823bf1427db63b21f23fdc28",
            "namespace {", "}  // namespace gufo"),
    }
    digest = "4f4ad353c3ab91e3cc49355cf46f201e622d6335dd29c255d35044347e6b5c07"
    for start, end in [("static constexpr std::size_t kWindow =", "/// Ring rows"),
                       ("struct WindowHeader {", "/// The window of a live")]:
        parts["Q_WINDOW"] = parts.get("Q_WINDOW", "") + fragment(qwen / "dflash2.hpp", digest, start, end)
    for name, body in parts.items():
        code = code.replace(name, body)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "layout"
        subprocess.run(["g++", "-std=c++20", "-x", "c++", "-Wall", "-Wextra", "-Werror",
                        "-O1", "-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        "-", "-o", exe], input=code, text=True, timeout=90, check=True)
        subprocess.run([exe], check=True, timeout=10)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
