// Distinct, colliding IDs. Repeated reads must recover even if workers saw
// only a partially successful batch. A failed gather is never consumed.
  read(2);
  read(slots + 2);
  read(2);
  unsigned seed = 13579u, total = 0, recovered = 0;
  auto gen = [&] { return seed = 1664525u * seed + 1013904223u; };
  for (unsigned r = 0; r < 5000; ++r) {
    const size_t count = r % 100 == 0 ? 1024 + r % 1025 : 1u + gen() % 19u;
    std::vector<std::uint32_t> ids(count);
    std::vector<float> output(count * 72, -1.0f);
    for (auto& id : ids)
      id = 2u + ((gen() >> 16) % 8u) + slots * ((gen() >> 8) % 9u);
    fail = r % 17 == 0;
    if (!table->Read(ids, output)) {
      assert(fail);
      fail = false;
      std::fill(output.begin(), output.end(), -1.f);
      assert(table->Read(ids, output));
      ++recovered;
    }
    for (size_t i = 0; i < count; ++i)
      for (unsigned j = 0; j < 72; ++j)
        assert(output[i * 72 + j] ==
               float((ids[i] * 17u + (ids[i] >> 8) + j * 31u) % 251u) + float(ids[i]) * 256);
    total += count;
  }
  assert(total == 124575 && recovered > 0);
  std::printf("stress total=%u retries=%u workers=%zu reads=%u\n", total, recovered, kWorkers, reads.load());
}
