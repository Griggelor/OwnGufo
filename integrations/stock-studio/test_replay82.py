"""Model-free counterexamples for the anonymised G81 incident replay."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from checks.replay82 import replay


ROOT = Path(__file__).resolve().parent
START = [
    "G81 event=launch profile=gufo-nano part=00001 quant=UD-Q4_K_XL load=unset lazy=unset",
    "G81 event=memory_guard ram_floor_mib=8192 commit_floor_mib=8192 shared_stop_mib=4096",
    "G81 event=memory_plan profile=gufo-nano context=12000 slots=1 draft=mtp checkpoint_bytes=2048 "
    "reserve_bytes=8589934592 splits=2 weights_bytes=10 draft_bytes=10 vision_bytes=3 files_bytes=23 "
    "kv_state_est_bytes=5 workspace_est_bytes=42 gpu_est_bytes=70 gpu_reserve_bytes=4",
]
PASS = ("G81 event=memory_preflight dedicated_free_bytes=100 dxgi_local_free_bytes=100 "
        "ram_free_bytes=12000000000 commit_free_bytes=16000000000 gpu_required_bytes=74 "
        "host_required_bytes=10737418240 gpu_est_context_limit=20000 result=pass reason=within_estimate")
DENY = "event=strict_vram phase=host_plan result=deny reason=host bytes=100 host_free=8589934691"
GPU = "G81 event=memory_stop phase=load reason=gpu_unknown action=already_exited"
VISION = "G81 Invalid launch arguments. Enable vision or specify --mmproj when using --no-mmproj-auto."
END = "[studio] attempt end reason=exited exit_code=2"
FAILED = [
    *START, PASS, DENY, "event=capacity_plan profile=nano result=deny reason=host",
    "2000-01-01 01:02:03 [ERROR] [loader] event=load_failed kind=text rss_mib=0 host_available_mib=0 "
    "gpu_device_free_mib=300 gpu_device_total_mib=500", GPU, END[:-1]+"1",
]
READY = [
    *START, PASS,
    "event=strict_vram phase=capacity_plan result=allow bytes=8 hip_free=9 hip_dedicated_free=9 "
    "local_free=9 usable=9 host_free=12000000000",
    "event=strict_vram phase=weights result=device bytes=50 status=0",
    "event=strict_vram phase=weights result=device bytes=5 status=0",
    "2000-01-01 01:02:03 [INFO] [nemochonk cache] schema=component-cache-v1 event=backing_prepared "
    "committed_bytes=1500 long_term_pinned_bytes=0 capacity_bytes=1500 backing=host_pages prepare_ms=3",
    "G81 ready context=12000 session=1 vision=on draft=mtp",
    "G81 event=memory unix_ms=1 pid=5 adapter_pid=4 phase=ready samples=1 ram_free_mib=9000 "
    "commit_free_mib=14000 private_mib=42 adapter_private_mib=22 gpu_dedicated_mib=5500 "
    "gpu_shared_mib=17 peak_since_ready_mib=17",
]
STOP = [
    "G81 event=memory_stop phase=prepare reason=ram action=requested",
    "G81 event=memory_summary unix_ms=5 pid=5 adapter_pid=4 phase=prepare samples=9 min_ram_free_mib=8191 "
    "min_commit_free_mib=13000 max_private_mib=100 max_adapter_private_mib=40 "
    "max_gpu_dedicated_mib=5600 max_gpu_shared_mib=18 pal_override81=unset peak_since_ready_mib=18",
    "G81 Windows memory guard unavailable or tripped. Closing child job.", END,
]


class Replay82(unittest.TestCase):
    def test_field_facts(self):
        report = json.loads((ROOT / "lab87/field82.json").read_bytes())
        self.assertEqual(report["schema"], "g81-field-replay-v1")
        runs = report["attempts"]
        self.assertEqual([r["primary"] for r in runs], [
            "guard_ram", "guard_ram", "unknown", "vision_args", "vision_args", "native_host", "preflight_ram"])
        self.assertEqual([r["min_ram_free_mib"] for r in runs[:2]], [8176, 8191])
        self.assertEqual([r["ready_shared_mib"] for r in runs[:2]], [2099, 2099])
        self.assertEqual([r["backing_bytes"] for r in runs[:2]], [1899233280, 1899233280])
        self.assertEqual(runs[0]["events"].count("wide_submitted"), 2)
        self.assertEqual(runs[0]["events"].count("chat_end"), 1)
        self.assertIn("guard_ram_chat", runs[0]["events"])
        self.assertIn("guard_ram_prepare", runs[1]["events"])
        self.assertEqual(runs[2]["exit"], "killed")
        self.assertNotIn("min_ram_free_mib", runs[2])
        self.assertEqual(runs[5]["events"][-3:], ["load_failed", "gpu_unknown_after_exit", "summary"])
        self.assertEqual(runs[5]["host_free_bytes"], 10659631104)
        self.assertEqual(runs[6]["preflight_ram_bytes"], 10596364288)

    def test_already_exited_is_never_the_cause(self):
        self.assertEqual(replay(FAILED)["primary"], "native_host")
        self.assertEqual(replay([*FAILED[:-2], FAILED[-1]])["primary"], "native_host")
        self.assertEqual(replay([*START, PASS, GPU, FAILED[-1]])["primary"], "unknown")
        for missing in (DENY, FAILED[5], FAILED[6]):
            self.assertEqual(replay([s for s in FAILED if s != missing])["primary"], "unknown")
        equal = [s.replace("8589934691", "8589934692") for s in FAILED]
        self.assertEqual(replay(equal)["primary"], "unknown")

    def test_guard_needs_consistent_phase_request_and_measurement(self):
        self.assertEqual(replay(READY + STOP)["primary"], "guard_ram")
        chat = ["G81 event=chat_forward unix_ms=20", "event=nano_vision encoded=2"]
        chat_stop = [s.replace("prepare", "chat") for s in STOP]
        self.assertEqual(replay(READY + chat + chat_stop)["primary"], "guard_ram")
        for tail in (chat_stop, chat + STOP, [STOP[0], chat_stop[1], *STOP[2:]], STOP[1:], [STOP[0], *STOP[2:]],
                     [s.replace("8191", "8192") for s in STOP], [GPU] + STOP,
                     [s.replace("requested", "already_exited") for s in STOP]):
            self.assertEqual(replay(READY + tail)["primary"], "unknown")

    def test_preflight_requires_actual_deficit(self):
        low = PASS.replace("12000000000", "10737418239").replace("pass reason=within_estimate", "blocked reason=ram_low")
        tail = ["G81 Strict memory preflight blocked launch. Check ram_low.", END]
        self.assertEqual(replay([*START, low, *tail])["primary"], "preflight_ram")
        self.assertEqual(replay([*START, low.replace("10737418239", "10737418240"), *tail])["primary"], "unknown")
        self.assertEqual(replay([*START, low + " reason=ram_low", *tail])["primary"], "unknown")

    def test_incomplete_killed_and_concatenated_attempts(self):
        for log in (READY + STOP, FAILED, [VISION, END]):
            for length in range(len(log)):
                self.assertEqual(replay(log[:length])["primary"], "unknown")
            self.assertEqual(replay(log + log)["primary"], "unknown")
            self.assertEqual(replay(log[:-1] + ["[studio] attempt end reason=killed exit_code=1"])["primary"], "unknown")

    def test_untrusted_text_and_invalid_bytes_do_not_escape_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            secret = Path(tmp) / "private-name.log"
            fake = ["user: " + VISION, "payload=" + STOP[0], json.dumps({"message": DENY}),
                    " " + GPU, STOP[0] + " private-suffix", "G81 event=memory_stop phase=private "
                    "reason=ram action=requested", "G81 event=chat_forward unix_ms=" + "1"*10000]
            secret.write_bytes(("\r\n".join(READY + fake + STOP[1:])).encode() + b"\r\n")
            second = Path(tmp) / "other-private.log"
            second.write_bytes(b"\xff" + VISION.encode() + b"\n" + END.encode())
            valid = Path(tmp) / "ok.log"
            valid.write_text(VISION + "\n" + END, encoding="ascii")
            cmd = [sys.executable, "-I", "-B", str(ROOT / "checks/replay82.py")]
            run = subprocess.run(cmd + [secret, second, valid], cwd=tmp, capture_output=True, timeout=10, check=True)
            self.assertEqual(run.stderr, b"")
            self.assertNotIn(b"private-", run.stdout)
            self.assertNotIn(str(tmp).encode(), run.stdout)
            self.assertNotIn(b"1111111111", run.stdout)
            self.assertEqual(json.loads(run.stdout)["attempts"], [
                replay(READY + STOP[1:]), {"events": [], "primary": "unknown"},
                {"events": ["vision_args"], "exit": "exited", "exit_code": 2, "primary": "vision_args"}])
            failed = subprocess.run(cmd + [valid, secret.with_suffix(".missing")], cwd=tmp, capture_output=True, timeout=10)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(failed.stdout, b"")
            self.assertEqual(failed.stderr.strip(), b"Cannot read replay input.")
