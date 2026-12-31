"""Preservation fixture, local-only. Check every pin before writing any file."""
from hashlib import sha256
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import archives as a


class Inputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / "dest"
        self.target.mkdir()
        self.file = self.root / "aggregate"
        self.pins = {}
        with ZipFile(self.file,"w") as z:
            for n in a.LABS:
                payload = ("lab"+str(n)).encode()
                self.pins[f"lab{n}_zip_sha256"] = sha256(payload).hexdigest()
                z.writestr(f"lab{n}.zip",payload)
        m = patch.object(a,"SHA",sha256(self.file.read_bytes()).hexdigest())
        m.start()
        self.addCleanup(m.stop)

    def test_source(self):
        run = dict(id=a.RUN,head_sha=a.REV,head_branch="studio",
                   path=".github/workflows/studio-g87-reproduce.yml",
                   conclusion="success",repository=dict(full_name=a.REPO))
        item = dict(id=a.ID,name="G87-lab-inputs",expired=False,digest="sha256:"+a.SHA,
                    workflow_run=dict(id=a.RUN,head_sha=a.REV))
        a.verify_source(run,item)
        for k in run:
            with self.assertRaises(ValueError):
                a.verify_source(dict(run,**{k: {} if k=="repository" else "wrong"}),item)
        for k in item:
            with self.assertRaises(ValueError):
                a.verify_source(run,dict(item,**{k: {} if k=="workflow_run" else "wrong"}))

    def test_restore_and_existing_file(self):
        a.restore(self.file,self.target,self.pins)
        self.assertEqual(len(list(self.target.iterdir())),9)
        for n in a.LABS:
            self.assertEqual((self.target/f"lab{n}.zip").read_text(),f"lab{n}")
        with self.assertRaisesRegex(ValueError,"old laboratory"):
            a.restore(self.file,self.target,self.pins)

    def test_mutations(self):
        for k in self.pins:
            with self.assertRaisesRegex(ValueError,"wrong lab"):
                a.restore(self.file,self.target,dict(self.pins,**{k:"0"*64}))
        with ZipFile(self.file,"a") as z:
            z.writestr("extra.zip","x")
        with self.assertRaisesRegex(ValueError,"collection"):
            a.restore(self.file,self.target,self.pins)
        with self.assertRaisesRegex(ValueError,"unexpected lab"):
            a.members(self.file,self.pins)
        self.assertFalse(list(self.target.iterdir()))

    def test_rollback(self):
        real=Path.open
        def fail(path,*args,**kwargs):
            if path.name=="lab96.zip":
                raise OSError("no space")
            return real(path,*args,**kwargs)
        with patch.object(Path,"open",fail),self.assertRaisesRegex(OSError,"no space"):
            a.restore(self.file,self.target,self.pins)
        self.assertFalse(list(self.target.iterdir()))


if __name__=="__main__":
    unittest.main()
