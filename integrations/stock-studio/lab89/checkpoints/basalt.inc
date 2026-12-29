// MIT, Copyright (c) 2026 Jesús Gulfo. See LICENSE.basalt.
// jesdga95/basalt #5403 17af2d9c and #5398 ce1727e0. Source excerpts.

// ---
    static constexpr size_t kBounceBytes = size_t(1) << 20;
    static constexpr size_t kMaxBounceBytes = size_t(128) << 20;
    static constexpr size_t bounce_bytes_for(size_t checkpoint_bytes, bool pool_locked) {
        if (pool_locked) return kBounceBytes;
        const size_t capped = checkpoint_bytes < kMaxBounceBytes ? checkpoint_bytes : kMaxBounceBytes;
        return capped > kBounceBytes ? capped : kBounceBytes;
    }

// ---
    e = cudaMalloc((void**) &spare_, bytes);
    if (e == cudaSuccess) {
        const size_t pool_reserved = CheckpointBytes::allocator_type::reserved_bytes();
        const size_t pool_locked_bytes = CheckpointBytes::allocator_type::locked_bytes();
        const bool pool_has_pageable =
            platform::kBoundHostRegistration || (pool_reserved > 0 && pool_locked_bytes < pool_reserved);
        const size_t want_bounce = bounce_bytes_for(bytes, !pool_has_pageable);
        if (cudaHostAlloc((void**) &bounce_, want_bounce, cudaHostAllocPortable) == cudaSuccess) {
            bounce_cap_ = want_bounce;
        } else if (want_bounce > kBounceBytes) {
            (void) cudaGetLastError();
            bounce_ = nullptr;
            e = cudaHostAlloc((void**) &bounce_, kBounceBytes, cudaHostAllocPortable);
            if (e == cudaSuccess) bounce_cap_ = kBounceBytes;
        } else {
            e = cudaGetLastError();
            if (e == cudaSuccess) e = cudaErrorMemoryAllocation;
        }
    }

// ---
    size_t total = 0, loose = 0;
    bool overflow = false;
    for (const SaveSegment& s : segments) {
        const size_t n = s.bytes();
        if (n > std::numeric_limits<size_t>::max() - total) {
            overflow = true;
            break;
        }
        total += n;
        if (n && !host_range_pinned(s.host)) loose += n;
    }
    // host bytes the driver would stage itself make the copy wait for the host: more than the bounce buffer holds, and
    // the save is made at once instead
    if (overflow || !spare_ || total > cap_ || !total || loose > bounce_cap_) return checkpoint_copy_out(segments, stream, error);

// ---
    size_t total = 0, loose = 0;
    bool overflow = false;
    for (const RestoreSegment& s : segments) {
        const size_t n = s.bytes();
        if (n > std::numeric_limits<size_t>::max() - total) {
            overflow = true;
            break;
        }
        total += n;
        if (n && !host_range_pinned(s.host)) loose += n;
    }
    if (overflow || !spare_ || total > cap_) return checkpoint_copy_in(segments, stream, error);
    const OnDevice on(device_);
    // one host copy a segment into the spare, then one launch spreads it over the regions; ordinary host bytes that fit
    // the pinned bounce buffer stage through it to avoid driver-side pageable staging
    const bool bounce_in = bounce_ && loose > 0 && loose <= bounce_cap_;

// ---
inline bool ram_below_floor(uint64_t avail, uint64_t floor) { return avail > 0 && avail < floor; }

/// Whether the guard gives the mapped view back now.  `avail` is the reading, `after` the high-water reading since
/// the last give-back (0 = none yet) and `since_ms` the time since it.  Within `lead` of `floor`, the first give-back
/// is due at once; later ones need the cooldown over and the reading down by `refill` since `after`, i.e. the view has
/// been read in again.  A reading that stays low with nothing refilling therefore causes no repeated give-backs.
inline bool reclaim_due(uint64_t avail, uint64_t floor, uint64_t lead, uint64_t after, uint64_t since_ms,
                        uint64_t refill = 256ull << 20, uint64_t cooldown_ms = 250) {
    const uint64_t band = floor > ~uint64_t{0} - lead ? ~uint64_t{0} : floor + lead;
    if (!ram_below_floor(avail, band)) return false;
    if (after == 0) return true;
    return since_ms >= cooldown_ms && after >= refill && avail <= after - refill;
}

/// Updates the post-reclaim high-water mark `after` as available RAM rises. Before the first give-back (`after == 0`)
/// it stays 0 so the first dip into the lead band reclaims immediately; afterwards it tracks the highest known reading
/// (both inside and above the lead band) so a transient low reading cannot latch future reclaims off, while edge-of-band
/// jitter still requires a full `refill` drop and `cooldown_ms` before reclaiming again.
inline uint64_t reclaim_after_update(uint64_t avail, uint64_t after) {
    return (after > 0 && avail > after) ? avail : after;
}

