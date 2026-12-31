"""Read one local G87/G88 aggregate. Never print raw fields or paths."""
import json
from pathlib import Path
import re
import sys

TIMES = "head_us trunk_us picker_us list_us draw_us round_us".split()
COUNTS = "steps rows timed compact full".split()
VERIFY = "compact full bonus_compact bonus_full listed overflow rows rounds".split()


def require(ok):
    if not ok:
        raise ValueError("invalid or incomplete target-head evidence")


def valid(row, keys):
    require(isinstance(row, dict))
    require(all(type(row.get(k)) is int and 0 <= row[k] < 2**53 for k in keys))


def audit(report):
    """Totals are log-scoped. The dispatch marker only proves one submission."""
    require(isinstance(report, dict) and report.get("generation") in (87, 88))
    n = report.get("native87")
    require(isinstance(n, dict) and not n.get("invalid") and n.get("by_rows"))
    total = n.get("total")
    valid(total, TIMES + COUNTS)
    require(0 < total["steps"] == total["timed"])
    require(isinstance(n["by_rows"], dict))
    sums = dict.fromkeys(TIMES + COUNTS, 0)
    widths = {}
    for key, row in n["by_rows"].items():
        m = re.fullmatch(r"(mtp|lookup|tree|guided|direct)_([1-8])", key)
        require(m)
        valid(row, TIMES + COUNTS)
        width = int(m[2])
        require(0 < row["steps"] == row["timed"] and width*row["steps"] == row["rows"])
        require(row["compact"]+row["full"] <= (row["steps"] if width==1 else 0))
        for k in sums:
            sums[k] += row[k]
        widths[key] = dict(steps=row["steps"], mean_us={
            k[:-3]: round(row[k]/row["steps"], 3) for k in TIMES})
    require(all(v == total[k] for k, v in sums.items()))
    submitted = n.get("head_submission")
    require(submitted is None or (type(submitted) is int and submitted in (3, 4)
                                  and any(k.endswith("_3") for k in widths)))
    out = dict(generation=report["generation"], by_width=widths, three_row_submission=submitted,
               single={k:total[k] for k in ("compact","full")}, verification=None)
    if "native86" in report:
        detail = report["native86"]
        require(isinstance(detail, dict) and not detail.get("invalid"))
        v = detail.get("total")
        valid(v, VERIFY)
        require(v["overflow"] <= v["listed"] <= v["rows"] and
                v["compact"]+v["bonus_compact"] <= v["listed"]-v["overflow"] and
                v["bonus_compact"]+v["bonus_full"] <= v["rounds"] <= total["steps"] and
                v["compact"]+v["full"]+v["bonus_compact"]+v["bonus_full"] <= v["rows"])
        out["verification"] = {k:v[k] for k in VERIFY}
    return out


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError()
        print(json.dumps(audit(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))),
                         sort_keys=True, indent=2))
    except (OSError, ValueError, TypeError, RecursionError):
        sys.exit("Kein auswertbarer, vollständig profilierter Einzelbericht.")
