"""Fixture table shared by both offline replay tests.

Historical revisions must exercise their original binaries even after the
portable package moves on. Only the current release reads the current pin.
"""
from copy import deepcopy
import json
from pathlib import Path


def cases(make, fixture, audit, execute):
    current = json.loads((Path(__file__).resolve().parents[1] / "engine67.json").read_bytes())
    assert type(current["generation"]) is int and current["generation"] == 88 and current["native"] is True
    archives = {
        "G88": current["exe_sha256"], "G87": audit.ENGINE87,
        "G86": audit.ENGINE86, "G85": audit.ENGINE85, "G84": audit.ENGINE84,
        "G83": audit.ENGINE83, "G82R3": audit.ENGINE82R3, "G82R2": audit.ENGINE82R2,
        **{f"G81R{n}": audit.ENGINE81 for n in range(2, 6)},
        "G82": audit.ENGINE82, "G82R1": audit.ENGINE82,
    }
    assert archives["G88"] not in list(archives.values())[1:]
    for revision, digest in archives.items():
        data = make(int(revision[1:3]), fixture.cases, fixture.short)
        data["adapter_revision"] = revision
        for run in data["runs"]:
            run["adapter_revision"] = revision
            run["run_info"]["engine"] = digest
        for other in ("G86", "G87", "G88"):
            if revision not in ("G86", "G87", "G88") or other == revision:
                continue
            mixed = deepcopy(data)
            wrong = archives[other]
            for run in mixed["runs"]:
                run["run_info"]["engine"] = wrong
            execute(json.dumps(mixed), False)
        yield data
