"""CPU verification of G81 guided selection. Pass the clean Gufo 4da5cd87 root."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "lab84/guide"))
import guide84 as ref


def source(clean):
    def inc(name):
        return (HERE / name).read_text(encoding="utf-8")

    original = ref.source(clean)
    once = ref.app.once
    definition = ref.old.definition
    # Retain exactly the two scans, all preconditions and fallback of lab84.
    pick = definition(original, "std::optional<std::int32_t> PickNear84(")
    prefix = pick[:pick.index("  std::array<Scored, 16> small;")]
    candidate = once(prefix, "PickNear84(", "PickNear85(") + "  return Tail85(row, best, second, ask);\n}\n"
    code = once(original, pick, pick + inc("near85.inc") + candidate)
    code = once(code, "PickNear84(g, near[row]", "PickNear85(g, near[row]")
    code = once(code, "pick(PickNear84, r,", "pick(PickNear85, r,")
    code = once(code, "{PickNear, PickNear84}", "{PickNear, PickNear85}")
    # Same pins checked by ref.source. Add the real select and mask paths.
    base = ref.app.BASE + "nemochonk_coupled.cpp"
    cpp = ref.app.transform(base, (clean / base).read_text(encoding="utf-8"))
    sampler = (clean / "src/runtime/sampling/sampling.cpp").read_text(encoding="utf-8")
    code = once(code, "struct TokenConstraint {", """struct TokenConstraint {
  std::shared_ptr<std::vector<unsigned>> Allowed(int next) const {
    auto mask = std::make_shared<std::vector<unsigned>>(vocabulary->size());
    for (unsigned i = 0; i < mask->size(); ++i)
      (*mask)[i] = vocabulary->Allows(*grammar, next, i);
    return mask;
  }""")
    code = once(code, "  std::shared_ptr<std::vector<unsigned>> constraint_mask_;",
                """  mutable std::shared_ptr<std::vector<unsigned>> constraint_mask_;
  mutable bool constraint_restricts_ = false;
  bool NeedsConstraintMask() const;""")
    code = once(code, "bool SamplerState::AllowsToken(",
                definition(sampler, "bool SamplerState::NeedsConstraintMask(") + "bool SamplerState::AllowsToken(")
    select = definition(cpp, "std::int32_t GuidedSelect(")
    if select.count("PickNear(") != 2:
        raise ValueError("unexpected GuidedSelect path")
    select85 = once(select, "GuidedSelect(", "GuidedSelect85(").replace("PickNear(", "PickNear85(")
    extra = definition(cpp, "constexpr float kWholeWindow", ";")
    extra += definition(cpp, "std::int32_t GuidedPickRow(")
    extra += once(inc("select85.inc"), "// @select", select + select85) + inc("tests85.inc")
    main = "int main(int argc, char**) {"
    code = once(code, main, extra + main + "\n  order85();\n  select85::cases();")
    return code[:code.index("void bench() {")] + inc("bench85.inc")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clean", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--bench", action="store_true")
    mode.add_argument("--sanitize", action="store_true")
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
