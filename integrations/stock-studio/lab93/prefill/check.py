"""Compile the G84 scheduler and run_dense with CPU substitutes for HIP."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from native84 import prefill as p


def cut(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def main(root):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for name in p.PINS:
            dst = base / name
            dst.parent.mkdir(exist_ok=True, parents=True)
            dst.write_bytes((root / name).read_bytes())
        p.apply(base)
        engine = (base / p.ENGINE).read_text()
        try:
            p.apply(base)
        except ValueError:
            pass
        else:
            raise AssertionError("already patched tree accepted")
        host = (ROOT / 'checks/prefill80_cpu.inc').read_text()
        prefix = host[:host.index('int fault,')]
        prefix += cut(host, 'struct C {', 'int cur,')
        prefix += cut(host, '// Do not touch', 'namespace hipk {')
        source = prefix + (HERE / 'host.inc').read_text()
        for token, body in {
            'stats': cut(engine, '  struct Filter80 {', '  bool counted{'),
            'reset': cut(engine, '  if (sc.prefill) {\n    sc.identity_rows',
                         '  static_assert(kMaxVerifyRows == hipk::kVerifyIds79)'),
            'loop': cut(engine, '    const auto run_dense =', ' else if (!sc.prefill && FilterDecode'),
            'trace': cut(engine, '    const auto& f = sc.filter80;', '\n  }'),
        }.items():
            source = p.once(source, '// @' + token, body)
        cpp, exe = base / "probe.cpp", base / "probe"
        cpp.write_text(source)
        subprocess.run(["g++", "-std=c++20", "-O1", "-fno-omit-frame-pointer",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        "-no-pie", str(cpp), "-o", str(exe)], timeout=90, check=True)
        result = subprocess.run([str(exe)], timeout=30, check=True, text=True,
                                stdout=subprocess.PIPE)
        assert result.stdout == "PASS selective84\n"
        print(result.stdout.strip())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
