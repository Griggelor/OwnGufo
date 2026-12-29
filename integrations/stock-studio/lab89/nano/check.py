"""G89: compile original Q6 fragments on a little-endian host, no HIP."""
import hashlib
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
raw = (here / 'q6.inc').read_text(encoding='utf-8')
if hashlib.sha256(raw.encode()).hexdigest() != 'a755b781d6c8bf54cb86b5e9e5e8f0a1de6317a8e6cf0012f5b0ac3e12f3933d':
    raise ValueError("Q6 source drift")
with tempfile.TemporaryDirectory(dir=here) as tmp:
    target = Path(tmp) / 'probe'
    subprocess.run(['g++', '-std=c++20', '-O2', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', '-x', 'c++', str(here / 'probe.cpp.in'),
                    '-o', str(target)], check=True, timeout=30)
    subprocess.run([str(target)], check=True, timeout=20)
