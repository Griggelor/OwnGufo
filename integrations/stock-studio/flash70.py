"""Read only GGUF v3 LE directories. No engine, device, logs or payload reads.

gufo-org/gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518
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
           _PLE+"layers":1, _PLE+"layer_multipliers":3,
           "qwen4exp.rope.dimension_sections":4, "dflash.target_layers":5}
_GEOMETRY = {
    "embedding_length": 2560, "hyper_connection.count": 4, "hyper_connection.low_rank": 320,
    "full_attention_interval": 4, "attention.head_count": 24, "attention.head_count_kv": 2,
    "attention.key_length": 256, "rope.dimension_count": 64,
    "attention.indexer.head_count": 4, "attention.indexer.key_length": 128, "attention.indexer.top_k": 2048,
    "ssm.conv_kernel": 4, "ssm.state_size": 128, "ssm.group_count": 16, "ssm.time_step_rank": 48,
    "ssm.inner_size": 6144, "expert_count": 512, "expert_used_count": 10,
    "expert_feed_forward_length": 640, "expert_shared_feed_forward_length": 640,
    "rope.dimension_sections": (11, 11, 10, 0),
}
_SHARED_FLOATS = ("qwen4exp.rope.freq_base", "qwen4exp.attention.layer_norm_rms_epsilon")
_INVENTORY = ("target_tensor_bytes", "target_other_tensor_bytes", "target_non_tensor_bytes",
              "target_geometry_complete", "target_context_length", "target_vocab_rows",
              "target_expert_tensor_bytes", "device_expert_request_bytes",
              "device_expert_heap_if_dedicated_bytes", "target_layers_complete",
              "device_vocab_base_heap_bytes", "device_q6_head_mtp_extra_heap_bytes",
              "host_expert_repack_largest_bytes", "device_ple_weights_heap_if_dedicated_bytes")
_ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError)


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

    def skip_strings(self, count):
        # Even empty strings need eight bytes each. Only read ahead within
        # that proven minimum, never into tensor data. This avoids hundreds
        # of thousands of unbuffered seeks in real tokenizer directories.
        block = b""
        offset = 0
        for remaining in range(count, 0, -1):
            if len(block) - offset < 8:
                tail = block[offset:]
                block = tail + self.take(min(65536, 8*remaining) - len(tail))
                offset = 0
            offset += 8 + struct.unpack_from("<Q", block, offset)[0]
            if offset > len(block):
                self.take(offset - len(block), skip=True)
                block = b""
                offset = 0

    def integers(self, element, count):
        # The Rust GGUF reader widens BOOL arrays to unsigned integers.
        # Read raw bytes first so invalid booleans cannot collapse to True.
        _require(element in (0, 1, 2, 3, 4, 5, 7, 10, 11))
        if element == 7:
            raw = self.take(count)
            _require(all(v <= 1 for v in raw))
            return tuple(raw)
        return tuple(self.number(_SCALARS[element]) for _ in range(count))

    def value(self, key):
        kind = self.number()
        if kind == 8:
            if key == "dflash.target_feature":
                n = self.number("Q")
                _require(n <= 64)
                return self.take(n).decode("ascii")
            if key in ("general.architecture", "general.type", "clip.projector_type"):
                return self.name(64)
            self.take(self.number("Q"), skip=True)
        elif kind == 9:
            element, count = self.number(), self.number("Q")
            if key in ("clip.vision.image_mean", "clip.vision.image_std"):
                _require(count == 3 and element in (6, 12))
                return tuple(self.number(_SCALARS[element]) for _ in range(count))
            if key == "clip.vision.is_deepstack_layers":
                _require(count == 27 and element in (0, 2, 4, 7, 10))
                return self.integers(element, count)
            if key == "qwen4exp.attention.compress_ratios":
                _require(count in (48, 49))
                return self.integers(element, count)
            if element == 8:
                self.strings_left -= count
                _require(self.strings_left >= 0)
                self.skip_strings(count)
            elif key in _ARRAYS:
                _require(count == _ARRAYS[key] or (key == _PLE+"layers" and count == 0))
                return self.integers(element, count)
            else:
                self.take(count * struct.calcsize("<"+_SCALARS[element]), skip=True)
        elif kind in (6, 12):
            value = self.number(_SCALARS[kind])
            if key in _SHARED_FLOATS or key == "clip.vision.attention.layer_norm_epsilon":
                return struct.unpack("<f", struct.pack("<f", value))[0]
        elif kind == 7:
            value = self.number("B")
            _require(value in (0, 1))
            if key in ("clip.has_vision_encoder", "clip.use_gelu"):
                return bool(value)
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
        if index is None:
            _require(meta.get("split.no", 0) == 0 and meta.get("split.count", 1) == 1
                     and meta.get("split.tensors.count", count) == count)
        else:
            _require(meta["split.no"] == index and meta["split.count"] == 4)
        align = meta.get("general.alignment", 32)
        _require(align in (32, 64, 128, 256, 512, 4096))
        spans = []
        table = None
        for _ in range(count):
            name = self.name(64)
            _require(name not in names)
            rank = self.number()
            _require(1 <= rank <= 4)
            shape = tuple(self.number("Q") for _ in range(rank))
            kind, offset = self.number(), self.number("Q")
            block, width = _BLOCKS[kind]
            _require(min(shape) > 0 and shape[0] % block == 0 and offset % align == 0)
            length = math.prod(shape) // block * width
            names[name] = (shape, kind, length)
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
    keys = _FIELDS + (_INVENTORY if inventory else ())
    try:
        tensors = total = 0
        _require(len(paths) == 4)
        names = {}
        table = None
        for index, path in enumerate(paths):
            _require(path.is_file())
            with path.open("rb", buffering=0) as stream:
                reader = _Header(stream)
                meta, found, payload = reader.directory(index, names)
                _require(os.fstat(stream.fileno()).st_size == reader.size)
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
        _require(first["general.architecture"] == "qwen4exp")
        geometry = _geometry(first, draft=False)
        required = _ple(first, draft=False)
        length, rows, kind = table
        _require(required <= min(rows, 0xffffffff))
        values = (length, rows, 160, length // rows, kind, required)
        result = dict(zip(_FIELDS, values, strict=True))
        if inventory:
            result.update(target_tensor_bytes=tensors, target_other_tensor_bytes=tensors-length,
                          target_non_tensor_bytes=total-tensors, target_geometry_complete=int(geometry),
                          target_context_length=first.get("qwen4exp.context_length"))
            result.update(_trunk(names, first[_PLE+"layers"][0]))
            # Private data for Config::MtpMatches, removed before reporting.
            result["_mtp_constants"] = tuple(first.get(k) for k in _SHARED_FLOATS)
        return result
    except _ERRORS:
        return dict.fromkeys(keys)


def _ple(meta, *, draft):
    # Config::FromGguf permits the draft to omit PLE entirely. If present,
    # its hash geometry must be valid even though the draft binds no table.
    layers = meta.get(_PLE+"layers", ())
    if draft and layers == ():
        return 0
    _require(isinstance(layers, tuple) and len(layers) == 1 and 0 <= layers[0] < 48
             and (draft or (layers[0]+1) % 4 != 0)
             and meta["qwen4exp.embedding_length_per_layer_input"] == 160
             and meta[_PLE+"ngram_size"] == 3 and meta[_PLE+"heads_per_ngram"] == 8
             and meta[_PLE+"conv_kernel"] == 4 and min(meta[_PLE+"layer_multipliers"]) >= 0)
    if draft or _PLE+"eos_token_id" in meta:
        _require(0 <= meta[_PLE+"eos_token_id"] <= 0xffffffff)
    offsets, sizes = meta[_PLE+"head_offsets"], meta[_PLE+"head_vocab_sizes"]
    _require(min(offsets) >= 0 and min(sizes) > 0)
    required = max(a+b for a, b in zip(offsets, sizes))
    _require(required <= 0xffffffff)
    return required


def _geometry(meta, *, draft):
    # Config::Validated. Report the PLE table on partial metadata, but never
    # infer that unobserved values match. An explicit contradiction is fatal.
    data = {k[9:]: v for k, v in meta.items() if k.startswith("qwen4exp.")}
    nextn = data.get("nextn_predict_layers", 0)
    _require(nextn in (0, 1) and (not draft or nextn == 1))
    checks = dict(_GEOMETRY, block_count=48+nextn)
    for key, expected in checks.items():
        _require(data.get(key, expected) == expected)
    _require(data.get("attention.value_length", 256) == 256)
    if "attention.compress_ratios" in data:
        ratios = data["attention.compress_ratios"]
        _require(len(ratios) == 48+nextn and ratios[:48] == (0, 0, 0, 4)*12
                 and ratios[-1] in (0, 4))
    if "context_length" in data:
        _require(0 < data["context_length"] <= 0x7fffffff)
    for key in ("rope.freq_base", "attention.layer_norm_rms_epsilon"):
        if key in data:
            _require(type(data[key]) is float and 0 < data[key] and math.isfinite(data[key]))
    required = set(checks) | {"attention.compress_ratios", "context_length", "rope.freq_base",
                              "attention.layer_norm_rms_epsilon"}
    if not draft:
        required.add("ple.eos_token_id")
    return required <= data.keys()


def _heap(size):
    # hip::DeviceHeapBytes, a heap accounting model, not WDDM usage.
    return size if size <= 1 << 20 else (size + (2 << 20) - 1) // (2 << 20) * (2 << 20)


def _experts(names, layers):
    requests = []
    packed = repack = 0
    for layer in layers:
        for part in ("gate", "up", "down"):
            tensor = names.get(f"blk.{layer}.ffn_{part}_exps.weight")
            if tensor is None:
                return None
            dims, kind, length = tensor
            packed += length
            # Only BF16 routed experts take CopyAsQ8_0. K-quants stay encoded.
            if kind == 30:
                length = math.prod(dims)//32*34
                repack = max(repack, length)
            requests.append(length + 4096)
    return packed, sum(requests), sum(map(_heap, requests)), repack


def _dense_upload(names, *, mtp):
    """Single-rank Uploader::Layer and Mixer at 4da5cd87 after directory validation.

    Count retained allocations, not file tensors. Report both conversion
    sources and the temporary combined MTP projection outside that sum.
    PLE, vocabulary, vision and routed experts each have their own ledger.
    """
    retained = conversions = c12 = temporary = 0

    def heap(n):
        return _heap(n + 4096)

    def upload(n):
        nonlocal retained
        retained += heap(n)

    def kind(name):
        return names[name + ".weight"][1]

    def encoded(t, cols, rows):
        block, size = _BLOCKS[t]
        _require(cols % block == 0)
        return cols // block * rows * size

    def matrix(t, cols, rows, *, half=False, mixer=False):
        nonlocal c12
        if t in (13, 14) or (mixer and t == 30):
            t = 8
        upload(encoded(t, cols, rows))
        # HalfProjection allocates this side buffer even if encoding fails.
        # Ordinary Projection uses a separate rule. None of the plain BF16
        # projections here has input width divisible by 2048.
        if half and t == 30 and (cols % 2048 == 0 or cols == 512):
            blocks = cols * rows // 32
            c12 += _heap(blocks * 49 + (blocks // 100 + 16) * 64)

    def group(parts):
        # Slice the fused file representation back into logical projections.
        # Equal Q8/Q5_K/Q6_K stacks and BF16 half stacks each get one tail.
        t = parts[0][0]
        if t in (8, 13, 14, 30) and all(t == k for k, _ in parts):
            matrix(t, 2560, sum(n for _, n in parts), half=True)
        else:
            for k, n in parts:
                matrix(k, 2560, n)

    def mixer(prefix, inject):
        nonlocal conversions
        upload(10240*4)
        matrix(kind(prefix+"_up"), 320, 10240, mixer=True)
        fused = inject and prefix+"_down_inject.weight" in names
        down = kind(prefix + ("_down_inject" if fused else "_down"))
        matrix(down, 10240, 320, mixer=True)
        if inject:
            # HcInjectUploadFor and CopyF32. Slice independently of down.
            t = down if fused else kind(prefix+"_inject")
            if t == 8:
                conversions += heap(encoded(t, 10240, 4))
            upload(encoded(0 if t in (8, 13, 30) else t, 10240, 4))

    if not mtp:
        mixer("output_hc", False)
    for i in ((48,) if mtp else range(48)):
        p = f"blk.{i}."
        for name in ("hc_attn", "hc_ffn"):
            mixer(p+name, True)
        # Stack router and shared gate as F32, then narrow to one F16 stack.
        conversions += heap(2560*513*4)
        upload(2560*513*2)
        for part in ("gate", "up", "down"):
            cols, rows = (640, 2560) if part == "down" else (2560, 640)
            matrix(kind(p+"ffn_"+part+"_shexp"), cols, rows, half=True)
        if mtp or i % 4 == 3:
            group([(kind(p+"attn_"+k), r) for k, r in (("q", 12288), ("k", 512), ("v", 512))])
            matrix(kind(p+"attn_output"), 6144, 2560, half=True)
            for k, rows in (("q", 512), ("k", 128)):
                upload(256*4)
                matrix(kind(p+"indexer."+k+"_proj"), 2560, rows)
                upload(128*4)
        else:
            if p+"attn_qkv_gate.weight" in names:
                t = kind(p+"attn_qkv_gate")
                group([(t, 10240), (t, 6144)])
            else:
                group([(kind(p+"attn_qkv"), 10240), (kind(p+"attn_gate"), 6144)])
            if p+"ssm_beta_alpha.weight" in names:
                t = kind(p+"ssm_beta_alpha")
            else:
                t = kind(p+"ssm_beta")
                _require(t == kind(p+"ssm_alpha"))  # Stack rejects mixed formats.
            if t == 8:
                conversions += heap(encoded(8, 2560, 96))
            conversions += heap(2560*96*4)
            upload(2560*96*2)
            for n in (4*10240, 48, 48, 128):
                upload(n*4)
            matrix(kind(p+"ssm_out"), 6144, 2560, half=True)
        if mtp:
            upload(2560*4)
            upload(10240*4)
            t = kind(p+"nextn.eh_proj")
            part = encoded(8 if t in (13, 14) else t, 2560, 2560)
            temporary = heap(2*part)
            upload(part)
            upload(part)
            before_head = retained
            mixer(p+"nextn.hc_head", False)
            head = retained - before_head

    prefix = "device_mtp_" if mtp else "device_target_"
    fields = {prefix+"dense_heap_bytes": retained+c12, prefix+"c12_heap_bytes": c12,
              prefix+"conversion_source_heap_bytes": conversions}
    if mtp:
        fields["device_mtp_combined_temporary_heap_bytes"] = temporary
        fields["device_mtp_final_mixer_heap_bytes"] = head
    return fields


def _trunk(names, ple):
    """Single rank, no tensor parallel slicing. Keep PLE and routed experts disjoint."""
    result = dict.fromkeys(_INVENTORY[5:])
    result["target_layers_complete"] = 0
    if "token_embd.weight" not in names:
        return result
    shape, kind, _ = names["token_embd.weight"]
    _require(len(shape) == 2 and shape[0] == 2560 and shape[1] <= 0xffffffff
             and kind in (0, 1, 8, 14, 20, 30))
    result["target_vocab_rows"] = shape[1]
    # Uploader::Model: IQ4_NL/Q6_K input embeddings are re-encoded as
    # Q8_0. Tied output aliases them. An independent Q6_K head stays Q6_K
    # and only MTP adds a Q8_0 copy for its draft tables and prefix.
    q8 = shape[1] * 80 * 34
    result["host_embedding_repack_bytes"] = q8 if kind in (14, 20) else 0
    embedding = q8 if kind in (14, 20) else names["token_embd.weight"][2]
    base = _heap(embedding + 4096)
    extra = 0
    if "output.weight" in names:
        out, kind, size = names["output.weight"]
        _require(len(out) <= 3 and out+(1,)*(3-len(out)) == shape+(1,) and kind in (0, 1, 8, 14, 30))
        base += _heap(size + 4096)
        if kind == 14:
            extra = _heap(q8 + 4096)
    result.update(device_vocab_base_heap_bytes=base, device_q6_head_mtp_extra_heap_bytes=extra)
    result["target_layers_complete"] = int(_layers_present(names, range(48), ple))
    if result["target_layers_complete"]:
        # rocm/device_model.cpp:Projection, Copy and Widened. PLE table
        # storage is separate. Both projections have 2560 input columns,
        # so BF16 never meets AddBf16C12's 2048-column divisibility test.
        prefix = f"blk.{ple}.ple_"
        weights = 0
        for part in ("key", "value", "norm_key", "norm_query", "norm_conv", "conv1d"):
            dims, kind, size = names[prefix + part + ".weight"]
            if part == "conv1d":
                size = math.prod(dims) * 4
            elif kind in (13, 14):
                size = math.prod(dims) // 32 * 34
            weights += _heap(size + 4096)
        result["device_ple_weights_heap_if_dedicated_bytes"] = weights
        result.update(_dense_upload(names, mtp=False))
    expert = _experts(names, range(48))
    if expert is None:
        return result
    packed, requested, heap, repack = expert
    result.update(host_expert_repack_largest_bytes=repack, target_expert_tensor_bytes=packed, device_expert_request_bytes=requested,
                  device_expert_heap_if_dedicated_bytes=heap)
    return result


def _layers_present(names, layers, ple=None):
    """weights.cpp inventory for both split and fused converter layouts."""
    dense = (0, 1, 8, 13, 14, 30)
    present = True

    def check(key, shape, kinds=(0,)):
        nonlocal present
        tensor = names.get(key)
        if tensor is None:
            present = False
            return
        dims, kind, _ = tensor
        # The binder treats missing second and third dimensions as one.
        _require(len(dims) <= 3 and dims+(1,)*(3-len(dims)) == shape+(1,)*(3-len(shape))
                 and kind in kinds)

    def mixer(prefix, inject=False):
        check(prefix+"_norm.weight", (10240,))
        check(prefix+"_up.weight", (320, 10240), dense)
        if inject and prefix+"_down_inject.weight" in names:
            check(prefix+"_down_inject.weight", (10240, 324), dense)
        else:
            check(prefix+"_down.weight", (10240, 320), dense)
            if inject:
                check(prefix+"_inject.weight", (10240, 4), (0, 8, 13, 30))

    if ple is not None:
        mixer("output_hc")
    for i in layers:
        p = f"blk.{i}."
        mixer(p+"hc_attn", True)
        mixer(p+"hc_ffn", True)
        check(p+"ffn_gate_inp.weight", (2560, 512))
        check(p+"ffn_gate_inp_shexp.weight", (2560,))
        for part in ("gate", "up", "down"):
            pair = (640, 2560) if part == "down" else (2560, 640)
            check(p+"ffn_"+part+"_exps.weight", pair+(512,), (7, 8, 12, 13, 14, 30))
            check(p+"ffn_"+part+"_shexp.weight", pair, dense)
        if i == 48 or i % 4 == 3:
            for name, rows in (("attn_q", 12288), ("attn_k", 512), ("attn_v", 512),
                               ("indexer.q_proj", 512), ("indexer.k_proj", 128)):
                check(p+name+".weight", (2560, rows), dense)
            check(p+"attn_output.weight", (6144, 2560), dense)
            for name in ("q", "k"):
                check(p+"attn_"+name+"_norm.weight", (256,))
                check(p+"indexer."+name+"_norm.weight", (128,))
        else:
            for fused, a, b, x, y, kinds in (
                    ("attn_qkv_gate", "attn_qkv", "attn_gate", 10240, 6144, dense),
                    ("ssm_beta_alpha", "ssm_beta", "ssm_alpha", 48, 48, (0, 8, 30))):
                if p+fused+".weight" in names:
                    check(p+fused+".weight", (2560, x+y), kinds)
                else:
                    check(p+a+".weight", (2560, x), kinds)
                    check(p+b+".weight", (2560, y), kinds)
            check(p+"ssm_a", (48,))
            check(p+"ssm_dt.bias", (48,))
            check(p+"ssm_conv1d.weight", (4, 10240))
            check(p+"ssm_norm.weight", (128,))
            check(p+"ssm_out.weight", (6144, 2560), dense)
        if i == ple:
            check(p+"ple_key.weight", (2560, 10240), dense)
            check(p+"ple_value.weight", (2560, 2560), dense)
            for part in ("key", "query", "conv"):
                check(p+"ple_norm_"+part+".weight", (10240,))
            check(p+"ple_conv1d.weight", (4, 10240), (0, 1, 30))
        if i == 48:
            mixer(p+"nextn.hc_head")
            check(p+"nextn.enorm.weight", (2560,))
            check(p+"nextn.hnorm.weight", (10240,))
            check(p+"nextn.eh_proj.weight", (5120, 2560), dense)
    return present


def _vision(meta, tensors):
    # qwen/vision/encoder.hip. The two FP32 patch tensors become one FP16
    # projection. Packed output channels (including biases) round up to 64.
    _require(meta["general.architecture"] == "clip" and meta["general.type"] == "mmproj"
             and meta["clip.projector_type"] == "qwen3vl_merger" and len(tensors) == 334)
    _require(meta["clip.has_vision_encoder"] is True and meta["clip.use_gelu"] is True
             and meta["clip.vision.image_mean"] == meta["clip.vision.image_std"] == (.5, .5, .5)
             and meta["clip.vision.is_deepstack_layers"] == (0,)*27
             and meta["clip.vision.attention.layer_norm_epsilon"] == struct.unpack("<f", struct.pack("<f", 1e-6))[0])
    for key, expected in (("projection_dim", 2560), ("embedding_length", 1152), ("block_count", 27),
                          ("attention.head_count", 16), ("patch_size", 16), ("spatial_merge_size", 2),
                          ("feed_forward_length", 4304), ("image_size", 768)):
        _require(meta["clip.vision."+key] == expected)

    def check(name, shape, kind=0):
        dims, actual, size = tensors[name]
        _require(dims == shape and actual == kind)
        return size

    def projection(name, inputs, outputs):
        check(name+".weight", (inputs, outputs), 30)
        check(name+".bias", (outputs,))
        return ((outputs+63)//64*64) * (inputs*2 + 4)

    h = 1152
    total = projection("mm.0", 4608, 4608) + projection("mm.2", 4608, 2560)
    for i in range(27):
        p = f"v.blk.{i}."
        for ln in ("ln1", "ln2"):
            total += check(p+ln+".weight", (h,)) + check(p+ln+".bias", (h,))
        total += projection(p+"attn_qkv", h, 3*h) + projection(p+"attn_out", h, h)
        total += projection(p+"ffn_up", h, 4304) + projection(p+"ffn_down", 4304, h)
    for suffix in ("", ".1"):
        check("v.patch_embd.weight"+suffix, (16, 16, 3, h))
    total += check("v.patch_embd.bias", (h,)) + 16*16*3*h*2
    total += check("v.position_embd.weight", (h, 2304))
    total += check("v.post_ln.weight", (h,)) + check("v.post_ln.bias", (h,))
    return dict(device_vision_weight_request_bytes=total, device_vision_weight_heap_bytes=_heap(total),
                host_vision_patch_work_bytes=(768+1)*1152*4,
                device_vision_upload_staging_bytes=4608*4608*2, host_vision_upload_pinned_bytes=16 << 20)


def _dflash(meta, tensors, vocab):
    # Dflash2::Open uploads each F32 vector or K-quant matrix separately.
    _require(meta["general.architecture"] == "dflash")
    for key, n in (("embedding_length", 2560), ("attention.head_count", 32),
                   ("attention.head_count_kv", 8), ("feed_forward_length", 7680), ("block_count", 5),
                   ("block_size", 8), ("conv_kernel_size", 2), ("conv_group_size", 16),
                   ("selector_rank", 256), ("selector_top_k", 16), ("attention.sliding_window", 2048)):
        _require(meta["dflash."+key] == n)
    layers = meta["dflash.target_layers"]
    _require(0 < layers[0] and layers[-1] < 48 and tuple(sorted(set(layers))) == layers)
    _require(meta.get("dflash.target_feature", "") in ("", "hc_mixed", "stream_mean"))
    selector = math.prod(tensors["selector_predecessor.weight"][0])
    rows = selector // 256
    _require(0 < rows <= 0xffffffff and rows % 16 == 0 and (vocab is None or rows == vocab)
             and 0 <= meta["tokenizer.ggml.mask_token_id"] < rows)
    costs = []

    def check(name, elements, matrix=False):
        dims, kind, size = tensors[name]
        _require(math.prod(dims) == elements and kind in ((12, 14) if matrix else (0,)))
        costs.append(_heap(size))

    check("enc.output_norm.weight", 2560)
    check("output_norm.weight", 2560)
    check("fc.weight", 2560*2560*5, True)
    check("selector_hidden.weight", 256*2560, True)
    for part in ("predecessor", "successor"):
        check("selector_"+part+".weight", rows*256, True)
    for i in range(5):
        p = f"blk.{i}."
        for part in ("attn", "ffn"):
            check(p+part+"_norm.weight", 2560)
            check(p+part+"_conv_base", 4*2560)
            check(p+part+"_conv_proj.weight", 640*2560, True)
        for part in ("q", "k"):
            check(p+"attn_"+part+"_norm.weight", 128)
        for key, width in (("attn_q", 4096), ("attn_k", 1024), ("attn_v", 1024), ("attn_output", 4096),
                           ("ffn_gate", 7680), ("ffn_up", 7680), ("ffn_down", 7680)):
            check(p+key+".weight", width*2560, True)
    # D.head2 and D.logits are extra allocations, absent from the draft file.
    # Executor::TakeBuffers keeps both F16 feature arrays, even on a
    # narrow-only executor. Five features per token, four checkpoints.
    feature_row = 5 * 2560 * 2
    feature_heap = _heap(64 * feature_row) + _heap(5 * 2048 * feature_row)
    return dict(device_dflash2_weight_heap_bytes=sum(costs),
                device_dflash2_feature_heap_bytes=feature_heap,
                device_dflash2_head_q2k_bytes=rows*10*84, device_dflash2_logits_bytes=8*8*rows*4,
                host_dflash2_table_bytes=1024*4, host_dflash2_pinned_io_bytes=2*8*4 + 64*(3+16*2)*4)


def sidecar(path, role, size, table):
    """Unknown on a truncated, contradictory or unsupported auxiliary directory."""
    key = "vision_tensor_bytes" if role == "vision" else "draft_tensor_bytes"
    try:
        tensors = {}
        _require(path.is_file())
        with path.open("rb", buffering=0) as stream:
            reader = _Header(stream)
            meta, _, payload = reader.directory(None, tensors)
            _require(reader.size == size and os.fstat(stream.fileno()).st_size == size)
        if role == "vision":
            extra = _vision(meta, tensors)
        elif role == "dflash2":
            extra = _dflash(meta, tensors, table.get("target_vocab_rows"))
        else:
            _require(role == "mtp" and meta["general.architecture"] == "qwen4exp"
                     and _geometry(meta, draft=True) and _layers_present(tensors, (48,)))
            _ple(meta, draft=True)
            for k, value in zip(_SHARED_FLOATS, table.get("_mtp_constants") or ()):
                _require(value is None or meta[k] == value)
            context = table.get("target_context_length")
            _require(context is None or meta["qwen4exp.context_length"] == context)
            extra = _dense_upload(tensors, mtp=True)
            _, _, heap, repack = _experts(tensors, (48,))
            extra.update(device_mtp_expert_heap_bytes=heap, host_mtp_expert_repack_largest_bytes=repack)
        return {key: payload, **extra}
    except _ERRORS:
        return {key: None}
