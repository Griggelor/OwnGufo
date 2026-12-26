"""Optional Linux negative controls. Never edit the original overlay or upstream."""
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# A failed assertion in the host binary, a rejected transformation and a
# failed source check are different signals. Do not accept a broken compiler.
CASES = (
    ("no growth", "capacity.hpp", "need.state_bytes, need.growth_bytes", "need.state_bytes, 0", "SIGABRT"),
    ("raw heap", "apply.py", "page ? bytes : DeviceHeapBytes(bytes)", "page ? bytes : bytes", "SIGABRT"),
    ("host plan", "capacity.hpp", 'if (!HostFits(host, "host_plan"))',
     'if (false && !HostFits(host, "host_plan"))', "SIGABRT"),
    ("cache byte", "cache.hpp", "requested <= available - reserve", "requested < available - reserve", "SIGABRT"),
    ("launch digest", "load2615.json", "aa812192ed9f6cbad8eedf8a4d9d3feee84acede",
     "ba812192ed9f6cbad8eedf8a4d9d3feee84acede", "differs from #2615"),
    ("managed", "capacity.hpp", "need.managed_bytes ||", "false ||", "SIGABRT"),
    ("direct pins", "host.hpp", 'if (!HostFits(bytes, "pin_direct"))',
     'if (false && !HostFits(bytes, "pin_direct"))', "SIGABRT"),
    ("session table", "apply.py", "Multiply(sessions, Add(need.session_host_bytes, table))",
     "Multiply(sessions, need.session_host_bytes)", "AssertionError"),
)


def run(root, clean):
    return subprocess.run([sys.executable, "-B", "checks/native71_test.py", clean],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=root, timeout=90)


def main(clean):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if run(ROOT, clean).returncode:
        raise RuntimeError("The unmodified test must pass first")
    for case, name, before, after, signal in CASES:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            for sub in ("native68", "native70", "native71", "checks"):
                shutil.copytree(ROOT/sub, folder/sub)
            path = folder / "native71" / name
            source = path.read_text(encoding="utf-8")
            if source.count(before) != 1:
                raise RuntimeError("Review mutation location for " + case)
            path.write_text(source.replace(before, after), encoding="utf-8")
            result = run(folder, clean)
            if result.returncode == 0 or signal.encode() not in result.stdout:
                raise RuntimeError(f"{case} failed to fire as expected {result.stdout[-350:]!r}")
            print(f"DETECTED {case} ({signal})", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
