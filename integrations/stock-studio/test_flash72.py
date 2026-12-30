"""Offline-only G72 checks. Synthetic logical payloads are never allocated."""
from io import BytesIO
from pathlib import Path
import math
import stat
from struct import pack
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import budget67
import flash70
from gufo_model import Components, PROFILES
from test_flash70 import shard, string

MIB = 1 << 20


def encode(value):
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return pack("<I", 8) + string(value)
    if isinstance(value, bool):
        return pack("<I?", 7, value)
    if isinstance(value, tuple):
        return pack("<IIQ", 9, 6, len(value)) + pack("<"+"f"*len(value), *value)
    if isinstance(value, float):
        return pack("<If", 6, value)
    if isinstance(value, list):
        return pack("<IIQ", 9, 4, len(value)) + pack("<"+"I"*len(value), *value)
    return pack("<II", 4, value)


def directory(meta, tensors):
    header = pack("<4sIQQ", b"GGUF", 3, len(tensors), len(meta))
    header += b"".join(string(k) + encode(v) for k, v in meta.items())
    offset = 0
    for name, (kind, *shape) in tensors.items():
        offset = (offset+31)//32*32
        header += string(name) + pack("<I"+"Q"*len(shape)+"IQ", len(shape), *shape, kind, offset)
        block, size = {0:(1,4), 7:(32,24), 8:(32,34), 12:(256,144), 14:(256,210), 20:(32,18), 30:(1,2)}[kind]
        offset += math.prod(shape)//block*size
    return header, (len(header)+31)//32*32+offset


def vision():
    meta = {"general.architecture":"clip", "general.type":"mmproj", "clip.projector_type":"qwen3vl_merger"}
    meta.update({"clip.has_vision_encoder":True, "clip.use_gelu":True,
                 "clip.vision.image_mean":(.5,.5,.5), "clip.vision.image_std":(.5,.5,.5),
                 "clip.vision.attention.layer_norm_epsilon":1e-6, "clip.vision.is_deepstack_layers":[0]*27})
    meta.update({"clip.vision."+k:v for k, v in {
        "projection_dim":2560, "embedding_length":1152, "block_count":27, "attention.head_count":16,
        "patch_size":16, "spatial_merge_size":2, "feed_forward_length":4304, "image_size":768}.items()})
    tensors = {"v.patch_embd.weight":(0,16,16,3,1152), "v.patch_embd.weight.1":(0,16,16,3,1152),
               "v.patch_embd.bias":(0,1152), "v.position_embd.weight":(0,1152,2304),
               "v.post_ln.weight":(0,1152), "v.post_ln.bias":(0,1152),
               "mm.0.weight":(30,4608,4608), "mm.0.bias":(0,4608),
               "mm.2.weight":(30,4608,2560), "mm.2.bias":(0,2560)}
    for layer in range(27):
        p = f"v.blk.{layer}."
        for ln in ("ln1", "ln2"):
            tensors[p+ln+".weight"] = tensors[p+ln+".bias"] = (0,1152)
        for key, x, y in (("attn_qkv",1152,3456), ("attn_out",1152,1152),
                          ("ffn_up",1152,4304), ("ffn_down",4304,1152)):
            tensors[p+key+".weight"] = (30,x,y)
            tensors[p+key+".bias"] = (0,y)
    return meta, tensors


def draft():
    meta = {"general.architecture":"dflash", "tokenizer.ggml.mask_token_id":8}
    meta.update({"dflash."+k:v for k,v in {
        "embedding_length":2560, "attention.head_count":32, "attention.head_count_kv":8,
        "feed_forward_length":7680, "block_count":5, "block_size":8, "conv_kernel_size":2,
        "conv_group_size":16, "selector_rank":256, "selector_top_k":16, "attention.sliding_window":2048,
        "target_layers":[1,12,24,36,47]}.items()})
    tensors = {"enc.output_norm.weight":(0,2560), "output_norm.weight":(0,2560),
               "fc.weight":(12,12800,2560), "selector_hidden.weight":(12,2560,256),
               "selector_predecessor.weight":(12,256,248320), "selector_successor.weight":(12,256,248320)}
    for layer in range(5):
        p = f"blk.{layer}."
        for name in ("attn", "ffn"):
            tensors[p+name+"_norm.weight"] = (0,2560)
            tensors[p+name+"_conv_base"] = (0,10240)
            tensors[p+name+"_conv_proj.weight"] = (12,2560,640)
        for key in ("attn_q_norm", "attn_k_norm"):
            tensors[p+key+".weight"] = (0,128)
        for key, width in (("attn_q",4096), ("attn_k",1024), ("attn_v",1024),
                           ("attn_output",4096), ("ffn_gate",7680), ("ffn_up",7680), ("ffn_down",7680)):
            tensors[p+key+".weight"] = (12,2560,width)
    return meta, tensors


class Virtual(BytesIO):
    def fileno(self):
        return self

    def read(self, n):
        if self.tell()+n > len(self.getbuffer()):
            raise AssertionError("tensor payload read")
        return super().read(n)


class Inventory(unittest.TestCase):
    def setUp(self):
        profile = PROFILES[1]
        self.parts = Components(Path(profile.first), Path(profile.dflash), Path("vision"), profile, "dflash2")
        self.paths = budget67._splits(self.parts)
        self.files = {p: (shard(i)[0], len(shard(i)[0])) for i,p in enumerate(self.paths)}
        self.files[self.parts.mmproj] = directory(*vision())
        self.files[self.parts.draft] = directory(*draft())

    def plan(self, context=131072):
        def opening(path, *args, **kwargs):
            data, size = self.files[path]
            f = Virtual(data)
            f.st_size = size
            return f

        def info(path):
            return SimpleNamespace(st_size=self.files[path][1], st_mode=stat.S_IFREG)

        # Python 3.14 can query file type without calling Path.stat. Model both operations.
        with patch.object(Path, "open", opening), patch.object(Path, "stat", info), \
                patch.object(Path, "is_file", lambda path: path in self.files), \
                patch.object(flash70.os, "fstat", lambda f:f), \
                patch.object(budget67, "_snapshot", side_effect=AssertionError):
            return budget67.offline_fields(self.parts, context)

    def install_target(self, metadata, tensors):
        for i,path in enumerate(self.paths):
            meta = {"split.no":i, "split.count":4, "split.tensors.count":len(tensors)}
            if i == 0:
                meta.update(metadata)
            entries = dict(list(tensors.items())[i-1::3]) if i else {}
            self.files[path] = directory(meta,entries)

    def test_full_directory_inspection_and_layer_loss(self):
        meta,tensors = target()
        self.install_target(meta,tensors)
        r = self.plan()
        self.assertEqual((r["inventory_complete"], r["plan_complete"]), (1,0))
        self.assertEqual(r["target_expert_tensor_bytes"], 72000*MIB)
        self.assertEqual(r["device_expert_request_bytes"], 72000*MIB + 144*4096)
        self.assertEqual(r["device_expert_heap_if_dedicated_bytes"], (72000+288)*MIB)
        self.assertGreater(r["reference_promotion_excess_bytes"], 0)
        self.assertGreater(r["device_full_context_subset_bytes"], 72000*MIB)
        self.assertIsNone(r["gpu_est_bytes"])
        self.assertFalse(self.plan(262145)["context_within_metadata"])
        self.assertNotIn("device_full_context_subset_bytes", self.plan(262145))
        tensors["blk.0.ffn_gate_exps.weight"] = (30,2560,640,512)
        self.install_target(meta,tensors)
        # Re-encode BF16 to Q8_0 for this one expert tensor.
        changed = self.plan()
        self.assertEqual(changed["device_expert_request_bytes"], r["device_expert_request_bytes"]+400*MIB)
        self.assertEqual(changed["host_expert_repack_largest_bytes"], 850*MIB)
        del tensors["blk.47.attn_output.weight"]
        self.install_target(meta,tensors)
        self.assertEqual(self.plan()["inventory_complete"], 0)
        tensors["blk.0.ffn_up_exps.weight"] = (12,2560,640,511)
        self.install_target(meta,tensors)
        self.assertIsNone(self.plan()["target_expert_tensor_bytes"])

    def test_mtp_block_detects_wrong_shape_or_context(self):
        self.install_target(*target())
        self.parts = Components(self.parts.model,self.parts.draft,self.parts.mmproj,self.parts.profile,"mtp")
        meta,tensors = target(True)
        self.files[self.parts.draft] = directory(meta,tensors)
        report = self.plan()
        self.assertNotIn("_mtp_constants", report)
        self.assertEqual(report["inventory_complete"], 1)
        self.assertNotIn("device_dflash2_head_q2k_bytes", report)
        for key,bad in (("qwen4exp.context_length",8192), ("qwen4exp.nextn_predict_layers",0)):
            self.files[self.parts.draft] = directory(dict(meta,**{key:bad}),tensors)
            self.assertIsNone(self.plan()["draft_tensor_bytes"])
        tensors["blk.48.nextn.eh_proj.weight"] = (8,2560,2560)
        self.files[self.parts.draft] = directory(meta,tensors)
        self.assertEqual(self.plan()["inventory_complete"], 0)

    def test_mtp_inference_constants_and_optional_ple(self):
        trunk,weights = target()
        self.install_target(trunk,weights)
        self.parts = Components(self.parts.model,self.parts.draft,self.parts.mmproj,self.parts.profile,"mtp")
        meta,tensors = target(True)
        for key,bad in (("rope.freq_base",5000.), ("attention.layer_norm_rms_epsilon",.1),
                        ("ple.layers",[200]), ("ple.layers",[1]), ("ple.layers",0)):
            with self.subTest(key=key,bad=bad):
                self.files[self.parts.draft] = directory(dict(meta, **{"qwen4exp."+key:bad}),tensors)
                self.assertEqual(self.plan()["inventory_complete"], 0)
        # Compare as float32 after conversion, including double metadata.
        meta["qwen4exp.rope.freq_base"] = pack("<Id", 12, 10000000.25)
        meta["qwen4exp.ple.layers"] = []
        self.files[self.parts.draft] = directory(meta,tensors)
        self.assertEqual(self.plan()["inventory_complete"], 1)
        meta.update({k:v for k,v in trunk.items() if ".ple." in k or k.endswith("per_layer_input")})
        meta["qwen4exp.ple.layers"] = [3]  # The linear-layer check is trunk-only.
        self.files[self.parts.draft] = directory(meta,tensors)
        self.assertEqual(self.plan()["inventory_complete"], 1)
        for key,bad in (("head_vocab_sizes",[0]*16), ("head_offsets",[0xffffffff]*16),
                        ("conv_kernel",5), ("layers",[200])):
            with self.subTest(key=key):
                self.files[self.parts.draft] = directory(dict(meta, **{"qwen4exp.ple."+key:bad}),tensors)
                self.assertIsNone(self.plan()["draft_tensor_bytes"])

    def test_dflash_vocab_must_be_multiple_of_sixteen(self):
        meta,tensors = target()
        drafter,weights = draft()
        for vocab,complete in ((248321,0), (248336,1)):
            tensors["token_embd.weight"] = (8,2560,vocab)
            for part in ("predecessor", "successor"):
                weights["selector_"+part+".weight"] = (12,256,vocab)
            self.files[self.parts.draft] = directory(drafter,weights)
            self.install_target(meta,tensors)
            self.assertEqual(self.plan()["inventory_complete"], complete)

    def test_output_may_have_one_expert_axis(self):
        meta,tensors = target()
        for suffix,complete in (((),1), ((1,),1), ((2,),0), ((1,1),0)):
            with self.subTest(suffix=suffix):
                tensors["output.weight"] = (8,2560,248320,*suffix)
                self.install_target(meta,tensors)
                self.assertEqual(self.plan()["inventory_complete"], complete)

    def test_deepstack_bool_array_preserves_raw_validation(self):
        self.install_target(*target())
        meta,tensors = vision()
        for last,complete in ((0,1), (1,0), (2,0), (255,0)):
            with self.subTest(last=last):
                meta["clip.vision.is_deepstack_layers"] = pack("<IIQ",9,7,27)+bytes(26)+bytes([last])
                self.files[self.parts.mmproj] = directory(meta,tensors)
                self.assertEqual(self.plan()["inventory_complete"], complete)

    def test_q6_head_adds_q8_copy_only_for_mtp(self):
        meta,tensors = target()
        self.install_target(meta,tensors)
        tied = self.plan()
        tensors["output.weight"] = (14,2560,248320)
        self.install_target(meta,tensors)
        head = self.plan()
        self.assertEqual(head["device_full_context_subset_bytes"]-tied["device_full_context_subset_bytes"],498*MIB)
        self.parts = Components(self.parts.model,self.parts.draft,self.parts.mmproj,self.parts.profile,"mtp")
        self.files[self.parts.draft] = directory(*target(True))
        mtp = self.plan()
        self.assertEqual(mtp["device_q6_head_mtp_extra_heap_bytes"], 646*MIB)
        del tensors["output.weight"]
        self.install_target(meta,tensors)
        self.assertEqual(mtp["device_full_context_subset_bytes"]-self.plan()["device_full_context_subset_bytes"],
                         (498+646)*MIB)

    def test_explicit_mismatch_invalidates_profile(self):
        for key, value in (("attention.head_count",16), ("expert_count",256), ("ssm.inner_size",12),
                           ("context_length",0), ("rope.dimension_count",0), ("attention.indexer.top_k",40),
                           ("attention.compress_ratios",[0]*48), ("rope.dimension_sections",[12,11,9,0]),
                           ("attention.layer_norm_rms_epsilon",float("nan"))):
            with self.subTest(key=key):
                data = shard(0, extra=[("qwen4exp."+key, encode(value))])[0]
                self.files[self.paths[0]] = (data,len(data))
                report = self.plan()
                self.assertIsNone(report["ngram_encoded_bytes"])
                self.assertNotIn("device_target_kv_shape_bytes", report)

    def test_partial_target_and_valid_sidecars(self):
        r = self.plan()
        self.assertEqual((r["target_geometry_complete"], r["inventory_complete"], r["plan_complete"]), (0,0,0))
        self.assertIsNone(r["target_expert_tensor_bytes"])
        self.assertNotIn("device_full_context_subset_bytes", r)
        # 334 tensors, one fused patch, padded FFN outputs from 4304 to 4352.
        self.assertEqual(r["vision_tensor_bytes"] - r["device_vision_weight_request_bytes"],
                         1152*768*6 - 27*48*(1152*2+4))
        self.assertEqual(r["device_vision_upload_staging_bytes"], 42467328)
        self.assertEqual(r["device_dflash2_head_q2k_bytes"], 208588800)
        self.assertEqual(r["device_dflash2_logits_bytes"], 63569920)
        self.assertEqual(r["host_dflash2_pinned_io_bytes"], 9024)
        self.assertIsNone(r["device_load_peak_bytes"])
        self.assertIsNone(r["host_prefill_peak_bytes"])

    def test_vision_metadata_and_dflash_fallback(self):
        meta,tensors = vision()
        for key,value in (("clip.has_vision_encoder",1), ("clip.use_gelu",False),
                          ("clip.vision.image_mean",(.5,.4,.5)), ("clip.vision.is_deepstack_layers",[1]*27),
                          ("clip.vision.attention.layer_norm_epsilon",1e-4)):
            self.files[self.parts.mmproj] = directory(dict(meta,**{key:value}),tensors)
            self.assertIsNone(self.plan()["vision_tensor_bytes"])
        meta,tensors = draft()
        meta["dflash.target_feature"] = ""
        self.files[self.parts.draft] = directory(meta,tensors)
        self.assertGreater(self.plan()["draft_tensor_bytes"], 0)

    def test_bad_auxiliary_never_claims_size(self):
        for path, key, build in ((self.parts.draft,"draft_tensor_bytes",draft),
                                 (self.parts.mmproj,"vision_tensor_bytes",vision)):
            meta, tensors = build()
            raw, size = directory(meta, tensors)
            broken = [(b"GGUF",4), (raw,size-1), directory(dict(meta, **{"general.architecture":"wrong"}),tensors)]
            tensors.pop(next(iter(tensors)))
            broken.append(directory(meta,tensors))
            for bad in broken:
                self.files[path] = bad
                r = self.plan()
                self.assertIsNone(r[key])
                self.assertEqual(r["inventory_complete"], 0)
                self.assertEqual(r["ngram_encoded_bytes"], 1620)
            self.files[path] = raw,size

    def test_index_ring_rounding_and_coexisting_scratch(self):
        for n in (1, 4224, 4225, 8192, 8193, 131072):
            r = self.plan(n)
            self.assertEqual(r["device_index_rings_narrow_bytes"], 6656 if n == 1 else 52*MIB)
            self.assertEqual(r["device_index_rings_wide_bytes"], 104*MIB if n > 8192 else r["device_index_rings_narrow_bytes"])
            self.assertEqual("device_wide_with_narrow_floor_bytes" in r, n > 4224)
        self.assertEqual(r["device_wide_with_narrow_floor_bytes"], 5100912640)
        self.assertEqual(r["reference_device_after_reserve_bytes"], 92 << 30)
        self.assertEqual(r["reference_host_after_reserve_bytes"], 24 << 30)
        self.assertEqual(r["host_gather_wide_x64_bytes"], 14336*16*44 + 4*MIB)

    def test_header_stops_before_payload_and_handles_cross_block_lengths(self):
        for widths in ([0]*8192, [1]*9000, [65527,80000,25]+[3,1,2]*3000, [0], []):
            raw = pack("<IIQ",9,8,len(widths))+b"".join(pack("<Q",w)+bytes(w) for w in widths)
            stream = Virtual(raw)
            stream.st_size = len(raw)+100
            with patch.object(flash70.os, "fstat", lambda f:f):
                reader = flash70._Header(stream)
                reader.value("tokenizer.ggml.tokens")
                self.assertEqual((reader.pos, stream.tell()), (len(raw),len(raw)))


def target(draft_only=False):
    """Independent mixed Q4_K, Q5_1 and Q8_0 geometry. No physical tensors."""
    data = {"embedding_length":2560, "block_count":48+int(draft_only), "nextn_predict_layers":int(draft_only),
            "context_length":262144, "full_attention_interval":4, "attention.head_count":24,
            "attention.head_count_kv":2, "attention.key_length":256, "attention.indexer.key_length":128,
            "attention.indexer.head_count":4, "attention.indexer.top_k":2048,
            "attention.compress_ratios":[0,0,0,4]*12+[0]*int(draft_only),
            "hyper_connection.count":4, "hyper_connection.low_rank":320, "ssm.conv_kernel":4,
            "ssm.state_size":128, "ssm.group_count":16, "ssm.time_step_rank":48, "ssm.inner_size":6144,
            "expert_feed_forward_length":640, "expert_shared_feed_forward_length":640,
            "expert_count":512, "expert_used_count":10, "rope.dimension_count":64,
            "rope.dimension_sections":[11,11,10,0], "rope.freq_base":1e7, "attention.layer_norm_rms_epsilon":1e-6}
    tensors = {}
    if not draft_only:
        data.update({"embedding_length_per_layer_input":160, "ple.layers":[1], "ple.eos_token_id":8,
                     "ple.heads_per_ngram":8, "ple.ngram_size":3, "ple.conv_kernel":4,
                     "ple.head_offsets":list(range(16)), "ple.layer_multipliers":[1,2,3], "ple.head_vocab_sizes":[1]*16})
        tensors["per_layer_token_embd.weight"] = (20,160,300000000)
        tensors["token_embd.weight"] = (8,2560,248320)
    head = "blk.48.nextn.hc_head_" if draft_only else "output_hc_"
    tensors[head+"norm.weight"] = (0,10240)
    tensors[head+"up.weight"] = (8,320,10240)
    tensors[head+"down.weight"] = (8,10240,320)
    for i in ([48] if draft_only else range(48)):
        p = f"blk.{i}."
        layer = {"ffn_gate_inp":(0,2560,512), "ffn_gate_inp_shexp":(0,2560),
                 "ffn_gate_exps":(12,2560,640,512), "ffn_up_exps":(12,2560,640,512),
                 "ffn_down_exps":(7,640,2560,512), "ffn_gate_shexp":(8,2560,640),
                 "ffn_up_shexp":(8,2560,640), "ffn_down_shexp":(8,640,2560)}
        for part in ("hc_attn_", "hc_ffn_"):
            layer[part+"up"] = (8,320,10240)
            layer[part+"norm"] = (0,10240)
            layer[part+"down_inject"] = (8,10240,324)
        if i % 4 == 3 or draft_only:
            layer.update({"attn_q":(8,2560,12288), "attn_k":(8,2560,512), "attn_v":(8,2560,512),
                          "attn_output":(8,6144,2560), "attn_q_norm":(0,256), "attn_k_norm":(0,256),
                          "indexer.q_proj":(8,2560,512), "indexer.k_proj":(8,2560,128),
                          "indexer.q_norm":(0,128), "indexer.k_norm":(0,128)})
        else:
            layer.update({"attn_qkv_gate":(8,2560,16384), "ssm_beta_alpha":(8,2560,96),
                          "ssm_conv1d":(0,4,10240), "ssm_norm":(0,128), "ssm_out":(8,6144,2560)})
            tensors[p+"ssm_a"] = tensors[p+"ssm_dt.bias"] = (0,48)
        if i == 1:
            layer.update({"ple_key":(30,2560,10240), "ple_value":(30,2560,2560), "ple_norm_key":(0,10240),
                          "ple_norm_query":(0,10240), "ple_norm_conv":(0,10240), "ple_conv1d":(0,4,10240)})
        if draft_only:
            layer.update({"nextn.enorm":(0,2560), "nextn.hnorm":(0,10240), "nextn.eh_proj":(8,5120,2560)})
        tensors.update({p+name+".weight":shape for name,shape in layer.items()})
    return {"general.architecture":"qwen4exp", **{"qwen4exp."+k:v for k,v in data.items()}}, tensors
