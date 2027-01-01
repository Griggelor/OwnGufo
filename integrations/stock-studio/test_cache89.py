"""G89 multi-history tests. Real Studio translation, deterministic loopback engine."""
import http.server
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import bridge
import continuation88 as c
import gufo_model
import test_evidence73
import test_field70
import test_g66
import test_qwen82r1
from checks import field64
import test_long73
import test_profile87
from vision_fixture import write_projector

GPU = (96 << 30, 0, 94 << 30, 0)
RAM = 13824 << 20
WIDE = 15872 << 20


def simulate(port, requested):
    for line in test_field70.run88(requested=requested, selected=requested):
        if "event=adapter_input" in line:
            break
        if "event=nano_cache82" in line:
            if requested == 4096:
                print("G89 Nano extended checkpoint admission")
            capacity = 3802267648 if requested == 4096 else 1899233280
            print(f"schema=component-cache-v1 event=backing_prepared committed_bytes={capacity} "
                  f"capacity_bytes={capacity} backing=host_pages prepare_ms=3")
        print(line.replace("context=8192", "context=131072").replace("context_tokens=8192", "context_tokens=131072"))
    calls = []

    class Native(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            assert "Authorization" not in self.headers
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            messages = data["messages"]
            assert data["model"] == "gufo-nano" and not data["cache_persist"]
            text = messages[0]["content"]
            prompt = (100 + 10 * len(text.splitlines()[6:-2]) +
                      len(text.split("Index: ")[1].splitlines()[0].split())) + 20 * (len(messages)-1)
            if self.path == bridge.COUNT:
                result = {"input_tokens":prompt}
            else:
                i = len(calls) % 6
                target = 65528 if len(calls) < 6 else 128000
                assert self.path == bridge.CHAT and data["cache_prompt"] == (i < 4)
                assert prompt == target + (40 if i >= 2 else 0)
                if i == 1:
                    assert text[:256] != calls[-1][0]["content"][:256]
                if i in (2, 3):
                    assert messages[:-2] == calls[-2] and messages[-2]["content"] == text.splitlines()[1][12:]
                if i >= 4:
                    assert messages == calls[-2]
                calls.append(messages)
                answer = text.splitlines()[2 if i >= 2 else 1].split(": ")[1]
                cached = target if (target == 65528 or requested == 4096) and i in (2, 3) else 0
                source = "ram" if cached else "none"
                fresh = prompt - cached
                result = test_long73.response(1 if i >= 2 else 0, source, target=target)
                result.update(model="gufo-nano", object="chat.completion", cache_persist=False)
                result["choices"][0]["message"]["content"] = answer
                u = result["usage"]
                u.update(prompt_tokens=prompt,total_tokens=prompt+20,cached_tokens=cached,
                         prompt_tokens_details=dict(cached_tokens=cached),draft_tokens=16,
                         prompt_tokens_per_second=fresh*10000,completion_tokens_per_second=100000)
                met = u["gufo"]
                met.update(prefill_tokens=fresh,prefill_ms=.1,decode_ms=.2,ttft_ms=.2,
                           cache_restore_ms=.1 if cached else 0,cache_snapshot_ms=.01)
                if i >= 4:
                    met.update(cache_miss_reason="disabled",cache_common_prefix_tokens=0)
                met["component_cache"].update(selected_tokens=cached,prefilled_tokens=fresh)
                for _ in range(8):
                    print(test_profile87.make(2,1,2))
                print("[INFO] [http] request=PRIVATE event=completed method=POST path=/v1/chat/completions "
                      f"status=200 duration_ms=0.5 outcome=completed prompt_tokens={prompt} prefill_tokens={fresh} "
                      f"generated_tokens=20 finish=stop cache={'memory' if cached else 'miss'} cached_tokens={cached} "
                      f"cache_restore_ms={met['cache_restore_ms']} ttft_ms=0.2 prefill_tps={fresh*10000}.0 decode_tps=100000.0 "
                      "draft_accepted=8 draft_proposed=16 draft_rounds=8 cache_schema=component-cache-v1 "
                      f"cache_reuse={source} cache_captures=1 cache_captured_capacity_bytes=2048 cache_global_ledger_bytes=8192 cache_snapshot_bytes=2048")
            raw = json.dumps(result).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    def phase(name):
        if name == "idle":
            print("G88 event=memory phase=idle gpu_shared_mib=100 peak_since_ready_mib=100")

    args = SimpleNamespace(port=port,ctx_size=131072,reasoning_budget=None,
                           chat_template_kwargs={"enable_thinking":False})
    with http.server.HTTPServer(("127.0.0.1",0),Native) as native, bridge.StudioServer(
            args,os.environ["LLAMA_API_KEY"]) as adapter:
        adapter.inner = native.server_port
        adapter.proc = SimpleNamespace(pid=os.getpid(),poll=lambda:None)
        adapter.watch = SimpleNamespace(admits=lambda:True,phase=phase)
        adapter.live.set()
        for host in (native,adapter):
            threading.Thread(target=host.serve_forever,args=(.01,),daemon=True).start()
        assert input() == "field-stop" and len(calls) == 12
        adapter.drain_post()
        print("G88 event=field_stopped")
        print("G88 event=memory_summary samples=8 min_ram_free_mib=8192 min_commit_free_mib=8192 "
              "max_gpu_shared_mib=200 max_gpu_dedicated_mib=50000 peak_since_ready_mib=200")
        adapter.shutdown()
        native.shutdown()


class CachePair(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        profile = gufo_model.PROFILES[0]
        self.first = self.root / profile.first
        for name in (profile.first,profile.first.replace("-00001-", "-00002-"),profile.mtp):
            (self.root/name).write_bytes(b"GGUF")
        write_projector(self.root/gufo_model.MMPROJ)
        self.parts = c.api.resolve(str(self.first), studio=True)

    def test_preflight(self):
        for free in (RAM-1, RAM, RAM+1, None):
            for ram, commit in ((free, 32 << 30), (32 << 30, free)):
                with patch.object(c.budget67, "_snapshot", return_value=(GPU, ram, commit)):
                    result = {}
                    if free is None or free < RAM:
                        with self.assertRaisesRegex(c.Stop, "memory_preflight" if free is None else "budget_reduced"):
                            c.pair_preflight(self.parts, result)
                    else:
                        c.pair_preflight(self.parts, result)
                        self.assertEqual(result["preflight_selected_mib"], 2048)

    def test_budget_rechecked(self):
        for options, failure in (({}, None), ({"selected":1024}, "budget_reduced"),
                                  ({"actual":(2 << 30)-1}, "budget_reduced")):
            state = c.api.evaluate(test_field70.run88(**options), context=8192, live=True, measure=True)
            if failure:
                with self.assertRaisesRegex(c.Stop, failure):
                    c.pair_budget(state)
            else:
                c.pair_budget(state)
                state["cache_budget82"]["disk_backing_bytes"] = 1
                with self.assertRaisesRegex(c.Stop, "cache_contract"):
                    c.pair_budget(state)

    def test_start_rejected_before_child(self):
        with patch.object(c.budget67,"_snapshot",return_value=(GPU,RAM-1,RAM)), \
                patch.object(c,"binding",return_value=("a"*64,"b"*64)), \
                patch.object(c.api,"ADAPTER",self.root), patch.object(c,"run") as run:
            with self.assertRaisesRegex(c.Stop, "budget_reduced"):
                c.main(["--cache-pair", "--model", str(self.first)])
            run.assert_not_called()
        out, = self.root.glob("Nano-G89-Cache-*.json")
        self.assertEqual(json.loads(out.read_text())["reason"], "budget_reduced")

    def test_cli_loopback(self):
        self.check_loopback(2048, "--cache-pair", 2)

    def test_cli_wide(self):
        self.check_loopback(4096, "--cache-wide", 0)

    def check_loopback(self, requested, option, status):
        run = c.run
        def loop(argv, port, report):
            args = bridge.parse(list(map(str,argv[1:])),require_model=True)
            self.assertEqual((args.ctx_size, args.cache_ram_mib, args.strict_vram), (131072,requested,True))
            run([sys.executable,"-B","-u",str(Path(__file__).resolve()),str(port),str(requested)], port, report)
        with patch.object(c.budget67,"_snapshot",return_value=(GPU,WIDE,WIDE)), \
                patch.object(c,"binding",return_value=("0123456789abcdef"*4,"a"*64)), \
                patch.object(c.api,"ADAPTER",self.root), patch.object(c,"run",side_effect=loop):
            self.assertEqual(c.main([option, "--model", str(self.first)]), status)
        out, = self.root.glob("Nano-G89-Cache-*.json")
        report = json.loads(out.read_text())
        self.assertEqual(len(report["rows"]), 12)
        self.assertFalse(report["approved"])
        self.assertEqual(report["verdict"], "measured" if not status else "no_pair_reuse_128k")
        self.assertEqual(report["cache_budget82"]["capacity_bytes"], requested << 20)
        short, long = report["pairs"]
        self.assertTrue(short["both_full_prefix"] and short["both_ram_restored"])
        self.assertEqual(long["both_full_prefix"], not status)
        self.assertEqual(long["both_ram_restored"], not status)
        self.assertEqual([long["returns"][k]["depth"] for k in "AB"],
                         ["miss" if status else "full_prefix"] * 2)
        for secret in ("PRIVATE", "ALPHA", "719406", "Opening register", str(self.root)):
            self.assertNotIn(secret, out.read_text())

    def test_backing(self):
        lines = ["G89 Nano extended checkpoint admission",
                 "schema=component-cache-v1 event=backing_prepared committed_bytes=3802267648 "
                 "capacity_bytes=3802267648 backing=host_pages prepare_ms=5"]
        report = {"requested_mib":4096}
        c.pair_backing(lines,report)
        for log in (lines[1:], lines[:1], lines+lines[:1], lines+[lines[1]],
                    [lines[0],lines[1].replace("host_pages","state_pages")],
                    [lines[0],lines[1].replace("3802267648","2147483648",1)],
                    [lines[0],lines[1].replace("3802267648","2147483648")]):
            with self.assertRaises(c.Stop):
                c.pair_backing(log,report)

    def test_return_is_local_to_this_row(self):
        for n, depth in ((0,"miss"), (127999,"partial"), (128000,"full_prefix"), (128001,"full_prefix")):
            row = dict(cached_tokens=n,cache_reuse="none" if not n else "live",
                       cache_restore_bytes=0,prefill_tokens=128018-n,cache_captures=2)
            result = c.return_evidence(row, 128000)
            self.assertEqual(result["depth"],depth)
            self.assertFalse(result["ram_restored"])


class WideAdmission(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch
    qwen = test_qwen82r1.Launch.qwen

    def test_strict_real_adapter(self):
        for delta, cap in ((-1,2048), (0,4096), (1,4096)):
            for ram, commit in ((WIDE+delta,32<<30), (32<<30,WIDE+delta)):
                with patch.object(c.budget67, "_snapshot", return_value=(GPU, ram, commit)):
                    self.launch(c.api.config.NATIVE88, ["--strict-vram", "--cache-ram-mib","4096"],
                                env={"OWNGUFO_NANO_CACHE82":"0"})
                args, env, cmd = self.started.pop()
                self.assertEqual(args.cache_ram_mib, cap)
                self.assertEqual(env["OWNGUFO_NANO_CACHE82"], str(cap))
                self.assertEqual(env["OWNGUFO_STRICT_VRAM"], "1")
                self.assertEqual(cmd[cmd.index("--cache-ram-bytes")+1], str(cap << 20))
                self.assertEqual(cmd[cmd.index("--cache-ram-reserve-bytes")+1], str(8 << 30))
                self.assertIn("--stream-experts=false", cmd)
        with patch.object(c.budget67, "_snapshot", return_value=(GPU, WIDE, WIDE)):
            self.launch(c.api.config.NATIVE88)
            self.assertEqual(self.started.pop()[0].cache_ram_mib, 2048)
            self.launch(c.api.config.NATIVE88, ["--cache-ram-mib","4096","--cache-reserve-mib","8193"])
            self.assertEqual(self.started.pop()[0].cache_ram_mib, 2048)

    def test_reject_other_profiles_and_limits(self):
        for engine, cap in ((c.api.config.NATIVE87,4096), (c.api.config.NATIVE88,4097),
                            (c.api.config.NATIVE88,4095), (c.api.config.NATIVE88,2049)):
            with self.assertRaisesRegex(ValueError, "2048"):
                self.launch(engine, ["--strict-vram", "--cache-ram-mib", str(cap)])
        with self.assertRaisesRegex(ValueError, "8192"):
            self.launch(c.api.config.NATIVE88, ["--cache-ram-mib","4096","--cache-reserve-mib","8191"])
        self.qwen()
        with self.assertRaisesRegex(ValueError, "2048"):
            self.launch(c.api.config.NATIVE88, ["--strict-vram","--cache-ram-mib","4096","-c","8192"])
        self.assertFalse(self.started)

    def test_budget_evidence(self):
        for selected in (0,512,1024,2048,4096):
            lines = test_evidence73.run88(requested=4096,selected=selected)
            report = c.api.evaluate(lines,measure=True)
            self.assertEqual(report["verdict"],"pass",report["reasons"])
            self.assertTrue(field64.summarize(lines)["host82"]["budget_consistent"])
            if selected != 4096:
                with self.assertRaisesRegex(c.Stop, "budget_reduced"):
                    c.pair_budget(report, 4096)
            else:
                c.pair_budget(report, 4096)
            for key, value in (("generation",87),("profile","gufo-qwen4-q4"),("draft","dflash2")):
                self.assertIsNone(c.cache73.budget_key82(dict(report, **{key:value})))
        for old,new in (("G88","G87"), ("profile=gufo-nano","profile=gufo-qwen4-q4"),
                        ("draft=mtp","draft=dflash2"), ("4294967296","4294967295")):
            damaged = [line.replace(old,new) for line in lines]
            self.assertEqual(c.api.evaluate(damaged,measure=True)["verdict"],"fail")
            self.assertFalse(field64.summarize(damaged)["host82"]["budget_consistent"])

    def test_capacity_overflow(self):
        lines = test_evidence73.run88(requested=4096, selected=4096)
        overflow = (1 << 64) - (4 << 30)
        changed = [s.replace("host_bytes=0", "host_bytes=" + str(overflow))
                   if "event=capacity_plan" in s else s for s in lines]
        self.assertIn("capacity_plan", c.api.evaluate(changed, measure=True)["reasons"])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1].isdigit():
        simulate(int(sys.argv[1]), int(sys.argv[2]))
    else:
        unittest.main()
