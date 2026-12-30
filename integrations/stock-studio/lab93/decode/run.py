"""Compile the G84 planner, tree, feedback and copy dispatch against a host fixture."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from native84 import decode


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def source(root, tmp):
    paths = {k: decode.BASE / ("nemochonk_" + k) for k in decode.PINS}
    (tmp / decode.BASE).mkdir(parents=True)
    for p in paths.values():
        (tmp / p).write_bytes((root / p).read_text(encoding="utf-8").replace("\n", "\r\n").encode())
    last = tmp / paths["coupled.cpp"]
    clean = last.read_bytes()
    last.write_bytes(clean + b"\n")

    def reject():
        before = [(tmp / p).read_bytes() for p in paths.values()]
        try:
            decode.apply(tmp)
        except ValueError:
            assert before == [(tmp / p).read_bytes() for p in paths.values()]
        else:
            raise AssertionError("corrupt source accepted")

    reject()
    last.write_bytes(clean)
    subprocess.run([sys.executable, "-B", decode.__file__, tmp], check=True, timeout=15)
    reject()
    s = {k: (tmp / p).read_text(encoding="utf-8") for k, p in paths.items()}
    for key, marker in (("coupled.cpp", "  out.mode = mode;"),
                        ("speculative.cpp", "  proposal.tokens = hit;"),
                        ("runner.cpp", "          // The tree reports no logprobs.")):
        assert s[key].split(marker, 1)[1] == (root / paths[key]).read_text(
            encoding="utf-8").split(marker, 1)[1]
    code = (HERE / "probe.cpp").read_text(encoding="utf-8")
    for marker, key, start, end in (
            ("COST", "engine.hpp", "  static constexpr int kMaxVerifyRows", "  static constexpr float kDraftGate"),
            ("FEEDBACK", "speculative.hpp", "struct NanoFeedback73 {", "class NemoChonkSlot;"),
            ("START", "runner.cpp", "          cost79.conditional84 =", "          // The tree reports no logprobs."),
            ("LOOKUP", "speculative.cpp", "/// Context lookup:", "\n}  // namespace"),
            ("BEGIN", "speculative.cpp", "int NemoChonkMtpDraftBackend::Begin(", "\nnamespace {"),
            ("PICK", "coupled.hpp", "struct CoupledDraft {", "[[nodiscard]] CoupledDraft CoupledDraftPick"),
            ("PLAN", "coupled.hpp", "class VerifyPlanner {", "/// The drafts of several sessions"),
            ("ACCEPT", "coupled.cpp", "float DraftAcceptance(float", "float SampledDraftAcceptance("),
            ("CONST", "coupled.cpp", "constexpr float kPassCost", "\n}  // namespace"),
            ("CHOOSE", "coupled.cpp", "VerifyPlanner::VerifyPlanner(", "\nnamespace {"),
            ("RESULT", "coupled.hpp", "struct NemoChonkTreeStep {", "[[nodiscard]] NemoChonkTreeStep Run"),
            ("TREE", "coupled.cpp", "NemoChonkTreeStep RunNemoChonkTreeStep(", "\n}  // namespace gufo")):
        code = code.replace("// @" + marker + "@", part(s[key], start, end))
    base = []
    for key, start, end in (
            ("coupled.hpp", "class VerifyPlanner {", "/// The drafts of several sessions"),
            ("coupled.cpp", "VerifyPlanner::VerifyPlanner(", "\nnamespace {"),
            ("coupled.cpp", "NemoChonkTreeStep RunNemoChonkTreeStep(", "\n}  // namespace gufo")):
        base.append(part((root / paths[key]).read_text(encoding="utf-8"), start, end))
    return code.replace("// @BASE@", "namespace g83 {\n" + "\n".join(base) + "\n}")


def run(root, sanitize):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        exe = tmp / "probe"
        code = source(root, tmp)
        flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                 if sanitize else ["-O3"])
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra",
                        "-Werror", *flags, "-x", "c++", "-", "-o", str(exe)], text=True,
                       input=code, check=True, timeout=90)
        outputs = []
        for trace in ("0", "1"):
            r = subprocess.run([exe], capture_output=True, text=True, timeout=15,
                               env=dict(os.environ, OWNGUFO_TRACE73=trace, OWNGUFO_BASE81="0"))
            if r.returncode:
                raise RuntimeError(r.stderr[-2000:])
            for action in ("shorter", "longer", "copy"):
                assert ("event=nano_decode84 action=" + action in r.stderr) == (trace == "1")
            outputs.append(r.stdout)
        assert outputs[0] == outputs[1]
        print(outputs[0], end="")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("g83", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    run(args.g83, args.sanitize)
