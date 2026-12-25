"""Contract checks with real G66 startup and a substituted child boundary."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import adapter_config as cfg
import bridge as b
import gufo_model as g
from vision_fixture import write_projector


class Launch(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        for name in (g.MODEL, g.SECOND, g.MTP, 'gufo.exe'):
            (self.root / name).write_bytes(b'GGUF')
        write_projector(self.root / g.MMPROJ)
        self.base = ['-m', str(self.root / g.MODEL), '--port', '52342']
        self.logs = StringIO()
        self.started = []

    def launch(self, label, options=(), env=None):
        def start(args, key, build, child_env, home):
            self.started.append((args, child_env, build(55444)))
            return 0
        with patch.dict(b.os.environ, env or {}, clear=True), patch.object(b, 'get_key', return_value='key'), \
             patch.object(b, 'identity', return_value=(label, 'a'*64)), \
             patch.object(b, 'run_studio', side_effect=start), redirect_stderr(self.logs):
            return b.main(self.base + list(options), self.root)

    def test_exact_engine_switches_no_stale_argv(self):
        for label in ('Gufo-ci-c8fe0858', 'Gufo-v0.44.0', 'Gufo-v0.45.0', 'external', 'OwnGufo-G64'):
            self.assertEqual(self.launch(label, env={'LLAMA_API_KEY':'private','GUFO_BAD':'private'}), 0)
        self.assertEqual([cmd.count('--no-download') for _, _, cmd in self.started], [1,0,1,0,0])
        self.assertEqual([a.prepared_ids for a, _, _ in self.started], [False]*4+[True])
        self.assertTrue(all(not env for _, env, _ in self.started))
        self.assertIn('engine=fixed policy=engine fix=present', self.logs.getvalue())
        self.assertIn('engine=stock45 policy=engine fix=absent', self.logs.getvalue())
        self.assertNotIn('private', self.logs.getvalue())

    def test_opt_in_only_exact_045_nano_mtp(self):
        for label in ('Gufo-ci-c8fe0858', 'Gufo-v0.44.0', 'external', 'OwnGufo-G64'):
            with self.assertRaisesRegex(ValueError, 'nano-queues'):
                self.launch(label, ['--nano-queues','3'])
        for profile, mode in [('gufo-qwen4-q4','mtp'),('gufo-nano','dflash2')]:
            with self.assertRaisesRegex(ValueError, 'nano-queues'):
                cfg.queue_policy('Gufo-v0.45.0', profile, mode, '3', {})
        self.assertFalse(self.started)
        self.launch('Gufo-v0.45.0', ['--nano-queues','3'])
        self.assertEqual(self.started[0][1], {'GPU_MAX_HW_QUEUES':'3'})
        self.assertIn('policy=probe3', self.logs.getvalue())

    def test_respect_inherited_queue_budget(self):
        env = {'GPU_MAX_HW_QUEUES':'private'}
        with self.assertRaisesRegex(ValueError, 'GPU_MAX_HW_QUEUES') as err:
            self.launch('Gufo-v0.45.0', ['--nano-queues','3'], env)
        self.assertFalse(self.started)
        for label in ('Gufo-ci-c8fe0858', 'Gufo-v0.45.0'):
            self.launch(label, env=env)
            self.assertEqual(self.started[-1][1], env)
        self.assertNotIn('private', str(err.exception)+self.logs.getvalue())
        self.assertIn('policy=inherited', self.logs.getvalue())

    def test_live_version_contract(self):
        args = b.parse(['--port','4444','--alias','nano'])
        service = type('S', (), {'args':args})()
        row = dict(id='nano', context_length=262144, architecture={'input_modalities':['text','image']})
        props = dict(total_slots=1, model_alias='nano', modalities={'vision':True},
                     default_generation_settings={'n_ctx':262144}, build_info='Gufo 0.45.0 private')
        for label in ('Gufo-v0.44.0','Gufo-v0.45.0','Gufo-ci-c8fe0858','external'):
            args.engine_label = label
            with patch.object(b,'request_json', side_effect=[(200, {'status':'ready'}),
                    (200, {'data':[row]}), (200, props)]), redirect_stderr(self.logs):
                if label == 'Gufo-v0.44.0':
                    with self.assertRaisesRegex(RuntimeError,'version'):
                        b.ready(service)
                else:
                    self.assertTrue(b.ready(service))
        self.assertNotIn('private',self.logs.getvalue())
