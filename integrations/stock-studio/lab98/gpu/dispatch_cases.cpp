void shapes() {
  static float scratch[32768];
  auto filter = [&](int pos, int rows, float* buffer, int capacity) {
    trace = launches = syncs = 0;
    return FilterDecode(pos, rows) && IndexerTopKDecodeFiltered(
      0, nullptr, nullptr, 1, nullptr, pos+rows, pos, rows, 2048,
      buffer, capacity, nullptr, nullptr, 0);
  };
  for (int rows = 1; rows <= 8; ++rows) {
    for (int pos : {2048-rows, 2049-rows, 16384, 65535, 65536, 128000}) {
      bool selected = filter(pos, rows, scratch, 67108864);
      assert(selected == (pos >= 65536 && rows >= 3));
      assert(syncs == 0 && launches == (selected ? 4 : 0));
      assert(trace == (selected ? (rows <= 4 ? 4 : 8) : 0));
      int counter = 0, mask = 1;
      for (int fallback : {0, 1, 2}) {
        int logged = -1;
        split = 0;
        Attention(0, nullptr, 0, nullptr, nullptr, pos, rows, pos+rows > 2048 ? &mask : nullptr,
                  nullptr, 2048, nullptr, 4096, fallback == 1 ? nullptr : scratch, 0,
                  {fallback == 2 ? nullptr : &counter}, &logged);
        assert(logged == (fallback ? 0 : 32) && split == (fallback ? -1 : 1));
      }
    }
  }
  for (int rows = 3; rows <= 8; ++rows) {
    assert(!filter(128000, rows, nullptr, 67108864) && !launches && !syncs);
    const int minbuf = 16384 + 2 * rows * 64 * 512;
    assert(!filter(128000, rows, scratch, minbuf - 1) && !launches && !syncs);
    for (int flag : {0, 1}) {
      overflow = flag;
      assert(filter(128000, rows, scratch, minbuf) == !flag);
      assert(launches == 4 && syncs == 1);
    }
    overflow = 0;
  }
  for (int rows : {3, 4}) {
    for (int n : {767, 768, 769, 3071, 3072, 3073, 4736, 4737}) {
      for (int k : {768, 800, 3072, 4096, 4128}) {
        Q8Matrix w;
        w.n = n; w.k = k;
        GemvQ8(0, w, nullptr, k, nullptr, n, rows, Epilogue::kStore);
        bool narrow = n >= 3072 && n <= 4736 && k <= 4096;
        assert(blockRows == (narrow ? 8 : 16));
        assert(lanes == (narrow ? rows : 4) && exact == (lanes == rows));
        assert(cells * blockRows >= n && (cells-1) * blockRows < n);
      }
    }
  }
}
