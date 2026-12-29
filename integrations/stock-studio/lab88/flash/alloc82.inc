  template<class T>
  T* Alloc(std::size_t n) {
    if (counter != nullptr)
      return counter->Take<T>(n);
    void* p = nullptr;
    Check(hipMalloc(&p, std::max<std::size_t>(1, n) * sizeof(T)), "scratch");
    allocs.push_back(p);
    return static_cast<T*>(p);
  }
  ~Impl() {
    ClearGraphs();
    if (upload) {
      std::string ignored;
      (void)upload->Finish(&ignored);
    }
    for (void* p : allocs)
      (void)hipFree(p);
    if (h_in)
      (void)hipHostFree(h_in);
    if (h_out)
      (void)hipHostFree(h_out);
  }
