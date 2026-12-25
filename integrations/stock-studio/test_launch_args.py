"""G66 preflight, including the three G65 field failure classes."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import bridge
import gufo_model as g


def metadata(arch, blocks, duplicate=False):
    def string(value):
        return struct.pack("<Q", len(value)) + value

    # A variable length array before the two fields, like a tokenizer.
    fields = [string(b"tokens") + struct.pack("<IIQ", 9, 8, 2) + string(b"a") + string(b"bb"),
              string(b"general.architecture") + struct.pack("<I", 8) + string(arch),
              string(arch + b".block_count") + struct.pack("<II", 4, blocks)]
    if duplicate:
        fields.append(fields[-1])
    return struct.pack("<4sIQQ", b"GGUF", 3, 1, len(fields)) + b"".join(fields)


class LaunchTests(unittest.TestCase):
    def test_field_conflicts_together_before_engine(self):
        for direct in (True, False):
            err = StringIO()
            args = ["--reasoning=SECRET", "--ctx-size", "SECRET", "--load-mode", "SECRET",
                    "--no-mmap", "-ngl", "10", "--port", "0", "-np", "2",
                    "--SECRET", "--api-key-file", "SECRET", "--host=SECRET",
                    "--chat-template-kwargs", '{"SECRET":1}', "--cache-reserve-mib", "0"]
            with redirect_stderr(err), patch.object(bridge, "child") as proc, \
                    patch.object(bridge, "resolve") as resolve, self.assertRaises(ValueError) as caught:
                bridge.main(args, None, direct)
            proc.assert_not_called()
            resolve.assert_not_called()
            msg = str(caught.exception)
            self.assertNotIn("SECRET", msg + err.getvalue())
            for expected in ("--model", "--reasoning", "--ctx-size", "--load-mode", "--no-mmap",
                             "--gufo-native-loading", "--gpu-layers", "Auto or -1", "--parallel",
                             "--host", "--port", "--chat-template-kwargs", "--cache-reserve-mib"):
                self.assertIn(expected, msg)

    def test_private_paths_never_become_profile_diagnostics(self):
        with redirect_stderr(StringIO()) as err, self.assertRaises(ValueError) as caught:
            bridge.main(["--memory-plan", "-m", "SECRET-53692-of-53693.gguf"], None)
        for token in ("SECRET", "53692", "53693"):
            self.assertNotIn(token, err.getvalue() + str(caught.exception))

    def test_duplicates_and_missing_values(self):
        for extra in (["--port", "80"], ["-ngl", "1", "--n-gpu-layers", "-1"],
                      ["--reasoning", "bad", "--reasoning=on"], ["--mmap", "--no-mmap"],
                      ["--no-mmap", "--load-mode", "mmap"], ["--mmap", "--load-mode", "direct"],
                      ["--api-key-file", "--reasoning", "on"], ["--no-mmap=off"],
                      ["--allow-flash-next=false"], ["--lazy-mode", "off", "-lzm", "auto"],
                      ["--reasoning-budget", "5_000"], ["--flash-attn", "SECRET"]):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                bridge.parse(["--port", "80", "--gufo-native-loading", *extra])

    def test_explicit_delegation(self):
        for flag in ("--mmap", "--no-mmap"):
            args = ["--port=80", "--load-mode", "auto", flag]
            with self.assertRaisesRegex(ValueError, "--gufo-native-loading"):
                bridge.parse(args)
            with redirect_stderr(StringIO()) as err:
                self.assertTrue(bridge.parse(args + ["--gufo-native-loading"]).gufo_native_loading)
            self.assertIn("llama_settings=not_applied", err.getvalue())

    def test_offload_requires_output_layer(self):
        with tempfile.TemporaryDirectory() as root:
            for profile, blocks in zip(g.PROFILES, (40, 48, 40, 41)):
                path = Path(root) / profile.first
                arch = b"nemochonk" if profile == g.PROFILES[0] else b"qwen4exp"
                path.write_bytes(metadata(arch, blocks))
                for flag in ("-ngl", "--gpu-layers", "--n-gpu-layers"):
                    args = ["-m", str(path), "--port", "80", flag]
                    with self.assertRaisesRegex(ValueError, "Auto or -1"):
                        bridge.parse(args + [str(blocks)])
                    for full in (blocks + 1, blocks + 2):
                        self.assertEqual(bridge.parse(args + [str(full)]).gpu_layers, str(full))
                path.unlink()

    def test_reserve_and_draft_conflicts_for_selected_profile(self):
        with tempfile.TemporaryDirectory() as root:
            args = ["--port", "88", "-m", root, "--cache-reserve-mib", "1024"]
            nano = Path(root) / g.MODEL
            nano.touch()
            with self.assertRaises(ValueError) as caught:
                bridge.parse(args + ["--dflash-model", "SECRET", "-fa", "off"])
            for name in ("--cache-ram-mib", "--dflash-model", "--flash-attn"):
                self.assertIn(name, str(caught.exception))
            self.assertNotIn("SECRET", str(caught.exception))
            nano.unlink()
            (Path(root) / g.PROFILES[1].first).touch()
            bridge.parse(args + ["-fa", "auto", "-ctk", "f16", "-ctv", "auto"])

    def test_unproven_offload(self):
        for alias in ("auto", "Auto", "all", "-1", "999", "9999"):
            bridge.parse(["--direct", "-ngl", alias])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / g.MODEL
            for bad in (b"GGUF", metadata(b"nemochonk", 40)[:-1], metadata(b"nemochonk", 40, True),
                        metadata(b"nemochonk", 0), metadata(b"qwen4exp", 40)):
                path.write_bytes(bad)
                with self.assertRaisesRegex(ValueError, "Auto or -1"):
                    bridge.parse(["--direct", "-m", root, "-ngl", "42"])
            path.write_bytes(metadata(b"nemochonk", 40))
            bridge.parse(["--direct", "-m", root, "-ngl", "41"])
