"""CPU-only G81 differential test. Supply the unmodified Gufo 4da5cd87 root."""
from pathlib import Path
import argparse
import hashlib
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "checks"), str(ROOT / "lab80")]
import draft80r
import gap80r2
import guided81_test as old
import settle81_test as settle
from native81 import apply as app


def source(clean):
    def read(name, sha):
        data = (clean / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"unreviewed {name}")
        return data.decode()

    def inc(name):
        return (HERE / name).read_text(encoding="utf-8")

    def block(src, *names):
        return "\n".join(old.definition(src, n) for n in names)

    part, definition = draft80r.part, old.definition
    raw = read(app.BASE+"nemochonk_coupled.cpp", app.FILES[app.BASE+"nemochonk_coupled.cpp"][0])
    c = app.transform(app.BASE+"nemochonk_coupled.cpp", raw)
    hdr = draft80r.read(clean, "hpp", "1bb3103d0b2a4baaab2e01492b13fc86836a70daf38f97bab80530e62711d526")
    hip = read(app.BASE+"hip/nemochonk_coupled.hpp", "25a85aeeb243178e043e6a24e67dc31416f6366b9da3b56314ce74186ed31818")
    runner = read(app.BASE+"nemochonk_runner.cpp", "94e4717badd4cf22b6e0dcf2d9fe6835934a131429cb6b7ac0dfcb134f804879")
    sampler = read("src/runtime/sampling/sampling.cpp", "c669ee95b85d3df9308e22374db6a0b399ad1f47cb0dd39b5a243cf94ef02b32")
    state = read("src/runtime/sampling/sampling.hpp", "7eff47de66a35277bb09114faeb69872aabc29fa7e17d24b9c987d6a18ba937e")
    gap80r2.intervals()
    share = settle.harness(clean)
    start = share[:share.index(settle.SAMPLER)]
    state_code = inc("state.inc").replace("// @budget", part(state, "struct ReasoningBudget {", "struct Probability {"))
    state_code = state_code.replace("// @phase", part(state, "  enum class ReasoningPhase", "\n};"))
    state_code = state_code.replace("// @sampler", block(
        sampler, "bool SamplingConfig::penalties_enabled()", "bool SamplerState::AllowsToken(",
        "void SamplerState::Accept(TokenId token)", "std::optional<TokenId> SamplerState::ForcedToken(",
        "void SamplerState::StartReasoning(", "void SamplerState::OpenReasoning(",
        "void SamplerState::AdvanceReasoning(", "void SamplerState::Accept(std::span",
        "void SamplerState::TrimHistory(", "void SamplerState::RebuildPenaltyCounts(",
        "std::vector<TokenId> SamplerState::DraftGrammarTokens("))
    state_code = state_code.replace("// @has", definition(state, "  [[nodiscard]] bool HasConstraint()", "\n  }"))
    # Instrument the actual permission call boundary in both arms.
    state_code = app.once(state_code, "bool SamplerState::AllowsToken(TokenId token) const {",
                          "bool SamplerState::AllowsToken(TokenId token) const {\n  OnQuery(token);")
    near = ("namespace hipk {\n" + definition(hip, "inline constexpr int kNearCap", ";")
            + definition(hip, "struct NearRow {", "\n};") + "}\n"
            + "struct CoupledPicker {\n" + definition(hdr, "  struct GuidedStats {", "\n  };")
            + inc("near_fixture.inc"))
    for name in ("kGuidedReach", "kGuidedUnresolved"):
        near += definition(hdr, "inline constexpr " + ("float " if name == "kGuidedReach" else "std::int32_t ") + name, ";")
    near += definition(c, "struct Scored {", "\n};")
    near += block(c, "float Slack(", "float ScreenWindow(", "float Score(", "void CheckFinite(",
                  "Guided MakeGuided(", "std::optional<std::int32_t> GuidedPick(",
                  "std::optional<std::int32_t> PickNear(")
    predict = definition(c, "std::vector<std::int32_t> GuidedPredict(")
    near += inc("near84.inc") + predict + predict.replace("GuidedPredict(", "GuidedPredict84(").replace("PickNear(", "PickNear84(")
    near += block(c, "CoupledSampling MakeCoupledSampling(")
    near += block(runner, "std::optional<CoupledSampling> NemoChonkCoupled(", "std::optional<Guided> NemoChonkGuided(")
    draft = definition(hdr, "struct GuidedDrafting {", "\n};")
    engine = part(share, "struct Session {", "  void MtpDraftTop(Session&,")
    engine = app.once(engine, "    return t;\n  }", "    if (!step && trigger >= 0) t.ids[0]=trigger;\n    return t;\n  }")
    # Keep Verify and AcceptTree doubles. Replace the expensive neural head
    # and HIP transfer only. Both arms call the same G81 tree and planner.
    engine += inc("transport.inc") + part(share, "  void Verify(", "namespace hipk {\nbool TopRowMapSmall")
    tree = block(c, "CoupledDraft CoupledDraftPick(", "CoupledDraft GuidedDraftPick(",
                 "static CoupledDraft GuidedDraftPick81(", "std::vector<std::int32_t> GuidedForced(",
                 "NemoChonkTreeStep RunNemoChonkTreeStep(")
    return "\n".join([inc("prelude.inc"), start, state_code, draft, near,
                      inc("chain84.inc"), engine, tree, inc("tests.inc"), inc("bench.inc")])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clean", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    cli.add_argument("--bench", action="store_true")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / ("guide.exe" if os.name == "nt" else "guide")
        flags = ["-O3"]
        if args.sanitize:
            flags = ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-ffp-contract=off", *flags, "-I", str(ROOT / "lab83"), "-x", "c++", "-", "-o", str(exe)],
                       input=source(args.clean), text=True, check=True, timeout=120)
        subprocess.run([exe, *(["--bench"] if args.bench else [])], check=True, timeout=120,
                       env=dict(os.environ, OWNGUFO_BASE81="0"))
