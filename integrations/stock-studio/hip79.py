"""Observe the native HIP module and compare two packaged runtimes in isolation."""
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
from statistics import median
import subprocess
import tempfile
import time

import adapter_config as config

DLL = "amdhip64_7.dll"
DEFAULT = "gufo/" + DLL
REFERENCE = "reference/" + DLL
PIN = "Adapter/runtime/hip71.sha256"
ENGINE = "gufo/gufo.exe"
ORDER = "ABBA"
VERSIONS = {"A": "10.1", "B": "10.2"}
REPORT = re.compile(r"Nano-G88-[0-9]{8}-[0-9]{6}-[a-f0-9]{12}\.json")
# Startup (390 s), one response (120 s), idle (65 s), shutdown and reporting.
SECONDS = 630


def _digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def _modules(proc):
    """Use the existing x64 Popen handle, never a PID lookup or a local load."""
    from ctypes import wintypes as w
    kernel = c.WinDLL("kernel32", use_last_error=True)
    enum = kernel.K32EnumProcessModules
    enum.argtypes = [w.HANDLE, c.POINTER(w.HMODULE), w.DWORD, c.POINTER(w.DWORD)]
    enum.restype = w.BOOL
    name = kernel.K32GetModuleFileNameExW
    name.argtypes = [w.HANDLE, w.HMODULE, w.LPWSTR, w.DWORD]
    name.restype = w.DWORD
    handle = w.HANDLE(int(proc._handle))
    modules, size = (w.HMODULE * 4096)(), w.DWORD()
    if (not enum(handle, modules, c.sizeof(modules), c.byref(size)) or
            not 0 < size.value <= c.sizeof(modules) or size.value % c.sizeof(w.HMODULE)):
        raise OSError("module enumeration")
    buffer = c.create_unicode_buffer(32768)
    for module in modules[:size.value // c.sizeof(w.HMODULE)]:
        if not module or not 0 < name(handle, module, buffer, len(buffer)) < len(buffer):
            raise OSError("module path")
        yield Path(buffer.value)


def loaded(proc, home):
    """Hash the module's backing file, not relocated in-memory code. No paths in logs."""
    result = dict(status="unavailable", match=False, sha256="")
    try:
        if proc.poll() is not None:
            return result
        matches = [p for p in _modules(proc) if p.name.casefold() == DLL]
        if len(matches) != 1:
            result["status"] = "multiple" if matches else "missing"
            return result
        expected = Path(home) / DLL
        if not matches[0].samefile(expected):
            result["status"] = "mismatch"
            return result
        digest = _digest(matches[0])
        pin = Path(__file__).with_name("hip71.sha256").read_text(encoding="ascii").strip()
        if proc.poll() is None:
            result.update(status="verified" if digest == pin else "mismatch", match=digest == pin, sha256=digest)
    except (AttributeError, OSError, TypeError, ValueError, c.ArgumentError):
        pass
    return result


class Invalid(ValueError):
    """Fixed diagnostic codes only."""


def _require(ok, reason):
    if not ok:
        raise Invalid(reason)


def _unique(items):
    data = dict(items)
    _require(len(data) == len(items), "duplicate_field")
    return data


def _manifest(root, *, include_info=False):
    path = root / "manifest.json"
    _require(not path.is_symlink() and path.stat().st_size <= 16 << 20, "manifest")
    info = json.loads(path.read_bytes(), object_pairs_hook=_unique)
    files = info["sha256"]
    _require(info["adapter"] == "G88" and type(info["native_generation"]) is int
             and info["native_generation"] == 88 and isinstance(files, dict),
             "generation")
    _require(files[ENGINE] == info["engine_exe_sha256"] and files[DEFAULT] == info["hip_runtime_sha256"]
             and files[REFERENCE] == info["hip_reference_sha256"] and files[DEFAULT] != files[REFERENCE],
             "binding")
    _require({PIN, "Adapter/runtime/native88.index", "Adapter/runtime/native68.sha256",
              "Adapter/runtime/adapter_config.py", "Adapter/runtime/probe70.py", "Adapter/runtime/python.exe",
              "Adapter/llama-server.exe", "Adapter/runtime/hip79.py"} <= files.keys(), "incomplete_package")
    seen = set()
    for name, digest in files.items():
        # All manifest entries are relative POSIX names. Reject Windows aliases,
        # traversal, streams, drives and UNC paths before creating any files.
        _require(name.casefold() not in seen and not re.search(r'[\\:*?"<>|\x00-\x1f]', name)
                 and all(part and not part.endswith((".", " ")) and
                         not re.fullmatch(r"(?i)(?:aux|prn|nul|con|com[0-9]|lpt[0-9])(?:\..*)?", part)
                         for part in name.split("/")), "package_path")
        seen.add(name.casefold())
        _require(re.fullmatch("[a-f0-9]{64}", digest), "digest")
    # Check the on-disk generation using the same marker index, engine hash
    # and HIP pin as the regular adapter, before starting either variant.
    try:
        identity = config.identity(config.engine_home(root / "Adapter"))
    except (OSError, ValueError):
        raise Invalid("engine_identity") from None
    _require(identity == (config.NATIVE88, files[ENGINE]), "engine_identity")
    # Staging uses the metadata and file bindings from one validated read.
    return info if include_info else files


def _copy(root, folder, files, variant):
    import shutil
    import stat

    # Ignore all files outside the manifest (including previous field reports).
    # Create real copies, never links into the installation.
    for name, digest in files.items():
        source = root
        for part in name.split("/"):
            source /= part
            entry = source.lstat()
            _require(not stat.S_ISLNK(entry.st_mode) and not
                     getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT, "package_link")
        _require(stat.S_ISREG(entry.st_mode), "package_file")
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
        _require(_digest(target) == digest, "package_hash")
    pin = folder / PIN
    _require(pin.read_text(encoding="ascii").strip() == files[DEFAULT], "default_pin")
    if variant == "A":
        shutil.copyfile(folder / REFERENCE, folder / DEFAULT)
        pin.write_text(files[REFERENCE], encoding="ascii")
    expected = files[REFERENCE if variant == "A" else DEFAULT]
    _require(_digest(folder / DEFAULT) == pin.read_text(encoding="ascii").strip() == expected, "copy_pin")
    return expected


def _diagnosis(data):
    # The absence of a module record after an early stop is a consequence.
    detail = data.get("stop_details", {})
    if isinstance(detail, dict) and detail.get("event") in ("strict_vram", "memory_stop", "capacity_plan"):
        code = "probe_" + detail["event"]
        if detail.get("reason") in ("device", "host", "overflow", "invalid_plan", "ram", "commit",
                                    "shared", "monitor", "gpu_unknown", "host_unknown"):
            code += "_" + detail["reason"]
        return code
    if data.get("hip_module_status") in ("missing", "multiple", "mismatch", "unavailable", "invalid"):
        return "probe_loaded_hip"
    for reason in ("memory_stop", "device_lost", "gpu_wait_gave_up", "load_failed", "load_timeout",
                   "startup", "loaded_hip", "answer", "usage_mismatch", "model_changed", "stop_error",
                   "incomplete_run"):
        if reason in data.get("reasons", ()):
            return "probe_" + reason
    return "probe_failed"


def _short(folder, model):
    import pairs72
    import probe70
    from win_guard import child

    adapter = folder / "Adapter"
    runtime = adapter / "runtime"
    argv = [runtime / "python.exe", "-I", "-B", "-u", runtime / "probe70.py", "--model", model]
    _require(not any(REPORT.fullmatch(p.name) for p in adapter.iterdir()), "old_report")
    # Use the same kill-on-close Windows job as the adapter. A timeout must also
    # stop descendants before the temporary runtime files are removed.
    # The outer probe gets no field controls or inherited credentials.
    # probe70 creates its own authenticated environment for the inner run.
    env = probe70.field_env("")
    del env["LLAMA_API_KEY"], env["OWNGUFO_FIELD_TEST"]
    with child(argv, env=env, cwd=adapter) as proc:
        code = proc.wait(timeout=SECONDS)
    reports = [p for p in adapter.iterdir() if REPORT.fullmatch(p.name)]
    _require(len(reports) == 1, "report_count")
    data = pairs72.read(reports[0])
    if code != 0:
        # Keep a bounded diagnosis even after the private single-run file is
        # removed. Never relay arbitrary child strings or process arguments.
        raise Invalid(_diagnosis(data))
    return data


def _drafts(data, row):
    """Keep the one-chat dispatch evidence and verified work after cleanup."""
    sources = data.get("mtp_sources")
    groups = row.get("draft_sources")
    _require(isinstance(sources, list) and 1 <= len(sources) <= 2
             and all(s in ("top", "lanes") for s in sources)
             and len(set(sources)) == len(sources) and row.get("mtp_first_dispatch") == sources
             and isinstance(groups, dict) and groups.keys() <= {"mtp", "tree", "lookup", "guided"}
             and groups.keys() & {"tree", "mtp"}, "mtp_activity")
    # Lookup proposals contribute to the native totals but cannot by
    # themselves establish MTP work. Do not retain arbitrary child fields.
    counters = {}
    for source, values in groups.items():
        _require(isinstance(values, dict), "mtp_activity")
        entry = {k: values.get(k) for k in ("rounds", "proposed", "accepted")}
        _require(all(type(v) is int and 0 <= v < 2**64 for v in entry.values())
                 and 0 < entry["rounds"] <= entry["proposed"]
                 and entry["accepted"] <= entry["proposed"], "mtp_activity")
        counters[source] = entry
    totals = {"draft_" + k: sum(v[k] for v in counters.values()) for k in ("rounds", "proposed", "accepted")}
    for key, total in totals.items():
        _require(total < 2**64 and type(row.get(key)) is int and row[key] == total, "mtp_activity")
        if key != "draft_accepted":
            _require(type(data.get(key)) is int and data[key] == total, "mtp_activity")
    return dict(mtp_sources=sources, draft_sources=counters, **totals)


def _extract(data, engine, expected, variant, model_stat):
    import cache73
    import pairs72
    import probe70

    _require(data["verdict"] == "pass" and data["reasons"] == [] and type(data["generation"]) is int
             and data["generation"] == 88 and data.get("adapter_revision") == config.ADAPTER_REVISION
             and data["plus"] is False and data["chats"] == 1 and len(data["requests"]) == 1
             and data["capacity_check"] is True and data["hip_runtime_verified"] is True
             and data["idle_ms"] >= 60000 and not data.get("wide_attempts", {}).get("failed"), "short_probe")

    def active(value):
        return type(value) is int and value == 1

    _require(active(data.get("fast81")) and active(data.get("filter80", {}).get("enabled"))
             and ("q8_dispatch80" not in data or active(data["q8_dispatch80"].get("split"))), "control_mode")
    probe70.check_growth(data)
    info, row, load = data["run_info"], data["requests"][0], data["load"]
    _require(data.get("loaded_hip_sha256") == expected, "loaded_module")
    _require(info["engine"] == engine and info["unchanged"] is True and info["model_stat"] == model_stat
             and re.fullmatch("[a-f0-9]{24}", info["id"]), "identity")
    _require(info["scheme"] == info["scheme_end"] and pairs72.valid_scheme(info["scheme"]),
             "power")
    _require(data["requested_context"] == data["context"] == load["context_tokens"] == 8192
             and data["temperature"] == data["reasoning_budget_tokens"] == 0
             and load["sessions"] == 1 and load["speculative"] == "mtp" and row["step"] == "copy"
             and row["finish"] in ("stop", "stop_sequence") and row["cache"] == "miss"
             and row["cached_tokens"] == 0 and row["input_tokens"] == row["prompt_tokens"] == row["prefill_tokens"],
             "workload")
    number = pairs72.number
    drafts = _drafts(data, row)
    start = number(info["started_ms"], 1, 10**14, integer=True)
    end = number(info["ended_ms"], start + 60000, 10**14, integer=True)
    values = {k: number(row[k], .000001) for k in ("ttft_ms", "prefill_tps", "decode_tps", "client_ms")}
    for phase, tokens in (("prefill", "prompt_tokens"), ("decode", "generated_tokens")):
        n = number(row[tokens], 1, 8192 if phase == "prefill" else 96, integer=True)
        ms = number(row[phase + "_ms"], .001)
        rate = values[phase + "_tps"]
        _require(abs(rate * ms - 1000*n) <= .050001*ms + .000501*rate, "timing")
        values[phase + "_ms"] = ms
    values.update(load_ms=number(load["elapsed_ms"], .001),
                  shared_mib=number(data["max_gpu_shared_mib"], 0, 4095),
                  dedicated_mib=number(data["max_gpu_dedicated_mib"], 1),
                  ram_free_mib=number(data["min_ram_free_mib"], 8192),
                  commit_free_mib=number(data["min_commit_free_mib"], 8192))
    # Non-streaming: the client encloses first token and each compute
    # phase. TTFT is logged to 0.1 ms, client/HTTP times to 0.001 ms.
    # Both Windows duration clocks are high-resolution. The journal and
    # idle endpoints instead use integer wall milliseconds. Allow two
    # coarse legacy Windows ticks there, plus load/endpoint rounding.
    client = values["client_ms"]
    idle = number(data["idle_ms"], 60000, integer=True)
    _require(values["ttft_ms"] <= client + .050501
             and max(values["prefill_ms"], values["decode_ms"]) <= client + .001001
             and values["load_ms"] + idle + client <= end - start + 34, "timing")
    _require(re.fullmatch(r"[a-f0-9]{64}", data.get("copy_digest","")), "answer_digest")
    budget = cache73.budget_key82(data)
    _require(budget is not None, "cache_budget")
    return dict(variant=variant, cache_budget82=budget, fast81=data["fast81"], filter_enabled=data["filter80"]["enabled"],
                q8_split=data.get("q8_dispatch80", {}).get("split"), copy_digest=data["copy_digest"],
                loaded_hip_sha256=expected, power=info["scheme"], id=info["id"],
                start_ms=start, end_ms=end, prompt_tokens=row["prompt_tokens"], generated_tokens=row["generated_tokens"],
                draft_limit=number(load["draft_limit"], 1, integer=True), metrics=values, **drafts)


def _model_stat(model):
    import pairs72
    from gufo_model import resolve

    return pairs72.model_stat(resolve(str(model), studio=True))


def series(root, model, model_stat):
    import pairs72
    import driver79
    from smoke71 import Stop

    path = root / "Adapter" / (time.strftime("Nano-G88-ROCm-%Y%m%d-%H%M%S-") + secrets.token_hex(6) + ".json")
    path.touch(exist_ok=False)
    runs = []
    summary = dict(verdict="incomplete", generation=88, adapter_revision=config.ADAPTER_REVISION,
                   order=ORDER, hip=VERSIONS, runs=runs, stage="manifest",
                   clocks_verified=False)
    pairs72.replace_report(path, summary)
    try:
        files = _manifest(root)
        driver = driver79.version()
        summary.update(display_driver=driver, engine_exe_sha256=files[ENGINE], hip_reference_sha256=files[REFERENCE],
                       hip_runtime_sha256=files[DEFAULT])
        for i, variant in enumerate(ORDER, 1):
            print(f"Nano ROCm {i}/4: HIP {VERSIONS[variant]}", flush=True)
            summary.update(stage="copy", attempt=i)
            pairs72.replace_report(path, summary)
            with tempfile.TemporaryDirectory(prefix="G88-") as temp:
                folder = Path(temp)
                expected = _copy(root, folder, files, variant)
                summary.update(stage="short_probe")
                pairs72.replace_report(path, summary)
                _require(_model_stat(model) == model_stat, "model_changed")
                _require(driver79.version() == driver, "driver_changed")
                outer_scheme = pairs72.power()
                data = _short(folder, model)
                _require(driver79.version() == driver, "driver_changed")
                run = _extract(data, files[ENGINE], expected, variant, model_stat)
                if run["power"].startswith("custom-"):
                    # Each isolated child has a different opaque label. It has
                    # already checked its own endpoints. Compare the parent's
                    # endpoints across launches, never labels between processes.
                    _require(outer_scheme.startswith("custom-") and outer_scheme == pairs72.power(),
                             "conditions_changed")
                    run["power"] = outer_scheme
            if runs:
                _require(all(run["id"] != old["id"] for old in runs)
                         and run["start_ms"] >= runs[-1]["end_ms"], "duplicate_or_overlap")
                _require(run["copy_digest"] == runs[0]["copy_digest"], "output_changed")
                _require(run["cache_budget82"] == runs[0]["cache_budget82"], "cache_budget_changed")
                _require(all(run[k] == runs[0][k] for k in ("power", "prompt_tokens", "generated_tokens",
                                                          "draft_limit")), "conditions_changed")
            runs.append(run)
        summary.update(verdict="pass", stage="complete", comparison="exploratory",
                       power_scheme_known=runs[0]["power"] != "unknown",
                       exact_copy_match=True,
                       same_draft_counts=all(all(run[k] == runs[0][k] for k in (
                            "draft_proposed", "draft_accepted", "draft_rounds", "draft_sources"))
                            for run in runs[1:]),
                       medians={v: {metric: median(r["metrics"][metric] for r in runs if r["variant"] == v)
                                    for metric in runs[0]["metrics"]} for v in VERSIONS})
        # Reverse the second pair to retain the B-minus-A convention.
        summary["paired_deltas"] = [
            {key: round(runs[b]["metrics"][key] - runs[a]["metrics"][key], 4)
             for key in runs[0]["metrics"]} for a,b in ((0,1), (3,2))]
    except (Invalid, pairs72.Invalid, Stop) as exc:
        summary.update(verdict="fail", reason=str(exc))
    except subprocess.TimeoutExpired:
        summary.update(verdict="fail", reason="timeout")
    except KeyboardInterrupt:
        summary.update(verdict="fail", reason="cancelled")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError, OverflowError,
            subprocess.SubprocessError):
        summary.update(verdict="fail", reason="package_or_report")
    pairs72.replace_report(path, summary)
    print(summary["verdict"].upper(), summary.get("reason", ""), path.name)
    return 0 if summary["verdict"] == "pass" else 1


def main():
    import probe70

    if os.name != "nt":
        return 2
    print("Vier getrennte Nano-Kurztests, je 65 s Leerlauf. Andere Modelle vorher entladen.")
    print("HIP 10.1 / 10.2 / 10.2 / 10.1. Platz fuer eine volle temporaere Paketkopie erforderlich.")
    if input("Nur nach bestandenem Kurztest fortfahren (ja): ").strip().lower() != "ja":
        print("Abgebrochen. Kein Modellstart.")
        return 0
    model = probe70.select_model()
    if not model:
        return 0
    first = probe70.command(model, 1)[2]
    return series(Path(__file__).resolve().parents[2], first, _model_stat(first))


if __name__ == "__main__":
    from smoke71 import Stop
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError, OSError, ValueError, Stop):
        print("Abbruch. Bitte Vollpaket, Modellteile und Schreibrechte pruefen.")
        raise SystemExit(2)
