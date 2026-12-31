"""Remove the padded fourth token in Nano's three-row full Q8 verification."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano")
ENGINE = "nemochonk_engine.cpp"
HEADER = "hip/nemochonk_kernels.hpp"
UNIT = "hip/nemochonk_kernels.hip"
COMMON = "hip/nemochonk_kernels_common.hpp"
PINS = {
    HEADER: "ab83890ea6c94dbf58f8fd31203c7786fb761d7a7527d5b869ee5f29b7b570c4",
    UNIT: "bdf1c760216a45081b447a77bc2acf0129d419f70fda5c9dded4bbdcbd4e9c9f",
    COMMON: "1f4620ca6b32b5108994fa1ca1d83701261ea1588091c848fa3420c06cf5a246",
}

# The screen has already returned. Exclude batched lanes, checkpoints and
# prefill, even if they happen to have three output rows.
GATE = """  if (rows == 3 && !sc.prefill && sc.log && verify_session_ != nullptr &&
      verify_rows_ == rows && logits != cp_logits_ &&
      ::gufo::hip::strict68::Enabled()) {
    hipk::VerifyHead87(stream_, output_, x, Config::kEmbd, logits,
                       Config::kVocab, rows);
    return;
  }
"""
SIGNATURE = """void VerifyHead87(hipStream_t s, const Q8Matrix& w, const float* x, int ldx,
                  float* y, int ldy, int rows)"""
BODY = r""" {
  if (rows != 3 || w.n != 262144 || w.k != 3072 || w.tail ||
      w.ldq != Q8RowStride(w.k) || w.d == nullptr || w.qs == nullptr ||
      ldx != w.k || ldy != w.n) {
    GemvQ8(s, w, x, ldx, y, ldy, rows, Epilogue::kStore);
    return;
  }
  static const bool exact = [] {
    const char* v = std::getenv("OWNGUFO_HEAD87");
    return v && std::strcmp(v, "1") == 0;
  }();
  if (exact) {
    // Same 16 output rows per block, same six stripes, no repeated token.
    static_assert(kGemvWaves == 8 && kWave == 32);
    const dim3 grid(1, Blocks(w.n, kGemvWaves * 2));
    GemvQ8Kernel<3, 2, kGemvWaves, true>
        <<<grid, kGemvWaves * kWave, 0, s>>>(
            w.qs, w.d, w.n, w.k, w.ldq, x, ldx, y, ldy, rows,
            static_cast<int>(Epilogue::kStore));
  } else {
    GemvQ8(s, w, x, ldx, y, ldy, rows, Epilogue::kStore);
  }
  static const bool reported = [] {
    const char* v = std::getenv("OWNGUFO_TRACE73");
    if (v && std::strcmp(v, "1") == 0)
      std::fprintf(stderr,
                   "event=nano_head87 rows=3 tokens=%d exact=%d stage=submitted\n",
                   exact ? 3 : 4, exact ? 1 : 0);
    return true;
  }();
  (void)reported;
}

"""


def before(src, marker, extra):
    if src.count(marker) != 1 or "VerifyHead87" in src and "VerifyHead87" in extra:
        raise ValueError(f"G87 head source drift at {marker!r}")
    return src.replace(marker, extra + marker)


def apply(root):
    base = root.resolve(strict=True) / BASE
    files, crlf = {}, {}
    for name in (*PINS, ENGINE):
        path = base / name
        if path.resolve(strict=True) != path:
            raise ValueError(f"G87 head linked input {name}")
        raw = path.read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        if name in PINS and sha256(lf).hexdigest() != PINS[name]:
            raise ValueError(f"G87 head input mismatch {name}")
        files[name], crlf[name] = lf.decode(), raw != lf
    files[HEADER] = before(files[HEADER], "/// y[t*ldy + r] = epilogue(sum_k W[r][k] x[t*ldx + k])",
                           SIGNATURE + ";\n\n")
    files[UNIT] = before(files[UNIT], "#include <stdexcept>",
                         "#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n")
    files[UNIT] = before(files[UNIT], "void GemvDense(", SIGNATURE + BODY)
    files[ENGINE] = before(files[ENGINE], "  // A request's logits (its last row, in-pass checkpoint rows)", GATE)
    for name in (HEADER, UNIT, ENGINE):
        data = files[name].encode()
        (base / name).write_bytes(data.replace(b"\n", b"\r\n") if crlf[name] else data)
        print("G87 Nano verify head", name, sha256(data).hexdigest())


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
