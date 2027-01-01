"""Offline screening of unmodified Nano Studio observations. No model or flags."""
from collections import Counter
import re
import sys

if __name__ == "__main__":
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parent))

import profile87
import profile88
import series88

BANDS = {"08_11": (8, 11), "12_15": (12, 15), "16_32": (16, 32)}
PREFIX = re.compile(r"(mtp|lookup)_r([2-8])_d([0-7])_m0_linear_p([1-7])_a([0-7])")


def require(ok):
    if not ok:
        raise ValueError("policy89")


def count(n):
    require(type(n) is int and 0 <= n < 2**64)
    return n


def counters(row, keys):
    return tuple(count(row[k]) for k in keys.split())


def baseline(report):
    """Match HTTP, G73 source totals, G83 linear prefixes and G87 target widths."""
    require(count(report["generation"]) == 88 and report["adapter_revision"] == "G88"
            and report.get("package_version", "G88") in ("G88", "G89"))
    g, s = report["native87"], report["native88"]
    require(report["trial88"] == s["mode"] == s["announced"] == s["mtp"]["mode"] == "observe"
            and counters(s, "mtp_trace active mx used") == (1, 0, 0, 0))
    require(not profile87.check(report, "profile"))
    row, = report["requests"]
    require(row["finish"] == "stop" and row["step"] == {
                8192: "studio_sample", 131072: "studio_long"}[count(report["requested_context"])]
            and count(report["studio_sample"]["verified_fields"]) == 32)
    status = report["verdict"], report["reasons"]
    if status == ("fail", ["native88_marker"]):
        require(s.get("invalid") is True and not s.get("rejected_markers")
                and report.get("package_version", "G88") == "G88")
        scope = "G88-Markerfehler. Ursache im Einzelbericht nicht eindeutig."
    else:
        require(not s.get("invalid"))
        if status == ("partial", ["trial88_gpu_coverage"]):
            require(profile88.partial_observe(report))
            scope = "Teilprofil mit unvollständiger GPU-Abdeckung."
        else:
            require(status == ("pass", []) and not profile88.check(report, "observe"))
            scope = "Einzelprofil mit bestandenem Feldtest."
    fields = "draft_rounds draft_proposed draft_accepted generated_tokens"
    totals = counters(row, fields)
    require(totals == counters(report, fields))
    rounds, proposed, accepted, emitted = totals
    steps, = counters(g["total"], "steps")
    require(emitted == steps + accepted and
            counters(g["total"], "rounds proposals accepted") == totals[:3])
    cells = {"mtp": [], "lookup": []}
    widths = {}
    for key, b in row["prefix83"].items():
        match = PREFIX.fullmatch(key)
        require(match)
        source = match[1]
        width, calls, p, a = map(int, match.groups()[1:])
        n = count(b["rounds"])
        require(n and a <= p == width - 1 and
                (calls in (p, p + 1) if source == "mtp" else calls == 0))
        cells[source].append((calls, p, a, n))
        c = widths.setdefault(f"{source}_{width}", Counter())
        c.update(steps=n, rounds=n, proposals=n*p, accepted=n*a, calls=n*calls)
    # G83 only writes proposing rounds. G87 also records single target rows.
    zero = steps - rounds
    if zero:
        require(zero > 0)
        calls = count(g["by_rows"]["mtp_1"]["calls"])
        require(calls <= zero)
        widths["mtp_1"] = dict(steps=zero, rounds=0, proposals=0, accepted=0, calls=calls)
        cells["mtp"].append((1, 0, 0, calls))
        cells["mtp"].append((0, 0, 0, zero-calls))
    require(set(widths) == set(g["by_rows"]))
    for key, expected in widths.items():
        require(all(count(g["by_rows"][key][k]) == n for k, n in expected.items()))
    for field in ("steps", "rounds", "calls", "proposals", "accepted"):
        require(sum(c[field] for c in widths.values()) == count(g["total"][field]))
    for scope_row in (row, report):
        by = scope_row["draft_sources"]
        require(set(by) == {k for k, v in cells.items() if any(p for _, p, _, n in v if n)})
        for key, source in by.items():
            proposals = [(p, a, n) for _, p, a, n in cells[key] if p]
            require(counters(source, "rounds proposed accepted") == (
                sum(n for _, _, n in proposals), sum(p*n for p, _, n in proposals),
                sum(a*n for _, a, n in proposals)))
    return scope, cells


def mtp(m, cells):
    """Reconstruct depth exposure independently from G83 and zero-proposal steps."""
    calls = sum(c*n for c, _, _, n in cells)
    steps = sum(n for _, _, _, n in cells)
    proposed = sum(p*n for _, p, _, n in cells)
    accepted = sum(a*n for _, _, a, n in cells)
    require(calls and counters(m, "steps calls proposed accepted attempts emitted") ==
            (steps, calls, proposed, accepted, steps+proposed, steps+accepted))
    stops = m["stops"]
    require(set(stops) <= {"worth", "next", "limit", "budget", "context", "state"}
            and not m.get("aborted_calls") and sum(map(count, stops.values())) == steps
            and stops.get("worth", 0) == calls - proposed
            and stops.get("state", 0) == sum(n for c, _, _, n in cells if not c))
    depth = m["depth"]
    require(set(depth) == {str(i) for i in range(1, max(c for c, _, _, n in cells if n)+1)})
    # A necessary condition for reach*p > .20 is p >= .20. Rounded bins
    # cannot prove the actual product, so this is strictly an upper bound.
    valid, discarded = Counter(), Counter()
    upper = 0
    for name, bucket in m["calibration"].items():
        require(re.fullmatch(r"d[1-7]_p[0-9]", name) and name[1] in depth)
        d = name[1]
        n, v = counters(bucket, "calls valid")
        draw = count(bucket["choice"].get("draw", 0))
        reject = count(bucket["choice"].get("discard", 0))
        require(n == v == reject+draw and n > 0 and set(bucket["choice"]) <= {"draw", "discard"})
        valid[d] += v
        discarded[d] += reject
        if d != "1" and int(name[-1]) >= 2:
            upper += reject
    rows = {}
    for d, b in sorted(depth.items()):
        i = int(d)
        paid = sum(n for c, p, a, n in cells if c >= i)
        drawn = sum(n for c, p, a, n in cells if p >= i)
        reached = sum(n for c, p, a, n in cells if c >= i and a >= i-1)
        verified = sum(n for c, p, a, n in cells if p >= i and a >= i-1)
        ok = sum(n for c, p, a, n in cells if a >= i)
        require(counters(b, "calls original drawn reached verified accepted") ==
                (paid, paid, drawn, reached, verified, ok))
        tested, v = counters(b, "tested valid")
        require(set(b["choice"]) <= {"draw", "discard"} and
                ok <= tested <= verified and v == valid[d] <= paid and
                count(b["choice"].get("discard", 0)) == paid-drawn and
                count(b["choice"].get("draw", 0)) == drawn and
                discarded[d] <= paid-drawn and paid-v >= paid-drawn-discarded[d])
        rows[d] = dict(calls=paid, drawn=drawn, tested=tested, accepted=ok)
    require(sum(count(b["verified"])-count(b["tested"]) for b in depth.values())
            <= count(m["eos"]) <= 1)
    groups = {}
    for key in ("first", "later"):
        n = sum(n for c, p, a, n in cells if c > p and (p == 0) == (key == "first"))
        reached = sum(n for c, p, a, n in cells if c > p == a and (p == 0) == (key == "first"))
        b = m.get("discarded", {}).get(key)
        require(bool(b) == bool(n))
        usable = 0
        overlap = None
        if n:
            require(counters(b, "calls reached drawn tested accepted") == (n, reached, 0, 0, 0))
            usable = count(b["usable"])
            amount = count(b.get("overlap_ppm", 0))
            require(usable <= reached and amount <= count(b.get("mass_ppm", 0)) <= usable*1000000)
            if usable:
                require("overlap_ppm" in b and "mass_ppm" in b)
                overlap = round(amount / (1000000*usable), 6)
        groups[key] = dict(calls=n, usable=usable, mean_overlap=overlap)
    caps = {}
    for cap in (1, 2, 3):
        caps["next"+str(cap)] = dict(calls_beyond=sum(max(0, c-cap)*n for c, _, _, n in cells),
                                      accepted_beyond=sum(max(0, a-cap)*n for _, _, a, n in cells))
    result = dict(depth=rows, discarded=groups, worth_upper=upper, caps=caps)
    if "worth89" in m:
        ledger = m["worth89"]
        require(set(ledger) <= {"above","boundary","below"})
        used = mass = reached = 0
        for b in ledger.values():
            n,r,u,x = counters(b,"calls reached usable overlap_ppm")
            require(n and u <= r <= n and x <= u*1000000)
            used += u
            reached += r
            mass += x
        source = m["discarded"]["later"]
        require(sum(b["calls"] for b in ledger.values()) ==
                sum(n for k,n in discarded.items() if k != "1"))
        require(used == source["usable"] and reached <= source["reached"]
                and mass == source.get("overlap_ppm",0))
        candidate = ledger.get("above", {})
        possible = candidate.get("calls",0) + ledger.get("boundary",{}).get("calls",0)
        require(possible <= upper)
        result.update(worth_lower=candidate.get("calls",0), worth_upper=possible,
                      worth_observed=candidate.get("usable",0),
                      worth_overlap_sum=candidate.get("overlap_ppm",0)/1000000)
    return result


def lookup(l, g, cells):
    """Reconcile G87 bands and independent prefix lengths with G88 copies."""
    hits = sum(n for _, _, _, n in cells)
    steps = count(g["total"]["steps"])
    require(counters(l, "hits active trials via_mtp dispatched trained") == (hits, 0, 0, 0, 0, 0)
            and not l.get("shadow", {}).get("broken"))
    state = count(g.get("no_proposal", {}).get("state", {}).get("steps", 0))
    searched, events = counters(l, "searched events")
    require(steps-state <= searched <= events <= steps and hits <= searched
            and count(l["ran_mtp"]) == steps-state-hits)
    expected = {}
    for key, b in g.get("lookup", {}).items():
        match = re.fullmatch(r"(08_11|12_15|16_32)_base_([1-7])", key)
        require(match and counters(b, "ran_mtp trained") == (0, 0))
        group = expected.setdefault(match[1], Counter())
        group[match[2]] += count(b["rounds"])
        for field in ("rounds", "proposed", "accepted", "emitted"):
            group[field] += count(b[field])
    bands = l.get("bands", {})
    require(set(expected) == set(bands))
    result = {}
    totals = Counter()
    stopped = 0
    for name, b in sorted(bands.items()):
        lower, upper = BANDS[name]
        require(set(b["arms"]) == {"copy"} and
                all(k in {str(i) for i in range(lower, upper+1)} for k in b["match"]))
        copy = b["arms"]["copy"]
        n, p, a, emitted = counters(copy, "steps proposed accepted emitted")
        require(0 < n == count(b["hits"]) == sum(map(count, b["match"].values()))
                and counters(expected[name], "rounds proposed accepted emitted") == (n, p, a, emitted)
                and emitted == n+a and a <= p)
        stopped += count(copy["stopped"])
        require(stopped <= 1 and count(copy["trained"]) == 0)
        widths = copy["width"]
        require(set(widths) <= set("1234567")
                and all(expected[name][k] == count(v) for k, v in widths.items())
                and sum(map(count, widths.values())) == n
                and sum(int(i)*v for i, v in widths.items()) == p)
        require(set(copy["depth"]) == {str(i) for i in range(1, max(map(int, widths))+1)}
                and set(copy.get("first_reject", {})) <= set(copy["depth"]))
        accepted = 0
        previous = n
        for d, t in sorted(copy["depth"].items()):
            offers, reached, ok, rejected = counters(t, "proposed reached accepted rejected")
            require(offers == sum(v for k, v in widths.items() if int(k) >= int(d))
                    and ok+rejected == reached <= min(previous, offers)
                    and rejected == count(copy.get("first_reject", {}).get(d, 0)))
            totals[d, "offered"] += offers
            totals[d, "accepted"] += ok
            totals[d, "rejected"] += rejected
            previous = ok
            accepted += ok
        require(accepted == a)
        result[name] = dict(hits=n, proposed=p, accepted=a, width3=widths.get("3", 0),
                            first_reject=copy["depth"]["1"]["rejected"],
                            first_reached=copy["depth"]["1"]["reached"])
    require(sum(b["hits"] for b in result.values()) == hits)
    censored = 0
    for i in range(1, 8):
        expected_reject = sum(n for _, p, a, n in cells if a+1 == i <= p)
        require(totals[str(i), "rejected"] <= expected_reject)
        censored += expected_reject - totals[str(i), "rejected"]
        require(totals[str(i), "offered"] == sum(n for _, p, _, n in cells if p >= i)
                and totals[str(i), "accepted"] == sum(n for _, _, a, n in cells if a >= i))
    require(censored <= stopped)
    return result


def evaluate(report):
    """Return only closed-set fields and counts. Keep contexts separate."""
    scope, cells = baseline(report)
    native = report["native88"]
    draft = mtp(native["mtp"], cells["mtp"])
    bands = lookup(native["lookup"], report["native87"], cells["lookup"])
    candidates = []
    middle = bands.get("12_15")
    # Require homogeneous width to attribute early rejections to three-row copies.
    # This is experiment ordering, never a deployment criterion.
    if (middle and middle["width3"] == middle["hits"] and middle["first_reject"]
            and 2*middle["first_reject"] >= middle["first_reached"]):
        candidates.append("lookup")
    if draft["worth_upper"]:
        candidates.append("worth")
    tail = draft["caps"]["next3"]
    if tail["calls_beyond"] > tail["accepted_beyond"]:
        candidates.append("next3")
    if (report.get("package_version") == "G89" and
            any(k[1] != "1" and b["choice"].get("discard") for k,b in native["mtp"]["calibration"].items())):
        require("worth_lower" in draft)
    return dict(scope=scope, context=report["requested_context"], candidates=candidates,
                mtp=draft, lookup=bands, automatic_promotion=False)


def describe(result):
    print(f'Kontext {result["context"]}. {result["scope"]}')
    print("Nur Zählerdiagnose. GPU-Zeiten bleiben ausgeschlossen.")
    for name, b in result["lookup"].items():
        first = (f'{b["first_reject"]}/{b["first_reached"]} an Position 1 abgelehnt'
                 if b["first_reached"] else 'Position 1 ohne auswertbare Prüfung')
        print(f'Wörterbuch {name.replace("_", "-")} · Treffer {b["hits"]}, '
              f'{b["accepted"]}/{b["proposed"]} angenommen, {first}.')
    draft = result["mtp"]
    for d, row in draft["depth"].items():
        print(f'MTP auf Tiefe {d} · {row["calls"]} berechnet, {row["drawn"]} gezogen, '
              f'{row["tested"]} geprüft ohne EOS, {row["accepted"]} angenommen.')
    late = draft["discarded"]["later"]
    print(f'MTP verwirft {draft["discarded"]["first"]["calls"]} erste und '
          f'{late["calls"]} weitere Zeilen. Nur Folgezeilen kommen für worth infrage.')
    if late["usable"]:
        print(f'Mittlere Überlappung bei {late["usable"]} verworfenen Folgezeilen '
              f'{late["mean_overlap"]:.2%}. Dies ist keine gemessene Annahme.')
    if "worth_lower" in draft:
        print(f'Für worth kämen im beobachteten Verlauf {draft["worth_lower"]} bis '
              f'{draft["worth_upper"]} Folgezeilen infrage. In {draft["worth_observed"]} sicheren '
              f'Fällen mit Zielverteilung beträgt die Summe der Überlappungen '
              f'{draft["worth_overlap_sum"]:.3f}. Keine gemessenen Zusatztokens.')
    else:
        print(f'Für worth bleiben höchstens {draft["worth_upper"]} der beobachteten Folgezeilen. '
              'Die Klassen belegen nicht, wie oft Reichweite mal Schätzung über 0,20 lag.')
    for key, row in draft["caps"].items():
        print(f'Jenseits der Tiefe von {key} wurden {row["calls_beyond"]} berechnet '
              f'und {row["accepted_beyond"]} angenommen.')
    print("Eine feste Tiefe kann vorher zusätzliche Aufrufe auslösen.")
    if result["candidates"]:
        print("Einzeln gegen den Standard prüfen, in dieser Reihenfolge")
        for idx, name in enumerate(result["candidates"], 1):
            print(f"{idx}. {name} " + {
                "lookup": "für 12-15 bei Breite drei. Mindestens die Hälfte scheitert an Position 1.",
                "worth": "für bereits berechnete Folgezeilen. Tatsächliche Übernahmen zählen.",
                "next3": "als Tiefenversuch. Spätere Annahmen und zusätzlichen Aufwand prüfen.",
            }[name])
    else:
        print("Kein isolierter Test aus diesen Zählern priorisiert.")
    print("Keine Aktivierung und kein Geschwindigkeitsnachweis. Pfad, Qualität, Streuung "
          "und Gesamtzeit getrennt prüfen.")


def main(args):
    if args == ["--check-install"]:
        print("G89 MTP und Wörterbuch OK")
        return 0
    if not args:
        try:
            args = [input("G88/G89 Studio-Einzelbericht hierher ziehen und Eingabe drücken\n")
                    .strip().strip('"')]
        except EOFError:
            return 2
    rc = 0
    for i, path in enumerate(args, 1):
        try:
            describe(evaluate(series88.read(path)))
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
                ArithmeticError, RecursionError):
            print(f"Bericht {i} ist unlesbar, kein unterstütztes Studio-Beobachtungsprofil "
                  "oder enthält widersprüchliche Zähler. Keine Empfehlung.")
            rc = 2
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
