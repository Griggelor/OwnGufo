"""Contract checks for interchangeable engines. No user files or models."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bridge as b
import gufo_model as g
from test_bridge import BODY
from vision_fixture import write_projector

class Contracts(unittest.TestCase):
    def test_split_and_legacy_are_mutually_exclusive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            adapter = root / "Adapter"
            legacy = adapter / "gufo"
            legacy.mkdir(parents=True)
            (legacy / "gufo.exe").touch()
            self.assertTrue(b.engine_home(adapter).samefile(legacy))
            sibling = root / "gufo"
            sibling.mkdir()
            (sibling / "gufo.exe").touch()
            with self.assertRaisesRegex(ValueError, "multiple"):
                b.engine_home(adapter)
            (legacy / "gufo.exe").unlink()
            self.assertTrue(b.engine_home(adapter).samefile(sibling))
            (sibling / "gufo.exe").unlink()
            with self.assertRaisesRegex(ValueError, "gufo.exe"):
                b.engine_home(adapter)

    def test_request_overrides_launch_for_all_chat_routes(self):
        base = {"reasoning_effort": "max", "preserve_thinking": False}
        for path in (b.CHAT, b.COUNT, "/apply-template"):
            req = dict(BODY, reasoning={"effort": "low"}, thinking_budget_tokens=0)
            out = json.loads(b.translate(path, b.encode(req), base))
            self.assertEqual(out["reasoning_effort"], "low")
            self.assertEqual(out["chat_template_kwargs"], {"preserve_thinking": False})
            self.assertEqual(out["thinking_budget_tokens"], 0)
            with self.assertRaises(ValueError):
                b.translate(path, b.encode(dict(req, reasoning_effort="high")), base)
        self.assertEqual(base["reasoning_effort"], "max")

    def test_props_stops_false_readiness(self):
        args = b.parse(["--port","5555","--alias","demo"])
        service = type("S", (), {"args": args})()
        row = dict(id="demo", context_length=262144, architecture={"input_modalities":["text","image"]})
        props = {"total_slots":1, "model_alias":"demo", "modalities":{"vision":True},
                 "default_generation_settings":{"n_ctx":262144}}
        for delta in [{"total_slots":2},{"total_slots":True},{"model_alias":"other"},
                      {"default_generation_settings":{"n_ctx":42}},{"modalities":{"vision":False}},{}]:
            with patch.object(b, "request_json", side_effect=[(200, {"status":"ready"}),
                    (200, {"data":[row]}), (200, dict(props, **delta))]):
                self.assertEqual(b.ready(service), not delta)

    def test_flash_protection_independent_of_alias(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            p=g.PROFILES[1]
            for i in range(1,5):
                (root / p.first.replace("00001", f"{i:05d}")).write_bytes(b"GGUF")
            write_projector(root/g.MMPROJ,nano=False)
            (root/p.dflash).write_bytes(b"GGUF")
            (root/"gufo.exe").touch()
            for extra in [[], ["--direct"], ["--allow-flash-next"], ["--direct", "--allow-flash-next"]]:
                argv = ["--model", str(root/p.first), "--alias", "nano", "--port", "5010", *extra]
                with patch.object(b,"child") as proc, self.assertRaisesRegex(ValueError, "Flash Next"):
                    b.main(argv, root)
                proc.assert_not_called()
                with patch.object(b,"child") as proc:
                    self.assertEqual(b.main(argv+["--memory-plan"],root), 0)
                    proc.assert_not_called()

    def test_native_extension_cannot_silently_degrade(self):
        service = type("S", (), {"args":type("A",(),{"prepared_ids": True})(), "rendered":b.PreparedPrompts()})()
        with patch.object(b,"request_json", return_value=(200, {"prompt":"img"})) as api:
            with self.assertRaises(KeyError):
                b.template_result(service, b"{}")
            api.assert_called_once_with(service,"/apply-template?studio_tokens=1",b"{}",180,b.LIMIT)
        with patch.object(b,"request_json", return_value=(200, {"prompt":"img","tokens":[5,8]})):
            self.assertEqual(b.template_result(service,b"{}"),(200,{"prompt":"img"}))
            self.assertEqual(service.rendered.take({"content":"img","add_special":True}),{"tokens":[5,8]})

    def test_cache_size_units_and_off(self):
        from adapter_config import memory_options
        for profile in (g.PROFILES[0],g.PROFILES[1]):
            parts=type("P",(),{"profile":profile})()
            def flags(*args):
                return memory_options(b.parse(["--port","5555", *args]),parts)
            self.assertEqual(flags("--cache-ram-mib","0","--cache-reserve-mib","8192"),
                             ["--cache-ram-bytes","off","--cache-ram-reserve-bytes",str(8<<30)])
            self.assertEqual(flags(), [] if profile is g.PROFILES[0] else
                             ["--cache-ram-bytes",str(2<<30),"--cache-ram-reserve-bytes",str(8<<30)])
            for opt in ("--cache-ram-mib","--cache-reserve-mib"):
                with self.assertRaises(ValueError):
                    flags(opt, "-1")

    def test_reasoning_budget_and_controls(self):
        args=b.parse(["--port","1234","--reasoning","on","--reasoning-effort","max","--reasoning-budget","1024"])
        defaults=args.chat_template_kwargs
        self.assertEqual(defaults, {"enable_thinking":True,"reasoning_effort":"max"})
        for path in (b.CHAT, b.COUNT, "/apply-template"):
            for budget in (0,-1,2050):
                data=json.loads(b.translate(path, b.encode(dict(BODY,thinking_budget_tokens=budget)),defaults,1024))
                self.assertEqual(data["thinking_budget_tokens"],budget)
                self.assertNotIn("reasoning_budget_tokens",data)
            self.assertEqual(json.loads(b.translate(path,b"{}",defaults,1024))["reasoning_budget_tokens"],1024)
        for path in ("/v1/responses", "/v1/responses/input_tokens"):
            self.assertEqual(json.loads(b.translate(path,b"{}",defaults,1024)),
                             {"reasoning":{"effort":"max"},"reasoning_budget_tokens":1024})
            self.assertEqual(json.loads(b.translate(path,b'{"reasoning":{"effort":"none"}}',defaults)),
                             {"reasoning":{"effort":"none"}})
        for opts in (["--reasoning-budget","-2"],["--reasoning","on","--reasoning-effort","none"],
                     ["--reasoning-effort","high","--chat-template-kwargs",'{"reasoning_effort":"low"}']):
            with self.assertRaises(ValueError):
                b.parse(["--port","5010", *opts])

    def test_no_private_content_in_diagnostics(self):
        from adapter_config import request_settings, safe_build
        self.assertEqual(safe_build({"build_info":"gufo 0.45.0 private"}),"0.45.0")
        s=request_settings({"messages":["private"],"top_p":"private","reasoning_effort":"private",
                            "min_p":0.005,"seed":12345}, {"temperature":1.0})
        self.assertNotIn("private",s)
        self.assertNotIn("12345",s)
        self.assertIn("min_p=0.005@request",s)
        self.assertIn("temperature=1.0@props",s)

    def test_standalone_render_probe_does_not_count(self):
        service = type("S", (), {"args":type("A",(),{"prepared_ids": False})()})()
        with patch.object(b,"request_json", return_value=(200, {"prompt":"img"})) as api:
            self.assertEqual(b.template_result(service,b"{}"),(200,{"prompt":"img"}))
            api.assert_called_once_with(service,"/apply-template",b"{}",180,b.LIMIT)

    def test_invalid_or_expired_counts(self):
        import hashlib
        pair=(hashlib.sha256(b"img").digest(),b"{}",float("inf"))
        req={"content":"img","add_special":True}
        for bad in (True, None, "5", 0,-1,1048577):
            with patch.object(b,"request_json",return_value=(200,{"input_tokens":bad})), self.assertRaises(ValueError):
                b.Handler.paired_count(type("H",(),{"server":None})(),pair,req)
        self.assertIsNone(b.Handler.paired_count(None,(*pair[:2],0),req))

    def test_native_loader_policy(self):
        for opt,val in (("--lazy-mode","off"),("--load-mode","none"),("-lzm","on"),("--load-mode","mmap")):
            args=["--port","5555",opt,val]
            with self.assertRaisesRegex(ValueError,"Gufo"):
                b.parse(args)
            self.assertTrue(b.parse([*args,"--gufo-native-loading"]).gufo_native_loading)
        with self.assertRaises(ValueError):
            b.parse(["--port","5555","--lazy-mode","on","--lazy-mode","auto"])
        self.assertEqual(b.parse(["--port","5555","--load-mode","auto"]).load_mode,["auto"])
        with self.assertRaises(ValueError) as error:
            b.parse(["--port","5555","--load-mode","private"])
        self.assertNotIn("private",str(error.exception))

    def test_real_engine_identity_used_for_launch(self):
        out=[]
        for label in ("OwnGufo-G64","Gufo-v0.45.0","external"):
            with tempfile.TemporaryDirectory() as td:
                root=Path(td)
                for name in (g.MODEL,g.SECOND,g.MTP):
                    (root/name).write_bytes(b"GGUF")
                write_projector(root/g.MMPROJ)
                (root/"gufo.exe").touch()
                def start(args,key,build,env,home):
                    out.append((args.prepared_ids,build(5556)))
                    return 0
                with patch.object(b,"identity",return_value=(label,"0"*64)), patch.object(b,"get_key",return_value="key"), patch.object(b,"run_studio",side_effect=start):
                    b.main(["--port","5555","-m",str(root/g.MODEL),"--cache-ram-mib","2048"],root)
        self.assertEqual([x[0] for x in out],[True,False,False])
        self.assertEqual(["--no-download" in x[1] for x in out],[False,True,False])
        for _,cmd in out:
            self.assertEqual(cmd[cmd.index("--cache-ram-bytes")+1],str(2<<30))
            self.assertEqual(cmd[cmd.index("--sessions")+1],"1")
