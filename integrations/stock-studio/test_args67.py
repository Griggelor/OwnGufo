"""Studio launch compatibility without pretending to apply llama.cpp controls."""
from contextlib import redirect_stderr
from io import StringIO
from types import SimpleNamespace
import unittest

from adapter_config import memory_options
from bridge import parse


class StudioArgs67(unittest.TestCase):
    def launch(self, *flags):
        with redirect_stderr(StringIO()) as log:
            args = parse(["--port=8091", *flags])
        return args, log.getvalue()

    def test_cache_translation(self):
        parts = SimpleNamespace(profile=SimpleNamespace(name="gufo-nano"))
        for flag in ("--cache-ram", "-cram"):
            for value, expected in (("0", "off"), ("13", "13631488")):
                args, _ = self.launch(flag, value, "-c8192")
                self.assertEqual(args.ctx_size, 8192)
                self.assertEqual(memory_options(args, parts), ["--cache-ram-bytes", expected])
            args, log = self.launch(flag + "=auto")
            self.assertIsNone(args.cache_ram_mib)
            self.assertIn("cache_ram=auto", log)
            for value in ("-1", "unlimited", str(2**43), "SECRET"):
                with self.assertRaisesRegex(ValueError, "--cache-ram") as caught:
                    self.launch(flag, value)
                self.assertNotIn("SECRET", str(caught.exception))
            with self.assertRaisesRegex(ValueError, "more than once"):
                self.launch(flag, "auto", "--cache-ram-mib=0")
        with self.assertRaises(ValueError):
            self.launch("--cache-ram-mib=auto")

    def test_load_delegation(self):
        for mode in ("none", "mmap", "mlock", "mmap+mlock", "dio", "direct"):
            with self.assertRaisesRegex(ValueError, "--gufo-native-loading"):
                self.launch("-lm", mode)
            args, log = self.launch("--gufo-native-loading", "-lm=" + mode, "-lzm", "on-direct")
            self.assertEqual((args.load_mode, args.lazy_mode), ([mode], ["on-direct"]))
            self.assertIn("llama_settings=not_applied flags=--load-mode,--lazy-mode", log)
        self.launch("-lm", "auto", "-lzm=auto")
        with self.assertRaisesRegex(ValueError, "--gufo-native-loading"):
            self.launch("-lzm=on-direct")
        for flags in (("-lm=dio", "--mmap"), ("-lm=mmap+mlock", "--no-mmap"),
                      ("-lm=mlock", "--mmap"), ("-lm=auto", "--load-mode=dio")):
            with self.assertRaises(ValueError):
                self.launch("--gufo-native-loading", *flags)

    def test_engine_controls(self):
        args, log = self.launch()
        self.assertIsNone(args.expert_mode)
        self.assertFalse(args.strict_vram)
        self.assertNotIn("not_applied", log)
        for mode in ("auto", "stream", "resident"):
            args, _ = self.launch("--expert-mode", mode, "--strict-vram")
            self.assertEqual(args.expert_mode, mode)
            self.assertTrue(args.strict_vram)
        for flags in (("--strict-vram=false",), ("--expert-mode=other",),
                      ("--expert-mode=stream", "--expert-mode=resident")):
            with self.assertRaises(ValueError):
                self.launch(*flags)

    def test_unapplied_controls_are_visible(self):
        _, log = self.launch("-b", "371", "-ub", "13", "-t", "4", "-tb", "5", "-fit", "on",
                             "-ctk", "f16", "-ctv", "auto", "-fa", "on", "--jinja",
                             "--no-context-shift", "--alias", "SECRET")
        for name in ("--batch-size", "--ubatch-size", "--threads", "--threads-batch", "--fit",
                     "--cache-type-k", "--cache-type-v", "--flash-attn", "--jinja", "--no-context-shift"):
            self.assertIn(name, log)
        self.assertIn("owner=gufo llama_settings=not_applied", log)
        self.assertNotIn("371", log)
        self.assertNotIn("SECRET", log)

    def test_draft_depth_unavailable(self):
        for flag in ("--draft-max", "--spec-draft-n-max"):
            with self.assertRaisesRegex(ValueError, "draft depth") as caught:
                self.launch(flag, "4")
            self.assertIn(flag, str(caught.exception))
