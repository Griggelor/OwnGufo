"""Audit both pinned lab83 Windows GPU images without loading either EXE."""
from io import BytesIO
import json
from pathlib import Path
import stat
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab80"))
import resources as r

# Exact symbols, including signatures. A replacement keeping the kernel
# count or a second object with identical metadata is not the same build.
EXPECTED = {
    "mtp83.exe": {"MtpChain83"},
    "compact83.exe": {
        "_Z10TopKKernelPKfiiiPiS1_",
        "_Z11MappedTop83PKiPKfiiiPiS3_",
        "_Z13MappedScore83PKiPKfS2_fPK6__halfiiiPfi",
        "_Z14TopKCandKernelILi16EEvPK15HIP_vector_typeIjLj2EEiPKjPjiiPiS7_",
        "_Z19TopKSplitHistKernelPKfiiP16TopKSplitScratch",
        "_Z19TopKSplitPickKerneliP16TopKSplitScratch",
        "_Z19TopKThresholdKernelPKfiiiPjS1_S1_",
        "_Z21IndexerScoreMmaKernelPKfS0_fPK6__halfiiiPfi",
        "_Z21TopKSplitFinishKernelPKfiiiPiS1_PK16TopKSplitScratch",
        "_Z22TopKSplitCollectKernelPKfiiP16TopKSplitScratch",
        "_Z27IndexerScoreMmaFilterKernelPKfS0_fPK6__halfiiiPKjP15HIP_vector_typeIjLj2EEiPjS9_",
        "_Z27IndexerScoreMmaSampleKernelPKfS0_fPK6__halfiiiPfi",
        "_Z9Compact83PKiiPi",
    },
}


def image(data, name, pin):
    digest = r.sha(data)
    r.require(digest == pin[Path(name).stem + "_exe_sha256"], name + ": executable digest")
    objects, rows = r.extract(data)
    r.require(len(objects) == 1 and len(rows) == len(EXPECTED[name])
              and {k for k, _ in rows} == EXPECTED[name], name + ": kernel inventory")
    kernels = {k: dict(zip(r.FIELDS, values, strict=True)) for k, values in rows}
    for key, v in kernels.items():
        r.require(v["wavefront_size"] == 32, key + ": wave size")
        r.require(v["vgpr_spill_count"] == v["sgpr_spill_count"] == 0
                  and v["private_segment_fixed_size"] == 0, key + ": spills or private segment")
    return dict(exe_sha256=digest, text_sha256=objects[0], kernels=kernels)


def audit(archive):
    pin = json.loads((ROOT / "engine67.json").read_bytes())
    with archive.open("rb") as stream:
        raw = stream.read((8 << 20) + 1)
    r.require(len(raw) <= 8 << 20 and r.sha(raw) == pin["lab83_zip_sha256"], "archive digest")
    with ZipFile(BytesIO(raw)) as z:
        r.require(sorted(z.namelist()) == sorted(EXPECTED), "archive inventory")
        for entry in z.infolist():
            r.require(stat.S_ISREG(entry.external_attr >> 16) and entry.file_size <= 8 << 20,
                      "unexpected member type or size")
        # Reading each entire member checks its ZIP CRC as well.
        images = {name: image(r.read(z, name), name, pin) for name in EXPECTED}
    return dict(source=pin["lab83_source"], zip_sha256=r.sha(raw), target=r.TARGET, images=images)


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
