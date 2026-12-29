"""Audit the pinned lab86 Actions ZIP without loading the executable."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"lab80"))
import resources as r


def audit(archive):
    pin = json.loads((ROOT/"engine67.json").read_bytes())
    r.require(archive.stat().st_size <= 8 << 20 and r.sha(archive.read_bytes())==pin["lab86_zip_sha256"],"archive")
    with ZipFile(archive) as z:
        r.require(z.namelist()==["short86.exe"], "unexpected extra file")
        data = r.read(z,"short86.exe")
    r.require(r.sha(data)==pin["short86_exe_sha256"],"executable")
    objects, rows = r.extract(data)
    r.require(len(objects)==1 and len(rows)==len(set(k for k,_ in rows))==22,"kernel inventory")
    r.require(sum("Fill86" in name for name,_ in rows)==1,"fixture")
    for mode in ("interleaved86", "ordered86", "skew86"):
        group = [k for k,_ in rows if mode in k]
        for fragment in ("BuildSignKernel", "SignScoresChunkTopKernelILb0", "SignScoresChunkTopKernelILb1",
                         "GatherGemvQ8Kernel", "ShortlistPickKernel", "MapIdsKernel", "ColumnEnergyKernel"):
            r.require(sum(fragment in name for name in group)==1,"kernel " + mode + fragment)
    kernels = {name:dict(zip(r.FIELDS,values,strict=True)) for name,values in rows}
    for v in kernels.values():
        r.require(v["wavefront_size"]==32 and v["vgpr_spill_count"]==v["sgpr_spill_count"]==0,"wave or spills")
    return dict(source=pin["lab86_source"], exe_sha256=r.sha(data), text_sha256=objects[0], kernels=kernels)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
