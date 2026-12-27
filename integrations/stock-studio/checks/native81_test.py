"""Check exactly five changed upstream files on top of G80 and fail before partial updates."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native81 import apply as overlay


def main(root):
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        previous = overlay.previous
        files = overlay.FILES
        changed = {overlay.BASE + "nemochonk_" + suffix for suffix in (
            "engine.hpp", "engine.cpp", "coupled.cpp", "speculative.cpp", "speculative.hpp")}
        assert files == previous.FILES and changed <= files.keys()
        orig = {}
        for name in files:
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            data = (root / name).read_bytes()
            if name in changed:
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            orig[name] = data
            (dest / name).write_bytes(data)
        last = list(files)[-1]
        (dest / last).write_bytes(orig[last]+b"// incompatible source")
        try:
            overlay.apply(dest)
        except ValueError as ex:
            assert "Upstream mismatch" in str(ex)
        else:
            raise AssertionError("late drift accepted")
        assert not (dest / overlay.HEADER).exists()
        (dest / last).write_bytes(orig[last])
        assert all((dest / k).read_bytes() == v for k,v in orig.items())
        overlay.apply(dest)
        for name in files:
            raw = (root / name).read_text()
            actual = (dest / name).read_text()
            assert actual == overlay.transform(name, raw)
            assert (previous.transform(name, raw) != actual) == (name in changed)
            if name in changed:
                assert b"\n" not in (dest / name).read_bytes().replace(b"\r\n",b"")
        try:
            overlay.apply(dest)
        except ValueError as ex:
            assert "not fresh" in str(ex)
        else:
            raise AssertionError("double overlay accepted")
        assert "event=nano_filter80" in (dest / previous.prefill.ENGINE).read_text()
        assert "event=nano_cost79" in (dest / (overlay.BASE+"nemochonk_engine.hpp")).read_text()
        assert "Observe81" in (dest / (overlay.BASE+"nemochonk_coupled.cpp")).read_text()
        print("PASS G81 no partial write, CRLF and exact five-file delta over G80")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
