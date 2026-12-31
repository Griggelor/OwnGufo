"""R01 candidate on the G88 staging tree. Own loose device buffers during construction."""
from pathlib import Path


def edit(text: str) -> str:
    def replace(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError(f"R01 unexpected scratch source near {old[:60]}")
        text = text.replace(old, new)

    # A completed delegating target ensures ~Scratch runs on a later exception.
    replace("""      : rows(r),
        prefill(prefill_pass),
        carved(static_cast<bool>(take)),
        shared(share != nullptr),
        routes_owned(own_routes),
        counted(counter != nullptr) {""", """      : Scratch() {
    rows = r;
    prefill = prefill_pass;
    carved = static_cast<bool>(take);
    shared = share != nullptr;
    routes_owned = own_routes;
    counted = counter != nullptr;""")
    replace("""  /// With `take`, the row buffers come from it""",
            """private:
  // R01: complete an empty object before acquiring any loose HIP resources.
  Scratch() = default;

public:
  /// With `take`, the row buffers come from it""")
    replace("""    (void)hipEventSynchronize(copied);
    (void)hipEventDestroy(copied);""", """    if (copied != nullptr) {
      (void)hipEventSynchronize(copied);
      (void)hipEventDestroy(copied);
    }""")
    replace("      (void)hipFree(score);",
            "      if (score != nullptr)\n        (void)hipFree(score);")
    replace("""                      static_cast<void*>(wts)})
        (void)hipFree(p);""",
            """                      static_cast<void*>(wts)})
        if (p != nullptr)
          (void)hipFree(p);""")
    replace("                    static_cast<void*>(upd), static_cast<void*>(upd2),",
            "                    static_cast<void*>(upd), static_cast<void*>(upd2),\n"
            "                    static_cast<void*>(lup),")
    # Do not publish output arguments until HIP has reported success.
    replace("""    if (!counted)
      Check(hipEventCreateWithFlags(&copied, hipEventDisableTiming),
            "token staging");""",
            """    if (!counted) {
      hipEvent_t ready{};
      Check(hipEventCreateWithFlags(&ready, hipEventDisableTiming),
            "token staging");
      copied = ready;
    }""")
    replace("""      if (prefill &&
          !sink.Loose(&moe_scratch, hipk::MoeGemmScratchBytes(), "MoE scratch",
                      /*heap=*/true))
        throw std::runtime_error("nemochonk: " + why);""",
            """      if (prefill) {
        void* workspace = nullptr;
        if (!sink.Loose(&workspace, hipk::MoeGemmScratchBytes(), "MoE scratch",
                        /*heap=*/true))
          throw std::runtime_error("nemochonk: " + why);
        moe_scratch = workspace;
      }""")
    return text


def apply(root: Path):
    path = Path(root) / "src/models/nemochonk_nano/nemochonk_engine.cpp"
    if path.is_symlink() or not path.is_file():
        raise ValueError("R01 missing engine")
    text = path.read_text(encoding="utf-8")
    path.write_bytes(edit(text).encode("utf-8"))
