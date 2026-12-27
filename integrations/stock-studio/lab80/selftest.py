"""Contract checks on the two known, locally verified historical Actions inputs."""
import sys
import unittest
from zipfile import ZipFile

import resources as r


class Resources(unittest.TestCase):
    def test_baselines(self):
        a,b = (r.image(p) for p in paths)
        self.assertEqual(a[0]["exe_sha256"],"ce99bd7f5198539806bffa74384e5ea0ee65e69d63eef2ba05f1e2601abae3bb")
        self.assertEqual(b[0]["exe_sha256"],"8c313c9a4581f790378ade3f8c29f42955dead9058fa9a615456ca1ff86de7dd")
        self.assertEqual(r.delta(a[1],b[1]), dict(same=122,left=5,right=5))
        self.assertEqual(r.delta(a[2],b[2]), dict(same=4915,left=2,right=6))
        for summary, _, rows in (a,b):
            self.assertEqual(summary["nano_vgpr_spills"],6)
            full = [v for k,v in rows if "nemochonk" in k and "GemmQ8RegWKernel" in k and v[4]]
            self.assertEqual([x[4] for x in full],[29,29])
            self.assertGreater(len(rows),len(set(k for k,_ in rows)))
        self.assertEqual(r.delta([2,2,3],[2,3,3]), dict(same=2,left=1,right=1))

    def test_malformed_pe_and_ccob(self):
        with ZipFile(paths[1]) as z:
            binary = r.read(z,"gufo.exe")
        for bad in (binary[:500],b"bad",binary.replace(b".hip_fat",b".bad_fat")):
            with self.assertRaises(ValueError):
                r.extract(bad)
        section = next(r.sections(binary))
        for bad in (section[:4],section[:97],section[:4]+b"\x02"+section[5:],
                    section[:16]+b"\xff"*8+section[24:]):
            with self.assertRaises(ValueError):
                next(r.bundles(bad))

    def test_bad_device_code(self):
        with ZipFile(paths[1]) as z:
            elf = next(r.bundles(next(r.sections(r.read(z, "gufo.exe")))))
        r.kernels(elf)
        for bad in (elf[:32],elf[:-1],elf.replace(b"gfx1151",b"gfx1150"),elf.replace(b".text\0",b".xxxx\0"),
                    elf.replace(b".vgpr_count",b".xxxx_count")):
            with self.assertRaises((ValueError,KeyError)):
                r.kernels(bad)


if __name__ == "__main__":
    paths = sys.argv[1:]
    unittest.main(argv=[sys.argv[0]])
