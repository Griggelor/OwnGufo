"""Verify the extracted Windows package with Studio's unmodified folder picker.
Pass llama_cpp_path_settings.py from 28affbc99932c51de59b0bb4809c0f0a12edd060
and the extracted hip directory. No Studio settings are read or written.
"""
import hashlib
from pathlib import Path
import sys
import types
from unittest.mock import patch

PIN = "a15fc519279644e63f0945e09cbc38fbe8cbcd83195949233cb1e8760c8da994"


def verify(source, root):
    data = source.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != PIN:
        raise ValueError("Different Studio directory picker revision")
    module = types.ModuleType("folder_probe")
    exec(compile(data, str(source), "exec"), module.__dict__)
    root = root.resolve(strict=True)
    with patch.object(module.sys, "platform", "win32"):
        if module._canonical_directory(str(root)) != root:
            raise RuntimeError("Directory rejected")
        exe = root / "llama-server.exe"
        if module.resolve_llama_server_binary(root) != exe:
            raise RuntimeError("Wrong executable")
        if module.binary_gpu_verdict(exe) != "unknown":
            raise RuntimeError("Unexpected external ggml libraries")
        try:
            module._canonical_directory(str(root.parent))
        except ValueError:
            pass
        else:
            raise RuntimeError("Unexpected candidate in the package root")
    print("G63 Studio folder test PASS. GPU libraries remain private to the Gufo child.")


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
