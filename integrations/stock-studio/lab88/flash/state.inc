bool Dflash2::NewState(State* st, std::string* error) const {
  void* p = nullptr;
  if (hipMalloc(&p, StateBytes()) != hipSuccess) {
    if (error)
      *error = "DFlash2 session state allocation failed";
    return false;
  }
  auto* base = static_cast<_Float16*>(p);
  const std::size_t ring = kRingRows * impl_->sh.kv();
  for (int l = 0; l < kLayers; ++l) {
    st->k[l] = base + (2 * l) * ring;
    st->v[l] = base + (2 * l + 1) * ring;
  }
  st->width = width_;
  st->ctx = base + 2 * kLayers * ring;
  st->restore = st->ctx + kRingRows * width_;
  st->table = reinterpret_cast<std::int32_t*>(st->restore + kWindow * width_);
  if (hipHostMalloc(reinterpret_cast<void**>(&st->host_table),
                    kTableRows * sizeof(std::int32_t)) != hipSuccess) {
    (void)hipFree(p);
    if (error)
      *error = "DFlash2 session table allocation failed";
    return false;
  }
  if (hipEventCreateWithFlags(&st->stored, hipEventDisableTiming) !=
      hipSuccess) {
    (void)hipHostFree(st->host_table);
    (void)hipFree(p);
    *st = {};
    if (error)
      *error = "DFlash2 session event creation failed";
    return false;
  }
  st->table_count = 0;
  st->memory = p;
  st->first = st->valid = st->pending = st->pending_end = 0;
  st->graph_id = ++impl_->next_state_id;
  return true;
}

void Dflash2::FreeState(State& st) noexcept {
  if (st.memory)
    (void)hipFree(st.memory);
  if (st.host_table)
    (void)hipHostFree(st.host_table);
  if (st.stored)
    (void)hipEventDestroy(st.stored);
  st = {};
}
