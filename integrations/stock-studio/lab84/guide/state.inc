namespace sampling {
using TokenId = unsigned;
struct NonfiniteLogits : std::runtime_error { using std::runtime_error::runtime_error; };
struct QueryError {};
struct Trace {
  std::vector<unsigned> calls;
  int fault = 0;
};
Trace* trace84 = nullptr;
void OnQuery(TokenId id) {
  if (!trace84) return;
  trace84->calls.push_back(id);
  if (static_cast<int>(trace84->calls.size()) == trace84->fault) throw QueryError{};
}

// Controlled vocabulary and grammar transitions. Actual sampler chooses
// when to consult them, including the reasoning end and mask invalidation.
struct Grammar {
  int force_at = -1;
  bool InReasoning(int next) const { return next == 0; }
  std::string ForcedPrefix(int next, size_t, const int*, int) const {
    return next == force_at ? "tool" : "";
  }
};
struct Vocabulary {
  unsigned minimum = 0;
  size_t size() const { return 60000; }
  bool Allows(const Grammar&, int next, TokenId t) const {
    return t >= minimum && (next == 0 || t % 7 != 3);
  }
  std::vector<TokenId> TokenizeForcedPrefix(const Grammar&, int, const std::string&, size_t) const {
    return {90,91,92,93,94,95};
  }
  int Accept(const Grammar&, int next, TokenId) const { return next + 1; }
  std::string_view PieceText(TokenId t) const {
    return t == 90 ? "[TOOL_" : t == 91 ? "CALLS]" : t == 92 ? "[ARGS]" : "x";
  }
};
struct TokenConstraint {
  std::shared_ptr<Vocabulary> vocabulary = std::make_shared<Vocabulary>();
  std::shared_ptr<Grammar> grammar = std::make_shared<Grammar>();
};
// @budget
struct SamplerState {
  SamplingConfig config_{};
  int constraint_state_ = 0;
  std::shared_ptr<std::vector<unsigned>> constraint_mask_;
  std::vector<TokenId> history_;
  std::vector<TokenPenalty> penalty_counts_;
  // @phase
  struct { int last_byte = 0; } grammar_style_;
  void ObserveGrammarBytes(std::string_view) {}
  int CurrentWhitespaceStyle() const { return 0; }
  std::uint64_t rng_state() const { return 84; }
  const SamplingConfig& config() const { return config_; }
  // @has
  bool AllowsToken(TokenId) const;
  void Accept(TokenId);
  void Accept(std::span<const TokenId>);
  void TrimHistory();
  void RebuildPenaltyCounts();
  std::optional<TokenId> ForcedToken() const noexcept;
  void StartReasoning();
  void OpenReasoning();
  void AdvanceReasoning(TokenId);
  std::vector<TokenId> DraftGrammarTokens(size_t) const;
};
// @sampler
}
namespace nemochonk::text {
namespace dialect { std::string_view StreamSpelling(std::string_view s) { return s; } }
struct Tokenizer {
  std::optional<unsigned> FindSpecial(std::string_view s) const {
    return s == "[TOOL_CALLS]" ? 500 : 501;
  }
  bool IsStop(unsigned t) const { return t == 0; }
};
}
