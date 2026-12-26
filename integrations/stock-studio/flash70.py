"""Read only GGUF v3 LE directories. No engine, device, logs or payload reads.

gufo-org/gufo 3eeeacf6a1f974599e2a107c0fa2f1bc203a47d3
src/families/qwen/qwen4exp_model/{config.hpp,config.cpp,weights.cpp,ngram.cpp}
kFlashNextGeometry, Config::FromGguf, ModelWeights::Bind and NgramTable::Open.
GGML IDs from src/formats/gguf/cpp/gguf_reader.hpp. The converter may pad rows.
Encoded bytes exclude alignment and imply neither placement nor peak memory.
Assumes ordered target splits selected by gufo_model. Directory consistency
cannot establish payload integrity, model identity or engine compatibility.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import struct

_FIELDS = ("ngram_encoded_bytes", "ngram_rows", "ngram_row_dim", "ngram_row_bytes",
           "ngram_ggml_type", "ngram_required_rows")
_SCALARS = {0:"B", 1:"b", 2:"H", 3:"h", 4:"I", 5:"i", 6:"f", 7:"?", 10:"Q", 11:"q", 12:"d"}
# GGML elements and encoded bytes per block, also for neighbouring tensors.
_BLOCKS = {0:(1,4), 1:(1,2), 2:(32,18), 3:(32,20), 6:(32,22), 7:(32,24),
           8:(32,34), 9:(32,36), 10:(256,84), 11:(256,110), 12:(256,144), 13:(256,176),
           14:(256,210), 15:(256,292), 16:(256,66), 17:(256,74), 18:(256,98),
           19:(256,50), 20:(32,18), 21:(256,110), 22:(256,82), 23:(256,136),
           26:(1,4), 29:(256,56), 30:(1,2), 39:(32,17)}
_PLE = "qwen4exp.ple."
_ARRAYS = {_PLE+"head_offsets":16, _PLE+"head_vocab_sizes":16,
           _PLE+"layers":1, _PLE+"layer_multipliers":3}


def _require(condition):
    if not condition:
        raise ValueError("Unsupported GGUF directory")


class _Header:
    def __init__(self, stream):
        self.stream = stream
        self.size = os.fstat(stream.fileno()).st_size
        self.limit = min(self.size, 32 << 20)
        self.pos = 0
        self.strings_left = 800_000

    def take(self, n, skip=False):
        self.pos += n
        _require(self.pos <= self.limit)
        if skip:
            self.stream.seek(self.pos)
            return
        value = self.stream.read(n)
        _require(len(value) == n)
        return value

    def number(self, fmt="I"):
        return struct.unpack("<"+fmt, self.take(struct.calcsize("<"+fmt)))[0]

    def name(self, limit):
        n = self.number("Q")
        _require(0 < n <= limit)
        return self.take(n).decode("ascii")

    def value(self, key):
        kind = self.number()
        if kind == 8:
            if key == "general.architecture":
                return self.name(64)
            self.take(self.number("Q"), skip=True)
        elif kind == 9:
            element, count = self.number(), self.number("Q")
            if element == 8:
                self.strings_left -= count
                _require(self.strings_left >= 0)
                for _ in range(count):
                    self.take(self.number("Q"), skip=True)
            elif key in _ARRAYS:
                _require(count == _ARRAYS[key] and element not in (6, 7, 12))
                return tuple(self.number(_SCALARS[element]) for _ in range(count))
            else:
                self.take(count * struct.calcsize("<"+_SCALARS[element]), skip=True)
        elif kind in (6, 7, 12):
            self.take(struct.calcsize("<"+_SCALARS[kind]), skip=True)
        else:
            return self.number(_SCALARS[kind])

    def directory(self, index, names):
        _require(self.take(8) == b"GGUF\x03\0\0\0")
        count, kv = self.number("Q"), self.number("Q")
        _require((count or index == 0) and count <= 16384 and kv <= 4096)
        meta = {}
        for _ in range(kv):
            key = self.name(256)
            _require(key not in meta)
            meta[key] = self.value(key)
        _require(meta["split.no"] == index and meta["split.count"] == 4)
        align = meta.get("general.alignment", 32)
        _require(align in (32, 64, 128, 256, 512, 4096))
        spans = []
        table = None
        for _ in range(count):
            name = self.name(64)
            _require(name not in names)
            names.add(name)
            rank = self.number()
            _require(1 <= rank <= 4)
            shape = tuple(self.number("Q") for _ in range(rank))
            kind, offset = self.number(), self.number("Q")
            block, width = _BLOCKS[kind]
            _require(min(shape) > 0 and shape[0] % block == 0 and offset % align == 0)
            length = math.prod(shape) // block * width
            spans.append((offset, offset + length))
            if name == "per_layer_token_embd.weight":
                _require(kind in (6, 8, 20, 30) and rank == 2 and shape[0] == 160)
                table = (length, shape[1], kind)
        end = 0
        for start, stop in sorted(spans):
            _require(start >= end)
            end = stop
        if spans:
            _require((self.pos + align - 1) // align * align + end <= self.size)
        return meta, table, sum(stop - start for start, stop in spans)


def offline_flash(paths: list[Path], *, inventory=False) -> dict:
    """Return a complete table description or uniformly unknown fields."""
    keys = _FIELDS + (("target_tensor_bytes", "target_other_tensor_bytes",
                       "target_non_tensor_bytes") if inventory else ())
    try:
        tensors = total = 0
        _require(len(paths) == 4)
        names = set()
        table = None
        for index, path in enumerate(paths):
            _require(path.is_file())
            with path.open("rb", buffering=0) as stream:
                reader = _Header(stream)
                meta, found, payload = reader.directory(index, names)
                tensors += payload
                total += reader.size
            if index == 0:
                first = meta
            for key, value in meta.items():
                if key in ("split.tensors.count", "general.architecture") or key.startswith("qwen4exp."):
                    _require(first[key] == value)
            _require(meta["split.tensors.count"] == first["split.tensors.count"])
            if found:
                table = found
        _require(table and len(names) == first["split.tensors.count"])
        _require(first["general.architecture"] == "qwen4exp"
                 and first["qwen4exp.embedding_length_per_layer_input"] == 160
                 and first["qwen4exp.embedding_length"] == 2560
                 and first[_PLE+"ngram_size"] == 3 and first[_PLE+"heads_per_ngram"] == 8
                 and first[_PLE+"conv_kernel"] == 4 and 0 <= first[_PLE+"layers"][0] < 48
                 and (first[_PLE+"layers"][0]+1) % 4 != 0
                 and min(first[_PLE+"layer_multipliers"]) >= 0)
        # Reject explicit contradictions even in partial metadata fixtures.
        for key, expected in (("attention.head_count_kv", 2), ("attention.key_length", 256),
                              ("attention.value_length", 256), ("full_attention_interval", 4),
                              ("attention.indexer.key_length", 128), ("hyper_connection.count", 4),
                              ("ssm.conv_kernel", 4), ("ssm.state_size", 128),
                              ("ssm.group_count", 16), ("ssm.time_step_rank", 48)):
            _require(first.get("qwen4exp."+key, expected) == expected)
        nextn = first.get("qwen4exp.nextn_predict_layers", 0)
        _require(nextn in (0, 1) and first.get("qwen4exp.block_count", 48+nextn) == 48+nextn)
        offsets, sizes = first[_PLE+"head_offsets"], first[_PLE+"head_vocab_sizes"]
        _require(min(offsets) >= 0 and min(sizes) > 0)
        required = max(a+b for a, b in zip(offsets, sizes))
        length, rows, kind = table
        _require(required <= min(rows, 0xffffffff))
        values = (length, rows, 160, length // rows, kind, required)
        if inventory:
            values += (tensors, tensors - length, total - tensors)
        return dict(zip(keys, values, strict=True))
    except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError):
        return dict.fromkeys(keys)
