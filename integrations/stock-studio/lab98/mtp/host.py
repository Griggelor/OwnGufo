"""Compile the installed G88 proposer with a CPU fixture, validate its wire events."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from mtp88parse import add, parse


def extract(root):
    base = root / "src/models/nemochonk_nano"

    def part(file, start, end):
        text = (base / ("nemochonk_" + file)).read_text(encoding="utf-8")
        i = text.index(start)
        return text[i:text.index(end, i)]
    return "\n".join((
        '#include "fixture.hpp"',
        part("engine.hpp", "struct Mtp88 {", "class Engine {"),
        part("coupled.hpp", "struct CoupledDraft {", "[[nodiscard]] CoupledDraft"),
        '#include "synthetic.hpp"',
        part("coupled.hpp", "class BatchVerifyPlanner {", "/// The chance that the MTP"),
        part("coupled.cpp", "constexpr float kNextDraft =", "}  // namespace"),
        part("coupled.cpp", "constexpr float kBatchPassMs", "}  // namespace"),
        part("coupled.cpp", "float DraftAcceptance(", "NemoChonkTreeStep RunNemoChonkTreeStep("),
        "namespace {",
        part("speculative.cpp", "struct SampledDraftRow {", "speculative::SpeculativeOptions NemoChonkSpeculativeOptions("),
        '#include "cases.cpp"',
    ))


def validate(root):
    with tempfile.TemporaryDirectory() as work:
        main = Path(work) / "host.cpp"
        main.write_text(extract(root), encoding="utf-8")
        exe = main.with_suffix(".exe")
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2",
                        "-I", str(HERE), str(main), "-o", str(exe)], timeout=90, check=True)

        def run(mode, *args):
            env = dict(os.environ, OWNGUFO_MTP88=mode)
            out = subprocess.run([str(exe), *args], env=env, text=True, capture_output=True, timeout=10)
            if out.returncode:
                raise RuntimeError(out.stderr)
            steps = [v for v in out.stderr.splitlines() if v.startswith("event=nano_mtp88 ")]
            return out.stdout, steps, [parse("pid=10 " + v) for v in steps]

        reference, lines, _ = run("disabled")
        assert not lines
        sample, lines, obs = run("observe")
        assert sample == reference and len(obs) == 11
        assert [(v["calls"], v["proposed"], v["accepted"]) for v in obs[:4]] == [
            (1, 0, 0), (2, 1, 1), (2, 1, 0), (7, 7, 2)]
        assert obs[0]["rows"][0]["prompt_best"] == 1
        assert obs[1]["rows"][1]["repeated"] == 1 and obs[1]["rows"][1]["usable"]
        assert not obs[2]["rows"][1]["reached"]
        assert [r["verified"] for r in obs[3]["rows"]] == [1, 1, 1, 0, 0, 0, 0]
        assert obs[4]["stop"] == "invalid" and obs[5]["stop"] == "context"
        assert obs[6]["eos"] and not obs[6]["rows"][0]["usable"]
        assert obs[7]["rows"][0]["target"] == "full" and obs[8]["stop"] == "state"
        assert obs[9]["stop"] == "next" and obs[10]["stop"] == "budget"
        stats = {}
        for event in obs:
            add(stats, event)
        assert stats["calls"] == sum(x["calls"] for x in stats["depth"].values())
        assert stats["proposed"] == sum(x["drawn"] for x in stats["depth"].values())
        assert stats["accepted"] == sum(x["accepted"] for x in stats["depth"].values())
        assert stats["discarded"]["first"]["usable"] == 1
        assert stats["discarded"]["later"]["usable"] == 1
        assert stats["discarded"]["later"]["calls"] == 2
        for mode in ("observe", "next1", "next2", "next3", "worth"):
            traced, _, events = run(mode)
            blind, _, empty = run(mode, "blind")
            assert traced == blind and not empty and len(events) == 11
            if mode.startswith("next"):
                assert events[3]["calls"] == int(mode[-1])
                assert events[3]["stop"] == "fixed"
                if mode != "next1":
                    assert events[9]["rows"][1]["original"] == 0
            if mode == "worth":
                assert events[0]["proposed"] == 0
                assert events[1]["proposed"] == 2 and events[1]["rows"][1]["choice"] == "retain"
        _, _, margins = run("observe", "extra", "cases")
        assert len(margins) == 6 and margins[-1]["stop"] == "abort"
        assert not margins[-1]["rows"][0]["usable"]
        add(stats, margins[-1])
        assert stats["steps"] == 11 and stats["aborted_calls"] == 1
        assert parse("event=nano_step87 source=mtp") is None
        bad = [lines[0] + " bad=1", lines[0].replace("calls=1", "calls=2"),
               lines[0].replace("calls=1", "calls=01"), lines[0].replace("mode=observe", "mode=base"),
               lines[0].replace("discard", "retain"), lines[1].replace("accepted=1", "accepted=0"),
               lines[2].replace("unreached", "paired"), lines[1].replace("paired", "full"),
               lines[3].replace("|", ",", 1), lines[0].replace("1000000", "9999999"),
               "event=other " + lines[0], lines[3].replace("proposed=7", "proposed=4")]
        for line in bad:
            try:
                parse(line)
            except ValueError:
                continue
            raise AssertionError("invalid mutation accepted")
        print("MTP88 host: 11 scenarios x 5 modes, profile on/off, 6 edge cases, 12 rejected mutations")


if __name__ == "__main__":
    validate(Path(sys.argv[1]))
