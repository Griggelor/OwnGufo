"""Windows host wait, optional wide pass and verification observability."""


def transform(src, once):
    src = once(src, "    xh = xh_all + C::kEmbd;",
               "    xh = counted ? nullptr : xh_all + C::kEmbd;")
    # Optional only. A refusal skips the wide optimization. The allocator
    # still requires its own live check. Never spend the dispatch reserve.
    src = once(src, "  return free_bytes >= bytes &&", """  if (!prefill_arena_ && ::gufo::hip::strict68::Enabled()) {
    auto& gate = ::gufo::hip::strict68::Policy();
    std::lock_guard lock(gate.lock);
    const auto cost = ::gufo::hip::DeviceHeapBytes(wide_bytes_);
    if (cost < wide_bytes_ || !gate.Check("nano_wide_probe", cost, false, true))
      return false;
  }
  return free_bytes >= bytes &&""")
    # Many Windows drivers implement sleep_for(100us) as a whole scheduler
    # tick. Only two yield attempts before the upstream sleep. Never touch
    # the device-side timeout or the reset/settle sequence.
    src = once(src, """  hipError_t status;
  while ((status = hipEventQuery(ev)) == hipErrorNotReady)
    std::this_thread::sleep_for(std::chrono::microseconds(100));
  Check(status, what);""", """  hipError_t status;
#if defined(_WIN32)
  int probes = ::gufo::hip::strict68::Enabled() ? 2 : 0;
#endif
  while ((status = hipEventQuery(ev)) == hipErrorNotReady) {
#if defined(_WIN32)
    if (probes > 0) {
      --probes;
      std::this_thread::yield();
      continue;
    }
#endif
    std::this_thread::sleep_for(std::chrono::microseconds(100));
  }
  Check(status, what);""")
    src = once(src, "  Check(hipEventRecord(pass_ev_, stream_), what);",
               """  using Clock73 = std::chrono::steady_clock;
  const auto started73 = Clock73::now();
  Check(hipEventRecord(pass_ev_, stream_), what);""")
    src = once(src, """  Synchronize(what);
}

void Engine::Prefill(""", r"""  Synchronize(what);
  if (::gufo::hip::strict68::Enabled())
    std::fprintf(stderr, "event=nano_wait final_us=%lld\n",
                 static_cast<long long>(std::chrono::duration_cast<std::chrono::microseconds>(
                     Clock73::now() - started73).count()));
}

void Engine::Prefill(""")
    # First actual dispatch of each target-head mode per process. The sign
    # head used for MTP drafting is separate. No extra reads or GPU waits.
    anchor = "  if (screen && screen_head_.first != nullptr && rows <= kMaxBatchRows) {"
    src = once(src, anchor, r"""  const bool screened = screen && screen_head_.first != nullptr && rows <= kMaxBatchRows;
  if (!sc.prefill && ::gufo::hip::strict68::Enabled()) {
    if (screened) {
      [[maybe_unused]] static const int first = std::fprintf(stderr, "event=nano_head mode=screen\n");
    } else if (rows <= kMaxBatchRows) {
      [[maybe_unused]] static const int first = std::fprintf(stderr, "event=nano_head mode=q8\n");
    }
  }
  if (screened) {""")
    return src
