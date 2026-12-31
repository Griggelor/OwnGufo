"""Use the real Studio HTTP adapter and process reader with a deterministic fake engine."""
import copy
import http.server
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import bridge
import qwen88 as q


def state(context=8192, profile=q.PROFILES[1]):
    return dict(profile=profile, draft="dflash2", engine="a"*64, hip_runtime_sha256="b"*64,
                context=context, rows=[], controls=[], encoded_batches=0)


def response(profile, answer, prompt=65, thought="PRIVATE", cached=0):
    return dict(object="chat.completion", model=profile, cache_persist=False,
                choices=[dict(index=0, finish_reason="stop",
                              message=dict(role="assistant", content=answer, reasoning_content=thought))],
                usage=dict(prompt_tokens=prompt, completion_tokens=40, total_tokens=prompt+40,
                           cached_tokens=cached, prompt_tokens_details=dict(cached_tokens=cached),
                           completion_tokens_details=dict(reasoning_tokens=10 if thought else 0),
                           draft_tokens=38, draft_tokens_accepted=18,
                           gufo=dict(draft_rounds=22, prefill_tokens=prompt-cached, cache_disk_hit=False,
                                     cache_hit=bool(cached), ttft_ms=33, decode_ms=670, prefill_ms=23)))


def serve(port, context):
    profile = q.PROFILES[1]
    print("G88 event=memory_preflight result=pass reason=within_estimate")
    print("G88 event=qwen_budget82 requested_mib=0 selected_mib=0 floor_mib=8192 offline=0")
    print(f"G88 event=memory_plan profile={profile} slots=1 draft=dflash2 context={context} "
          "checkpoint_bytes=off reserve_bytes=8589934592")
    print("event=qwen_head85 target=bf16 draft=q8_0")
    print("G88 engine=" + q.api.config.NATIVE88 + " sha256=" + "a"*16 +
          f" profile={profile} native scheduler/KV/template, draft=dflash2, vision=on, context={context}")
    print("event=strict_vram phase=capacity_plan result=allow bytes=1073741849")
    print("event=capacity_plan profile=qwen result=allow weight_bytes=12 buffer_bytes=3 "
          "state_bytes=2 growth_bytes=5 host_bytes=11 error_bytes=1073741824 gpu_bytes=1073741849 later_bytes=3")
    print("event=qwen_plan result=allow gpu_bytes=1073741849 host_bytes=11")
    print("event=qwen_dflash82 state_bytes=200 heap_bytes=256")
    print("schema=component-cache-v1 event=configured capacity_bytes=0 ram_cache=off "
          "disk_capacity_bytes=0 disk_backing_bytes=0")
    print("G88 event=slot_contract speculative=1")
    print(f"G88 event=engine_contract context={context} slots=1 vision=1")
    print("G88 event=hip_module status=verified sha256="+"b"*64)
    calls = []

    class Peer(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            assert "Authorization" not in self.headers
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            data = json.loads(raw)
            assert data["model"] == profile
            text = data["messages"][-1]["content"]
            long = context == 131072
            prompt = (100 + 10 * len(text.splitlines()[5:-2]) + len(text.split("Index: ")[1].splitlines()[0].split())
                      if isinstance(text,str) and text.startswith("Opening register") else 65)
            if self.path == "/v1/chat/completions/input_tokens":
                result = {"input_tokens": prompt}
            else:
                assert self.path == "/v1/chat/completions"
                if long:
                    answer = ("Über dem See steht ein Regenbogen.", q.api.long73.KEYS[0][1], "rot", "blau")[len(calls)]
                    thought = ""
                    if len(calls) == 2:
                        print("event=qwen_vision82 images=1 patches=12 padded=16")
                        assert text[0]["image_url"]["url"].startswith("data:image/png;base64,")
                    if len(calls) == 3:
                        assert data["messages"][1]["content"] == "rot"
                else:
                    assert data["seed"] == 88 and data["temperature"] == (0 if len(calls)<4 else .6)
                    answer = q.TASKS[len(calls)%4][2] or "Wasser verdunstet. Wolken entstehen. Regen fällt."
                    thought = "PRIVATE" + ("文" if len(calls)==3 else "")
                result = response(profile, answer, prompt, thought, 44 if long and len(calls)==3 else 0)
                calls.append(1)
            raw = json.dumps(result, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    args = SimpleNamespace(port=port,ctx_size=context,reasoning_budget=None,
                           chat_template_kwargs={"enable_thinking": context == 8192})
    with http.server.HTTPServer(("127.0.0.1",0),Peer) as native, bridge.StudioServer(
            args,os.environ["LLAMA_API_KEY"]) as adapter:
        adapter.inner = native.server_port
        adapter.proc = SimpleNamespace(pid=os.getpid(),poll=lambda:None)
        adapter.watch = SimpleNamespace(admits=lambda:True,phase=lambda _:None)
        adapter.live.set()
        print("G88 event=memory phase=ready gpu_shared_mib=100 peak_since_ready_mib=100")
        for host in (native,adapter):
            threading.Thread(target=host.serve_forever,args=(.01,),daemon=True).start()
        assert input() == "field-stop"
        adapter.drain_post()
        print("G88 event=field_stopped")
        print("G88 event=memory_summary samples=8 min_ram_free_mib=8192 min_commit_free_mib=8192 "
              "max_gpu_shared_mib=200 max_gpu_dedicated_mib=50000 peak_since_ready_mib=200")
        adapter.shutdown()
        native.shutdown()


class Test(unittest.TestCase):
    def test_non_bmp_quote_and_decoding(self):
        item = q.script("前"+"杭州"*2+"𠀀", True)
        self.assertEqual((item["han_total"], item["unrequested"], item["first"]), (6,4,0))
        self.assertEqual(q.script("杭州")["unrequested"],2)
        self.assertEqual(q.script("杭州",True)["unrequested"],0)
        self.assertEqual(q.script("Umlaute und ersetzen �")["replacement"],1)
        self.assertEqual(q.script(r"\u4e00")["escaped"],1)
        with self.assertRaisesRegex(q.Stop, "unicode_scalar"):
            q.script("\ud800")

    def test_bad_usage_and_channels(self):
        profile = q.PROFILES[0]
        for field, value in [("draft_tokens",True), ("cached_tokens",3),
                             ("draft_tokens_accepted",39), ("total_tokens",0)]:
            data = response(profile, "SECRET")
            data["usage"][field] = value
            with self.assertRaises(q.Stop):
                q.sample(data, profile, 8192, q.TASKS[0])
        data = response(profile,"SECRET")
        data["choices"][0]["message"]["reasoning"] = "PRIVATE"
        with self.assertRaises(q.Stop):
            q.sample(data,profile,8192,q.TASKS[0])
        with self.assertRaises(q.Stop):
            q.sample(response(profile,"SECRET"),q.PROFILES[1],8192,q.TASKS[0])

    def test_compare_profiles(self):
        def measured(profile):
            s = state(profile=profile)
            s.update(cache_off=True,bf16_target_q8_draft=True,field_stopped=True,loaded_hip_sha256="b"*64)
            for arm in q.ARMS:
                for t in q.TASKS:
                    ans = t[2] or "Wasser, Regen und Wolken."
                    if profile == q.PROFILES[0] and arm=="sample" and t[0]=="inventory":
                        ans += "甲"
                    row = q.sample(response(profile,ans),profile,8192,t)
                    s["rows"].append(dict(row,arm=arm))
                    s["controls"].append(arm)
            report = dict(generation=88,adapter_revision=q.api.config.ADAPTER_REVISION,kind="language",
                          profile=profile,revision=q.model85.REVISIONS[1],draft=s["draft"],context=8192,
                          fixture=q.fixture(),approved=False,verdict="measured",runs=[s],engine="a"*64,
                          hip_runtime_sha256="b"*64)
            report["signals"] = q.signals(report)
            return report
        with tempfile.TemporaryDirectory() as folder:
            a,b = Path(folder)/"A.json", Path(folder)/"B.json"
            left,right = map(measured,q.PROFILES)
            a.write_text(json.dumps(left))
            b.write_text(json.dumps(right))
            pair = q.compare(a,b)
            self.assertEqual(pair["changed"],["profile"])
            self.assertEqual(pair["left"]["sample"]["visible_han"],1)
            self.assertEqual(pair["right"]["sample"]["visible_han"],0)
            self.assertFalse(pair["approved"])
            self.assertNotIn("PRIVATE", json.dumps(left))
            for mutation in ("wrong_engine", "bad_metrics", "bad_fixture", "off", "order", "prompt"):
                source = copy.deepcopy(right)
                run = source["runs"][0]
                if mutation=="wrong_engine": source["engine"]="c"*64
                if mutation=="bad_metrics": run["rows"][4]["visible"]["unrequested"]=1
                if mutation=="bad_fixture": source["fixture"]="wrong"
                if mutation=="off": run["cache_off"]=False
                if mutation=="order": run["rows"].reverse()
                if mutation=="prompt": run["rows"][3]["prompt"]+=1
                b.write_text(json.dumps(source))
                with self.assertRaises(q.Stop):
                    q.compare(a,b)

    def test_preflight_guards(self):
        s = state(131072)
        bad = ["G88 event=engine_contract context=8192 slots=1 vision=1",
               "G88 event=qwen_budget82 selected_mib=0 floor_mib=8100 offline=0",
               "event=configured schema=component-cache-v1 ram_cache=on",
               "event=memory_stop", "event=qwen_dflash82 state_bytes=0 heap_bytes=1",
               "G88 event=chat_options temperature=1@request", "event=backing_grown"]
        for line in bad:
            with self.subTest(line=line), self.assertRaises(q.Stop):
                q.Evidence(s).observe(line)

    def test_no_escalation(self):
        q8 = SimpleNamespace(name=q.PROFILES[1])
        parts = SimpleNamespace(mode="dflash2",profile=SimpleNamespace(first="test_qwen88.py"),
                                model=Path(__file__),draft=Path(__file__),mmproj=Path(__file__))
        with patch.object(q,"binding",return_value=("a"*64,"b"*64)), \
             patch.object(q.api,"first_split",return_value=("secret",q8)), \
             patch.object(q.api,"resolve",return_value=parts), \
             patch.object(q.pairs72,"model_stat",return_value="fixed"), \
             patch.object(q.model85,"verify",return_value=q.model85.REVISIONS[0]), \
             patch.object(q,"run") as run:
            with self.assertRaisesRegex(q.Stop,"q8_revision"):
                q.launch("x",True)
            run.assert_not_called()
        def wrong(payload):
            return response(q.PROFILES[1],"falsch",thought="")
        count = unittest.mock.Mock()
        with self.assertRaisesRegex(q.Stop,"long_quality"):
            q.long_test(q.PROFILES[1],wrong,count,state(131072))
        count.assert_not_called()

    def test_explicit_mtp_and_strict_argv(self):
        import gufo_model as models
        from vision_fixture import write_projector
        profile = models.PROFILES[2]
        with tempfile.TemporaryDirectory(prefix="Qwen 88 ") as d:
            root = Path(d)
            for name in (profile.first,profile.first.replace("-00001-", "-00002-"),profile.dflash,profile.mtp):
                (root/name).write_bytes(b"GGUF")
            write_projector(root/models.MMPROJ,nano=False)
            with patch.object(q,"binding",return_value=("a"*64,"b"*64)), \
                 patch.object(q.api,"ADAPTER",root), \
                 patch.object(q.model85,"verify",return_value=q.model85.REVISIONS[1]), \
                 patch.object(q,"run",side_effect=q.Stop("fixture")) as run:
                with self.assertRaisesRegex(q.Stop, "fixture"):
                    q.launch(root/profile.first,False,str(root/profile.mtp))
                argv = run.call_args.args[0]
                args = bridge.parse(list(map(str,argv[1:])),require_model=True)
                self.assertEqual(args.ctx_size,8192)
                self.assertTrue(args.strict_vram)
                self.assertEqual(args.cache_ram_mib,0)
                self.assertEqual(Path(args.mtp_model),root/profile.mtp)
                self.assertEqual(Path(args.mmproj),root/models.MMPROJ)
                report, = root.glob("Qwen4-G88-*.json")
                self.assertNotIn(str(root),report.read_text())
                self.assertEqual(json.loads(report.read_text())["verdict"],"failed")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            out = subprocess.run([sys.executable,"-I","-B",str(ROOT/"qwen88.py"),"--check-install"],
                                 cwd=d, capture_output=True, timeout=20)
            self.assertEqual(out.returncode,0)
            self.assertEqual(list(Path(d).iterdir()),[])
        with self.assertRaises(q.Stop):
            q.main(["--check-install","--model","foo"])

    def test_loopback(self):
        for context, reload, n in [(8192,False,8),(131072,False,4),(131072,True,1)]:
            s = state(context)
            with socket.socket() as sock:
                sock.bind(("127.0.0.1",0))
                port = sock.getsockname()[1]
            q.run([sys.executable,"-B","-u",str(Path(__file__).resolve()),str(port),str(context)],port,s,reload)
            self.assertEqual(len(s["rows"]), n)
            self.assertTrue(all(r["target_met"] for r in s["rows"]))
            self.assertNotIn("PRIVATE", json.dumps(s))
            if n==8:
                self.assertEqual(s["rows"][3]["reasoning"]["unrequested"],1)
                self.assertEqual(s["rows"][3]["visible"]["unrequested"],0)
            elif n==4:
                self.assertEqual(s["rows"][1]["prompt"],128000)
                self.assertEqual(s["rows"][-1]["cached"],44)


if __name__ == "__main__":
    if len(sys.argv)==3 and sys.argv[1].isdigit():
        serve(int(sys.argv[1]), int(sys.argv[2]))
    else:
        unittest.main()
