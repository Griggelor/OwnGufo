"""One-slot Strix preflight. No HIP context, allocation or engine startup.

The snapshot is taken in the adapter process. DXGI LOCAL alone may include
shared RAM. Cap it with the adapter's dedicated size less global WDDM usage.
Neither a snapshot nor an estimated allowance reserves memory for the child.
"""
from __future__ import annotations

import ctypes as c
from copy import copy
from uuid import UUID

from adapter_config import CAPACITY, NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88, plan
from flash70 import _heap as _flash_heap, offline_flash
from memory_watch import _Host, _local_commit, _try, _bind, _Value

MIB = 1 << 20
GPU_RESERVE = 4096 * MIB
HOST_RESERVE = 8192 * MIB

# gufo 3eeeacf6, src/models/qwen4_35b_a3b/models.lock.json.
# Match every component separately. The following limits apply only to
# strict admission. Size is not a claim about the identity of the contents.
QWEN = {
    ("gufo-qwen4-q4", "mtp"): (131072, [24719106144, 11520258240, 2006805984, 902822144]),
    ("gufo-qwen4-q4", "dflash2"): (131072, [24719106144, 11520258240, 240356608, 902822144]),
    ("gufo-qwen4-q8", "dflash2"): (8192, [40530169952, 21760487616, 240356608, 902822144]),
}


# Dynamic 3.5 (Gufo PR #2662) replaces split 1 only.
QWEN35_FIRST = {"gufo-qwen4-q4": 25096552544, "gufo-qwen4-q8": 41651081312}


def qwen_limit(parts, label):
    legacy, _ = QWEN[parts.profile.name, parts.mode]
    return 262144 if label in (NATIVE85, NATIVE86, NATIVE87, NATIVE88) and parts.mode == "dflash2" else legacy


def _qwen_match(parts, context, sizes, label):
    spec = QWEN.get((parts.profile.name, parts.mode))
    if spec is None or not 8192 <= context <= qwen_limit(parts, label):
        return False
    return sizes == spec[1] or (
        label in (NATIVE85, NATIVE86, NATIVE87, NATIVE88) and sizes == [QWEN35_FIRST[parts.profile.name], *spec[1][1:]])


def _splits(parts):
    count = int(parts.profile.first[-10:-5])
    paths = [parts.model] + [
        parts.model.with_name(parts.profile.first.replace("-00001-", f"-{i:05d}-"))
        for i in range(2, count + 1)]
    return paths


def _estimate(parts, context, label=None):
    paths = _splits(parts)
    count = len(paths)
    try:
        sizes = [p.stat().st_size for p in (*paths, parts.draft)]
        if parts.mmproj is not None:
            sizes.append(parts.mmproj.stat().st_size)
    except OSError:
        raise ValueError("Cannot size all GGUF components. Check local files.") from None
    if min(sizes) <= 0:
        raise ValueError("Empty GGUF component.")
    if parts.mmproj is None:
        sizes.append(0)
    fields = dict(splits=count, weights_bytes=sum(sizes[:count]), draft_bytes=sizes[-2],
                  vision_bytes=sizes[-1], files_bytes=sum(sizes), kv_state_est_bytes=None,
                  workspace_est_bytes=None, gpu_est_bytes=None, gpu_reserve_bytes=GPU_RESERVE)
    if parts.profile.name == "gufo-nano" and parts.mode == "mtp":
        # FIELD64: 2911 MiB session at 262144. Allow a fixed 1 GiB plus
        # 12 KiB/position (4 GiB total). Workspace includes repacking,
        # driver, speculative and vision scratch. FIELD65: 77746 MiB HIP
        # device occupancy after load is a conservative floor, not a peak.
        state = 1024*MIB + context*12288
        workspace = 16384*MIB
        fields.update(kv_state_est_bytes=state, workspace_est_bytes=workspace,
                      gpu_est_bytes=max(77746*MIB, sum(sizes) + state + workspace))
    elif parts.profile.name == "gufo-flash-next":
        # FIELD64: disk includes an n-gram table. No residency assumption.
        # The existing target/index and speculative estimates are partial.
        fields["offline_only"] = 1
        # db9b741 models.lock.json. Show a like-for-like sensitivity calculation
        # only for sizes from FIELD64. This is not a forecast of peak memory.
        if sizes == [10946618, 49720539552, 32803030176, 28800138432, 362124704, 907542944]:
            def known_kv(n):
                return 12 * (2048*n + 256*(n//4 + 1))
            delta = known_kv(262000) - known_kv(context)
            fields.update(field64_size_match=1, field64_load_mib=94581,
                          field64_kv_adjusted_bytes=94581*MIB - delta,
                          field64_target_kv_delta_bytes=abs(delta),
                          field64_delta_is_saving=int(delta > 0))
    elif _qwen_match(parts, context, sizes, label):
        # This is an early rejection screen, not an estimate of resident bytes.
        # Allow all files plus our 16 GiB staging margin. The engine separately
        # checks the counted tensors, scratch, context growth and pinned host.
        fields.update(qwen_size_match=1, workspace_est_bytes=16384*MIB,
                      gpu_est_bytes=sum(sizes) + 16384*MIB)
        if label in (NATIVE85, NATIVE86, NATIVE87, NATIVE88) and parts.mode == "dflash2":
            # Logical shapes within the margin, not additional allocations.
            # DeclareSessionState: 40/4 attention layers + speculative KV.
            # VisionStateBytes: 2048 floats and 3 int32s per position.
            fields.update(qwen_kv_pool_shape_bytes=11 * (2048*context + 256*(context//4 + 1)),
                          qwen_vision_shape_bytes=8204*context + 64)
    return fields


def _format(fields):
    return " ".join(f"{key}={value if value is not None else 'unknown'}"
                    for key, value in fields.items())


def plan67(args, parts):
    offline = copy(args)
    offline.allow_flash_next = False
    fields = (offline_fields(parts, args.ctx_size) if args.memory_plan else
              _estimate(parts, args.ctx_size, getattr(args, "engine_label", None)))
    return plan(offline, parts) + " " + _format(fields)


def _flash_shapes(context, mode, table):
    """Single-slot GGUF scenarios at the flash70.py pin, without allocation.

    DEVICE denotes logical device requests before page rounding, managed
    fallback or eviction. HOST includes device-mapped pinned storage once.
    Shape assumptions are those of a compatible Flash Next profile, not a
    validation of the draft/vision sidecars. Do not sum alternative phases.
    """
    # NgramTable::OpenRows/LoadResident. Payload only: tags, gather jobs,
    # vector capacity and OS cache are additional. Promotion reads the full
    # table before relinquishing the old row cache.
    if type(context) is not int or not 1 <= context <= 0x7fffffff or mode not in ("mtp", "dflash2"):
        raise ValueError("Invalid Flash context or drafter")
    row = table["ngram_row_bytes"]
    cache_rows = 1 << ((128*MIB // row).bit_length() - 1)
    resident = table["ngram_encoded_bytes"]
    fields = dict(ngram_host_if_resident_bytes=resident,
                  ngram_host_cache_rows=cache_rows,
                  ngram_host_cache_payload_bytes=cache_rows * row,
                  ngram_host_promotion_payload_bytes=resident + cache_rows * row)
    # NgramTable::CacheEntry on x64 (atomic flag, uint32 row, bool).
    # ReadAllRows rejects padded tables beyond uint32 even if their head
    # indices fit. SSD/probe/available RAM and commit remain unobserved.
    tags = cache_rows * 12
    fields.update(ngram_cache_tags_x64_bytes=tags,
                  ngram_promotion_x64_floor_bytes=resident + cache_rows * row + tags,
                  ngram_promotion_row_range_ok=int(table["ngram_rows"] <= 0xffffffff))
    # DeviceModel::UploadShards -> runtime/hip/weight_upload.cpp, large
    # staging for one target uploader. Pack buffers are allocated on demand.
    fields.update(host_upload_slots_bytes=16 * (16*MIB + 4096),
                  host_upload_pack_if_all_bytes=16 * 16*MIB,
                  device_runtime_allowance_bytes=430*MIB)  # Model::Announce
    # Executor::DeclareSessionState. Full capacity, not pages held at load.
    # Attention in 12 of 48 layers. Speculative mode declares one more
    # region even with DFlash2 (DeviceModel::draft_heads uses trunk heads).
    kv = 2 * 2 * 256 * 2 * context
    pool = 128 * 2 * (context//4 + 1)
    channels = (2 * 16 + 48) * 128
    hc = 4 * 2560
    fields.update(device_target_kv_shape_bytes=12 * kv,
                  device_target_pool_shape_bytes=12 * pool,
                  device_spec_kv_pool_shape_bytes=kv + pool,
                  device_gdn_shape_bytes=36 * (3 * channels + 48 * 128**2) * 4,
                  device_ple_history_shape_bytes=3 * 3 * hc * 4)
    if mode == "dflash2":
        # Dflash2::StateBytes, dflash2_shape.hpp. Separate from draft
        # weights and workspace. MTP has no DFlash2 ring.
        fields["device_dflash2_state_shape_bytes"] = (
            5 * 2 * 2112 * (8 * 128) * 2 + (2112 + 2048) * 2560 * 2 + 1024 * 4)
    # SetWidths/TakeBuffers: one mapped pinned buffer at the chosen maximum
    # width. PrefetchPle may keep another vector for the next chunk.
    # The separate device copy only holds kRouteRows, regardless of T.
    ple = 16 * 160 * 4
    fields["device_ple_copy_bytes"] = 64 * ple
    for label, width in (("narrow", 4096 + 128), ("wide", 14208 + 128)):
        rows = min(context, width)
        fields[f"prefill_{label}_rows"] = rows
        fields[f"host_ple_pinned_{label}_bytes"] = rows * ple
        fields[f"host_ple_prefetch_{label}_bytes"] = rows * ple
        # Executor::Create -> ReserveGather, Job and Copy on x64, plus
        # first_rows_ (size_t) and Executor::host_rows_ (uint32).
        jobs = rows * 16
        slots = 1 << (2 * jobs - 1).bit_length()
        fields[f"host_gather_{label}_x64_bytes"] = jobs * (24 + 16 + 4) + slots * 8
        # DeclareSessionState: 12 trunk rings plus one speculative ring.
        # IndexerCapacity uses the maximum pass size, even before prefill.
        ring = 1 << (min(context, 2048 + rows) - 1).bit_length()
        fields[f"device_index_rings_{label}_bytes"] = 13 * ring * 128 * 4
        # CarveRowScratch: res, xn, mixed, block_out and the linear part
        # of max(linear, attention, expert, ...), never all stages summed.
        # Extra wide set requires demand mapping and a successful reservation.
        linear = rows * (channels + 48*128 + 2*48 + 2*16*128 + 2*48*128)
        linear += (rows + 4) * channels
        fields[f"device_scratch_{label}_floor_bytes"] = (
            rows * (2 * hc + 2 * 2560) + linear) * 4
    # Executor::Create keeps the regular row buffers while AcquireWidePasses
    # maps ONE extra set. A virtual reservation is not a physical allocation.
    if fields["prefill_wide_rows"] > fields["prefill_narrow_rows"]:
        fields["device_wide_with_narrow_floor_bytes"] = (
            fields["device_scratch_narrow_floor_bytes"] + fields["device_scratch_wide_floor_bytes"])
        fields["wide_pass_spare_bytes"] = 1 << 30
    return fields


def _shared_free_bytes(*, budget, usage, shared, cached, pinned, available):
    """Gufo 4da5cd87 Store::AvailableBytes, Windows host-cache branch only.

    Pass post-allocation readings: spill is already in usage. A reported
    shared size of zero disables just that cap. An absent reading cannot
    establish a bound. Reject invalid or wrapped counters.
    """
    inputs = (budget, usage, shared, cached, pinned, available)
    if any(type(n) is not int or not 0 <= n < 2**64 for n in inputs) or cached + pinned >= 2**64:
        return None
    room = min(max(0, available - 5632*MIB), max(0, budget - usage))
    return min(room, max(0, shared - cached - pinned)) if shared else room


def _flash_reference():
    # Flash-Next uploads expert projections, it does not call Store::Fit.
    # This counterfactual is only a comparison to a host-streaming engine.
    # 96 GiB dedicated > even the entire 32 GiB host, so Gufo would prefer
    # dedicated memory when both figures are visible. No DXGI query here.
    gib = 1 << 30
    cap = 16 * gib
    fields = dict(flash_uses_expert_store=0, reference_shared_assumed_bytes=cap,
                  reference_stream_host_margin_bytes=5632*MIB,
                  stream_budget_bytes=None, stream_usage_bytes=None,
                  stream_shared_bytes=None, stream_cache_held_bytes=None,
                  stream_pinned_held_bytes=None, stream_host_available_bytes=None,
                  stream_additional_bytes=None)
    # Sensitivity to held bytes assuming no tighter budget or host limit.
    # These are upper bounds for the hypothetical branch, never grants.
    for held in (0, 8, 16):
        fields[f"reference_stream_if_held_{held}gib_ceiling_bytes"] = _shared_free_bytes(
            budget=96*gib, usage=0, shared=cap, cached=0, pinned=held*gib,
            available=(32-held)*gib)
    return fields


def _flash_ple_overlap(fields):
    # For single-rank GGUF on Windows SetWidths falls back to narrow
    # without a demand-mapped arena. ReserveGather and the mapped reader
    # buffer exist before runner.cpp calls PlaceNgramTable. The encoded
    # rows live on the CPU, not in the DXGI held/pinned counter.
    common = fields["host_ple_pinned_narrow_bytes"] + fields["host_gather_narrow_x64_bytes"]
    cached = fields["ngram_host_cache_payload_bytes"] + fields["ngram_cache_tags_x64_bytes"]
    table = fields["ngram_encoded_bytes"]
    fields["host_ple_disk_subset_bytes"] = common + cached
    # A promotion overlaps both sets of rows, but not a next-chunk prefetch.
    if fields["ngram_promotion_row_range_ok"]:
        fields["host_ple_resident_subset_bytes"] = common + table
        peak = common + cached + table
        fields["host_ple_promotion_subset_bytes"] = peak
        fields["reference_ple_promotion_subset_excess_bytes"] = max(
            0, peak - fields["reference_host_after_reserve_bytes"])
    # The prefetch vector is an alternative during inference, not at upload.
    fields["host_ple_disk_with_prefetch_subset_bytes"] = (
        common + cached + fields["host_ple_prefetch_narrow_bytes"])


def _dflash_workspace(vocab):
    """Dflash2::Open allocations after upload. Excludes head2 and logits
    already in persistent. Eight session lanes even for one active slot.
    """
    lanes, rows, width, ff, query, kv = 8, 8*8, 2560, 7680, 4096, 1024
    # x/h/y, h16/hc16/a16, q/o16, successor/predecessor, anchor,
    # k/v, g/u, convolution coefficients and selector hidden rows.
    trunk = rows * (3*width*4 + (2*width + ff)*2 + query*6
                    + (2*16*256 + 2*kv + 2*ff + 640 + 256)*4) + lanes*256*4
    # Shortlist, table, split attention, TopK workspace/values/IDs, mask.
    select = (rows*(3*64 + 1024 + (vocab+31)//32 + 2*16)
              + lanes*32*32*8*(128+2) + width)*4
    # 512 injection rows with five features. qa, qs, xs, xs16, c16, c
    # and raw key and value arrays across all five layers.
    features = 5*width
    inject = 512*(features + (2*(features//32) + features//16)*4 + width*6 + 2*5*kv*4)
    return trunk + select + inject


def _flash_workspace(shape, native_context):
    """Executor::CarveRowScratch and TakeBuffers, Windows narrow single rank.

    Logical requests only. Leave format-dependent Q8 tiles, extra half
    columns, routed maps, fused states, graph and verification buffers out.
    """
    rows = shape["prefill_narrow_rows"]
    hc, hidden = 10240, 2560
    # max_half_cols is at least 2560 from the router's FinishStack.
    # XnHalfStride is at least hc. Exclude its optional pitch padding.
    halves = rows * (hidden + 64 + hc + 640) * 2
    # tokens, lo, hc_defer_w, router, ids, weights, shared gate/up/out.
    extras = rows * (1 + 320 + 4 + 513 + 2*10 + 2*640 + hidden) * 4
    # Stage aliases linear, attention and MoE. The linear part is already
    # in the R2 subset. Mask width uses max(native, session), here native.
    words = (native_context + 127) // 128
    base = rows * (2*hc + 2*hidden) * 4
    attention = rows * (5*6144 + 4*512 + 4*128 + 128 + words) * 4
    experts = rows * 10 * (2*640 + hidden) * 4
    scratch = max(shape["device_scratch_narrow_floor_bytes"], base + attention, base + experts)
    # Lower branch of max(kVecBatch*stride, min(...)), exclusive of padding.
    scores = min(5*1024*1024, 512*words*32) * 4
    return (scratch + extras + halves + scores + shape["device_ple_copy_bytes"]
            + shape["device_ple_history_shape_bytes"])


def _flash_phases(fields, mode, shape, persistent, state, growth):
    """Conditional coexisting subsets, never a measured peak or an admission.

    GGUF order at 4da5cd87: Model::Load, DeviceModel::UploadShards,
    Executor::Create, CreateRunner/PrepareForServing, PlaceNgramTable.
    No allocation of a session is assumed before table placement.
    """
    result = {}

    def record(side, phase, size):
        result[f"{side}_{phase}_subset_bytes"] = size
        limit = fields[f"reference_{side}_after_reserve_bytes"]
        result[f"reference_{side}_{phase}_excess_bytes"] = max(0, size-limit)

    # Target and optional MTP share a walk. All queued conversion sources
    # survive through synchronization. DFlash2 and vision upload later.
    conversion = sum(fields[key] for key in (
        "device_expert_heap_if_dedicated_bytes", "device_target_dense_heap_bytes",
        "device_ple_weights_heap_if_dedicated_bytes", "device_vocab_base_heap_bytes",
        "device_target_conversion_source_heap_bytes"))
    repack = max(fields["host_expert_repack_largest_bytes"], fields["host_embedding_repack_bytes"])
    if mode == "mtp":
        conversion += sum(fields[key] for key in (
            "device_mtp_expert_heap_bytes", "device_mtp_dense_heap_bytes",
            "device_q6_head_mtp_extra_heap_bytes", "device_mtp_conversion_source_heap_bytes"))
        # SplitMtpProjection frees the combined tensor before nextn_head.
        record("device", "mtp_split", conversion - fields["device_mtp_final_mixer_heap_bytes"]
               + fields["device_mtp_combined_temporary_heap_bytes"])
        head_repack = (fields["target_vocab_rows"] * 80 * 34
                       if fields["device_q6_head_mtp_extra_heap_bytes"] else 0)
        repack = max(repack, fields["host_mtp_expert_repack_largest_bytes"], head_repack)
    record("device", "conversion", conversion)
    workspace = _flash_workspace(shape, fields["target_context_length"])
    if mode == "dflash2":
        draft = _dflash_workspace(fields["target_vocab_rows"])
        result["device_dflash2_workspace_request_bytes"] = draft
        workspace += draft
    result["device_workspace_subset_bytes"] = workspace
    # DFlash2 feature buffers already belong to persistent in the R2 ledger.
    ready = persistent + workspace
    record("device", "vision_upload", ready + fields["device_vision_upload_staging_bytes"])
    record("device", "ready", ready)
    record("device", "prefill", ready + state)
    record("device", "prefill_vision", ready + state + growth)
    # R03. _device_subset requires a complete in-range Flash Next directory.
    # Executor::EnsureRollback retains one allocation per row, independently
    # of checkpoints. The first copies full linear state. Subsequent rows
    # retain GdnRollbackRowFloats(1, 16, 48, 128), conv and PLE history.
    # Conditional depths only: runtime max_verify and actual use are unknown.
    if (fields.get("offline_only") == 1 and fields.get("plan_complete") == 0
            and fields.get("target_geometry_complete") == fields.get("target_layers_complete") == 1
            and fields.get("device_mtp_expert_heap_bytes" if mode == "mtp"
                           else "device_dflash2_weight_heap_bytes")):
        ple = shape["device_ple_history_shape_bytes"]
        first = shape["device_gdn_shape_bytes"] + ple
        conv = 3 * (2*16 + 48) * 128
        following = 36 * (conv + 16*128 + 48*(128+2)) * 4 + ple
        for depth in (1, 3, 7):
            if depth >= shape["prefill_narrow_rows"]:  # verify also needs an anchor
                continue
            heap = _flash_heap(first) + (depth-1) * _flash_heap(following)
            result[f"device_rollback_{depth}_request_bytes"] = first + (depth-1) * following
            result[f"device_rollback_{depth}_heap_if_dedicated_bytes"] = heap
            record("device", f"if_rollback_{depth}", ready + state + heap)
            record("device", f"if_rollback_{depth}_vision", ready + state + growth + heap)
    # CheckpointSlotBytes: one possible extra slot. MTP keeps at least
    # one hidden row. Actual number of slots and allocator are unknown.
    result["checkpoint_slot_floor_bytes"] = (
        shape["device_gdn_shape_bytes"] + shape["device_ple_history_shape_bytes"]
        + (2048*2560*2 if mode == "dflash2" else 10240*4))

    cached = shape["ngram_host_cache_payload_bytes"] + shape["ngram_cache_tags_x64_bytes"]
    # WeightUpload slots coexist with one synchronous CopyAsQ8_0 vector.
    # Do not sum successive repacks, optional pack slots or mapped files.
    record("host", "weight_upload", cached + shape["host_upload_slots_bytes"] + repack)
    rows = shape["prefill_narrow_rows"]
    # Pinned tokens, expert counts, draft token pair and at least one
    # logit row. DFlash2 I/O outlives OpenDflash2. PLE mapping counted once.
    common = (shape["host_ple_pinned_narrow_bytes"] + shape["host_gather_narrow_x64_bytes"]
              + (rows + 512 + 2 + fields["target_vocab_rows"])*4
              + fields.get("host_dflash2_pinned_io_bytes", 0))
    record("host", "vision_upload", common + cached + fields["host_vision_upload_pinned_bytes"]
           + fields["host_vision_patch_work_bytes"])
    # PrefetchPle keeps tokens and decoded rows. A full-width next chunk
    # is a sensitivity scenario. Neither idle vector capacity nor prompt
    # cache occupancy is inferable from a directory.
    # Dflash2::NewState also creates one pinned table for this session.
    prefetch = (shape["host_ple_prefetch_narrow_bytes"] + rows*4
                + fields.get("host_dflash2_table_bytes", 0))
    record("host", "ready_disk", common + cached)
    record("host", "prefill_disk", common + cached + prefetch)
    if shape["ngram_promotion_row_range_ok"]:
        resident = common + fields["ngram_encoded_bytes"]
        record("host", "promotion", resident + cached)
        record("host", "ready_resident", resident)
        record("host", "prefill_resident", resident + prefetch)
        # cache_rows_ = {} clears size but need not release vector capacity.
        record("host", "prefill_resident_if_cache_kept",
               resident + prefetch + shape["ngram_host_cache_payload_bytes"])
    return result


def _device_subset(fields, mode, context):
    """Sum a known subset of retained allocations at the given capacity.

    Single-rank Windows with dedicated heaps, narrow buffers and one slot.
    Keep conversion sources, upload staging and all host costs separate.
    """
    limit = fields["reference_device_after_reserve_bytes"]
    count = fields.get("target_context_length")
    result = dict(context_within_metadata=int(context <= count) if count else None)
    if not (fields["inventory_complete"] and result["context_within_metadata"]
            and fields.get("device_expert_heap_if_dedicated_bytes")):
        return result
    shape = _flash_shapes(context, mode, fields)
    # PLE history is stored once in the session and once in scratch.
    persistent = sum(fields[key] for key in (
        "device_expert_heap_if_dedicated_bytes", "device_target_dense_heap_bytes",
        "device_vision_weight_heap_bytes", "device_ple_weights_heap_if_dedicated_bytes",
        "device_vocab_base_heap_bytes"))
    if mode == "mtp":
        persistent += sum(fields[key] for key in (
            "device_mtp_expert_heap_bytes", "device_mtp_dense_heap_bytes",
            "device_q6_head_mtp_extra_heap_bytes"))
    else:
        persistent += sum(fields[key] for key in (
            "device_dflash2_weight_heap_bytes", "device_dflash2_feature_heap_bytes",
            "device_dflash2_head_q2k_bytes", "device_dflash2_logits_bytes"))
    state = sum(shape[key] for key in (
        "device_target_kv_shape_bytes", "device_target_pool_shape_bytes",
        "device_spec_kv_pool_shape_bytes", "device_gdn_shape_bytes",
        "device_ple_history_shape_bytes", "device_index_rings_narrow_bytes"))
    state += shape.get("device_dflash2_state_shape_bytes", 0)
    scratch = shape["device_scratch_narrow_floor_bytes"] + shape["device_ple_copy_bytes"]
    subset = persistent + state + scratch + shape["device_ple_history_shape_bytes"]
    growth = context * (2560*4 + 3*4) + 64
    result.update(_flash_phases(fields, mode, shape, persistent, state, growth))
    result.update(device_persistent_subset_bytes=persistent,
                  device_capacity_state_subset_bytes=state,
                  device_ple_history_scratch_bytes=shape["device_ple_history_shape_bytes"],
                  device_vision_growth_shape_bytes=growth,
                  device_full_context_subset_bytes=subset,
                  reference_device_subset_excess_bytes=max(0, subset-limit),
                  device_subset_with_vision_growth_bytes=subset+growth,
                  reference_vision_subset_excess_bytes=max(0, subset+growth-limit))
    return result


def flash_scenarios(fields, mode):
    """Use one validated inventory for every capacity. Never issue an admission."""
    if fields.get("offline_only") != 1 or fields.get("plan_complete") != 0:
        raise ValueError("Offline Flash inventory required")
    if mode not in ("mtp", "dflash2") or (fields.get("inventory_complete") and
            not fields.get("device_mtp_expert_heap_bytes" if mode == "mtp"
                           else "device_dflash2_weight_heap_bytes")):
        raise ValueError("Mismatched Flash inventory")
    rows = []
    for context in (8192, 65536, 131072, 262000, 262144):
        row = dict(context=context, status="unknown")
        if fields.get("ngram_encoded_bytes"):
            row.update(_device_subset(fields, mode, context))
            if row["context_within_metadata"] == 0:
                row["status"] = "outside_metadata"
            elif "device_full_context_subset_bytes" in row:
                if row["reference_device_subset_excess_bytes"]:
                    row["status"] = "over_reference"
                elif row["reference_vision_subset_excess_bytes"]:
                    row["status"] = "over_with_vision_growth"
                else:
                    row["status"] = "partial_only"
        # Keep status tied to the legacy R2 subtotal for existing readers.
        # The revised status compares device phases only. Host alternatives
        # (especially promotion) have independent excess counters.
        row["phase_status"] = row["status"]
        if "device_prefill_subset_bytes" in row:
            if row["reference_device_prefill_excess_bytes"]:
                row["phase_status"] = "over_reference"
            elif row["reference_device_prefill_vision_excess_bytes"]:
                row["phase_status"] = "over_with_vision_growth"
            else:
                row["phase_status"] = "partial_only"
        rows.append(row)
    return rows


def offline_fields(parts, context):
    # Model-only scenario. A launch still requires verified engine identity.
    fields = _estimate(parts, context, NATIVE88)
    if fields.get("offline_only"):
        fields.update(_flash_reference())
        paths = _splits(parts)
        table = offline_flash(paths, inventory=True)
        # Do not combine a stale file-size snapshot with a new directory.
        # Equal sizes cannot prove identity or exclude concurrent writes.
        payload = table["target_tensor_bytes"]
        if payload is not None and payload + table["target_non_tensor_bytes"] != fields["weights_bytes"]:
            table = dict.fromkeys(table)
        from flash70 import sidecar
        fields.update(sidecar(parts.draft, parts.mode, fields["draft_bytes"], table))
        table.pop("_mtp_constants", None)
        fields.update(table)
        fields.update(sidecar(parts.mmproj, "vision", fields["vision_bytes"], table))
        ngram = table["ngram_encoded_bytes"]
        fields["inventory_complete"] = int(all(fields.get(key) for key in (
            "target_geometry_complete", "target_layers_complete", "target_tensor_bytes",
            "draft_tensor_bytes", "vision_tensor_bytes")))
        # Fixed comparison only. Neither limit is live free memory. A zero
        # excess for these partial components makes no admission claim.
        device_limit = (96 << 30) - GPU_RESERVE
        host_limit = (32 << 30) - HOST_RESERVE
        fields.update(reference_device_after_reserve_bytes=device_limit,
                      reference_host_after_reserve_bytes=host_limit)
        # Missing metadata cannot establish placement or even a table length.
        # The engine's #2597 error bound concerns a native count at ready.
        # Never apply it to these illustrative shapes or to process peaks.
        fields.update(host_load_peak_bytes=None, device_load_peak_bytes=None,
                      host_prefill_peak_bytes=None, device_prefill_peak_bytes=None,
                      host_idle_peak_bytes=None, device_idle_peak_bytes=None,
                      host_prompt_cache_bytes=None, ngram_resident=None,
                      device_weights_resident_bytes=None, managed_bytes=None,
                      native_count_error_bytes=None, plan_complete=0)
        if ngram:
            fields["weights_excluding_ngram_bytes"] = fields["weights_bytes"] - ngram
            fields.update(_flash_shapes(context, parts.mode, table))
            _flash_ple_overlap(fields)
            fields["reference_promotion_excess_bytes"] = max(
                0, fields["ngram_promotion_x64_floor_bytes"] - host_limit)
            fields.update(_device_subset(fields, parts.mode, context))
    return fields


_U, _P = c.c_uint32, c.c_void_p


class _Desc(c.Structure):
    # DXGI_ADAPTER_DESC1
    _fields_ = ([("description", c.c_wchar * 128), ("vendor", _U), ("device", _U),
                 ("subsystem", _U), ("revision", _U), ("dedicated", c.c_size_t),
                 ("system", c.c_size_t), ("shared", c.c_size_t), ("low", _U),
                 ("high", _U), ("flags", _U)])


class _Local(c.Structure):
    _fields_ = [(name, c.c_uint64) for name in ("budget", "usage", "available", "reservation")]


def _usage(high, low):
    """Use a single LUID-specific counter, never process totals."""
    dll = c.WinDLL("pdh.dll", winmode=0x800)
    open_query = _bind(dll, "PdhOpenQueryW", c.c_wchar_p, c.c_size_t, c.POINTER(_P))
    close = _bind(dll, "PdhCloseQuery", _P)
    add = _bind(dll, "PdhAddEnglishCounterW", _P, c.c_wchar_p, c.c_size_t, c.POINTER(_P))
    collect = _bind(dll, "PdhCollectQueryData", _P)
    read = _bind(dll, "PdhGetFormattedCounterValue", _P, _U, c.POINTER(_U), c.POINTER(_Value))
    path = rf"\GPU Adapter Memory(luid_0x{high:08x}_0x{low:08x}_phys_0)\Dedicated Usage"
    query, counter, value = _P(), _P(), _Value()
    if open_query(None, 0, c.byref(query)) or not query:
        return None
    try:
        if (add(query, path, 0, c.byref(counter)) or not counter or collect(query)
                or read(counter, 0x9400, None, c.byref(value))
                or value.status not in (0, 1) or value.large < 0):
            return None
        return value.large
    finally:
        close(query)


def _iid(value):
    return (c.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le)


def _invoke(obj, index, types=(), *args):
    vtable = c.cast(obj, c.POINTER(c.POINTER(_P)))[0]
    return c.WINFUNCTYPE(_U, _P, *types)(vtable[index])(obj, *args)


def _adapter_info(adapter, desc):
    iid = _iid("645967A4-1392-4310-A798-8053CE3E93FD")  # IDXGIAdapter3
    obj, info = _P(), _Local()
    if _invoke(adapter, 0, (_P, _P), iid, c.byref(obj)) or not obj:
        return None
    try:
        # QueryVideoMemoryInfo, node 0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL
        if _invoke(obj, 14, (_U, _U, _P), 0, 0, c.byref(info)) or not info.budget:
            return None
        return desc.dedicated, _usage(desc.high, desc.low), info.budget, info.usage
    finally:
        _invoke(obj, 2)


def _gpu():
    dll = c.WinDLL("dxgi.dll", winmode=0x800)
    create = _bind(dll, "CreateDXGIFactory1", _P, c.POINTER(_P))
    iid = _iid("770aae78-f26f-4dba-a829-253c83d1b387")  # IDXGIFactory1
    factory = _P()
    if create(iid, c.byref(factory)) or not factory:
        return None
    try:
        result = None
        for index in range(32):
            adapter, desc = _P(), _Desc()
            status = _invoke(factory, 12, (_U, _P), index, c.byref(adapter))  # EnumAdapters1
            if status == 0x887A0002:  # DXGI_ERROR_NOT_FOUND
                return result
            if status or not adapter:
                return None
            try:
                if _invoke(adapter, 10, (_P,), c.byref(desc)):  # GetDesc1
                    return None
                if desc.flags & 2:  # software
                    continue
                if result is not None or desc.vendor != 0x1002 or not desc.dedicated:
                    return None  # ambiguous device mapping or unsupported hardware
                result = _adapter_info(adapter, desc)
                if result is None:
                    return None
            finally:
                _invoke(adapter, 2)
    finally:
        _invoke(factory, 2)


def inventory71(total, free):
    """Conservative Studio inventory on one unambiguous AMD adapter.

    Follow Gufo DedicatedFreeBytes even if the HIP total includes host
    memory. This number is before the independent admission reserves.
    """
    info = _try(_gpu)
    if not info or total <= 0 or not 0 <= free <= total:
        return None
    size, used, budget, current = info
    if not size:
        return None
    dedicated = min(size, total)
    if (used is None or not 0 <= used <= size or current is None or
            not budget or current < 0):
        return dedicated, 0
    return dedicated, max(0, min(free - (total - dedicated), size - used, budget - current))


def _host_limits(host):
    # Keep both GlobalMemoryStatusEx snapshots around the system commit
    # query. Choosing RAM from one and local commit from the other can
    # manufacture headroom even when neither snapshot permits a launch.
    before = host.status()
    commit = host.commit(before)
    after = host.status()
    ram = host.ram(before), host.ram(after)
    bounds = commit, _local_commit(after)
    return (min(ram) if None not in ram else None,
            min(bounds) if None not in bounds else None)


def _snapshot():
    host = _try(_Host)
    gpu = _try(_gpu) or (None,) * 4
    limits = _try(_host_limits, host) if host else None
    return (gpu, *(limits or (None, None)))


def wide_cache89(parts, label):
    # NATIVE88 is the verified engine protocol label. The G89 adapter
    # requires the new binary marker at identity(), even for this label.
    return label == NATIVE88 and parts.profile.name == "gufo-nano" and parts.mode == "mtp"


def nano_budget82(requested, floor, ram, commit, *, wide=False):
    """Bound optional checkpoints only. All counters and the reserve are bytes.

    The first G81R5 field run lost 4727 MiB from preflight to stop, including
    1811 MiB of backing. Round the residual up to 3 GiB, then add 512 MiB
    of slack for cache selection. No extrapolation to a guaranteed peak.
    """
    available = min(ram, commit) if ram is not None and commit is not None else 0
    room = available - floor - 3584 * MIB
    tiers = (4096, 2048, 1024, 512) if wide and requested == 4096 else (2048, 1024, 512)
    tier = next((n for n in tiers if room >= n * MIB), 0)
    # 43 MiB leaves 552 pages. A nonempty Nano MTP checkpoint needs
    # at least 554; see lab87/pages.py. Do not start a useless pool.
    selected = min(requested, tier) if requested >= 44 else 0
    # Native admission retains at least 1 GiB + counted bytes, even with
    # checkpoints off. Leave another 512 MiB for launch and observation skew.
    required = floor + (max(1024, selected) + 512) * MIB
    return selected, required


def require67(args, parts, note):
    if not getattr(args, "strict_vram", False) or args.memory_plan:
        return
    label = getattr(args, "engine_label", None)
    fields = _estimate(parts, args.ctx_size, label)
    estimate = fields["gpu_est_bytes"]
    if estimate is None or args.cache_ram_mib is None:
        note("event=memory_preflight result=blocked reason=unknown_plan")
        raise ValueError("Strict memory estimate unavailable. Use --memory-plan.")
    (size, used, budget, current), ram, commit = _snapshot()
    dedicated = size - used if size and used is not None and 0 <= used <= size else None
    local = max(0, budget - current) if budget and current is not None else None
    gpu_need = estimate + GPU_RESERVE
    checkpoint = args.cache_ram_mib * MIB
    floor = max(HOST_RESERVE, (args.cache_reserve_mib or 0) * MIB)
    host_need = checkpoint + floor
    if label in (NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) and parts.profile.name == "gufo-nano":
        requested = args.cache_ram_mib
        args.cache_ram_mib, host_need = nano_budget82(
            requested, floor, ram, commit, wide=requested == 4096 and wide_cache89(parts, label))
        reason = ("too_small" if 0 < requested < 44 else
                  "pressure" if args.cache_ram_mib < requested else "requested")
        note(f"event=nano_budget82 requested_mib={requested} selected_mib={args.cache_ram_mib} "
             f"floor_mib={floor // MIB} startup_mib=512 working_mib=3072 reason={reason}")
    elif label in CAPACITY:
        # Older engines and Qwen still charge the full 2 GiB.
        host_need = max(host_need, HOST_RESERVE + 2048 * MIB)
    # Invert only the same monotone estimate. Never change the actual request.
    max_ctx = None
    if parts.profile.name == "gufo-nano" and local is not None and dedicated is not None:
        room = min(local, dedicated) - GPU_RESERVE
        fixed = fields["files_bytes"] + fields["workspace_est_bytes"] + 1024*MIB
        max_ctx = 0 if room < 77746*MIB else max(0, min(262144, (room-fixed)//12288))
    failures = []
    for key, value, need in (("dedicated", dedicated, gpu_need), ("dxgi_local", local, gpu_need),
                             ("ram", ram, host_need), ("commit", commit, host_need)):
        if value is None or value < need:
            failures.append(key + ("_unknown" if value is None else "_low"))
    note("event=memory_preflight " + _format(dict(
        dedicated_free_bytes=dedicated, dxgi_local_free_bytes=local,
        ram_free_bytes=ram, commit_free_bytes=commit, gpu_required_bytes=gpu_need,
        host_required_bytes=host_need, gpu_est_context_limit=max_ctx, result="blocked" if failures else "pass",
        reason=",".join(failures) or "within_estimate")))
    if failures:
        advice = ""
        if any(key in failures for key in ("dedicated_low", "dxgi_local_low")) and max_ctx is not None:
            advice = (f" Estimated GPU context limit: {max_ctx} positions." if max_ctx else
                      " No context fits the conservative GPU estimate. Free GPU memory first.")
        if label in (NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) and ("ram_low" in failures or "commit_low" in failures):
            advice += f" Free at least {host_need // MIB} MiB of both RAM and commit before loading."
        raise ValueError("Strict memory preflight blocked launch. Check " + ", ".join(failures) + "." + advice)


def vram_checkpoint84(result):
    """Estimate a *hypothetical* Nano device pool from one completed field64 log.

    Diagnostic only. Neither admission nor allocation may depend on this result.
    WDDM process counters measure pressure, never adapter-wide free capacity.
    """
    if not isinstance(result, dict) or not isinstance(result.get("safety"), list):
        return None
    rows = result["safety"]
    if not any(isinstance(r, dict) and (r.get("event") == "nano_plan" or
               (r.get("event") == "capacity_plan" and r.get("profile") == "nano"))
               for r in rows):
        return None

    def stop(reason, status="unknown"):
        return dict(status=status, reason=reason, allocation_enabled=False)

    def one(name, phase=None):
        hits = [r for r in rows if r.get("event") == name and
                (phase is None or r.get("phase") == phase)]
        if len(hits) != 1:
            raise ValueError(name)
        return hits[0]

    def count(row, key):
        value = row[key]
        limit = 2**44 - 1 if key.endswith("_mib") else 2**64
        if type(value) is not int or not 0 <= value < limit:
            raise ValueError(key)
        return value

    def total(row, names):
        return sum(count(row, k) for k in names.split())

    try:
        if result.get("chat_run_status") == "failed" or any(
                r.get("event") == "memory_stop" or r.get("result") in ("deny", "blocked", "failed")
                for r in rows):
            return stop("failed_run", "blocked")
        if (result.get("guard_anomalies81") or result.get("actual_placement") != "resident"
                or result.get("chat_run_status") != "completed"):
            return stop("incomplete_run")
        host = result["host82"]
        if host.get("budget_consistent") is not True or len(result["memory_plans"]) != 1:
            return stop("ambiguous_budget")
        plan = result["memory_plans"][0]
        pre, guard = one("memory_preflight"), one("memory_guard")
        cap, gate = one("capacity_plan"), one("strict_vram", "capacity_plan")
        load, upload, nano = one("load_completed"), one("nano_upload"), one("nano_plan")
        ctx = count(plan, "context")
        if not (cap.get("profile") == "nano" and upload.get("allocator") == "device"
                and count(upload, "stream") == 0 and plan.get("draft") == load.get("speculative") == "mtp"
                and count(plan, "slots") == count(load, "sessions") == 1
                and 0 < ctx == count(load, "context_tokens") <= 262144
                and pre.get("result") == "pass"
                and all(r.get("result") == "allow" for r in (cap, gate, nano))):
            return stop("profile_mismatch")
        native = count(cap, "gpu_bytes")
        estimate = count(plan, "gpu_est_bytes")
        files = count(plan, "files_bytes")
        stage = count(nano, "total_bytes")
        if not (native == count(gate, "bytes") == total(cap,
                "weight_bytes buffer_bytes state_bytes growth_bytes later_bytes error_bytes")
                and count(cap, "error_bytes") == 1024*MIB
                and count(cap, "buffer_bytes") and total(cap, "state_bytes growth_bytes")
                and stage == total(nano, "trunk_bytes mtp_bytes other_bytes staging_bytes")
                and all(0 < count(nano, k) == count(upload, k) for k in ("trunk_bytes", "mtp_bytes"))
                and count(cap, "weight_bytes") >= total(upload, "trunk_bytes mtp_bytes")
                and files == total(plan, "weights_bytes draft_bytes vision_bytes")
                and count(plan, "kv_state_est_bytes") == 1024*MIB + ctx*12288
                and count(plan, "workspace_est_bytes") == 16384*MIB
                and estimate == max(77746*MIB, files + total(plan, "kv_state_est_bytes workspace_est_bytes"))
                and count(plan, "gpu_reserve_bytes") == GPU_RESERVE
                and count(pre, "gpu_required_bytes") == estimate + GPU_RESERVE):
            return stop("plan_mismatch")
        before = min(count(pre, "dedicated_free_bytes"), count(pre, "dxgi_local_free_bytes"))
        usable = count(gate, "usable")
        if not (before >= estimate + GPU_RESERVE and usable >= native
                and usable <= count(gate, "local_free")
                and usable <= count(gate, "hip_dedicated_free") <= count(gate, "hip_free")):
            return stop("inconsistent_free")
        pool = count(host, "selected_bytes")
        backing = 0 if not pool and "prepared_host_bytes" not in host else count(host, "prepared_host_bytes")
        wide = pool == 4096*MIB and host.get("requested_mib") == 4096
        if not ((pool == 0 or 44*MIB <= pool <= 2048*MIB or wide) and pool % MIB == 0
                and pool == count(host, "backing_limit_bytes") ==
                (0 if plan.get("checkpoint_bytes") == "off" else count(plan, "checkpoint_bytes"))
                and (0 < backing <= pool or backing == pool == 0)):
            return stop("backing_mismatch")
        windows = result["memory_sampled"]
        if not isinstance(windows, dict) or not all(name in windows for name in ("ready", "chat")):
            return stop("missing_windows")
        peak = 0
        if any(not count(guard, k) for k in ("ram_floor_mib", "commit_floor_mib", "shared_stop_mib")):
            return stop("invalid_guard")
        ram = max(8192, count(guard, "ram_floor_mib"))
        commit = max(8192, count(guard, "commit_floor_mib"))
        shared = min(4096, count(guard, "shared_stop_mib"))
        for phase, w in windows.items():
            n, pairs = count(w, "samples"), count(w, "gpu_pairs")
            low, high = count(w, "min_gpu_dedicated_mib"), count(w, "max_gpu_dedicated_mib")
            # At startup the first poll can precede the child's PDH instance.
            if not (0 < pairs <= n and n - pairs <= int(phase == "load") and 0 < low <= high):
                return stop("incomplete_counters")
            if (count(w, "min_ram_free_mib") < ram or count(w, "min_commit_free_mib") < commit
                    or count(w, "max_gpu_shared_mib") >= shared):
                return stop("pressure", "blocked")
            peak = max(peak, high)
        # PDH readings are floored to whole MiB. Keep another observed
        # ready-to-peak excursion in reserve, never below the launch floor.
        swing = (peak + 1 - count(windows["ready"], "min_gpu_dedicated_mib")) * MIB
        reserve = max(GPU_RESERVE, swing)
        bound = min(before, usable)
        charge = max(estimate, native, stage, (peak + 1)*MIB)
        room = max(0, bound - charge - reserve) // MIB * MIB
        return dict(status="estimate", reason="observed_run", allocation_enabled=False,
                    free_bound_bytes=bound, model_charge_bytes=charge, peak_process_mib=peak,
                    swing_bytes=swing, reserve_bytes=reserve, additional_pool_bytes=room,
                    host_budget_bytes=pool, prepared_host_bytes=backing,
                    full_mirrors=room // pool if pool else None,
                    remaining_after_one_mirror_bytes=room - pool if pool and room >= pool else None)
    except (KeyError, ValueError, TypeError, AttributeError, IndexError):
        return stop("missing_or_invalid")
