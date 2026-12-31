"""Guarded, explicit Q4 and Q8 reasoning experiment. No network except the owned loopback child."""
import http.client
import re
import secrets
import socket
import subprocess
import threading
import time

import pairs72
import thinking80
from adapter_config import ADAPTER_REVISION, NATIVE86
from smoke71 import Stop

PROFILES = ("gufo-qwen4-q4", "gufo-qwen4-q8")


def _number(fields, name):
    s = fields.get(name, "")
    if not re.fullmatch(r"[0-9]{1,20}", s) or int(s) >= 1 << 64:
        raise Stop("qwen_counters")
    return int(s)


class Evidence:
    def __init__(self, report):
        self.report = report
        self.seen = set()
        self.error = None
        self.ready = threading.Event()
        self.calls = 0

    def observe(self, line):
        pairs = re.findall(r"(?:^|\s)(\w+)=(\S*)", line)
        f = dict(pairs)
        event = f.get("event")
        if sum(k == "event" for k, _ in pairs) > 1:
            raise Stop("qwen_duplicate")
        if re.match(r"^G[0-9]+\s", line) and not line.startswith("G86 "):
            raise Stop("qwen_identity")
        if line.startswith("G86 engine="):
            if (len(f) != len(pairs) or "identity" in self.seen or f.get("engine") != NATIVE86 or f.get("profile") not in PROFILES or
                    f.get("profile") != self.report.get("profile") or
                    (f["profile"] == PROFILES[1] and f.get("draft") != "dflash2,") or
                    f.get("sha256") != self.report.get("engine","")[:16] or
                    f.get("draft") != self.report.get("draft","") + "," or f.get("context") != "8192"):
                raise Stop("qwen_identity")
            self.seen.add("identity")
        if event == "strict_vram":
            if len(f) != len(pairs) or f.get("result") not in ("allow","device") or f.get("status","0") != "0":
                raise Stop("qwen_strict")
            if f.get("phase") == "capacity_plan":
                if "capacity_gate" in self.seen or f["result"] != "allow":
                    raise Stop("qwen_gate")
                self.report["gate_bytes"] = _number(f,"bytes")
                self.seen.add("capacity_gate")
        if "[ERROR]" in line or event in ("memory_stop", "device_lost", "device_lost_shutdown",
                                          "load_failed", "adapter_incomplete", "adapter_drain_timeout"):
            raise Stop("qwen_runtime")
        if event in ("memory_preflight", "capacity_plan", "qwen_plan", "hip_module",
                     "engine_contract", "slot_contract", "memory_summary", "field_stopped"):
            if event in self.seen or len(f) != len(pairs):
                raise Stop("qwen_duplicate")
            self.seen.add(event)
        if event == "memory_preflight" and f.get("result") != "pass":
            raise Stop("qwen_preflight")
        if event == "capacity_plan":
            total = sum(_number(f, key) for key in ("weight_bytes", "buffer_bytes", "state_bytes",
                                                  "growth_bytes", "later_bytes", "error_bytes"))
            if (f.get("profile") != "qwen" or f.get("result") != "allow" or not _number(f,"weight_bytes")
                    or total != self.report.get("gate_bytes") or total != _number(f,"gpu_bytes") or _number(f,"error_bytes") != 1 << 30):
                raise Stop("qwen_capacity")
            self.report.update(gpu_bytes=total, host_bytes=_number(f,"host_bytes"))
        if event == "qwen_plan" and (f.get("result") != "allow" or
                any(self.report.get(k) != _number(f,k) for k in ("gpu_bytes", "host_bytes"))):
            raise Stop("qwen_plan")
        if event == "slot_contract" and f.get("speculative") != "1":
            raise Stop("qwen_slot")
        if event == "engine_contract" and (f.get("context"),f.get("slots"),f.get("vision")) != ("8192","1","1"):
            raise Stop("qwen_contract")
        if event == "hip_module":
            if f.get("status") != "verified" or not re.fullmatch("[a-f0-9]{64}",f.get("sha256","")):
                raise Stop("qwen_runtime")
            if f["sha256"] != self.report.get("hip_runtime_sha256"):
                raise Stop("qwen_runtime")
            self.report["loaded_hip_sha256"] = f["sha256"]
        if event == "adapter_input" and f.get("route") == "v1_responses":
            self.calls += 1
        if event == "memory" and len(f) != len(pairs):
            raise Stop("qwen_duplicate")
        if event == "memory" and f.get("phase") == "ready" and not self.ready.is_set():
            self.report["initial_shared_mib"] = _number(f, "gpu_shared_mib")
            self.ready.set()
        if event == "memory_summary":
            self.report["memory"] = {k:_number(f,k) for k in (
                "samples","peak_since_ready_mib","min_ram_free_mib","min_commit_free_mib",
                "max_gpu_shared_mib","max_gpu_dedicated_mib")}
            sample = self.report["memory"]
            if (min(sample["min_ram_free_mib"], sample["min_commit_free_mib"]) < 8192
                    or not sample["max_gpu_dedicated_mib"] or sample["max_gpu_shared_mib"] >= 4096
                    or sample["samples"] < 2):
                raise Stop("qwen_memory")
        if self.ready.is_set() and event in ("memory", "memory_summary"):
            peak = _number(f, "peak_since_ready_mib")
            self.report["peak_shared_mib"] = max(peak, self.report.get("peak_shared_mib", 0))
            if peak - self.report["initial_shared_mib"] >= 512:
                raise Stop("shared_growth")

    def verify(self, *, end=False):
        if self.error:
            raise Stop(self.error)
        expected = {"identity","capacity_gate","memory_preflight","capacity_plan","qwen_plan","hip_module","engine_contract","slot_contract"}
        if end:
            expected.update(("field_stopped","memory_summary"))
            if self.calls != 8:
                raise Stop("qwen_request_count")
        if not self.ready.is_set() or not expected <= self.seen:
            raise Stop("qwen_evidence")

    def pump(self, pipe):
        size = 0
        try:
            with pipe:
                while data := pipe.readline(65537):
                    size += len(data)
                    if len(data) > 65536 or size > 8 << 20:
                        self.error = self.error or "log_overflow"
                    if not self.error:
                        try:
                            self.observe(data.decode("utf-8","replace").strip())
                        except Stop as exc:
                            self.error = str(exc)
        except OSError:
            self.error = self.error or "log_read"


def run(api, argv, port, report, *, idle=65):
    key = secrets.token_urlsafe(32)
    ev = Evidence(report)
    env = api.field_env(key)
    failure = None
    reader = None
    try:
        with api.child(argv, env, api.ADAPTER, capture=True) as proc:
            reader = threading.Thread(target=ev.pump, args=(proc.stdout,), daemon=True)
            reader.start()
            try:
                deadline = time.monotonic() + 390
                while time.monotonic() < deadline:
                    if ev.error or proc.poll() is not None:
                        raise Stop(ev.error or "startup")
                    try:
                        if api.request(proc, port):
                            break
                    except (OSError, http.client.HTTPException):
                        pass
                    time.sleep(.25)
                else:
                    raise Stop("load_timeout")
                ev.ready.wait(6)
                ev.verify()

                def send(body):
                    ev.verify()
                    result = api.request(proc, port, key, body=body, responses=True)
                    ev.verify()
                    return result

                try:
                    thinking80.exercise(send, report["experiment"])
                except Stop as exc:
                    if str(exc) not in ("thinking_quality", "thinking_unverified", "thinking_cache",
                                        "thinking_budget_unverified"):
                        raise
                    failure = exc
                print("Qwen4. Messe den Leerlauf.", flush=True)
                start = time.monotonic()
                try:
                    proc.wait(timeout=idle)
                except subprocess.TimeoutExpired:
                    report["idle_ms"] = int(1000*(time.monotonic()-start))
                else:
                    raise Stop("idle_exit")
                proc.stdin.write(b"field-stop\n")
                proc.stdin.close()
                if proc.wait(timeout=10) != 0:
                    raise Stop("stop_error")
            finally:
                proc.stdin.close()
    finally:
        if reader is not None and reader.ident is not None:
            reader.join(4)
            if reader.is_alive():
                raise Stop("log_drain")
    ev.verify(end=True)
    if failure:
        raise failure


def launch(api, model, digest):
    first, profile = api.first_split(model)
    if profile.name not in PROFILES:
        raise Stop("qwen_profile")
    parts = api.resolve(str(first), studio=True)
    with socket.socket() as sock:
        sock.bind((api.HOST, 0))
        port = sock.getsockname()[1]
    argv = [api.ADAPTER/"llama-server.exe", "-m", first, "--port", str(port),
            "-c","8192","--parallel","1","--strict-vram","--cache-ram-mib","0","--reasoning","on"]

    def binding():
        # Check both before launch and after measurement. Never combine an
        # earlier engine digest with a replaced runtime or its new pin.
        try:
            if api.config.identity(api.config.engine_home(api.ADAPTER)) != (NATIVE86, digest):
                raise Stop("qwen_identity")
            pin = (api.ADAPTER / "runtime" / "hip71.sha256").read_text(encoding="ascii").strip()
        except (OSError, ValueError):
            raise Stop("qwen_identity") from None
        if not re.fullmatch("[a-f0-9]{64}", pin):
            raise Stop("qwen_runtime")
        return pin

    path = api.ADAPTER/(time.strftime("Qwen4-G86-Budget-%Y%m%d-%H%M%S-")+secrets.token_hex(6)+".json")
    report = dict(verdict="incomplete", generation=86, adapter_revision=ADAPTER_REVISION,
                  profile=profile.name, draft=parts.mode,
                  model_stat=pairs72.model_stat(parts), engine=digest, experiment={})
    path.touch(exist_ok=False)
    pairs72.replace_report(path, report)
    print("Qwen4 Budget", path.name, flush=True)
    try:
        report["hip_runtime_sha256"] = binding()
        run(api, argv, port, report)
        if binding() != report["hip_runtime_sha256"]:
            raise Stop("qwen_runtime")
        if pairs72.model_stat(api.resolve(str(first),studio=True)) != report["model_stat"]:
            raise Stop("model_changed")
        report.update(verdict="pass")
    except Stop as exc:
        report.update(verdict="fail", reason=str(exc))
    except (OSError, http.client.HTTPException, subprocess.SubprocessError, ValueError, TypeError,
            KeyError, AttributeError, IndexError, RecursionError):
        report.update(verdict="fail", reason="transport_or_process")
    pairs72.replace_report(path, report)
    print(report["verdict"].upper(), report.get("reason", ""), path.name)
    return int(report["verdict"] != "pass")
