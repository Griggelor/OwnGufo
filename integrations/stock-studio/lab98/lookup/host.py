"""Compile the installed scanner and feedback against small CPU-only fixtures."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile


def fixture(root):
    base = root / "src/models/nemochonk_nano"
    header = (base / "nemochonk_speculative.hpp").read_text(encoding="utf-8")
    cpp = (base / "nemochonk_speculative.cpp").read_text(encoding="utf-8")
    return """
#include <algorithm>
#include <bit>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <span>
#include <vector>
#include <optional>
#include <string_view>
#include <immintrin.h>
namespace sampling { using TokenId = std::uint32_t; }
struct Engine {
  static constexpr int kDraftDepth=3, kLookupDepth=7, kMaxVerifyRows=8;
};
""" + header[header.index("struct Lookup87 {"):header.index("// Per slot. The verifier")] + cpp[
        cpp.index("/// Context lookup:"):cpp.index("}  // namespace", cpp.index("/// Context lookup:"))
    ] + Path(__file__).with_name("cases.cpp").read_text(encoding="utf-8")


def run(root):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "host.cpp"
        path.write_text(fixture(root), encoding="utf-8")
        binary = Path(temp) / "host"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2",
                        str(path), "-o", str(binary)], check=True)
        check = subprocess.run([str(binary)], env=dict(os.environ, OWNGUFO_LOOKUP88="0",
                               OWNGUFO_PROFILE87="1", CROSS_CHECK="1"), text=True,
                               capture_output=True, check=True)
        bonuses = [s for s in check.stderr.splitlines() if " opened=0 " not in s]
        assert len(bonuses) > 250 and all(" bonus=1 " in s for s in bonuses)
        for enabled, profile in [(0, 0), (1, 0), (0, 1), (1, 1)]:
            env = dict(os.environ, CROSS_CHECK="0", OWNGUFO_LOOKUP88=str(enabled), OWNGUFO_PROFILE87=str(profile))
            result = subprocess.run([str(binary)], env=env, text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stderr)
            if not profile:
                assert not result.stderr
            else:
                yield result.stderr.splitlines()



def validate(root):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from lookup88parse import add, parse
    assert parse("event=nano_lookup87 active=1") is None
    for enabled, rows in enumerate(run(root)):
        events = [parse("pid=10 " + row) for row in rows]
        assert [v["via_mtp"] for v in events[:4]] == [0, enabled, enabled, 0]
        assert [v["first_reject"] for v in events[:4]] == [1, 1-enabled, 1-enabled, 1]
        assert [v["bonus"] for v in events if v["opened"]] == [1, 2, 1, 1]
        assert [v["difference"] for v in events if v["overlap"]] == [0, 0, 1, 0, 2, 0]
        assert [v["match"] for v in events[-8:]] == [8, 11, 12, 15, 16, 32, 8, 0]
        assert not any(v["first_reject"] for v in events if v["stop"])
        assert events[-2]["gap"] == 4 and events[-2]["region"] == 1
        result = {}
        for event in events:
            add(result, event)
        assert result["dispatched"] == 2 * enabled
        shadow = result["shadow"]
        assert shadow["complete"] == shadow["censored"] == 1
        assert shadow["first_difference"] == {"8": 1, "13": 1}
        assert shadow["bonus_match"] == 3 and shadow["bonus_diff"] == 1
        depth = result["bands"]["12_15"]["arms"]["copy"]["depth"]
        assert depth["1"]["rejected"] == 4 - 2*enabled and depth["2"]["reached"] == 0
        for bad in [rows[0] + " path=private", rows[0] + " active=1",
                    rows[0].replace("sites=3", "sites=02"),
                    rows[0].replace("lead=2", "lead=4"),
                    rows[0].replace("first_reject=1", "first_reject=0"),
                    rows[4].replace("opened=8", "opened=7"),
                    rows[5].replace("tested=4", "tested=3"),
                    rows[0].replace("accepted=0", "accepted=1"),
                    rows[0].replace("match=12", "match=7")]:
            try:
                parse(bad)
            except ValueError:
                continue
            raise AssertionError("malformed event accepted")
        print(f"lookup88 active={enabled}, {len(events)} profile events validated")


if __name__ == "__main__":
    validate(Path(sys.argv[1]))
