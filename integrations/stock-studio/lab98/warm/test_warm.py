"""Deterministic CPU fixtures with public G86 observations, no private logs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from warm88 import analyze, MAX_LINE

G86 = [(127375, 6468, 104, 68.8, 67, 93, 2849.6),
       (128073, 594, 205, 112.0, 167, 179, 459.0),
       (128309, 31, 482, 48.0, 182, 268, 295.4)]
LEMON = [(117656, 43, 113, 78.9, 77, 92, 338.3),
         (117779, 10, 69, 106.6, 54, 60, 336.5),
         (117867, 19, 432, 56.0, 206, 274, 330.3)]


def http(t, i, data=None, endpoint="/v1/chat/completions"):
    event = "received" if data is None else "completed"
    return (f"[Proxy] 2026-12-31 16:00:{t} [INFO] [http] request=secret{i} event={event} "
            f"method=POST path={endpoint} " + (data or "body_bytes=111"))


def completion(row):
    p, f, n, rate, a, d, ttft = row
    return (f"status=200 duration_ms=10000.0 outcome=completed prompt_tokens={p} prefill_tokens={f} "
            f"cached_tokens={p-f} generated_tokens={n} decode_tps={rate} draft_accepted={a} "
            f"draft_proposed={d} ttft_ms={ttft} cache=memory finish=stop cache_reuse=live")


def rejected(ms):
    return f"status=400 duration_ms={ms} outcome=completed error_code=context_length_exceeded"


def sequence():
    result = ["event=load_completed context_tokens=131072 model=C:/private/model"]
    for i, row in enumerate(LEMON):
        j = i*15
        result += [http(f"{j:02d}.000", i*3),
                   http(f"{j:02d}.076", i*3, rejected(76.4)),
                   http(f"{j+1:02d}.000", i*3+1),
                   http(f"{j+1:02d}.076", i*3+1, rejected(76.2 if i==0 else 76.4)),
                   http(f"{j+2:02d}.400", i*3+2),
                   http(f"{j+12:02d}.400", i*3+2, completion(row))]
    return result


class Tests(unittest.TestCase):
    def test_historical_totals(self):
        for rows, tps, ratio, n, longest in [(G86, 59.1, 52.6, 791, 37.8), (LEMON, 62.7, 54.9, 614, 47.7)]:
            report = analyze([http("20", i, completion(row)) for i,row in enumerate(rows)])
            self.assertFalse(report["comparable"])
            totals = report["last_three"]
            self.assertEqual(round(totals["reconstructed_tps"], 1), tps)
            self.assertEqual(round(totals["accepted_output_pct"], 1), ratio)
            self.assertEqual(totals["generated_tokens"], n)
            self.assertEqual(round(report["longest_last_three"]["accepted_output_pct"], 1), longest)
            self.assertEqual(report["counts"]["missing_receipt"], 3)
            self.assertIsNone(totals["client_ttft_ms"])

    def test_400(self):
        report = analyze(sequence())
        self.assertEqual(report["counts"]["context_400"], 6)
        self.assertEqual(report["counts"]["context_400_ms"], 458.2)
        for row in report["attempts"][2::3]:
            self.assertEqual(row["possible_retries"], 2)
            self.assertEqual(row["before_success_ms"], [2399, 2401])
            self.assertEqual(row["first_to_http_end_ms"], [12399, 12401])
        self.assertEqual(len(report["by_class"]), 2)
        for secret in ("secret", "private", "2026-12-31", "model"):
            self.assertNotIn(secret, json.dumps(report))

    def test_no_join(self):
        for barrier in ["event=load_completed context_tokens=262144",
                        http("01", 100, "status=503 duration_ms=21.0"),
                        http("01", 100, "status=400 duration_ms=2.0 error_code=other")]:
            report = analyze(sequence()[:3]+[barrier]+sequence()[5:7])
            self.assertEqual(report["attempts"][-1]["possible_retries"], 0)
        report = analyze(sequence()[:3]+sequence()[11:13])
        self.assertEqual(report["attempts"][-1]["possible_retries"], 0)
        report = analyze(sequence()[:3]+[http("01", 50, rejected(33), "/tokenize")]+sequence()[5:7])
        self.assertEqual(report["counts"]["http_400"], 1)

    def test_concurrent(self):
        report = analyze([http("00", 1), http("00", 2), http("00", 1, rejected(100)),
                          http("10", 2, completion(G86[0]))])
        self.assertGreater(report["counts"]["ambiguous"], 0)
        self.assertEqual(report["attempts"][-1]["possible_retries"], 0)

    def test_invalid(self):
        for field in ("prefill_tokens=11", "draft_accepted=150", "cache_reuse=disk",
                      "ttft_ms=nan", "cache=miss", "draft_proposed=0", "client_ms=-1"):
            name = field.split("=")[0]
            text = " ".join(field if w.startswith(name+"=") else w for w in completion(LEMON[0]).split())
            if name == "client_ms":
                text += " "+field
            report = analyze([http("00", 1, text)])
            self.assertEqual(report["counts"]["malformed"], 1)
            self.assertEqual(report["totals"]["turns"], 0)
        report = analyze([http("00", 1, completion(LEMON[0]))]*2)
        self.assertEqual(report["counts"]["malformed"], 1)
        self.assertEqual(report["totals"]["turns"], 1)

    def test_cache(self):
        for occupancy in (131071,131072,131073):
            report = analyze(["event=load_completed context_tokens=131072",
                              "G88 event=adapter_input route=v1_chat_completions bytes=333",
                              "G88 input_tokens=117656 context=131072 count_ms=1.5",
                              http("00", 4), http("10", 4, completion(LEMON[0]).replace("live","ram")+
                                  f" max_tokens={occupancy-117656} cache_snapshot_bytes=123")])
            row = report["attempts"][0]
            self.assertEqual(row["reuse"], "ram")
            self.assertEqual(row["requested_minus_capacity"], occupancy-131072)
            self.assertEqual(row["count_delta"], 0)

    def test_cold_and_abort(self):
        cold = (completion((1585, 1585, 1, 0, 0, 0, 300.4))
                .replace("memory", "miss").replace("live", "none") +
                " client_ttft_ms=310 client_ms=10020")
        report = analyze([http("20", 1, cold), http("22", 2, cold.replace("stop", "cancelled")),
                          http("23", 3, cold.replace("outcome=completed", "outcome=stream_error"))])
        self.assertEqual(report["counts"]["other_failed"], 2)
        self.assertEqual(report["totals"]["turns"], 1)
        self.assertEqual(report["totals"]["client_ttft_ms"], 310)
        self.assertIsNone(report["totals"]["reconstructed_tps"])
        self.assertEqual(report["attempts"][0]["size"], "short")

    def test_seconds_and_clock(self):
        lines = [http("00", 1), http("00", 1, rejected(70)), http("02", 2),
                 http("12", 2, completion(LEMON[0]))]
        report = analyze(lines)
        self.assertEqual(report["attempts"][-1]["before_success_ms"], [1000, 3000])
        self.assertEqual(report["attempts"][-1]["first_to_http_end_ms"], [11000, 13000])
        lines[-1] = http("03", 2, completion(LEMON[0]))
        report = analyze(lines)
        self.assertEqual(report["counts"]["ambiguous"], 1)
        self.assertEqual(report["counts"]["possible_retries"], 0)

    def test_adapter_rejection(self):
        report = analyze(["G88 event=adapter_input route=v1_chat_completions bytes=333",
                          "G88 input_tokens=131072 context=131072 count_ms=1.5"])
        self.assertEqual(report["counts"]["adapter_no_room"], 1)
        self.assertEqual(report["counts"]["http_400"], 0)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"private log.txt"
            path.write_text("\n".join(sequence()),encoding="utf-8")
            def run(*args, stdin=""):
                return subprocess.run([sys.executable,"-I","-B",str(ROOT/"warm88.py"),*args],
                                      input=stdin,cwd=temp,text=True,capture_output=True,timeout=10)
            self.assertEqual(run("--check-install").returncode,0)
            self.assertEqual(run("--check-install",str(path)).returncode,2)
            self.assertFalse(list(Path(temp).glob("*.json")))
            report = json.loads(run(str(path),"--stdout").stdout)
            result = run(stdin=f'"{path}"\n')
            self.assertEqual(result.returncode,0)
            self.assertNotIn("private", result.stdout + result.stderr)
            dest, = Path(temp).glob("*.json")
            self.assertEqual(run(str(path),"--out",str(dest)).returncode,2)
            self.assertEqual(json.loads(dest.read_text()),report)
            path.write_text("x"*(MAX_LINE+1))
            self.assertEqual(run(str(path),"--stdout").returncode,2)


if __name__ == "__main__":
    unittest.main()
