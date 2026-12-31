"""Portable comparisons with fake full packages, real copies and a bounded child."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import adapter_config as config
import hip79 as hip
import win_guard


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class Modules(unittest.TestCase):
    def test_selected_file_and_pin(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            dll = home / hip.DLL
            other = home / "other" / hip.DLL
            other.parent.mkdir()
            for item in (dll, other):
                item.write_bytes(b"runtime")
            pin = home / "hip71.sha256"
            pin.write_text(digest(b"runtime"))
            proc = Mock()
            proc.poll.return_value = None
            with patch.object(hip, "__file__", str(home / "hip79.py")), patch.object(hip, "_modules") as modules:
                for files, status in (([], "missing"), ([other], "mismatch"), ([dll, other], "multiple"),
                                      ([home / "kernel32.dll", dll], "verified")):
                    modules.return_value = files
                    result = hip.loaded(proc, home)
                    self.assertEqual(result["status"], status)
                    self.assertEqual(result["match"], status == "verified")
                    self.assertNotIn(temp, str(result))
                self.assertEqual(result["sha256"], digest(b"runtime"))
                pin.write_text(digest(b"changed"))
                self.assertEqual(hip.loaded(proc, home)["status"], "mismatch")
                modules.side_effect = OSError("private")
                self.assertEqual(hip.loaded(proc, home), dict(status="unavailable", match=False, sha256=""))
                proc.poll.return_value = 0
                self.assertFalse(hip.loaded(proc, home)["match"])

    @unittest.skipUnless(os.name == "nt", "Win32 process handle required")
    def test_windows_module_list(self):
        with subprocess.Popen([sys.executable, "-u", "-c", "print('ready');input()"],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            try:
                self.assertEqual(proc.stdout.readline().strip(), b"ready")
                paths = list(hip._modules(proc))
                self.assertTrue(any(p.samefile(sys.executable) for p in paths))
                self.assertIn("kernel32.dll", {p.name.lower() for p in paths})
                # Exercise the entire path-to-file check on a real mapped
                # Windows module. The runner needs neither HIP nor a model.
                home = Path(os.environ["SystemRoot"]) / "System32"
                with tempfile.TemporaryDirectory() as tmp, patch.object(hip, "DLL", "kernel32.dll"), \
                        patch.object(hip, "__file__", str(Path(tmp) / "hip79.py")):
                    pin = Path(tmp) / "hip71.sha256"
                    expected = digest((home / "kernel32.dll").read_bytes())
                    pin.write_text(expected, encoding="ascii")
                    self.assertEqual(hip.loaded(proc, home), dict(status="verified", match=True, sha256=expected))
                    pin.write_text("0"*64, encoding="ascii")
                    self.assertEqual(hip.loaded(proc, home)["status"], "mismatch")
            finally:
                proc.kill()
                proc.wait(timeout=5)


class Package(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name) / "Package with spaces"
        self.adapter = self.root / "Adapter"
        self.model = Path(work.name) / "private-model.gguf"
        self.model.write_bytes(b"synthetic")
        native = b"|".join(config.STRICT87)
        files = {hip.DEFAULT: b"current", hip.REFERENCE: b"reference", hip.ENGINE: native,
                 "Adapter/runtime/native68.sha256": digest(native).encode(),
                 "Adapter/runtime/native87.index": config.marker_offsets(native, 87).encode(),
                 "Adapter/runtime/adapter_config.py": b"test",
                 hip.PIN: digest(b"current").encode(), "Adapter/llama-server.exe": b"adapter",
                 "Adapter/runtime/python.exe": b"test", "Adapter/runtime/probe70.py": b"test",
                 "Adapter/runtime/hip79.py": b"test", "gufo/other/library.dll": b"fixed"}
        for name, blob in files.items():
            dest = self.root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(blob)
        self.info = dict(adapter="G87", native_generation=87, sha256={k: digest(v) for k, v in files.items()},
                         hip_runtime_sha256=digest(b"current"), hip_reference_sha256=digest(b"reference"),
                         engine_exe_sha256=digest(native))
        self.enterContext(patch.object(config, "__file__", str(self.adapter / "runtime/adapter_config.py")))
        self.manifest()
        (self.adapter / "Nano-G87-20261111-101010-0123456789ab.json").write_text("private")
        (self.adapter / "other.dll").write_bytes(b"unbound")
        self.before = snapshot(self.root)
        self.folders = []

    def manifest(self):
        (self.root / "manifest.json").write_text(json.dumps(self.info))

    def observe(self, folder, model):
        self.assertEqual(model, self.model)
        self.assertFalse(any(previous.exists() for previous in self.folders))
        self.folders.append(folder)
        n = len(self.folders)
        expected = b"reference" if n in (1, 4) else b"current"
        self.assertEqual(snapshot(folder), {k: (expected if k == hip.DEFAULT else digest(expected).encode()
                                               if k == hip.PIN else self.before[k]) for k in self.info["sha256"]})
        self.assertFalse((folder / hip.ENGINE).samefile(self.root / hip.ENGINE))
        start = 100000 * n
        info = dict(id=f"{n:024x}", unchanged=True, scheme="balanced", scheme_end="balanced",
                    started_ms=start, ended_ms=start+75000, model_stat="7"*64, engine=self.info["engine_exe_sha256"])
        request = dict(step="copy", finish="stop", cache="miss", cached_tokens=0, input_tokens=42,
                       prompt_tokens=42, prefill_tokens=42, generated_tokens=14, ttft_ms=135.2,
                       client_ms=400+n*n, prefill_ms=83.612, decode_ms=252.25, prefill_tps=502.3, decode_tps=55.5,
                       mtp_first_dispatch=["top"], draft_proposed=20, draft_accepted=8, draft_rounds=6,
                       draft_sources={"tree": dict(rounds=5, proposed=17, accepted=6),
                                      "lookup": dict(rounds=1, proposed=3, accepted=2)})
        return dict(verdict="pass", reasons=[], private="private", generation=87,
                    capacity_plan={"host_bytes":23}, cache_budget82=self.budget(23),
                    adapter_revision=config.ADAPTER_REVISION, fast81=1, filter80={"enabled":1}, copy_digest="4"*64, loaded_hip_sha256=digest(expected),
                    run_info=info, requests=[request], chats=1, plus=False, capacity_check=True,
                    mtp_sources=["top"], draft_proposed=20, draft_rounds=6,
                    hip_runtime_verified=True, idle_ms=65000, requested_context=8192, context=8192,
                    temperature=0, reasoning_budget_tokens=0, initial_shared_mib=100,
                    phases={}, load=dict(speculative="mtp", sessions=1, context_tokens=8192,
                                         draft_limit=3, elapsed_ms=9281),
                    max_gpu_shared_mib=480, max_gpu_dedicated_mib=65000, min_ram_free_mib=9500, min_commit_free_mib=10000)

    @staticmethod
    def budget(host):
        return dict(requested_mib=2048, selected_mib=1024, floor_mib=8192, startup_mib=512,
                    working_mib=3072, reason="pressure", plan_bytes=1<<30, checkpoint_bytes=1<<30,
                    admission_bytes=1<<30, host_bytes=(1<<30)+host, budget_bytes=1<<30, margin_mib=512,
                    capacity_bytes=1<<30, disk_capacity_bytes=0, disk_backing_bytes=0, ram_cache="on")

    def test_budget_change_blocks_runtime_deltas(self):
        def pressure(folder, model):
            run = self.observe(folder, model)
            if len(self.folders) == 2:
                run["cache_budget82"]["budget_bytes"] -= 4096
                run["cache_budget82"]["capacity_bytes"] -= 4096
            return run
        data, n = self.simulate(pressure)
        self.assertEqual((n, data["verdict"]), (2, "fail"))
        self.assertNotIn("paired_deltas", data)
        self.assertNotIn("medians", data)

    def simulate(self, effect, fingerprints=None):
        with patch.object(hip, "_model_stat", return_value="7"*64, side_effect=fingerprints), \
                patch.object(hip, "_short", side_effect=effect) as short, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            code = hip.series(self.root, self.model, "7"*64)
        self.assertNotIn("private", output.getvalue())
        self.assertFalse(any(folder.exists() for folder in self.folders))
        report, = self.adapter.glob("Nano-G87-ROCm-*.json")
        data = json.loads(report.read_bytes())
        self.assertNotIn("private", report.read_text())
        self.assertEqual(code, int(data["verdict"] != "pass"))
        return data, short.call_count

    def test_abba(self):
        data, count = self.simulate(self.observe)
        self.assertEqual(count, 4)
        self.assertEqual(data["verdict"], "pass")
        self.assertEqual((data["generation"], data["adapter_revision"]), (87, config.ADAPTER_REVISION))
        self.assertTrue(all(r["fast81"] == 1 for r in data["runs"]))
        self.assertEqual([r["variant"] for r in data["runs"]], list("ABBA"))
        self.assertEqual(data["medians"]["A"]["client_ms"], 408.5)
        self.assertEqual(data["medians"]["B"]["client_ms"], 406.5)
        self.assertTrue(data["power_scheme_known"])
        self.assertTrue(data["exact_copy_match"] and data["same_draft_counts"])
        self.assertEqual([x["client_ms"] for x in data["paired_deltas"]], [3, -7])
        self.assertEqual(data["runs"][0]["mtp_sources"], ["top"])
        self.assertEqual(data["runs"][0]["draft_sources"]["lookup"]["accepted"], 2)
        self.assertEqual({k:v for k,v in snapshot(self.root).items() if "Nano-G87-ROCm-" not in k}, self.before)

    def test_same_length_changed_text_stops_series(self):
        def changed(folder, model):
            data = self.observe(folder, model)
            if len(self.folders) == 2:
                data["copy_digest"] = "9"*64
            return data
        data, n = self.simulate(changed)
        self.assertEqual((n, data["reason"]), (2, "output_changed"))
        self.assertNotIn("medians", data)

    def test_driver_change_before_b_stops_series(self):
        with patch("driver79.version", side_effect=["32.0.1.1"]*3+["32.0.1.2"]):
            data, n = self.simulate(self.observe)
        self.assertEqual((n, data["reason"]), (1, "driver_changed"))

    def test_bad_client_time_stops_series(self):
        def too_fast(folder, model):
            data = self.observe(folder, model)
            data["requests"][0]["client_ms"] = .01
            return data
        data, count = self.simulate(too_fast)
        self.assertEqual((count, data["reason"], data["runs"]), (1, "timing", []))

    def custom_child(self, folder, model):
        data = self.observe(folder, model)
        token = f"custom-{len(self.folders):024x}"
        data["run_info"].update(scheme=token, scheme_end=token)
        return data

    def test_custom_hip_scheme_uses_controller_scope(self):
        outer = "custom-" + "c"*24
        with patch("pairs72.power", return_value=outer) as query:
            data, count = self.simulate(self.custom_child)
        self.assertEqual((count, data["verdict"], query.call_count), (4, "pass", 8))
        self.assertEqual({row["power"] for row in data["runs"]}, {outer})

    def test_custom_hip_scheme_changes_reject_comparison(self):
        with patch("pairs72.power", side_effect=["custom-"+"a"*24,"custom-"+"b"*24]):
            data, count = self.simulate(self.custom_child)
        self.assertEqual((count, data["reason"]), (1, "conditions_changed"))
        self.assertNotIn("paired_deltas", data)

    def test_unknown_scheme_stays_exploratory(self):
        def unknown(folder, model):
            data = self.observe(folder, model)
            data["run_info"].update(scheme="unknown", scheme_end="unknown")
            return data
        data, count = self.simulate(unknown)
        self.assertEqual((count, data["comparison"], data["power_scheme_known"]), (4, "exploratory", False))

    def test_native_report_contract(self):
        import copy
        import field70
        from test_evidence73 import run87

        # Production order: bridge logs the module just after ready() has
        # emitted engine_contract. The HTTP probe then adds client timings.
        lines = run87()
        i = next(i for i, line in enumerate(lines) if "event=hip_module" in line)
        lines[i], lines[i+1] = lines[i+1], lines[i]
        base = field70.evaluate(lines, measure=True)
        base["cache_budget82"] = self.budget(base["capacity_plan"]["host_bytes"])
        base.update(adapter_revision=config.ADAPTER_REVISION, plus=False, copy_digest="5"*64, requested_context=8192, temperature=0, reasoning_budget_tokens=0,
                    run_info=dict(id="1"*24, started_ms=1000, ended_ms=76000, scheme="balanced",
                                  scheme_end="balanced", unchanged=True, engine="a"*64, model_stat="b"*64))
        base["requests"][0].update(step="copy", client_ms=400, prefill_ms=83.612, decode_ms=252.25)
        def extract(data):
            return hip._extract(data, "a"*64, "a"*64, "A", "b"*64)
        self.assertEqual(extract(base)["draft_rounds"], 6)
        for field, value in (("mtp_first_dispatch", []), ("mtp_first_dispatch", ["lanes"]),
                             ("draft_rounds", 0), ("draft_proposed", 0), ("draft_accepted", 21),
                             ("draft_sources", {"lookup": dict(rounds=6, proposed=20, accepted=8)})):
            with self.subTest(field=field, value=value):
                data = copy.deepcopy(base)
                data["requests"][0][field] = value
                with self.assertRaisesRegex(hip.Invalid, "mtp_activity"):
                    extract(data)
        for field, value in (("mtp_sources", ["top", "top"]), ("draft_rounds", 7), ("draft_proposed", 19)):
            with self.subTest(field=field):
                with self.assertRaisesRegex(hip.Invalid, "mtp_activity"):
                    extract(dict(base, **{field: value}))
        row = base["requests"][0]
        row.update(ttft_ms=400.0, client_ms=399.950)
        extract(base)
        row["client_ms"] = 399.949
        with self.assertRaisesRegex(hip.Invalid, "timing"):
            extract(base)
        row["client_ms"] = 400
        base["run_info"]["ended_ms"] -= 5000
        with self.assertRaisesRegex(hip.Invalid, "timing"):
            extract(base)

    def test_wrong_package_generation_stops_before_child(self):
        for key, value in (("adapter","G80"), ("native_generation",80), ("native_generation",87.0)):
            with self.subTest(key=key), patch.dict(self.info, {key:value}):
                self.manifest()
                self.assertRaisesRegex(hip.Invalid, "generation", hip._manifest, self.root)
        self.manifest()
        (self.adapter / "runtime/native87.index").unlink()
        data, count = self.simulate(self.observe)
        self.assertEqual((count, data["verdict"]), (0, "fail"))

    def test_reject_stale_report_and_control_modes(self):
        for key, value in (("generation",80), ("generation",87.0), ("adapter_revision","G80R2"),
                           ("fast81",0), ("fast81",True), ("fast81",None), ("cache_budget82",{}),
                           ("filter80",{"enabled":0}), ("q8_dispatch80",{"split":0})):
            with self.subTest(key=key):
                self.folders.clear()
                def changed(folder, model):
                    return dict(self.observe(folder, model), **{key:value})
                data, count = self.simulate(changed)
                self.assertEqual((count, data["runs"], data["verdict"]), (1, [], "fail"))
                self.assertNotIn("medians", data)
                next(self.adapter.glob("Nano-G87-ROCm-*.json")).unlink()

    def test_tampered_copy_never_starts(self):
        (self.root / hip.REFERENCE).write_bytes(b"unbound")
        data, count = self.simulate(self.observe)
        self.assertEqual((count, data["reason"]), (0, "package_hash"))

    def test_manifest_aliases_and_binding(self):
        for name in ("../outside", "C:/file", "//other", "gufo/x:ads", "gufo/CON", "gufo/Gufo.exe",
                     "gufo/./other", "gufo\\..\\x"):
            with self.subTest(name=name):
                self.info["sha256"][name] = "0"*64
                self.manifest()
                with self.assertRaisesRegex(hip.Invalid, "package_path"):
                    hip._manifest(self.root)
                del self.info["sha256"][name]
        self.info["hip_reference_sha256"] = "0"*64
        self.manifest()
        data, count = self.simulate(self.observe)
        self.assertEqual((count, data["reason"]), (0, "binding"))

    def test_changed_loaded_module(self):
        def changed(folder, model):
            data = self.observe(folder, model)
            if len(self.folders) == 2:
                data["loaded_hip_sha256"] = digest(b"reference")
            return data
        data, count = self.simulate(changed)
        self.assertEqual((count, data["reason"], len(data["runs"])), (2, "loaded_module", 1))

    def test_no_second_start_after_model_change(self):
        data, count = self.simulate(self.observe, ["7"*64, "9"*64])
        self.assertEqual((count, data["reason"], len(data["runs"])), (1, "model_changed", 1))

    def test_stop_on_drift(self):
        def changed(folder, model):
            data = self.observe(folder, model)
            data["peak_since_ready_mib"] = 612
            return data
        data, count = self.simulate(changed)
        self.assertEqual((count, data["reason"]), (1, "shared_growth"))

    def test_repeated_id(self):
        def changed(folder, model):
            data = self.observe(folder, model)
            data["run_info"]["id"] = "0"*24
            return data
        data, count = self.simulate(changed)
        self.assertEqual((count, data["reason"]), (2, "duplicate_or_overlap"))
        self.assertNotIn("medians", data)

    def test_early_failure_does_not_blame_hip(self):
        from field70 import evaluate
        from test_evidence73 import run87
        lines = run87()
        pos = next(i for i,s in enumerate(lines) if "event=capacity_plan" in s)
        report = evaluate(lines[:pos]+["event=capacity_plan profile=nano result=deny reason=device"], measure=True)
        self.assertIn("loaded_hip", report["reasons"])
        self.assertEqual(hip._diagnosis(report), "probe_capacity_plan_device")
        self.assertEqual(hip._diagnosis(dict(reasons=["loaded_hip","load_timeout"])), "probe_load_timeout")
        report = evaluate([s.replace("status=verified","status=mismatch") for s in lines], measure=True)
        self.assertEqual(hip._diagnosis(dict(report, reasons=["loaded_hip","startup"])), "probe_loaded_hip")
        report["stop_details"] = {"event":"memory_stop", "reason":"PRIVATE"}
        self.assertEqual(hip._diagnosis(report), "probe_memory_stop")

    def test_no_result_after_timeout(self):
        data, count = self.simulate(subprocess.TimeoutExpired("private", 630))
        self.assertEqual((count, data["reason"], data["runs"]), (1, "timeout", []))

    def test_reread_only_single_new_short_report(self):
        runtime = self.adapter / "runtime"
        (runtime / "probe70.py").write_text("""
import json,sys,os
assert not any(k.upper().startswith(("GUFO_", "LLAMA_", "OWNGUFO_")) for k in os.environ)
assert "GPU_MAX_HW_QUEUES" not in os.environ
assert sys.argv[1] == '--model'
with open('Nano-G87-20261227-000000-0123456789ab.json', 'x') as out:
    json.dump({'verdict':'pass'}, out)
""")
        original = win_guard.child

        @contextlib.contextmanager
        def replaced(argv, cwd, env):
            self.assertEqual(argv, [runtime / "python.exe", "-I", "-B", "-u", runtime / "probe70.py",
                                    "--model", self.model])
            with original([sys.executable, *argv[1:]], env=env, cwd=cwd) as proc:
                yield proc

        inherited = {"OWNGUFO_HOST_CONTROL81":"original", "OWNGUFO_BASE81":"1", "owngufo_filter_control80":"single", "GPU_MAX_HW_QUEUES":"2",
                     "LLAMA_API_KEY":"private", "GUFO_PRIVATE":"private"}
        with patch.object(win_guard, "child", replaced), patch.dict(os.environ, inherited):
            with self.assertRaisesRegex(hip.Invalid, "old_report"):
                hip._short(self.root, self.model)
            (self.adapter / "Nano-G87-20261111-101010-0123456789ab.json").unlink()
            self.assertEqual(hip._short(self.root, self.model), {"verdict": "pass"})
            self.assertEqual(os.environ["OWNGUFO_BASE81"], "1")
            (self.adapter / "Nano-G87-20261227-000000-0123456789ab.json").unlink()
            (runtime / "probe70.py").write_text("""
import json
with open('Nano-G87-20261227-000000-0123456789ab.json', 'x') as out:
    json.dump({'verdict':'fail','reasons':['private', 'loaded_hip']}, out)
raise SystemExit(1)
""")
            with self.assertRaisesRegex(hip.Invalid, "^probe_loaded_hip$"):
                hip._short(self.root, self.model)
