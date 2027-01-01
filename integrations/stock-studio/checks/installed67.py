"""Model-free test of both unpacked hosts with the real Gufo bundle."""
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gufo_model as g
from adapter_config import NATIVE88, memory_options
from vision_fixture import write_projector


def parse_real_arguments(exe, base, profile, mode):
    """Run the actual parser without allowing a server to start, even for the negative control."""
    first = base / profile.first
    for name in (first.name, first.name.replace("-00001-", "-00002-"),
                 profile.mtp if mode == "mtp" else profile.dflash):
        (base / name).write_bytes(b"GGUF")
    write_projector(base / g.MMPROJ, nano=profile.name == "gufo-nano")
    parts = g.resolve(str(first), mtp_model=str(base/profile.mtp) if mode == "mtp" else None)
    if parts.mode != mode:
        raise ValueError("Wrong drafter")
    variants = [(parts, 0 if mode == "mtp" else 2048)]
    if mode == "dflash2":
        variants.append((parts, 0))
    if profile.name == "gufo-nano":
        variants.extend((parts, cap) for cap in (512, 1024, 2048))
        text_only = g.resolve(str(first), studio=True, no_mmproj_auto=True)
        if text_only.mmproj is not None:
            raise ValueError("Implicit projector in text-only mode")
        variants.append((text_only, 0))
    for selected, cap in variants:
        cmd = g.command(exe, selected, 5010, "-G88 alias", 8192)
        cmd.insert(2, "--no-download")
        if profile.name == "gufo-nano":
            cmd += ["--stream-experts=false"]
        cmd += memory_options(SimpleNamespace(cache_ram_mib=cap, cache_reserve_mib=8192), selected)
        for bad in (False, True):
            args = cmd.copy()
            if bad:
                args[args.index("--context")+1] = "invalid_integer"
            result = subprocess.run(args + ["--help"], capture_output=True, timeout=30, cwd=exe.parent)
            output = result.stdout + result.stderr
            if ((bad and (not result.returncode or b"invalid_integer" not in output))
                    or (not bad and (result.returncode or b"--speculative" not in output))):
                raise ValueError(f"Native CLI parsing failed {mode} {bad} {cap} {output[:600]!r}")
    print("G88 parser PASS", profile.name, mode)


def hip_copies(folder, base):
    """Build both private trees with the shipped interpreter. No model or GPU."""
    rt = folder / "Adapter/runtime"
    verify = """
import driver79, hip79, os, pairs72, re, subprocess, sys
from adapter_config import identity, NATIVE88
from pathlib import Path
from tempfile import TemporaryDirectory
root = Path(sys.argv[1])
files = hip79._manifest(root)
scheme = pairs72.power()
assert pairs72.valid_scheme(scheme)
print("G88 power probe", pairs72._status(scheme))
assert re.fullmatch(r'unknown|[0-9]{1,5}(?:[.][0-9]{1,5}){3}', driver79.version())
for variant in 'AB':
    with TemporaryDirectory(prefix='control with space ') as tmp:
        target = Path(tmp)
        expected = hip79._copy(root, target, files, variant)
        runtime = target / 'Adapter/runtime'
        assert (runtime / 'hip71.sha256').read_text('ascii').strip() == expected
        assert hip79._digest(target / hip79.ENGINE) == files[hip79.ENGINE]
        assert not (root / hip79.ENGINE).samefile(target / hip79.ENGINE)
        assert not (target / 'manifest.json').exists()
        # The installed host must resolve its own pin and CLI from a foreign cwd.
        cli = [runtime / 'python.exe', '-I', '-B', runtime / 'probe70.py', '--check-install']
        assert subprocess.check_output(cli,timeout=25).strip() == b'G88 install OK'
        result = subprocess.run([target / hip79.ENGINE, 'serve', '--no-download', 'llm', '--help'],
                                capture_output=True, timeout=30, cwd=target / 'gufo')
        assert result.returncode == 0 and b'--speculative' in result.stdout+result.stderr
    assert not target.exists()
    assert identity(root / 'gufo') == (NATIVE88, files[hip79.ENGINE])
    print("G88 isolated HIP copy PASS", variant)
"""
    subprocess.run([rt/"python.exe", "-I", "-B", "-c", verify, folder], cwd=base,
                   check=True, timeout=180)


def exercise(folder):
    info = json.loads((folder / "manifest.json").read_bytes())
    if info["adapter"] != "G88" or info.get("package_version") != "G89":
        raise ValueError("Expected G88 adapter manifest")
    native = bool(info["native_overlay"])
    rt = folder / "Adapter/runtime"
    probe = [rt / "python.exe", "-I", "-B", "-u", rt / "probe70.py"]
    lab = [*probe[:-1], rt/"prefill82.py"]
    for name, args, banner in (("Head", ["--lab96"], b"HEAD96 READY"),
                               ("Qwen4-Kernel", ["--lab92"], b"QWEN92 READY"),
                               ("Pfade", ["--lab90"], b"PATHS90 READY"),
                               ("VRAM", ["--lab88"], b"VRAM88 READY"),
                               ("Prefill", [], b"PREFILL82 READY"),
                               ("MTP", ["--lab83", "mtp"], b"MTP83 READY"),
                               ("Kompakt", ["--lab83", "compact"], b"COMPACT83 READY"),
                               ("Reuse", ["--lab84"], b"REUSE84 READY"),
                               ("Register", ["--lab85"], b"HELD85 READY"),
                               ("Shortlist", ["--lab86"], b"SHORT86 READY")):
        check = subprocess.run(lab+args+["--check-install"],capture_output=True,timeout=60)
        if check.returncode or check.stdout.strip()!=banner:
            raise ValueError(f"{name} installation check failed {check!r}")
        launcher = (f"{name}.cmd" if name == "Qwen4-Kernel" else
                    f"{name}-Test.cmd" if name in ("VRAM", "Pfade") else f"Nano-{name}.cmd")
        cancelled = subprocess.run(["cmd.exe", "/d", "/c", str(folder/"Adapter"/launcher)],
                                   capture_output=True,input=b"nein\r\nx\r\n",timeout=30)
        if cancelled.returncode or b"Abgebrochen. Kein GPU-Test." not in cancelled.stdout:
            raise ValueError(f"{name} cancellation failed {cancelled!r}")
        print(f"G88 optional {name} operator load + cancel PASS")
    decline = subprocess.run(["cmd.exe", "/d", "/c", str(folder/"Adapter/Flash-Ereignisse.cmd")],
                             input=b"nein\r\nx\r\n", capture_output=True, timeout=30)
    if decline.returncode or b"Abgebrochen." not in decline.stdout or list((folder/"Adapter").glob("Flash-G64-Ereignisse-*.json")):
        raise ValueError("Unexpected event report without consent")
    print("G88 local event summary cancellation PASS")
    valid = type(info.get("native_generation")) is int and info["native_generation"] == 88
    for host in ("llama-server.exe", "Gufo-Direct.exe"):
        banner = subprocess.check_output([folder / "Adapter" / host, "--version"], timeout=20)
        if b"Gufo Studio G88, package G89," not in banner or (valid and NATIVE88.encode() not in banner):
            raise ValueError(f"Wrong adapter version in {host}")
    check = subprocess.run(probe+["--flash-plan", "--check-install"], capture_output=True, timeout=20)
    if check.returncode or check.stdout.strip() != b"Flash dialog OK":
        raise ValueError(f"Missing file dialog {check!r}")
    check = subprocess.run(probe+["--check-install"], capture_output=True, timeout=20)
    if (check.returncode, check.stdout.strip()) != ((0, b"G88 install OK") if valid else
                                                   (2, b"Abbruch matching_G88_required")):
        raise ValueError(f"Incorrect test launcher generation {check!r}")
    check_ref = subprocess.run([*probe[:-1], rt/"compare87.py", "--check-install"],
                               capture_output=True, timeout=20, input=b"")
    if check_ref.returncode or check_ref.stdout.strip() != b"G88 reference OK":
        raise ValueError(f"Broken reference check {check_ref!r}")
    subprocess.run([*probe[:-1], rt/"qwen88.py", "--check-install"], timeout=25, check=True)
    subprocess.run([*probe[:-1], rt/"series88.py", "--check-install"], timeout=25, check=True)
    for v in ("workloads88.py","continuation88.py","bench89.py","policy89.py"):
        subprocess.run([*probe[:-1], rt/v, "--check-install"], timeout=25, check=True)
    subprocess.run([*probe[:-1], rt/"warm88.py", "--check-install"], timeout=25, check=True)
    for launcher in ("Nano-Alltag-G89", "Nano-G89", "Nano-G89-Lang", "Nano-Cache-G89", "Nano-Cache-G89-Plus",
                     "Nano-Vergleich-G89"):
        run = subprocess.run(["cmd.exe", "/d", "/c", str(rt.parent/(launcher+".cmd"))],
                             input=b"nein\r\nx\r\n", timeout=30, capture_output=True)
        if run.returncode or b"[ja/Nein]" not in run.stdout:
            raise ValueError(f"G89 cancellation failed {launcher} {run.stdout[:240]!r}")
    check89 = subprocess.run(["cmd.exe", "/d", "/c", "Nano-Analyse-G89.cmd", "--check-install"],
                             cwd=rt.parent, input=b"x\r\n", timeout=30, capture_output=True)
    if check89.returncode or b"G89 MTP" not in check89.stdout:
        raise ValueError(f"G89 offline analysis arguments {check89!r}")
    print("G89 launchers cancelled before model selection")
    for flags in (["--lab88","observe"], ["--lab88","mx","--long-context"], ["--lab87"], ["--lab87", "--long-context"], ["--verify-trial"], ["--studio-sample", "--long-context"], ["--studio-sample"], ["--qwen-budget"], ["--host-trial"], ["--filter-trial"], ["--q8-trial"], ["--boundary"], ["--prefill-cancel"], ["--plus"], ["--long-test"], ["--long-agent"], ["--switch-test"], ["--series"], ["--compare-6001"], ["--compare-6001", "--long-context"]):
        extra = subprocess.run(probe+flags+["--check-install"], capture_output=True, timeout=20, input=b"")
        if (extra.returncode, extra.stdout) != (check.returncode, check.stdout):
            raise ValueError(f"Field launcher generation mismatch {extra!r}")
    with tempfile.TemporaryDirectory(prefix="Gufo check ") as tmp:
        base = Path(tmp)
        # Verify the packaged, isolated interpreter can import the common
        # event parser with no additional PYTHONPATH and a foreign cwd.
        trace = base / "probe with spaces.log"
        trace.write_text("event=nano_wait final_us=73 path=PRIVATE\n"
                         "event=nano_penalty83 result=compact\n"
                         "event=nano_penalty83 result=full result=PRIVATE\n"
                         "event=nano_decode84 action=copy proposed=4 accepted=2\n"
                         "event=studio_probe84 source=cached\n"
                         "event=media_skip84 reason=coverage\n"
                         "event=nano_direct87 reason=context\n"
                         "event=nano_head87 rows=3 tokens=3 exact=1 stage=submitted\n"
                         "event=nano_head mode=PRIVATE\n", encoding="utf-8")
        raw = subprocess.check_output([rt/"python.exe", "-I", "-B", folder/"Adapter/diagnose.py", trace],
                                      timeout=20, cwd=base)
        diag = json.loads(raw)
        if (diag["native87"] != dict(scope="log", direct={"context":1}, head_submission=3)
                or diag["native83"] != dict(scope="log", penalty_compact=True, invalid=True)
                or diag["native84"] != dict(scope="log", copy=dict(rounds=1, proposed=4, accepted=2))
                or diag["studio84"] != dict(scope="log", probe_cached=1, media_coverage=1)):
            raise ValueError("Broken G88 observations")
        detail = json.loads(raw)["nano_native"]
        if b"PRIVATE" in raw or detail["issues"] != ["head_marker"] or detail["prefill_finish"]["total_us"] != 73:
            raise ValueError("Broken packaged diagnostics")
        trace.write_text(
            "event=nano_cost79 source=tree proposed=2 accepted=2 rows=3 depth=2 draft_us=10 wait_us=5 "
            "verify_us=7 round_us=20 mode=0 direct=0 inline_ids=1 fast81=1 probe81=1 skip81=1 "
            "greedy81=0 guided81=1 possible81=0 private=PRIVATE\n"
            "event=memory_window phase=idle samples=2 gpu_pairs=2 handle_samples81=2 "
            "first_handles81=102 last_handles81=133 min_handles81=102 max_handles81=133\n"
            "event=memory_summary phase=idle pal_override81=one\n"
            "event=strict_vram phase=pin_host result=device status=1 status=0\n", encoding="utf-8")
        raw = subprocess.check_output([rt/"python.exe", "-I", "-B", folder/"Adapter/diagnose.py", trace],
                                      timeout=20, cwd=base)
        diag = json.loads(raw)
        host81 = diag["nano_native"]["observed_host81"]
        if (b"PRIVATE" in raw or host81["guided81"] != 1 or host81["skip81"] != 1
                or diag["memory_sampled"]["idle"]["handles81"]["last"] != 133
                or diag["memory_summary"][0]["pal_override81"] != "one"
                or diag["chat_run_status"] != "failed" or diag["guard_anomalies81"] != 1):
            raise ValueError("G88 diagnostic coverage")
        print("G88 isolated diagnostics PASS")
        if valid:
            hip_copies(folder, base)
            # Run the unchanged launcher in the final tree, from another
            # directory. Declining must stop before any picker or model I/O.
            for name in ("Nano-Labor.cmd", "Nano-Labor-Lang.cmd", "Nano-Verifikation.cmd", "Nano-Studio-Lang.cmd", "Nano-Studio.cmd", "Qwen4-Modellcheck.cmd", "Qwen4-Budget.cmd", "Nano-Host.cmd", "Nano-Filter.cmd", "Nano-Q8.cmd", "Nano-Grenze.cmd", "Nano-Abbruch.cmd", "Nano-ROCm.cmd", "Nano-Serie.cmd", "Nano-Lang.cmd", "Nano-Agent.cmd", "Nano-Wechsel.cmd", "Nano-131k.cmd"):
                result = subprocess.run(["cmd.exe", "/d", "/c", str(folder/"Adapter"/name)],
                                        cwd=base, capture_output=True, input=b"nein\r\nx\r\n", timeout=30)
                if result.returncode or b"Abgebrochen. Kein Modellstart." not in result.stdout:
                    raise ValueError(f"Incorrect opt-out {result!r}")
                print("Fresh cancel PASS", name)
            for idx, mode in ((0,"mtp"), (2,"mtp"), (2,"dflash2"), (3,"dflash2")):
                parse_real_arguments(folder/"gufo/gufo.exe", base, g.PROFILES[idx], mode)
            for name in ("llama-server.exe", "Gufo-Direct.exe"):
                for idx, cap in ((2, "auto"), (2, "6144"), (3, "auto"), (3, "6144")):
                    cmd = [folder/"Adapter"/name, "-m", base/g.PROFILES[idx].first, "-c", "262112",
                           "--cache-ram", cap, "--memory-plan"]
                    run = subprocess.run(cmd, capture_output=True, timeout=20, cwd=base)
                    output = run.stdout + run.stderr
                    if (run.returncode or b"event=engine_contract" in output or not all(token in output for token in (
                            b"event=qwen_budget82 requested_mib=" + cap.encode() + b" selected_mib=0",
                            f"profile={g.PROFILES[idx].name} context=262112 slots=1 draft=dflash2".encode(),
                            b"checkpoint_bytes=off reserve_bytes=8589934592"))):
                        raise ValueError(f"G88 Qwen4 preview failed {name} {cap} {output[:800]!r}")
                print("G88 Qwen4 preview PASS", name)
        # Execute all exact batch files from a different cwd, including
        # spaces and non-ASCII in the path. Only the model picker is replaced.
        shell = base / "Gufo Ü Test"
        shutil.copytree(rt, shell / "runtime")
        script = shell / "runtime/probe70.py"
        body = script.read_text(encoding="utf-8")
        marker = '    args = parser.parse_args()'
        assert body.count(marker) == 1
        script.write_text(body.replace(marker, marker+'\n    args.check_install = True'), encoding="utf-8")
        shutil.copyfile(folder/"Adapter/llama-server.exe", shell/"llama-server.exe")
        # No gufo folder here. A Nano launcher must reject this layout and
        # preserve the nonzero exit status through pause.
        for batch, code, message in (("Nano-Labor.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Labor-Lang.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Verifikation.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Studio-Lang.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Studio.cmd", 2, b"Bitte Paket"),
                                     ("Qwen4-Budget.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Host.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Filter.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Q8.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Test.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Plus.cmd", 2, b"Bitte Paket"),
                                     ("Nano-6001.cmd", 2, b"Bitte Paket"),
                                     ("Nano-131k.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Serie.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Wechsel.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Agent.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Lang.cmd", 2, b"Bitte Paket"),
                                     ("Nano-Auswertung.cmd", 1, b"no_pair"),
                                     ("Flash-Plan.cmd", 0, b"Flash dialog OK")):
            shutil.copyfile(folder/"Adapter"/batch, shell/batch)
            res = subprocess.run(["cmd.exe", "/d", "/c", str(shell/batch)], input=b"x\r\n", cwd=base,
                                 capture_output=True, timeout=20)
            if res.returncode != code or message not in res.stdout:
                raise ValueError(f"Broken batch launcher {res!r}")
            print("Batch PASS", batch)
        if valid:
            # The copied adapter has the exact pins. A stale local HIP DLL
            # must fail even on the device-list route, before loading HIP.
            wrong = shell / "gufo"
            wrong.mkdir()
            shutil.copyfile(folder/"gufo/gufo.exe", wrong/"gufo.exe")
            for name in ("amdhip64_7.dll", "amdhip64.dll"):
                (wrong/name).write_bytes(b"stale copy")
            for flag in ("--version", "--list-devices"):
                res = subprocess.run([shell/"llama-server.exe", flag], cwd=base,
                                     capture_output=True, timeout=20)
                if res.returncode != 2 or b"Unmatched G88 HIP runtime" not in res.stderr:
                    raise ValueError(f"Stale runtime not rejected {res!r}")
            print("G88 stale runtime PASS")
            (shell/"runtime/native88.index").write_text("0", encoding="ascii")
            res = subprocess.run([shell/"llama-server.exe", "--list-devices"], cwd=base,
                                 capture_output=True, timeout=20)
            if res.returncode != 2 or b"Invalid G88 engine index" not in res.stderr:
                raise ValueError(f"Bad native index not rejected {res!r}")
            print("G88 index PASS")
        for profile in g.PROFILES[:2]:
            nano = profile.name == "gufo-nano"
            for i in range(1,3 if nano else 5):
                (base / profile.first.replace("00001", f"{i:05d}")).write_bytes(b"GGUF")
            (base / profile.mtp).write_bytes(b"GGUF")
            write_projector(base / g.MMPROJ, nano=nano)
            if not nano:
                offline = subprocess.run(probe+["--flash-plan", "--model", base/profile.first],
                                         capture_output=True, timeout=20)
                out = list((folder/"Adapter").glob("Flash-G88-*.json"))
                if offline.returncode or len(out) != 1:
                    raise ValueError("Offline runner broke")
                data = json.loads(out[0].read_bytes())
                if (data.get("adapter_revision") != "G88" or data.get("launch_allowed") is not False
                        or len(data["context_scenarios"][data["draft"]]) != 5):
                    raise ValueError("Missing G88 offline Flash matrix")
                if not data["flash_hold"] or data["verdict"] != "unknown" or data["gpu_est_bytes"] is not None:
                    raise ValueError("Invalid metadata became a known Flash estimate")
                out[0].unlink()
                print("G88 offline runner PASS")
            if valid and not nano:
                bad = subprocess.run(probe+["--model", base/profile.first], capture_output=True, timeout=20)
                if bad.returncode != 2 or bad.stdout.strip() != b"Abbruch nano_only":
                    raise ValueError("Field test did not block Flash")
                print("G88 installed runner PASS")
            for name in ("llama-server.exe", "Gufo-Direct.exe"):
                cmd = [folder / "Adapter" / name, "-m", base / profile.first, "--port", "5010", "-c", "131072"]
                def invoke(*extra):
                    result = subprocess.run(cmd + list(extra), cwd=base, capture_output=True, timeout=20)
                    output = result.stdout + result.stderr
                    if b"event=memory_plan" not in output or b"event=engine_contract" in output:
                        raise ValueError("Missing or unexpected engine activity during preflight")
                    return result.returncode, output
                code, output = invoke("--memory-plan")
                if code or (not nano and b"flash_hold=1" not in output):
                    raise ValueError("Offline check failed")
                if nano:
                    if native and not all(s in output for s in (
                            b"strict=1 verified_switch=0 offline=1 preview_native=1",
                            b"checkpoint_bytes=2147483648 reserve_bytes=8589934592")):
                        raise ValueError("Offline preview did not use native Nano defaults")
                    code, output = invoke("--memory-check")
                    if valid and not all(s in output for s in (b"event=nano_budget82", b"selected_mib=",
                                                                b"working_mib=3072", b"startup_mib=512")):
                        raise ValueError("Installed adapter missed the G88 cache budget")
                    if code not in (0,2) or b"event=memory_preflight" not in output:
                        raise ValueError("No Windows preflight in installed adapter")
                    if b"strict_allocator=" + str(int(native)).encode() not in output:
                        raise ValueError("Wrong strict allocator capability")
                    wave69 = info.get("native_generation") in (69,70,71,72,73,79,80,81,82,83,84,85,86,87,88)
                    if b"joint_nano_plan=" + str(int(info.get("native_generation") in (70, 71, 72, 73, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88))).encode() not in output:
                        raise ValueError("Wrong joint Nano generation")
                    for feature in (b"nano_wait_check=", b"qwen_need="):
                        if feature + str(int(wave69)).encode() not in output:
                            raise ValueError("Incorrect G69 capabilities")
                    if (code == 0) != (b"result=pass" in output):
                        raise ValueError("Wrong admission result")
                    if (b"verified_switch=1" in output) is False:
                        raise ValueError("Missing package identity")
                    if valid and name == "llama-server.exe":
                        code, out = invoke("--memory-check", "--no-mmproj-auto", "--cache-ram", "0")
                        if code not in (0, 2) or not all(k in out for k in (
                                b"projector=off", b"checkpoint_bytes=off", b"vision_bytes=0",
                                b"event=nano_budget82 requested_mib=0 selected_mib=0", b"event=memory_preflight")):
                            raise ValueError("Installed text-only budget mismatch")
                print("Installed probe PASS", name, profile.name, "native" if native else "stock")
if __name__ == "__main__":
    exercise(Path(sys.argv[1]).resolve())
