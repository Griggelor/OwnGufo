"""Audit the pinned lab85 Actions ZIP without loading the executable."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"lab80"))
import resources as r


def audit(archive):
    pin = json.loads((ROOT/"engine67.json").read_bytes())
    r.require(archive.stat().st_size <= 8 << 20 and r.sha(archive.read_bytes())==pin["lab85_zip_sha256"],"archive")
    with ZipFile(archive) as z:
        r.require(z.namelist()==["held85.exe"], "unexpected extra file")
        data = r.read(z,"held85.exe")
    r.require(r.sha(data)==pin["held85_exe_sha256"],"executable")
    objects, rows = r.extract(data)
    r.require(len(objects)==1 and len(rows)==len(set(k for k,_ in rows))==12,"kernel inventory")
    for fragment in ("HeldThreshold85","ReuseThreshold84","ReuseFilter84","TopKThresholdKernel",
                     "IndexerScoreMmaFilterKernel","IndexerScoreMmaSampleKernel","TopKCandKernel"):
        r.require(sum(fragment in name for name,_ in rows)==1,"kernel " + fragment)
    kernels = {name:dict(zip(r.FIELDS,values,strict=True)) for name,values in rows}
    for v in kernels.values():
        r.require(v["wavefront_size"]==32 and v["vgpr_spill_count"]==v["sgpr_spill_count"]==0,"wave or spills")
    return dict(source=pin["lab85_source"], exe_sha256=r.sha(data), text_sha256=objects[0], kernels=kernels)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
