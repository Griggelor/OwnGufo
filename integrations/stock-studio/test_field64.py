import json
import unittest

from checks.field64 import summarize


class FieldMetrics(unittest.TestCase):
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
