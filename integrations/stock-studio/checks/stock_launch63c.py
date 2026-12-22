"""Isolated contract test for Studio launch arguments.

Run with Python -I, a local copy of Unsloth's studio/backend/core/inference/
llama_cpp.py at 28affbc99932c51de59b0bb4809c0f0a12edd060, and the trusted
OwnGufo integrations/stock-studio directory. Never reads Studio settings.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import textwrap
from types import SimpleNamespace
from unittest.mock import Mock

PIN = "23f7a3783542de49e4280bcf229e3310c621fecee07becc8c3b85d578e4d3dde"


def verify(source, adapter):
    lines = source.read_text(encoding="utf-8").split("\n")
    reasoning = lines[16126:16138]
    spec = lines[56855:57557]
    fixture = "\n".join(reasoning + spec) + "\n"
    if hashlib.sha256(fixture.encode()).hexdigest() != PIN:
        raise ValueError("Unexpected Studio argument builders")
    # Keep the original emitters intact. Fix only discovery and device inputs.
    scope = dict(json=json, logger=Mock(), _MTP_MIN_SIZE_B=3, _SPEC_KIND_CAPABILITY={},
                 _canonicalize_spec_mode=lambda mode: mode,
                 _extra_args_set_spec_type=lambda args: False,
                 _is_mtp_model_name=lambda *args: False,
                 _is_gemma_mtp_name=lambda *args: False,
                 _extract_model_size_b=lambda *args: 95)
    functions = "\n".join(reasoning) + "\n" + textwrap.dedent("\n".join(spec))
    exec(compile(functions, str(source), "exec"), scope)
    sys.path.insert(0, str(adapter.resolve(strict=True)))
    import bridge
    caps = {"supports_reasoning_flag": False, "mtp_token": None}
    cases = 0
    for mode in ("auto", "off"):
        for path in (None, "synthetic-mtp.gguf"):
            probe = SimpleNamespace(_nextn_predict_layers=0, _kv_lora_rank=None, _architecture="nemochonk",
                                    _auto_mtp_slower_than_ngram=lambda *args: False,
                                    _auto_mtp_crashes_prebuilt=lambda *args: False,
                                    probe_server_capabilities=lambda binary: caps)
            flags = scope["_build_speculative_flags"](
                probe, speculative_type=mode, spec_draft_n_max=None, extra_args=[], model_identifier="Nano",
                model_path=None, gpus=True, binary=None, eagle3_draft_path="", mtp_trained=False,
                mtp_draft_path=path)
            if flags != (["--spec-default"] if mode == "auto" else []):
                raise RuntimeError("Unexpected speculation marker")
            for kw in ({}, {"enable_thinking": False}, {"reasoning_effort": "high", "preserve_thinking": True}):
                more = scope["_build_launch_reasoning_args"](caps, kw)
                args = bridge.parse(["--port", "8001", "--parallel", "1", *flags, *more, "--mmproj", "mock.gguf"])
                if (args.spec_default, args.mmproj, args.chat_template_kwargs) != (mode == "auto", "mock.gguf", kw):
                    raise RuntimeError("Launch argument contract failed")
                cases += 1
    print("G63c Studio launch arguments PASS", cases)


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
