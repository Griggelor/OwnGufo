"""CPU differential of merged #2664 against local, temporary extra views."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LAB86 = HERE.parents[1] / "lab86/copy"
sys.path.insert(0, str(LAB86))
from views import PINS, once, run


def generate(root, tmp, unchanged):
    def read(name):
        return run.read(root / run.MODEL / name, PINS[name])

    header = read("text/nemochonk_copy_views.hpp")
    source = read("text/nemochonk_copy_views.cpp")
    tests = read("tests/text/nemochonk_copy_views_test.cpp")
    tests = tests[tests.index("namespace nt ="):tests.index("// The share of")]
    old = (LAB86 / "views.inc").read_text(encoding="utf-8")
    tokenizer = old[old.index("namespace model86::text"):old.index("#define nemochonk")]
    for name in ("before", "after"):
        code = source
        if name == "after" and not unchanged:
            code = once(code, "ViewTexts ViewsOf(", (HERE / "extra.inc").read_text(encoding="utf-8")
                        + "\nViewTexts ViewsOf(")
            code = once(code, "  text.reserve(source.size());",
                        "  text.reserve(source.size());\n  std::size_t raw = 0;")
            code = once(code, "    at = end;", """    bool crlf = false;
    for (std::size_t i = 0; i < lines; ++i) {
      auto line = LineAt(source, raw);
      crlf |= line.ends_with("\\r\\n");
      raw += line.size();
    }
    at = end;""")
            code = once(code, "      out.json.push_back(JsonBody(run));",
                        """      AddExtra(out, run, crlf);
      out.json.push_back(JsonBody(run));""")
        code = once(code, '#include "src/models/nemochonk_nano/text/nemochonk_copy_views.hpp"', "")
        code = once(code, '#include "src/models/nemochonk_nano/text/nemochonk_tokenizer.hpp"', "")
        # Keep each version's namespace separate, including the original tests.
        combined = (tokenizer.replace("model86::", name + "::") + header.replace("#pragma once", "")
                    + code + "\nnamespace " + name + "_tests {\n" + tests + "\n}\n")
        (tmp / (name + ".inc")).write_text(combined.replace("nemochonk::", name + "::"),
                                             encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("merged", type=Path, help="Gufo a85d75bc34a789f894503493b0f59585882da2fc")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--unchanged", action="store_true", help="negative control, must fail")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        generate(args.merged, tmp, args.unchanged)
        flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                 if args.sanitize else ["-O3"])
        exe = tmp / "compare"
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-pthread", "-Wall", "-Wextra",
                        "-Werror", *flags, "-I", tmp, HERE / "compare.cpp", "-o", exe],
                       check=True, timeout=100)
        subprocess.run([exe], check=True, timeout=90)


if __name__ == "__main__":
    main()
