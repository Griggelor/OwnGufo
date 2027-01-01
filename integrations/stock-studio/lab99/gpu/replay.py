"""Compile the two native emitters with host clocks and replay their wire format."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def emit(profile, reader):
    # Reuse the seven original calls and stream timestamps. The C++ emitter
    # decides which native samples to mark invalid, independently of Python.
    fixtures = ROOT / "lab98" / "gpu"
    spies = (fixtures / "spies.cpp").read_text(encoding="utf-8")
    calls = (fixtures / "cases.cpp").read_text(encoding="utf-8")
    calls = calls[calls.index("void events("):calls.index("void groups();")]
    # Control, isolated pairwise bias and genuinely reversed boundary.
    spies = "bool bias = false, backward = false;\n" + spies.replace(
        "*t = float(*b-*a)/1000;", """auto pos=[](int t) { return backward && t==500 ? 149.7f : float(t); };
        *t = (pos(*b)-pos(*a) + (bias && *a==150 && *b==500 ? 10 : 0))/1000;""")
    calls = calls.replace("p.Mark(P::Mixed, 500);", "p.Mark(P::Mixed, id==8 ? 140 : 500);")
    cpp = "\n".join((spies, "struct Engine {", profile, "};", reader, calls,
                     "int main() { for (int id=0; id<10; ++id) { bias = id==7; backward = id==9; events(id); } }"))
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "emit"
        subprocess.run(["g++", "-x", "c++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-o", str(binary), "-"], input=cpp, text=True, check=True, timeout=30)
        run = subprocess.run([str(binary)], capture_output=True, text=True, check=True, timeout=10)
    markers = run.stderr.splitlines()
    assert len(markers) == 10
    return markers


def main():
    sys.path.insert(0, str(ROOT))
    from native88.gpu import PROFILE, READ
    from native89.apply import ENGINE, edit
    import profile88

    old, new = emit(PROFILE, READ), emit(PROFILE, edit(ENGINE, READ))
    assert old[:7] == new[:7]
    assert old[7] != old[0] and new[7] == new[0]
    for version, markers in ((88, old), (89, new)):
        stats = {}
        for line in markers[:7]:
            profile88.observe(stats, line)
        gpu = stats["gpu"]
        assert (gpu["valid"], gpu["native_invalid"], gpu["timing_rejected"]) == (5, 2, 0)
        assert gpu["reasons"] == {"missing_up": 1, "side_gt_fork": 1}
        assert (gpu["trunk_us"], gpu["head_us"]) == (5000, 500)
        profile88.observe(stats, markers[7])
        profile88.observe(stats, markers[8])
        profile88.observe(stats, markers[9])
        assert gpu["reasons"]["missing_mix"] == 2
        assert gpu["reasons"].get("fork_span", 0) == int(version == 88)
        valid = 5 if version == 88 else 6
        assert (gpu["valid"], gpu["native_invalid"], gpu["timing_rejected"]) == (valid, 4, 6-valid)
        assert (gpu["trunk_us"], gpu["head_us"]) == (1000*valid, 100*valid)
        print(f"G{version} host: {valid}/10 valid, 4 native exclusions, {6-valid} timing conflicts")


if __name__ == "__main__":
    main()
