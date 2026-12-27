import json
import unittest

from checks.field64 import summarize


class FieldMetrics(unittest.TestCase):
    def test_mixed_filter_modes_are_not_prefill_records(self):
        from test_evidence73 import run73
        legacy = run73()
        baseline = summarize(legacy)["nano_native"]["prefill_passes"]
        line = ("event=nano_filter80 rows=32768 enabled=1 groups=512 submitted=511 "
                "checks=8 overflows=2 rejected=1 stage=checked user=PRIVATE")
        control = line.replace("enabled=1", "enabled=0").replace("checks=8", "checks=511")
        data = summarize(legacy + ["event=engine_contract context=262144", control] + [line] * 8)
        native = data["nano_native"]
        self.assertEqual(native["issues"], [])
        self.assertEqual(native["prefill_passes"], baseline)
        self.assertEqual(native["filter80"]["grouped"], dict(
            passes=8, rows=262144, groups=4096, submitted=4088, checks=64,
            rejected=8, overflows=16, saved_checks=4024))
        self.assertEqual(native["filter80"]["single"]["saved_checks"], 0)
        self.assertNotIn("PRIVATE", json.dumps(data))
        self.assertNotIn("filter80", summarize(legacy)["nano_native"])

    def test_filter_log_validity_and_partial_evidence(self):
        line = ("event=nano_filter80 rows=513 enabled=1 groups=16 submitted=15 "
                "checks=8 overflows=1 rejected=1 stage=checked")
        for bad in ("rows=0", "rows=32769", "enabled=2", "groups=15", "checks=7", "checks=9",
                    "overflows=16", "submitted=11", "stage=submitted", "rejected=２",
                    "enabled=0", "submitted=" + "9" * 5000):
            field = bad.split("=")[0]
            broken = " ".join(bad if k.startswith(field+"=") else k for k in line.split())
            with self.subTest(field=field):
                native = summarize([line, broken])["nano_native"]
                self.assertEqual(native["issues"], ["filter80_marker"])
                self.assertEqual(native["filter80"]["grouped"]["passes"], 1)
                self.assertNotIn("prefill_passes", native)
        zero = ("event=nano_filter80 rows=42 enabled=1 groups=0 submitted=0 "
                "checks=0 overflows=0 rejected=0 stage=checked")
        data = summarize([line+" checks=8", zero])["nano_native"]
        self.assertEqual(data["issues"], ["duplicate_fields"])
        self.assertEqual(data["filter80"]["grouped"]["checks"], 0)
        self.assertEqual(data["filter80"]["grouped"]["passes"], 1)

    def test_retention_at_adapter_context_limit(self):
        line = ("schema=component-cache-v1 event=retention action=2 reason=1 tokens=262144 "
                "purpose=2 rank=3 unique_bytes_freed=512 ledger_bytes=1000 path=PRIVATE")
        report = summarize([line, line.replace("262144", "262145")])
        self.assertEqual(report["retention80"]["invalid_rows"], 1)
        self.assertEqual(report["retention80"]["capacity_removals"]["max_boundary_tokens"], 262144)
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertNotIn("retention80", summarize([]))

    def test_isolated_portable_diagnose(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        from build65 import MODULES

        src = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / "Adapter/runtime"
            runtime.mkdir(parents=True)
            for name in MODULES:
                (runtime / name).write_bytes((src / name).read_bytes())
            program = runtime.parent / "diagnose.py"
            program.write_bytes((src / "checks/field64.py").read_bytes())
            sample = root / "sample.log"
            sample.write_text("event=nano_filter80 rows=42 enabled=1 groups=0 submitted=0 "
                              "checks=0 overflows=0 rejected=0 stage=checked\n", encoding="utf-8")
            # Emulate embedded Python's ._pth. Neither the source checkout nor
            # the input folder belongs on the interpreter search path.
            (root / "filter80.py").write_text("raise RuntimeError('wrong import')", encoding="utf-8")
            command = ("import sys, runpy; sys.path.insert(0,sys.argv.pop(1)); "
                       "runpy.run_path(sys.argv.pop(1),run_name='__main__')")
            output = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", command,
                                     str(runtime), str(program), str(sample)], cwd=root,
                                    check=True, capture_output=True, timeout=15)
            self.assertEqual(json.loads(output.stdout)["nano_native"]["filter80"]["grouped"]["rows"], 42)

    def test_native_scope_and_privacy(self):
        from test_evidence73 import run73
        report = summarize(run73() + ["event=nano_head mode=q8 path=PRIVATE",
                                     "event=memory_summary phase=idle phase_overlaps=1 peak_since_ready_mib=555"])
        detail = report["nano_native"]
        self.assertEqual(detail["issues"], [])
        self.assertEqual(detail["scope"], "log")
        self.assertEqual(detail["draft_sources"]["tree"]["mean_round_us"], 150)
        self.assertEqual(detail["draft_sources"]["tree"]["acceptance_pct"], 44.44)
        self.assertEqual(detail["prefill_finish"]["total_us"], 7)
        self.assertEqual(detail["prefill_passes"]["narrow"]["rows"], 42)
        self.assertEqual(detail["target_head_dispatch"], ["q8"])
        self.assertEqual(report["memory_summary"][-1]["peak_since_ready_mib"], 555)
        self.assertNotIn("PRIVATE", json.dumps(report))
        bad = summarize(["event=nano_wide result=failed bytes=45",
                         "event=nano_head mode=PRIVATE", "event=nano_wait final_us=5 final_us=6",
                         "event=nano_drafts source=lookup proposed=0 accepted=0 us=0 expanded=0"])
        self.assertNotIn("PRIVATE", json.dumps(bad))
        self.assertEqual(bad["chat_run_status"], "failed")
        self.assertEqual(bad["nano_native"]["issues"],
                         ["draft_marker", "duplicate_fields", "head_marker", "wide_allocation"])
        self.assertNotIn("nano_native",summarize(["event=memory_summary phase=load samples=1"]))

    def test_cache_origins_and_lookup_need_explicit_evidence(self):
        line = ("event=completed path=/v1/chat/completions status=200 outcome=completed finish=stop "
                "prompt_tokens=200 prefill_tokens=50 cached_tokens=150 cache=memory "
                "cache_schema=component-cache-v1 cache_reuse=live cache_snapshot_bytes=0 "
                "lookup_proposed=7 lookup_accepted=4")
        report = summarize([line, "event=host_pressure_release evicted=1 released_bytes=512 reason=PRIVATE",
                            "event=host_pressure_release evicted=2 released_bytes=1024",
                            "event=capture_refused reason=PRIVATE"])
        self.assertEqual(report["chat_run_status"],"completed")
        row = report["chats"][0]
        self.assertEqual((row["cache_reuse"],row["reused_pct"],row["lookup_accepted_pct"]),("live",75,57.14))
        pressure = report["cache_events"]["host_pressure_release"]
        self.assertEqual(pressure,dict(count=2,sum_evicted=3,sum_released_bytes=1536))
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertNotIn("cache_reuse",summarize([line.replace("=live","=PRIVATE")])["chats"][0])
        for bad in (line + " cache=miss",line.replace("=150","=151"),line.replace("accepted=4","accepted=8")):
            self.assertEqual(summarize([bad])["chat_run_status"],"incomplete")

    def test_only_http_completion_counts(self):
        result = summarize([
            "event=expert_placement mode=resident source=dedicated_vram host_mib=1",
            "event=completed path=/tokenize status=400",
            "event=studio_cpu phase=chat engine_cores=1.25",
            "event=studio_speed generated=100",
            "event=completed path=/v1/chat/completions status=200 duration_ms=2000 "
            "generated_tokens=100 draft_rounds=40 finish=stop",
            "event=completed path=/private status=403",
        ])
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(len(result["chats"]), 1)
        self.assertEqual(result["chats"][0]["http_output_tps"], 50)
        self.assertEqual(result["chats"][0]["output_per_round"], 2.5)
        self.assertEqual(result["http_errors"]["/tokenize 400"], 1)
        self.assertEqual(result["placements"][0]["mode"], "resident")
        self.assertEqual(result["speed_lines"], 1)
        self.assertEqual(result["cpu"], [{"phase": "chat", "engine_cores": 1.25}])
        self.assertEqual(result["expert_intervals"], 0)

    def test_internal_units(self):
        row = ("expert cache interval: 100.0% route hits, 0.00 MiB read/token (0.0% prefetched), "
               "{} ms host wait/token (1.00 routes, 0.00 reads), 44.70 GiB allocated, {} tokens")
        data = summarize([row.format(1, 1500), row.format(1, 20), row.format(4, 10)])
        self.assertEqual(data["small_blocks"]["wait_ms"], 2)
        self.assertEqual(data["large_blocks"]["intervals"], 1)

    def test_idle_sampling_and_unknown_are_distinct(self):
        data = summarize(["event=memory phase=idle ram_free_mib=7000 gpu_shared_mib=unknown",
                          "event=memory phase=idle ram_free_mib=4100 gpu_dedicated_mib=22000",
                          "event=memory phase=chat gpu_shared_mib=0 ram_free_mib=8000",
                          "event=memory_plan slots=1 draft=mtp checkpoint_bytes=off personal=secret",
                          "event=studio_tokenize source=studio_count_only count=1200",
                          "event=chat_options temperature=1.0@props top_k=0@request effort=high min_p=secret"])
        self.assertEqual(data["memory_logged"]["idle"],{"logged_samples":2, "min_ram_free_mib":4100,
                                                        "max_gpu_dedicated_mib":22000})
        self.assertEqual(data["memory_logged"]["chat"]["max_gpu_shared_mib"],0)
        self.assertEqual(data["memory_plans"],[{"slots":1,"draft":"mtp","checkpoint_bytes":"off"}])
        self.assertEqual(data["chat_options"],[{"temperature":"1.0@props","top_k":"0@request","effort":"high"}])
        self.assertNotIn("secret",json.dumps(data))
        self.assertEqual(data["stock_counts"],1)

    def test_placement_evidence_and_conflicts(self):
        resident = "event=expert_placement mode=resident allocation_fallback=0"
        stream = "nemochonk: streaming routed experts: 123 MiB resident weights"
        self.assertEqual(summarize([resident])["actual_placement"], "resident")
        self.assertEqual(summarize([stream])["actual_placement"], "stream")
        self.assertEqual(summarize([resident, stream])["actual_placement"], "unknown")
        self.assertEqual(summarize(["event=expert_placement mode=resident allocation_fallback=1"])["actual_placement"], "unknown")
        self.assertEqual(summarize(["resident_at_admission=1"])["actual_placement"], "unknown")

    def test_queue_and_contract_are_allowlisted(self):
        result = summarize([
            "event=queue_policy engine=stock45 policy=probe3 fix=absent private=secret",
            "event=engine_contract version=0.45.0 slots=1 context=262144 vision=1 private=secret",
            "event=queue_budget kind=llm observed=3 budget=8 expected_max=unknown cap=operator",
            "event=queue_budget kind=other observed=999 cap=secret",
            "event=queue_policy engine=secret policy=secret fix=secret",
            "event=engine_contract version=secret slots=secret",
        ])
        self.assertEqual(result["queue_policies"], [{"engine":"stock45", "policy":"probe3", "fix":"absent"}, {}])
        self.assertEqual(result["engine_contracts"], [{"version":"0.45.0", "slots":1, "context":262144, "vision":1}, {}])
        self.assertEqual(result["queue_budgets"], [{"observed":3, "budget":8, "cap":"operator"}])
        self.assertNotIn("secret", json.dumps(result))

    def test_full_cache_route_wait_is_only_a_hint(self):
        row = ("expert cache interval: {}% route hits, 0.00 MiB read/token (0.0% prefetched), "
               "{} ms host wait/token ({} routes, 0.00 reads), 44.70 GiB allocated, {} tokens")
        self.assertTrue(summarize([row.format(100, 50, 49, 100)])["high_route_wait_full_cache"])
        self.assertFalse(summarize([row.format(99, 50, 49, 100)])["high_route_wait_full_cache"])
        self.assertFalse(summarize([row.format(100, 5, 4, 100)])["high_route_wait_full_cache"])
        self.assertIsNone(summarize([])["high_route_wait_full_cache"])
        self.assertEqual(summarize([row.format(100, 50, 49, 100)])["actual_placement"], "stream")

    def test_need_signed_difference_optional_calibration_and_privacy(self):
        line = ("[INFO] [server] event=model_need kind=llm announced_mib=63300 held_mib=63250 "
                "difference_mib=-50 weights_mib=51000 managed_mib=0 buffers_mib=9300 "
                "state_mib=3000 host_mib=10 growth_mib=5 flexible_mib=2400")
        result = summarize([line + " error_mib=0 model=secret error_bytes=7",
                            line.replace("63250", "63308").replace("-50", "8"),
                            "event=model_need kind=secret announced_mib=123",
                            "event=model_need kind=llm host_mib=-100 error_mib=secret difference_mib=4.5"])
        first, second, malformed = result["model_needs"]
        self.assertEqual(first, dict(kind="llm", announced_mib=63300, held_mib=63250,
                                    difference_mib=-50, weights_mib=51000, managed_mib=0,
                                    buffers_mib=9300, state_mib=3000, host_mib=10,
                                    growth_mib=5, flexible_mib=2400, error_mib=0))
        self.assertNotIn("error_mib", second)
        self.assertEqual(second["difference_mib"], 8)
        self.assertEqual(malformed, {"kind":"llm"})
        self.assertNotIn("secret", json.dumps(result))
        self.assertEqual(result["chat_run_status"], "unknown")

    def test_gpu_wait_is_step_scoped_and_never_joins_adjacent_requests(self):
        wait = "[ERROR] [nemochonk] event=gpu_wait_gave_up: blocks of a launch did not run in time secret"
        good = ("request=secret event=completed method=POST path=/v1/chat/completions "
                "status=200 outcome=completed generated_tokens=42 finish=stop")
        bad = good.replace("secret", "private").replace("completed generated", "stream_error generated")
        for rows in ([good, wait, bad], [wait, bad, good], [bad, wait, good]):
            result = summarize(rows)
            self.assertEqual(result["chats"], [{"stopped":True,"generated_tokens":42}])
            self.assertEqual(result["gpu_wait_gave_up"], 1)
            self.assertEqual(result["chat_failures"], 1)
            self.assertEqual(result["chat_run_status"], "failed")
            self.assertNotRegex(json.dumps(result), "secret|private")
        self.assertEqual(summarize([wait])["chat_run_status"], "failed")
        self.assertEqual(summarize([good, wait])["chat_run_status"], "failed")
        self.assertEqual(summarize([good])["chat_run_status"], "completed")
        self.assertEqual(summarize(["event=gpu_wait_gave_up_extra"])["gpu_wait_gave_up"], 0)

    def test_http_success_cannot_mask_failed_or_incomplete_generation(self):
        prefix = "event=completed method=POST path=/v1/chat/completions "
        for suffix in ("status=503 outcome=completed", "status=200 outcome=stream_error finish=stop",
                       "status=200 outcome=disconnected finish=stop", "status=200 finish=cancelled",
                       "status=200 finish=error", "status=200 finish=stop error_code=private",
                       "status=200 outcome=stream_error outcome=completed finish=stop"):
            with self.subTest(suffix=suffix):
                data = summarize([prefix + suffix])
                self.assertEqual(data["chats"], [])
                self.assertEqual(data["chat_run_status"], "failed")
                self.assertNotIn("private", json.dumps(data))
        for suffix in ("status=200", "status=200 outcome=completed finish=length", "status=200 finish=stop"):
            self.assertEqual(summarize([prefix + suffix])["chat_run_status"], "incomplete")

    def test_prior_completion_cannot_mask_guard_stop_or_truncated_log(self):
        good = "event=completed path=/v1/chat/completions status=200 outcome=completed finish=stop"
        start = "event=chat_options temperature=1@props"
        for rows, expected in (([good, start], "incomplete"),
                               ([start, good, start], "incomplete"),
                               ([start, good, start, good], "completed"),
                               ([good, "event=memory_stop phase=idle reason=shared"], "failed")):
            self.assertEqual(summarize(rows)["chat_run_status"], expected)
