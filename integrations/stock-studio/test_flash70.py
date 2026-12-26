"""Small synthetic GGUF directories with a metadata-only first split."""
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import flash70


def string(value):
    return pack("<Q", len(value)) + value.encode()


def shard(index, kind=20, rows=18, width=160, name=None, extra=()):
    metadata = [("split.no", pack("<IH", 2, index)), ("split.count", pack("<IH", 2, 4)),
                ("split.tensors.count", pack("<Ii", 5, 3))]
    if not index:
        metadata.extend([("general.architecture", pack("<I", 8)+string("qwen4exp")),
                         ("tokenizer.ggml.tokens", pack("<IIQ", 9, 8, 2)+string("a")+string("b"))])
        for key, value in [("embedding_length_per_layer_input", 160), ("embedding_length", 2560),
                           ("ple.ngram_size", 3), ("ple.heads_per_ngram", 8), ("ple.conv_kernel", 4)]:
            metadata.append(("qwen4exp."+key, pack("<II", 4, value)))
        for key, array in [("head_offsets", range(16)), ("head_vocab_sizes", [1]*16),
                           ("layers", [0]), ("layer_multipliers", [1, 2, 3])]:
            metadata.append(("qwen4exp.ple."+key, pack("<IIQ", 9, 4, len(array))+bytes().join(
                pack("<I", i) for i in array)))
    metadata.extend(extra)
    data = pack("<4sIQQ", b"GGUF", 3, int(index > 0), len(metadata))
    data += b"".join(string(k)+v for k, v in metadata)
    if not index:
        return data, len(data)
    if index == 2:
        data += string(name or "per_layer_token_embd.weight")+pack("<IQQIQ", 2, width, rows, kind, 0)
        length = rows * {20:90, 8:170, 30:320}.get(kind, 90)
    else:
        data += string(name or f"blk.{index}.weight")+pack("<IQIQ", 1, 256, 12, 0)
        length = 144
    return data + bytes(-len(data) % 32 + length), len(data)


class FlashTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.paths = [Path(temp.name)/str(i) for i in range(4)]
        for i, path in enumerate(self.paths):
            path.write_bytes(shard(i)[0])

    def unknown(self, paths=None):
        self.assertEqual(flash70.offline_flash(self.paths if paths is None else paths),
                         dict.fromkeys(("ngram_encoded_bytes", "ngram_rows", "ngram_row_dim",
                                        "ngram_row_bytes", "ngram_ggml_type", "ngram_required_rows")))

    def test_padding_and_no_payload_read(self):
        original = flash70._Header.take

        def bounded(reader, n, skip=False):
            index = int(Path(reader.stream.name).name)
            self.assertLessEqual(reader.pos+n, shard(index)[1])
            return original(reader, n, skip)

        for kind, width in [(20, 90), (8, 170), (30, 320)]:
            self.paths[2].write_bytes(shard(2, kind)[0])
            with patch.object(flash70._Header, "take", bounded):
                self.assertEqual(flash70.offline_flash(self.paths),
                                 dict(ngram_encoded_bytes=18*width, ngram_rows=18,
                                      ngram_row_dim=160, ngram_row_bytes=width,
                                      ngram_ggml_type=kind, ngram_required_rows=16))

    def test_table(self):
        for args in [dict(rows=15), dict(kind=1), dict(kind=6), dict(kind=999), dict(width=32),
                     dict(name="other"), dict(name="blk.1.weight")]:
            self.paths[2].write_bytes(shard(2, **args)[0])
            self.unknown()
        self.paths[2].write_bytes(shard(2, rows=16)[0])
        self.assertEqual(flash70.offline_flash(self.paths)["ngram_encoded_bytes"], 1440)
        self.paths[2].write_bytes(shard(2, rows=16)[0][:-1])
        self.unknown()

    def test_invalid_or_missing(self):
        self.unknown(self.paths[:-1])
        self.unknown(self.paths[::-1])
        self.unknown(self.paths[:3]+[self.paths[2]])
        self.paths[3].unlink()
        self.unknown()
        for data in [b"test", shard(3)[0][:-1], shard(3, extra=[("split.no", pack("<II", 4, 3))])[0],
                     shard(3, extra=[("a", pack("<IIQ", 9, 8, 2**64-1))])[0],
                     shard(3, extra=[("general.architecture", pack("<I", 8)+string("qwen"))])[0]]:
            self.paths[3].write_bytes(data)
            self.unknown()

    def test_every_truncation_of_metadata_split(self):
        data = shard(0)[0]
        for n in range(len(data)):
            self.paths[0].write_bytes(data[:n])
            self.unknown()
