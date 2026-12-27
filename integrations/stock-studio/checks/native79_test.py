"""Check the exact cumulative overlay, including a rejected final input."""
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path


def main(root):
    spec = importlib.util.spec_from_file_location('wave79', Path(__file__).resolve().parents[1]/'native79/apply.py')
    overlay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(overlay)
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        for name in overlay.FILES:
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root/name, dest/name)
        late = dest/list(overlay.FILES)[-1]
        late.write_bytes(late.read_bytes()+b"// incompatible source")
        try:
            overlay.apply(dest)
        except ValueError as ex:
            assert "Upstream mismatch" in str(ex)
        else:
            raise AssertionError("late mismatch accepted")
        assert not (dest / overlay.HEADER).exists()
        for name in list(overlay.FILES)[:-1]:
            assert (dest/name).read_bytes() == (root/name).read_bytes()
        shutil.copyfile(root/list(overlay.FILES)[-1], late)
        qwen = dest/overlay.QWEN
        raw = qwen.read_text()
        qwen.write_bytes(raw.replace("\n","\r\n").encode())
        overlay.apply(dest)
        actual = qwen.read_text()
        assert actual == raw.replace("ss = BlockSum(ss, shared);", "ss = BlockSum<true>(ss, shared);", 2)
        assert actual.count("ss = BlockSum(ss, shared);") == 1
        assert b"\r\n" in qwen.read_bytes() and b"\r\r" not in qwen.read_bytes()
        try:
            overlay.reduction(actual)
        except ValueError:
            pass
        else:
            raise AssertionError("already changed kernel accepted")
        try:
            overlay.apply(dest)
        except ValueError as ex:
            assert "not fresh" in str(ex)
        else:
            raise AssertionError("double overlay accepted")
        nano = dest / "src/models/nemochonk_nano"
        kernel = (nano/"hip/nemochonk_kernels.hip").read_text()
        assert "event=nano_index79" in kernel and "IndexerScoreDecodeBlock<8>" in kernel
        engine = (nano/"nemochonk_engine.cpp").read_text()
        assert "hipk::EmbedVerify79(" in engine and "hipk::EmbedQ8(" in engine
        assert "Strict VRAM requires resident Nano experts" in engine
        assert "identity_rows=" in engine
        assert "event=nano_cost79" in (nano/"nemochonk_engine.hpp").read_text()
        assert "EmbedVerifyKernel79<<<" in (nano/"hip/nemochonk_mega_misc.hip").read_text()
        print("PASS G79 native pins, no partial write, Qwen4 RMS, G73 guards and G79 integration")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
