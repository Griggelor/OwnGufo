"""Model-free test of both unpacked hosts with the real Gufo bundle."""
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gufo_model as g
from vision_fixture import write_projector

def exercise(folder):
    info = json.loads((folder / "manifest.json").read_bytes())
    native = bool(info["native_overlay"])
    rt = folder / "Adapter/runtime"
    probe = [rt / "python.exe", "-I", "-B", "-u", rt / "probe70.py"]
    check = subprocess.run(probe+["--flash-plan", "--check-install"], capture_output=True, timeout=20)
    if check.returncode or check.stdout.strip() != b"Flash dialog OK":
        raise ValueError(f"Missing file dialog {check!r}")
    valid = info.get("native_generation") == 70
    check = subprocess.run(probe+["--check-install"], capture_output=True, timeout=20)
    if (check.returncode, check.stdout.strip()) != ((0, b"G70 install OK") if valid else
                                                   (2, b"Abbruch matching_G70_required")):
        raise ValueError(f"Incorrect test launcher generation {check!r}")
    with tempfile.TemporaryDirectory(prefix="Gufo check ") as tmp:
        base = Path(tmp)
        # Execute both exact batch files from a different cwd, including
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
        for batch, code, message in (("Nano-Test.cmd", 2, b"Bitte Paket"),
                                     ("Flash-Plan.cmd", 0, b"Flash dialog OK")):
            shutil.copyfile(folder/"Adapter"/batch, shell/batch)
            res = subprocess.run(["cmd.exe", "/d", "/c", str(shell/batch)], input=b"x\r\n", cwd=base,
                                 capture_output=True, timeout=20)
            if res.returncode != code or message not in res.stdout:
                raise ValueError(f"Broken batch launcher {res!r}")
            print("Batch PASS", batch)
        for profile in g.PROFILES[:2]:
            nano = profile.name == "gufo-nano"
            for i in range(1,3 if nano else 5):
                (base / profile.first.replace("00001", f"{i:05d}")).write_bytes(b"GGUF")
            (base / profile.mtp).write_bytes(b"GGUF")
            write_projector(base / g.MMPROJ, nano=nano)
            if not nano:
                offline = subprocess.run(probe+["--flash-plan", "--model", base/profile.first],
                                         capture_output=True, timeout=20)
                out = list((folder/"Adapter").glob("Flash-G70-*.json"))
                if offline.returncode or len(out) != 1:
                    raise ValueError("Offline runner broke")
                data = json.loads(out[0].read_bytes())
                if not data["flash_hold"] or data["verdict"] != "unknown" or data["gpu_est_bytes"] is not None:
                    raise ValueError("Invalid metadata became a known Flash estimate")
                out[0].unlink()
                print("G70 offline runner PASS")
            if valid and not nano:
                bad = subprocess.run(probe+["--model", base/profile.first], capture_output=True, timeout=20)
                if bad.returncode != 2 or bad.stdout.strip() != b"Abbruch nano_only":
                    raise ValueError("Field test did not block Flash")
                print("G70 installed runner PASS")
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
                    code, output = invoke("--memory-check")
                    if code not in (0,2) or b"event=memory_preflight" not in output:
                        raise ValueError("No Windows preflight in installed adapter")
                    if b"strict_allocator=" + str(int(native)).encode() not in output:
                        raise ValueError("Wrong strict allocator capability")
                    wave69 = info.get("native_generation") in (69,70)
                    if b"joint_nano_plan=" + str(int(info.get("native_generation")==70)).encode() not in output:
                        raise ValueError("Wrong G70 native generation")
                    for feature in (b"nano_wait_check=", b"qwen_need="):
                        if feature + str(int(wave69)).encode() not in output:
                            raise ValueError("Incorrect G69 capabilities")
                    if (code == 0) != (b"result=pass" in output):
                        raise ValueError("Wrong admission result")
                    if (b"verified_switch=1" in output) is False:
                        raise ValueError("Missing package identity")
                print("Installed probe PASS", name, profile.name, "native" if native else "stock")
if __name__ == "__main__":
    exercise(Path(sys.argv[1]).resolve())
