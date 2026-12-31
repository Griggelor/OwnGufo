"""Install on a private copy and exercise real G87 Nano proposal planning."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from native87 import lookup


def part(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def build(root, tmp, integrated):
    paths = {k: lookup.BASE / ("nemochonk_" + k) for k in lookup.PINS}
    (tmp / lookup.BASE).mkdir(parents=True)
    for p in paths.values():
        (tmp / p).write_bytes((root / p).read_text().replace("\n", "\r\n").encode())
    subprocess.run([sys.executable, "-IB", lookup.__file__, tmp], check=True, timeout=15)
    src = {k: (tmp / p).read_text() for k, p in paths.items()}
    for key in paths:
        for k, p in paths.items():
            (tmp / p).write_bytes((src[k].encode() if k == key else (root / p).read_bytes()))
        before = [(tmp / p).read_bytes() for p in paths.values()]
        try:
            lookup.apply(tmp)
        except ValueError:
            assert before == [(tmp / p).read_bytes() for p in paths.values()]
        else:
            raise AssertionError("partial installation accepted")
    if integrated:
        src = {k: (integrated / p).read_text() for k, p in paths.items()}
    engine = ((integrated or root) / lookup.BASE / "nemochonk_engine.hpp").read_text()
    cpp = src["speculative.cpp"]
    coupled = (root / lookup.BASE / "nemochonk_coupled.cpp").read_text()
    header = (root / lookup.BASE / "nemochonk_coupled.hpp").read_text()
    planner = (part(header,"class BatchVerifyPlanner {","/// The chance that the MTP") +
               part(coupled,"constexpr float kNextDraft =", "}  // namespace") +
               part(coupled,"constexpr float kBatchPassMs", "}  // namespace") +
               part(coupled,"float DraftAcceptance(", "CoupledDraft GreedyDraftPick") +
               part(coupled,"CoupledDraft GreedyDraftPick(", "NemoChonkTreeStep RunNemoChonkTreeStep"))
    harness = (HERE / "probe.cpp").read_text()
    for name, body in (
        ("COST", part(engine, "struct Cost79 {", "  Cost79* solo79_")),
        ("PLANNER", planner),
        ("FEEDBACK", part(src["speculative.hpp"], "struct Lookup87 {", "class NemoChonkSlot;")),
        ("ORIGINAL", part((root / paths["speculative.cpp"]).read_text(), "/// Context lookup:", "}  // namespace")),
        ("LOOKUP", part(cpp,"/// Context lookup:", "}  // namespace")),
        ("BACKEND", part(cpp,"int NemoChonkMtpDraftBackend::Begin(", "  return proposals;") + "  return proposals;\n}\n"),
    ):
        harness = harness.replace("// " + name, body)
    return harness


def run(root, sanitize, integrated):
    flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
             if sanitize else ["-O2"])
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        exe = tmp / "probe"
        unit = build(root, tmp, integrated)
        if integrated:
            flags.append("-DINTEGRATED87")
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra",
                        "-Werror", *flags, "-x", "c++", "-", "-o", str(exe)], text=True,
                       input=unit, check=True, timeout=120)
        for enabled in ("0", "1", "yes"):
            for trace in ("0", "1"):
                env = dict(os.environ, OWNGUFO_LOOKUP87=enabled, OWNGUFO_MTP87=trace, OWNGUFO_TRACE73=trace)
                result = subprocess.run([exe, *(["active"] if enabled=="1" else [])], env=env,
                                        capture_output=True, text=True, timeout=20)
                if result.returncode:
                    raise RuntimeError(result.stderr)
                lines = [line for line in result.stderr.splitlines() if "event=nano_lookup87 " in line]
                assert len(lines) == (6 if trace=="1" else 0), lines
                if trace=="1" and enabled=="1":
                    assert "action=mtp" in lines[2] and "ran_mtp=1 proposed=0 accepted=0 emitted=1" in lines[2]
                    assert sum("trained=1" in line for line in lines)==4
                else:
                    assert not any("trained=1" in line for line in lines)
    print("G87 lookup passed: 6 processes, 3000 baseline cases each, planner, draws, trace, lab widths 8..15")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("g86", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    cli.add_argument("--integrated", type=Path, help="extract backend from a fully overlaid G87 tree")
    args = cli.parse_args()
    run(args.g86, args.sanitize, args.integrated)
