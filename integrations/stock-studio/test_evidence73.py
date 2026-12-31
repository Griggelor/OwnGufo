"""Inject losses and contradictions into serial Nano G73 measurement runs."""
import json
import re
import unittest

import field70
from test_field70 import run72


def prefill(rows, wide=False):
    capacity, saved = (32768, 822083584) if wide else (5632, 141295616)
    return (f"event=nano_prefill rows={rows} wide={int(wide)} dense_rows=20 filtered_rows=12 "
            f"fallback_rows=2 saved_bytes={saved} capacity_rows={capacity} stage=submitted identity_rows=0")


DRAFTS = [f"event=nano_drafts source={name} proposed={n} accepted={k} us={us} expanded={x}"
          for name, n, k, us, x in (("tree", 5, 2, 100, 0), ("mtp", 3, 1, 150, 0),
                                    ("tree", 4, 2, 200, 0), ("mtp", 3, 0, 40, 0),
                                    ("lookup", 3, 2, 25, 1), ("guided", 2, 1, 2, 0))]
COUNT = "event=completed method=POST path=/v1/chat/completions/input_tokens status=200 outcome=completed"


def run73():
    lines = []
    for line in run72():
        if "event=nano_mtp" in line:
            lines += [prefill(42), "event=nano_wait final_us=7", *DRAFTS]
        lines.append(line.replace("G72", "G73").replace("9f626137", "4da5cd87"))
    return lines

def run79():
    lines = []
    for line in run73():
        if "event=engine_contract" in line:
            lines.append("G79 event=hip_module status=verified sha256=" + "a"*64)
        lines.append(line.replace("G73", "G79"))
    return lines



def long_run():
    lines = [s.replace("context=8192", "context=131072").replace("context_tokens=8192", "context_tokens=131072")
             + (" disk_cache=off" if "event=load_completed" in s else "") for s in run73()]
    start = next(i for i, s in enumerate(lines) if "event=adapter_input" in s)
    end = next(i for i, s in enumerate(lines) if "event=field_idle begin" in s)
    log = lines[:start]
    for ms in (100270, 100360):
        log += [f"G73 event=adapter_input unix_ms={ms} route=v1_chat_completions_input_tokens", COUNT]
    result = dict(counts=[140, 130000], target=130000, answers_verified=3, reuse_verified=True, turns=[])
    for i, (step, reuse) in enumerate(zip(("long_cold", "long_followup", "long_return"), ("none", "live", "ram"))):
        prompt = 130000 + i * 50
        cached = [0, 130000, 129000][i]
        result["turns"].append(dict(step=step, reuse=reuse, captures=1, original_prefix_not_reused=130000-cached))
        for line in lines[start:end]:
            if i and ("phase=ready" in line or "event=nano_mtp" in line):
                continue
            if "event=nano_prefill" in line:
                if not i:
                    log += ["event=nano_wide result=allocated bytes=10000000000",
                            *[prefill(n, True) for n in (32768, 32768, 32768, 31696)]]
                else:
                    log.append(prefill(prompt-cached))
                continue
            if "input_tokens=42" in line:
                log.append(COUNT)
            if "event=completed " in line:
                line += (f" cache_schema=component-cache-v1 cache_reuse={reuse} cache_captures=1"
                         " cache_captured_capacity_bytes=8192 cache_global_ledger_bytes=12000")
                if i:
                    line = line.replace("cache=miss", "cache=memory")
            line = (line.replace("input_tokens=42", f"input_tokens={prompt}")
                    .replace("prompt_tokens=42", f"prompt_tokens={prompt}")
                    .replace("prefill_tokens=42", f"prefill_tokens={prompt-cached}")
                    .replace("cached_tokens=0", f"cached_tokens={cached}")
                    .replace("samples=3 ", f"samples={3+i} "))
            for stamp, offset in ((100500, 0), (100505, 5), (100510, 10), (101000, 140)):
                line = line.replace(f"unix_ms={stamp}", f"unix_ms={100500+170*i+offset}")
            log.append(line)
    for line in lines[end:]:
        if "event=memory " in line:
            line = re.sub(r"samples=(\d+)", lambda m: "samples="+str(int(m[1])+1), line)
        if "phase=chat" in line:
            line = line.replace("samples=2 gpu_pairs=2", "samples=3 gpu_pairs=3")
        log.append(line)
    return log, result


class Evidence73(unittest.TestCase):
    def test_native(self):
        report = field70.evaluate(run73(), measure=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["draft_sources"]["tree"], dict(rounds=2, proposed=9, accepted=4, us=300, expanded=0))
        self.assertEqual(report["draft_sources"], report["requests"][0]["draft_sources"])
        self.assertEqual(report["prefill_passes"]["narrow"]["fallback_rows"], 2)
        self.assertNotIn("secret", json.dumps(report))

    def test_optional_without_measurement(self):
        lines = [s for s in run73() if "event=nano_drafts " not in s and "event=nano_prefill " not in s]
        self.assertEqual(field70.evaluate(lines)["verdict"], "pass")
        report = field70.evaluate(lines, measure=True)
        self.assertEqual(report["verdict"], "incomplete")
        self.assertCountEqual(report["reasons"], ["draft_sources", "prefill_passes"])
        self.assertEqual(field70.evaluate(run72())["verdict"], "pass")

    def test_marker_mutations(self):
        raw = "\n".join(run73())
        for old, new in (("rows=42", "rows=41"), ("fallback_rows=2", "fallback_rows=21"),
                         ("stage=submitted", "stage=PRIVATE"), ("saved_bytes=141295616", "saved_bytes=0"),
                         ("source=tree", "source=PRIVATE"), ("source=tree", "source=tree source=mtp"),
                         ("us=100", "us=18446744073709551616"), ("accepted=2", "accepted=6"),
                         ("expanded=1", "expanded=2"), ("expanded=0", "expanded=1"), (DRAFTS[3], ""), ("expanded=1", "expanded=1 us=17"),
                         ("G73 input_tokens", "G72 input_tokens"), ("4da5cd87", "9f626137")):
            with self.subTest(old=old, new=new):
                self.assertIn(old, raw)
                report = field70.evaluate(raw.replace(old,new,1).splitlines(), measure=True)
                self.assertEqual(report["verdict"], "fail")
                self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertIn("native_order", field70.evaluate(run73()+DRAFTS)["reasons"])

    def test_long_measurements(self):
        lines, result = long_run()
        report = field70.evaluate(lines, context=131072, long_test=result, measure=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["prefill_passes"]["wide"]["rows"], 130000)
        self.assertEqual(report["prefill_passes"]["wide"]["saved_bytes"], 822083584)
        self.assertEqual(report["wide_attempts"]["allocated"], 1)
        self.assertEqual(report["draft_sources"]["tree"]["rounds"], 6)
        for old,new in (("result=allocated","result=denied"),("cache_reuse=ram","cache_reuse=disk"),
                        (COUNT, ""),("disk_cache=off","disk_cache=on")):
            changed = "\n".join(lines).replace(old,new,1).splitlines()
            report = field70.evaluate(changed, context=131072, long_test=result, measure=True)
            self.assertEqual(report["verdict"], "fail", (old,report["reasons"]))
        for key, value in (("answers_verified",2), ("reuse_verified",False), ("counts",[140,129999]),
                           ("turns",list(reversed(result["turns"])))):
            report = field70.evaluate(lines, context=131072, long_test=dict(result, **{key:value}), measure=True)
            self.assertNotEqual(report["verdict"], "pass", key)


if __name__ == "__main__":
    unittest.main()


def prefill80(rows, wide=False, *, pos=0, enabled=1):
    """Emit the two native lines for a complete pass, no capacity rejection."""
    capacity, saved = (32768, 822083584) if wide else (5632, 141295616)
    dense = 8*rows if pos < 49152 and pos+rows > 2048 else 0
    skip = 8*max(0, 2048-pos) if dense else 0
    filtered = 8*rows if pos >= 49152 else 0
    groups = 8*((rows+511)//512) if filtered else 0
    checks = 8 if enabled and groups else groups
    return (f"event=nano_prefill rows={rows} wide={int(wide)} dense_rows={dense} filtered_rows={filtered} "
            f"fallback_rows=0 saved_bytes={saved} capacity_rows={capacity} stage=submitted identity_rows={skip}\n"
            f"event=nano_filter80 rows={rows} enabled={enabled} groups={groups} submitted={groups} "
            f"checks={checks} overflows=0 rejected=0 stage=checked")


def run80():
    lines = []
    for line in run79():
        if line.startswith("event=nano_prefill "):
            lines.extend(prefill80(42).splitlines())
        else:
            lines.append(line.replace("G79","G80"))
    return lines


def details81(event, fast=1, guided=False):
    if event.startswith("event=nano_cost79 "):
        tree = int("source=tree " in event)
        probe = fast * int(tree or "source=lookup " in event)
        event += (f" fast81={fast} probe81={probe} skip81={tree*fast}"
                  f" greedy81={tree*int(not guided)} guided81={tree*int(guided)} possible81={2*tree*int(not guided)}")
    return event


def drafts81(fast=1, *, guided=True):
    from test_metrics79 import measured
    for event in measured(DRAFTS):
        if event.startswith(("event=nano_cost79 ", "event=nano_drafts ")):
            yield details81(event, fast, guided)


def run82(fast=1, **options):
    from test_field70 import with_budget82
    return with_budget82(run81(fast), **options)


def run81(fast=1):
    from test_metrics79 import measured
    return [details81(line.replace("G80", "G81"), fast) for line in measured(run80())]


def run83(*args, **kwargs):
    return [s.replace("G82", "G83") for s in run82(*args, **kwargs)]


def run84(*args, **kwargs):
    return [s.replace("G83", "G84").replace(" stage=checked", " reads84=0 selective84=0 retained84=0 stage=checked")
            for s in run83(*args, **kwargs)]


def prefill84(*args, **kwargs):
    return prefill80(*args, **kwargs).replace(
        " stage=checked", " reads84=0 selective84=0 retained84=0 stage=checked")


def run85(*args, **kwargs):
    return [s.replace("G84", "G85") for s in run84(*args, **kwargs)]


def run86(*args, **kwargs):
    return [s.replace("G85", "G86") for s in run85(*args, **kwargs)]


def run87(*args, **kwargs):
    return [s.replace("G86", "G87") for s in run86(*args, **kwargs)]


prefill87 = prefill86 = prefill85 = prefill84


def run88(*args, **kwargs):
    return [s.replace("G87", "G88") for s in run87(*args, **kwargs)]
