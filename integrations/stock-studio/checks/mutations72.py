"""Opt-in Linux negative controls. Always execute modified copies in fresh folders."""
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Hiding a guard must trip its own assertion, not a syntax or compiler error.
CASES = (
    ("lookup", "tie order", "lookup.inc", "len > best_len", "len >= best_len"),
    ("lookup", "oldest window boundary", "lookup.inc", "i >= lo +", "i > lo +"),
    ("lookup", "short suffix", "lookup.inc", "len >= kLookupMinMatch", "len > kLookupMinMatch"),
    ("lookup", "extended draft", "lookup.inc", "best_len >= kLookupLong", "best_len > kLookupLong"),
    ("lookup", "pending token", "lookup.inc", "history.size() ? current", "history.size() ? 0"),
    ("pins", "transient Windows reservation", "apply.py",
     "if (!platform::DirectHostPin())", "if (true)"),
    ("native", "deferred memory", "apply.py", "need.growth_bytes), need.later_bytes)",
     "need.growth_bytes), 0)"),
    ("native", "unexpected device", "apply.py", "need.managed_bytes || need.npu_bytes ||",
     "need.managed_bytes || false ||"),
    ("native", "stale host credit", "apply.py", "if (platform::StrictAvailableBytes() < kHostFloor)",
     "if (false && platform::StrictAvailableBytes() < kHostFloor)"),
)


def trial(root, clean, name):
    return subprocess.run([sys.executable, "-B", f"checks/{name}72_test.py", clean],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=root, timeout=120)


def main(clean):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for name in sorted({case[0] for case in CASES}):
        if trial(ROOT,clean,name).returncode:
            raise RuntimeError(f"Unmodified {name} must pass first")
    for test, case, path, before, after in CASES:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            for sub in ("native68", "native70", "native71", "native72", "checks"):
                shutil.copytree(ROOT/sub, folder/sub, ignore=shutil.ignore_patterns("__pycache__"))
            p = folder / "native72" / path
            s = p.read_text(encoding="utf-8")
            if s.count(before) != 1:
                raise RuntimeError(f"Review mutation location for {case}")
            p.write_text(s.replace(before,after), encoding="utf-8")
            result = trial(folder,clean,test)
            if result.returncode == 0 or b"SIGABRT" not in result.stdout or b"Assertion" not in result.stdout:
                raise RuntimeError(f"{case} did not trigger a control assertion: {result.stdout[-480:]!r}")
            print(f"DETECTED {case}", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
