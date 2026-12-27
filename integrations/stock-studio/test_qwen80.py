"""Simulate the device and weights, retaining the two local HTTP hops and process lifetime."""
from contextlib import redirect_stdout
import http.server
from io import StringIO
import json
import os
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import bridge
import gufo_model
import memory_watch
import probe70 as api
import qwen80
from test_g66 import Launch as _Launch
from test_probe70 import free_port
from test_thinking80 import answer
from vision_fixture import write_projector

PLAN = ("event=capacity_plan profile=qwen result=allow weight_bytes=12 buffer_bytes=3 "
        "state_bytes=2 growth_bytes=5 host_bytes=11 error_bytes=1073741824 gpu_bytes=1073741849 later_bytes=3")


def serve(port, scenario):
    assert not os.environ.get("OWNGUFO_PREFILL80") and not os.environ.get("GPU_MAX_HW_QUEUES")
    assert os.environ["OWNGUFO_FIELD_TEST"] == "1"
    print("G80 event=memory_preflight result=pass reason=within_estimate")
    print("G80 engine=OwnGufo-G80-4da5cd87 sha256=" + "a"*16 +
          " profile=gufo-qwen4-q4 native scheduler/KV/template, draft=mtp, vision=on, context=8192")
    print("event=strict_vram phase=capacity_plan result=allow bytes=1073741849")
    print(PLAN)
    print("event=qwen_plan result=allow gpu_bytes=1073741849 host_bytes=11")
    print("G80 event=slot_contract speculative=1")
    print("G80 event=engine_contract context=8192 slots=1 vision=1")
    print("G80 event=hip_module status=verified sha256="+"a"*64)
    proc = SimpleNamespace(pid=os.getpid(),poll=lambda:None)
    watch = memory_watch._Watch(proc,bridge.note,strict=True)
    calls = []

    def sample(phase):
        watch.record(phase, (10000, 12000, 25, 30, 50000, 612 if scenario=="growth" and calls else 100),
                     time.monotonic())

    class Peer(http.server.BaseHTTPRequestHandler):
        def log_message(self,*_):
            pass

        def do_POST(self):
            assert self.path == "/v1/responses" and "Authorization" not in self.headers
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            assert json.loads(raw)["reasoning"]["effort"] == "high"
            calls.append(1)
            sample("chat")
            result = answer(raw,129 if scenario=="overrun" and len(calls)==2 else None)
            if scenario == "wrong" and len(calls) == 1:
                result["output"][-1]["content"][0]["text"] = "PRIVATE"
            data = json.dumps(result).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    args = SimpleNamespace(port=port,ctx_size=8192,reasoning_budget=None,chat_template_kwargs={"enable_thinking":True})
    with http.server.HTTPServer(("127.0.0.1",0),Peer) as native, bridge.StudioServer(args,os.environ["LLAMA_API_KEY"]) as adapter:
        adapter.inner = native.server_port
        adapter.proc = proc
        adapter.watch = SimpleNamespace(admits=lambda:True,phase=lambda _:None)
        adapter.live.set()
        sample("ready")
        for host in (native,adapter):
            threading.Thread(target=host.serve_forever,args=(.01,),daemon=True).start()
        assert input() == "field-stop"
        adapter.drain_post()
        assert len(calls) == 8
        print("G80 event=field_stopped")
        sample("idle")
        watch.emit("idle",watch.extrema,summary=True)
        adapter.shutdown()
        native.shutdown()


class TestQwen(unittest.TestCase):
    setUp = _Launch.setUp

    def test_controller_loopback(self):
        for scenario, expected in (("normal",None), ("wrong","thinking_quality"), ("growth","shared_growth"),
                                   ("overrun","thinking_budget_unverified")):
            report = {"experiment":{}, "engine":"a"*64, "draft":"mtp"}
            port = free_port()
            cmd = [sys.executable,"-B","-u",Path(__file__).resolve(),str(port),scenario]
            with self.subTest(scenario=scenario), patch.object(api,"ADAPTER",self.root), \
                 patch.dict(os.environ, {"OWNGUFO_PREFILL80":"0","GPU_MAX_HW_QUEUES":"2"}):
                try:
                    qwen80.run(api,cmd,port,report,idle=.05)
                except api.Stop as exc:
                    self.assertEqual(str(exc),expected)
                    if scenario == "overrun":
                        self.assertEqual(report["experiment"]["status"],"budget_unverified")
                        self.assertEqual(report["memory"]["samples"],10)
                        self.assertNotIn("reasoning_saved", report["experiment"])
                else:
                    self.assertIsNone(expected)
                    self.assertEqual(report["experiment"]["status"],"cap_observed")
                    self.assertEqual(report["memory"]["samples"],10)
                for secret in ("PRIVATE","DO_NOT_LOG","reasoning_budget_tokens","Authorization"):
                    self.assertNotIn(secret,json.dumps(report))

    def test_q4_launcher_with_user_cancel_and_bad_model(self):
        with patch.object(api,"ADAPTER",self.root), patch.object(api,"os",SimpleNamespace(name="nt")), \
                patch.object(api.config,"engine_home"),patch.object(api.config,"identity",return_value=(api.config.NATIVE80,"a"*64)), \
                patch.object(sys,"argv",["probe","--qwen-budget"]),patch("builtins.input",return_value="nein"), \
                patch.object(api,"select_model") as select,patch.object(qwen80,"run") as run,redirect_stdout(StringIO()):
            (self.root/"llama-server.exe").touch()
            self.assertEqual(api.main(),0)
            select.assert_not_called()
            run.assert_not_called()
        with self.assertRaisesRegex(api.Stop,"qwen_q4_only"):
            qwen80.launch(api,self.root/gufo_model.MODEL,"a"*64)
        profile = next(p for p in gufo_model.PROFILES if p.name=="gufo-qwen4-q4")
        for n in (profile.first,profile.first.replace("00001-","00002-"),profile.dflash):
            (self.root/n).write_bytes(b"GGUF")
        write_projector(self.root/gufo_model.MMPROJ,nano=False)
        with patch.object(api,"ADAPTER",self.root),patch.object(qwen80,"run",side_effect=api.Stop("load_timeout")) as run:
            self.assertEqual(qwen80.launch(api,self.root/profile.first,"a"*64),1)
            argv = run.call_args.args[1]
            self.assertIn("--strict-vram",argv)
            self.assertEqual(argv[-4:], ["--cache-ram-mib","0","--reasoning","on"])
            path, = self.root.glob("Qwen4-G80-*.json")
            self.assertEqual(json.loads(path.read_text())["reason"],"load_timeout")

    def test_missing_or_mixed_evidence(self):
        for line in ("event=strict_vram phase=capacity_plan result=deny reason=host",
                     "event=strict_vram phase=pin result=device status=1",
                     PLAN.replace("1073741849","99"),PLAN.replace("qwen","nano"),"event=hip_module status=unknown",
                     "event=memory_stop", "event=qwen_plan result=allow gpu_bytes=1 host_bytes=11",
                     "event=engine_contract context=8192 slots=2 vision=1", "event=slot_contract speculative=0"):
            with self.subTest(line=line),self.assertRaises(api.Stop):
                qwen80.Evidence({}).observe(line)
        with self.assertRaisesRegex(api.Stop,"duplicate"):
            ev=qwen80.Evidence({})
            ev.observe("event=strict_vram phase=capacity_plan result=allow bytes=1073741849")
            ev.observe(PLAN)
            ev.observe(PLAN)
        with self.assertRaisesRegex(api.Stop,"qwen_evidence"):
            qwen80.Evidence({}).verify()


del _Launch
if __name__ == "__main__":
    serve(int(sys.argv[1]),sys.argv[2])
