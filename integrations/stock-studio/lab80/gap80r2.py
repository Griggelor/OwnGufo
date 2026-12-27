"""CPU-only greedy draft gate. Supply the root of gufo-org/gufo at 4da5cd87."""
import argparse
import hashlib
import math
from pathlib import Path
import subprocess
import tempfile

import draft80r


def intervals():
    # Bound the probability expression over all gaps, not just sampled points.
    for i in range(57):
        a = i / 8
        if a < 7:
            # Beyond the runner-up, each of six tails is <= exp(-9).
            best = a - math.log1p(6 * math.exp(a - 9))
            alt = -a - 1/8 - math.log1p(6 * math.exp(-9))
            floors = (45, 35) if a < 1.5 else (64, 55) if a < 3 else (80, 73)
        else:
            # Includes a zero second probability due to underflow.
            best, alt, floors = 5, -7, (82, 75)
        for later, lower in enumerate(floors):
            z = -0.128 + 1.067*best - 0.385*later + 0.526*alt
            if 1 / (1 + math.exp(-z)) < lower / 100 + .001:
                raise ValueError(f"unsafe interval at {a}, later={later}")


def generate(folder):
    template = draft80r.ROOT / "draft80r.cpp"
    if hashlib.sha256(template.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != (
            "f94b2b3d1583dac9f838e27d939b6bb6e21bd92c751a41004c9642963c646de4"):
        raise ValueError("unreviewed fixture")
    pinned = draft80r.generate(folder)
    # Change only the test callback supplied to the unchanged Gufo function.
    callback = "[](int id){return id == 0;}"
    if pinned.count(callback) != 1:
        raise ValueError("unexpected stop callback")
    pinned = pinned.replace(callback, "[&](int id){return e.is_stop(id);}")
    source = (draft80r.ROOT / "gap80r2.cpp").read_text(encoding="utf-8")
    return (source.replace("// @pinned_prefix", pinned[:pinned.index("struct Engine {")])
            .replace("// @pinned_engine", draft80r.part(pinned, "struct Engine {", "  void MtpDraftTop("))
            .replace("// @pinned_verifier", draft80r.part(pinned, "  void Verify(", "int main() {")))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("upstream", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    intervals()
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "probe"
        flags = ["-O3"]
        if args.sanitize:
            flags = ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-ffp-contract=off",
                        *flags, "-x", "c++", "-", "-o", str(exe)], input=generate(args.upstream),
                       text=True, check=True)
        subprocess.run([exe], check=True)
