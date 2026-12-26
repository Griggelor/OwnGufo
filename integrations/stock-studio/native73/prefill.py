"""Nano resident prefill scratch and launch counters, after the G72 delta."""

NANO = "src/models/nemochonk_nano/nemochonk_engine.cpp"


def transform(name, src):
    if name != NANO:
        return src

    def replace(old, new):
        nonlocal src
        if src.count(old) != 1:
            raise ValueError(f"Nano prefill source drift: {old[:74]}")
        src = src.replace(old, new)

    replace("  bool counted{false};", """  std::size_t saved_bytes{}, dense_rows{}, filtered_rows{}, fallback_rows{};
  bool counted{false};""")
    # Keep the choice in Scratch so counting, the aligned size walk and the
    # actual carve use the same condition. Streaming always owns its routes.
    old = '''    mx = Alloc.template operator()<float>(R * kLdU, "scratch");
    mres = Alloc.template operator()<float>(R * kLdU, "scratch");'''
    replace(old, '''    if (prefill && !own_routes && ::gufo::hip::strict68::Enabled()) {
      // Only MtpFollow uses this scratch, always with kv_only. Its output
      // projection borrows streams, and it never produces a residual.
      static_assert(C::kStreams * C::kEmbd >= kLdU);
      saved_bytes = 2 * R * kLdU * sizeof(float);
    } else {
      mx = Alloc.template operator()<float>(R * kLdU, "scratch");
      mres = Alloc.template operator()<float>(R * kLdU, "scratch");
    }''')
    replace('static_cast<void*>(mres)})\n      (void)hipFree(p);',
            'static_cast<void*>(mres)})\n      if (p != nullptr)\n        (void)hipFree(p);')
    replace('''  s.BackMtpRows(mpos0, mpos0 + static_cast<std::size_t>(rows));''',
            '''  if (sc.saved_bytes && (!kv_only || rows > sc.rows))
    throw std::logic_error("nemochonk: invalid prefill MTP scratch use");
  s.BackMtpRows(mpos0, mpos0 + static_cast<std::size_t>(rows));''')
    replace('''  Mm(sc, mtp_eh_proj_, sc.hid, kLdHid, sc.mx, kLdU, rows,
     hipk::Epilogue::kStore);
  hipk::RmsNorm(st, sc.mx, kLdU, b.attn_norm, sc.xa, kLdE, C::kEmbd, rows, eps);''',
            '''  // Pass has enqueued the final HcRead and all checkpoint reads
  // on stream_ before MtpFollow. Nothing reads streams again until
  // EmbedQ8 overwrites the next pass's active rows on the same stream.
  float* const projection = sc.saved_bytes ? sc.streams : sc.mx;
  Mm(sc, mtp_eh_proj_, sc.hid, kLdHid, projection, kLdU, rows,
     hipk::Epilogue::kStore);
  hipk::RmsNorm(st, projection, kLdU, b.attn_norm, sc.xa, kLdE, C::kEmbd, rows, eps);''')
    replace('''    (void)Scratch(kPassRows, max_context_, true, count, prefill_scratch_.get());''',
            '''    // A size walk needs no real token staging pin or HIP event.
    hip::CountingSink sizing;
    (void)Scratch(kPassRows, max_context_, true, count, prefill_scratch_.get(),
                  false, &sizing);''')
    replace('''  sc.CopyTokens(stream_, tokens_host, rows);''','''  if (sc.prefill)
    sc.dense_rows = sc.filtered_rows = sc.fallback_rows = 0;
  sc.CopyTokens(stream_, tokens_host, rows);''')
    replace('''    const auto run_dense = [&](int r_begin, int r_end) {''',
            '''    const auto run_dense = [&](int r_begin, int r_end) {
      if (sc.prefill)
        sc.dense_rows += static_cast<std::size_t>(r_end - r_begin);''')
    replace('''                sc.count + r0))
          run_dense(r0, r0 + nr);''','''                sc.count + r0)) {
          sc.fallback_rows += static_cast<std::size_t>(nr);
          run_dense(r0, r0 + nr);
        } else {
          sc.filtered_rows += static_cast<std::size_t>(nr);
        }''')
    old = '''  if (mtp_loaded_ && follow)
    MtpFollow(s, sc, pos0, rows);'''
    replace(old, old + r'''
  // One line per submitted pass. FinishPrefill checks completion later.
  if (sc.prefill && ::gufo::hip::strict68::Enabled())
    std::fprintf(stderr,
                 "event=nano_prefill rows=%d wide=%d dense_rows=%zu "
                 "filtered_rows=%zu fallback_rows=%zu saved_bytes=%zu "
                 "capacity_rows=%d stage=submitted\n",
                 rows, &sc != prefill_scratch_.get() ? 1 : 0, sc.dense_rows,
                 sc.filtered_rows, sc.fallback_rows, sc.saved_bytes, sc.rows);''')
    replace('''  return wide_scratch_ != nullptr || (WideFits() && AllocateWideScratch());''',
            r'''  if (wide_scratch_ != nullptr)
    return true;
  const bool fits = WideFits();
  const bool allocated = fits && AllocateWideScratch();
  if (::gufo::hip::strict68::Enabled())
    std::fprintf(stderr, "event=nano_wide result=%s bytes=%zu\n",
                 !fits ? "denied" : allocated ? "allocated" : "failed",
                 static_cast<std::size_t>(wide_bytes_));
  return allocated;''')
    return src
