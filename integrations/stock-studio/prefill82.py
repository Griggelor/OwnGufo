"""Isolated optional gfx1151 check. Never load a model or change the serving binaries."""
import argparse
import os
from contextlib import ExitStack, contextmanager
from pathlib import Path
import re
import secrets
import shutil
import stat
import statistics
import subprocess
import sys
import tempfile
import time

import adapter_config
import budget67
import hip79
import labcheck83
import labcheck84
import labcheck85
import labcheck86
import labcheck88
import labcheck90
import labcheck92
import labcheck96
import memory_watch
import pairs72
import win_guard

ROOT = Path(__file__).resolve().parents[2]
PROGRAM = "lab82/prefill82.exe"
LIBS = ("rocm_kpack.dll", "amd_comgr.dll", "msvcp140.dll", "vcruntime140.dll",
        "vcruntime140_1.dll")
EXE_SHA = "e272c367ad53ab46d12d1027a858d47e76b12b370a9a1bab6114826a02cf3cb7"
SOURCE = "c104cbe14b999ba4d072e88610d4fa41e0e2ce6a"
END = ("PASS lab=82 mode=hip rows=644 overflow=6 fallback=545 ids=1318912 "
       "mutations=8 selective=6 candidates=5141836")
CASES = ((65536, 512, 1, 256 << 20), (130000, 33, 5, 65536 + 8*33*16*4095))


class Stop(ValueError):
    """Fixed codes only. No driver messages, raw streams or local paths."""


def require(ok, code):
    if not ok:
        raise Stop(code)


def parse(data):
    require(type(data) is bytes and 0 < len(data) <= 8192, "output_size")
    lines = data.decode("ascii").replace("\r\n","\n").split("\n")
    require(len(lines) == 13 and lines[-1] == "" and lines[-2] == END, "incomplete")
    device = re.fullmatch(r"DEVICE arch=gfx1151 wave=32 runtime=([1-9][0-9]{0,9}) driver=([1-9][0-9]{0,9})", lines[0])
    require(device, "device")
    out = dict(arch="gfx1151", wave=32, runtime=int(device[1]), driver=int(device[2]), cases=[],
               rows=644, overflow=6, fallback=545, selective=6, ids=1318912, candidates=5141836, mutations=8)
    for i, (end, rows, failed, size) in enumerate(CASES):
        pos = 1 + 5*i
        require(lines[pos] == f"CASE end={end} rows={rows} per_split=4095 scratch_bytes={size}", "geometry")
        times = {"A":[], "B":[]}
        for j, arm in enumerate("ABBA", pos+1):
            work = rows if arm == "A" else failed
            prefix = f"RECOVERY end={end} rows={rows} arm={arm} work={work} us="
            require(lines[j].startswith(prefix), "order_or_work")
            value = lines[j][len(prefix):]
            require(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})[.][0-9]{3}", value) and
                    0 < float(value) <= 180_000_000, "duration")
            times[arm].append(float(value))
        a, b = times["A"], times["B"]
        out["cases"].append(dict(end=end, rows=rows, failed=failed, scratch_bytes=size,
            full_us=a, selective_us=b,
            selective_change_pct=round(100*(statistics.mean(b)/statistics.mean(a)-1),3),
            shorter_in_both_pairs=all(y < x for x,y in zip(a,b))))
    return out


def capacity(gpu_bytes=1 << 30):
    (size, used, budget, current), ram, commit = budget67._snapshot()
    require(all(type(v) is int and v >= 0 for v in (size, used, budget, current, ram, commit)),
            "memory_unknown")
    # Leave the production reserves plus space for the bounded synthetic job.
    require(min(size-used, budget-current) >= budget67.GPU_RESERVE + gpu_bytes, "gpu_low")
    require(min(ram, commit) >= budget67.HOST_RESERVE + (1 << 30), "host_low")


def _io_reason(phase, exc):
    if isinstance(exc, FileNotFoundError):
        return phase + "_missing"
    if isinstance(exc, PermissionError):
        return phase + "_denied"
    return phase + "_io"


@contextmanager
def _input_step(step):
    """Report only adapter-owned step names, never paths or OS exception text."""
    try:
        yield
    except Stop:
        raise
    except hip79.Invalid as exc:
        # Keep an explicit allowlist even though hip79 currently uses fixed codes.
        code = str(exc)
        if code not in ("duplicate_field", "generation", "binding", "incomplete_package",
                        "package_path", "digest", "engine_identity"):
            code = "invalid"
        raise Stop(step + "_" + code) from None
    except OSError as exc:
        raise Stop(_io_reason(step, exc)) from None
    except KeyError:
        raise Stop(step + "_field_missing") from None
    except (ValueError, TypeError, RecursionError):
        raise Stop(step + "_invalid") from None


def _copy_input(root, name, dest, digest, label):
    with _input_step(label):
        path = root / name
        for item in (path.parent, path):
            entry = item.lstat()
            require(not stat.S_ISLNK(entry.st_mode) and not
                    getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                    label + "_link")
        require(stat.S_ISREG(entry.st_mode) and 0 < entry.st_size <= 128 << 20, label + "_size")
        with path.open("rb") as src, _input_step(label + "_copy"):
            with dest.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            require(hip79._digest(dest) == digest, label + "_binding")


def stage(root, target, trial=None):
    with _input_step("manifest"):
        info = hip79._manifest(root, include_info=True)
        files = info["sha256"]
    if trial is None:
        program, source, digest, key = PROGRAM, SOURCE, EXE_SHA, "lab82"
        source_key = "lab82_source"
    elif trial == "head":
        key, source_key = "head96", "lab96_source"
        program, source, digest = "lab96/head96.exe", labcheck96.SOURCE, labcheck96.EXE_SHA
    elif trial == "qwen":
        key, source_key = "qwen92", "lab92_source"
        program, source, digest = "lab92/qwen92.exe", labcheck92.SOURCE, labcheck92.EXE_SHA
    elif trial == "paths":
        key, source_key = "paths90", "lab90_source"
        program, source, digest = "lab90/paths90.exe", labcheck90.SOURCE, labcheck90.EXE_SHA
    elif trial == "vram":
        key, source_key = "vram88", "lab88_source"
        program, source, digest = "lab88/vram88.exe", labcheck88.SOURCE, labcheck88.EXE_SHA
    elif trial == "short":
        key, source_key = "short86", "lab86_source"
        program, source, digest = "lab86/short86.exe", labcheck86.SOURCE, labcheck86.EXE_SHA
    elif trial == "held":
        key, source_key = "held85", "lab85_source"
        program, source, digest = "lab85/held85.exe", labcheck85.SOURCE, labcheck85.EXE_SHA
    elif trial == "reuse":
        key, source_key = "reuse84", "lab84_source"
        program, source, digest = "lab84/reuse84.exe", labcheck84.SOURCE, labcheck84.EXE_SHA
    else:
        key = trial + "83"
        program, source, digest = f"lab83/{key}.exe", labcheck83.SOURCE, labcheck83.PINS[trial]
        source_key = "lab83_source"
    require(info.get(source_key) == source and info.get(key+"_exe_sha256") == digest, "program_version")
    require(program in files, "program_unlisted")
    require(files[program] == digest, "program_binding")
    require(files[hip79.DEFAULT] == info.get("hip_runtime_sha256"), "hip_binding")
    with _input_step("hip_pin"):
        require(files[hip79.DEFAULT] == (root / hip79.PIN).read_text("ascii").strip(), "hip_pin")
    _copy_input(root, program, target / Path(program).name, digest, "program")
    _copy_input(root, hip79.DEFAULT, target / hip79.DLL, files[hip79.DEFAULT], "hip")
    # Keep the exact package names even on a case-insensitive filesystem.
    for lib in LIBS:
        label = Path(lib).stem
        name = "gufo/" + lib
        require(name in files, label + "_unlisted")
        _copy_input(root, name, target / lib, files[name], label)
    return dict(exe=files[program], hip=files[hip79.DEFAULT], source=source)


def execute(target, check, trial=None):
    # Load the pinned runtime beside the executable. No working directory,
    # user PATH entry or SDK installation is needed for either variant.
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(str(Path(env["SYSTEMROOT"])/part) for part in ("System32", ""))
    programs = {None: "prefill82.exe", "compact": "compact83.exe", "mtp": "mtp83.exe",
                "reuse": "reuse84.exe", "held": "held85.exe", "short": "short86.exe",
                "vram": "vram88.exe", "paths": "paths90.exe", "qwen": "qwen92.exe", "head": "head96.exe"}
    require(trial in programs, "program")
    exe = programs[trial]
    test = "--host" if trial == "mtp" else "--check-install"
    args = [target/exe, test if check else "--run" if trial == "head" else "--run-gfx1151"]
    if check:
        result = subprocess.run(args,cwd=target,env=env,capture_output=True,timeout=25)
        require(result.returncode == 0, "load")
        if trial == "head":
            require(not result.stderr, "head_host")
            return labcheck96.parse(result.stdout, host=True)
        if trial == "qwen":
            require(not result.stderr, "qwen_host")
            return labcheck92.parse(result.stdout, host=True)
        if trial == "paths":
            require(not result.stderr, "paths_host")
            return labcheck90.parse(result.stdout, host=True)
        if trial == "vram":
            return labcheck88.parse(result.stdout,host=True)
        if trial == "short":
            return labcheck86.parse(result.stdout,host=True)
        if trial == "held":
            return labcheck85.parse(result.stdout,host=True)
        if trial == "reuse":
            return labcheck84.parse(result.stdout,host=True)
        if trial:
            return labcheck83.parse(trial, result.stdout, host=True)
        require(result.stdout.strip() == b"PREFILL82 READY", "load")
        return {}
    if trial == "vram":
        # Separate live and saved buffers, one family at a time, plus overhead.
        capacity(labcheck88.SIZE)
    elif trial == "short":
        # Three sign matrices, padded Q8 rows, scales and working space.
        capacity(1536 << 20)
    else:
        capacity()
    # Kill and join before closing pipes. A blocked stdout reader can
    # otherwise postpone the process-tree cleanup indefinitely on timeout.
    failure = []
    def notice(event):
        match = re.fullmatch(r"event=memory_stop phase=load reason=(ram|commit|host_unknown|shared|monitor|gpu_unknown) action=[a-z_]+", event)
        if match:
            failure.append(match[1])

    def guard(watch):
        require(not watch.unhealthy(), "memory_stop" + ("_" + failure[0] if failure else ""))

    with ExitStack() as cleanup:
        with win_guard.child(args,env,cwd=target,capture=True) as proc:
            cleanup.callback(proc.stdin.close)
            cleanup.callback(proc.stdout.close)
            with memory_watch.monitor(proc, notice, strict=True) as watch:
                deadline = time.monotonic() + 180
                while True:
                    guard(watch)
                    require(time.monotonic() < deadline, "timeout")
                    try:
                        output, _ = proc.communicate(timeout=.25)
                        break
                    except subprocess.TimeoutExpired:
                        continue
            # Include a stop racing the last read. A short job can finish
            # before Windows exposes the GPU counters. Record that explicitly.
            guard(watch)
            if trial == "paths" and proc.returncode == 82:
                raise Stop("paths_unregister")
            require(proc.returncode == 0, "operator")
    if trial in ("vram", "paths", "qwen", "head"):
        try:
            result = {"vram":labcheck88, "paths":labcheck90, "qwen":labcheck92, "head":labcheck96}[trial].parse(output)
        except ValueError as exc:
            raise Stop(trial + "_transcript") from exc
        ram, commit, _, _, dedicated, shared = watch.extrema
        require(watch.seen_gpu is True and
                all(type(v) is int and v >= 0 for v in (ram, commit, dedicated, shared)) and
                dedicated > 0, "memory_unknown")
        require(shared < memory_watch._SHARED_STOP_MIB and min(ram, commit) >= memory_watch._HOST_FLOOR_MIB,
                "memory_stop")
        # Peaks are sampled, floored to whole MiB, and include runtime allocations.
        # Coverage is descriptive only. No driver residency or performance claim.
        if trial == "vram":
            peak = 2 * max(case["row_bytes"] for case in result["cases"]) + 4
            result.update(peak_buffer_bytes=peak,
                          dedicated_peak_covers_buffers_mib=dedicated >= peak // (1 << 20))
        result.update(max_dedicated_mib=dedicated, max_shared_mib=shared,
                      min_ram_free_mib=ram, min_commit_free_mib=commit)
    elif trial == "short":
        result = labcheck86.parse(output)
    elif trial == "held":
        result = labcheck85.parse(output)
    elif trial == "reuse":
        result = labcheck84.parse(output)
    else:
        result = labcheck83.parse(trial, output) if trial else parse(output)
    return dict(result, gpu_pair_observed=watch.seen_gpu is True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check-install",action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lab83", dest="trial", choices=tuple(labcheck83.PINS))
    options = {"reuse": (84, "Reuse84"), "held": (85, "Held85"), "short": (86, "Short86"),
               "vram": (88, "VRAM88"), "paths": (90, "Paths90"), "qwen": (92, "Qwen92"), "head": (96, "Head96")}
    for name, (number, _) in options.items():
        mode.add_argument(f"--lab{number}", dest="trial", action="store_const", const=name)
    args = parser.parse_args()
    check, trial = args.check_install, args.trial
    if trial in options:
        number, label = options[trial]
    elif trial is None:
        number, label = 82, "Prefill"
    else:
        number, label = 83, {"mtp": "MTP83", "compact": "Compact83"}[trial]
    if not check:
        print("Nur fuer Radeon 8060S auf Windows. Modelle entladen und laufende Server beenden.")
        if trial == "head":
            print("Nano Q8, drei Zeilen gegen die Viererform. Synthetische Daten ohne Modell.")
        if trial == "qwen":
            print("Qwen4 Q8_0, Register gegen Gruppenspeicher. Sechs Testformen ohne Modell.")
        if trial == "paths":
            print("Gather, Staging und 2 MiB HIP-Hostregistrierung. Kein Modellstart.")
        if trial == "vram":
            print("Synthetische Nano- und Qwen4-Zeilen, bis zu 5,12 GiB Testpuffer. Kein Modellstart.")
        try:
            if input(f"Separaten GPU-{label}-Test ohne Modell starten? [ja/Nein] ").strip().casefold()!="ja":
                print("Abgebrochen. Kein GPU-Test.")
                return 0
        except EOFError:
            print("Abgebrochen. Kein GPU-Test.")
            return 0
    report = dict(verdict="incomplete", lab=number, adapter_revision=adapter_config.ADAPTER_REVISION)
    if trial:
        report["trial"] = trial
    path = None
    phase = "report"
    try:
        require(os.name=="nt", "windows_required")
        if not check:
            prefix = "OwnGufo" if trial in ("paths", "vram", "qwen") else "Nano"
            reserved = ROOT/"Adapter"/(time.strftime(f"{prefix}-G88-{label}-%Y%m%d-%H%M%S-")+secrets.token_hex(6)+".json")
            reserved.touch(exist_ok=False)
            path = reserved
            pairs72.replace_report(path, report)
            print("Bericht", path.name,flush=True)
        phase = "temp_create"
        with tempfile.TemporaryDirectory(prefix="OwnGufo Operator ") as tmp:
            folder = Path(tmp)
            phase = "stage"
            report["inputs"] = stage(ROOT, folder, trial)
            phase = "execute"
            report["operator"] = execute(folder, check, trial)
            phase = "temp_cleanup"
        if trial == "paths" and not check and not report["operator"]["roundtrip_verified"]:
            report["verdict"] = "denied"
        else:
            report["verdict"] = "pass"
    except Stop as exc:
        report.update(verdict="fail",reason=str(exc))
    except OSError as exc:
        report.update(verdict="fail", reason=_io_reason(phase, exc))
    except KeyboardInterrupt:
        report.update(verdict="fail", reason=phase + "_cancelled")
    except (KeyError, TypeError, ValueError, subprocess.SubprocessError):
        report.update(verdict="fail", reason=phase + "_failed")
    if path:
        try:
            pairs72.replace_report(path, report)
        except OSError as exc:
            print("Abbruch", _io_reason("report_write", exc), report.get("reason", ""))
            return 2
    if report["verdict"] == "denied":
        print("Gather und Staging bestanden. Kein Transfernachweis:", report["operator"]["registration"])
        return 3
    if report["verdict"]!="pass":
        print("Abbruch",report["reason"])
        if phase == "temp_create" or "_copy_" in report["reason"]:
            print("Schreibrechte und freien Speicher im Windows-Temp-Ordner pruefen.")
        elif phase == "stage":
            print("Vollstaendiges Paket frisch entpacken. manifest.json, Adapter, gufo und "
                  f"lab{number} im selben Hauptordner belassen. Keine DLLs einzeln ersetzen.")
        return 2
    if trial == "head" and not check:
        op = report["operator"]
        print("Alle Logits bitgleich. Median in ms, Viererform", op["padded_ms"], "Dreierform", op["three_ms"])
    print((label.upper()+" READY" if trial else "PREFILL82 READY") if check else "Operator bestanden. Modellleistung weiterhin separat messen.")
    return 0


if __name__=="__main__":
    sys.exit(main())
