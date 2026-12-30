#include "meter.hpp"
#include <cstdio>
#include <span>
#include <string>
#include <string_view>

void Expect(bool ok, const char* message) {
  if (!ok) throw std::runtime_error(message);
}

#include "lab87.inc"
#include "base.inc"
#include "pr.inc"

namespace b = base::speculative;
namespace p = pr::speculative;
using Old = after::text::CopyViews;
using Ids = std::vector<std::uint32_t>;
using History = std::vector<std::int32_t>;
using Lines = std::vector<std::string>;

Ids bytes(std::string_view s) {
  Ids v;
  for (unsigned char c : s) v.push_back(c);
  return v;
}

template<class V> auto tokenizer() {
  auto append = [](unsigned id, std::string& text) {
    if (id > 255) return false;
    text += char(id);
    return true;
  };
  auto encode = [](std::string_view s, Ids& v) {
    for (unsigned char c : s) v.push_back(c);
  };
  if constexpr (std::is_same_v<V, Old>) return std::make_shared<after::text::Tokenizer>();
  else if constexpr (std::is_same_v<V, b::PromptViews>) return b::ViewTokenizer{append, encode};
  else return p::ViewTokenizer{append, encode};
}

template<class V> auto find(const V& v, const History& past, std::int32_t token, bool json) {
  if constexpr (std::is_same_v<V, Old>) return v.Find(past, token, 16, 15, json);
  else return v.Find(past, {&token, 1}, 16, 15, json);
}

struct Result {
  std::size_t steps = 0, accepted = 0, wrong = 0, proposed = 0, peak = 0;
};

template<class V>
Result replay(const char* label, const char* arm, const Ids& prompt,
              const Ids& target, bool json) {
  meter::start();
  V views(prompt, tokenizer<V>());
  views.Wait();
  Expect(views.ready() && views.IsOf(prompt), "index build failed");
  Result r;
  r.peak = meter::peak;
  History h;
  while (h.size() < target.size()) {
    auto next = target[h.size()];
    auto copy = find(views, h, next, json);
    Expect(copy.tokens.size() <= 15 && (copy.tokens.empty() || copy.match >= 16), "depth");
    h.push_back(next);
    ++r.steps;
    r.proposed += copy.tokens.size();
    for (auto id : copy.tokens) {
      if (h.size() == target.size()) break;
      if (unsigned(id) != target[h.size()]) {
        ++r.wrong;
        break;
      }
      h.push_back(id);
      ++r.accepted;
    }
  }
  Expect(r.steps + r.accepted == target.size() &&
         std::equal(h.begin(), h.end(), target.begin(), target.end(),
                    [](int a, unsigned t) { return unsigned(a) == t; }), "emission drift");
  std::printf("%s,%s,%zu,%zu,%zu,%zu,%zu,%zu,%zu,%zu,%zu\n", label, arm, prompt.size(),
              target.size(), views.tokens(), meter::live.load(), r.peak, r.steps, r.proposed,
              r.accepted, r.wrong);
  return r;
}

void compare(const char* label, const std::string& source, const std::string& reply,
             bool json, int direction) {
  auto prompt = bytes(source), target = bytes(reply);
  auto old = replay<Old>(label, "Lab87", prompt, target, json);
  auto base = replay<b::PromptViews>(label, "base", prompt, target, json);
  auto pr = replay<p::PromptViews>(label, "PR2696", prompt, target, json);
  if (direction == 1) Expect(pr.steps < base.steps && pr.steps < old.steps, "CRLF coverage");
  if (direction == -1) Expect(pr.steps > old.steps, "lost Lab87 advantage not detected");
  if (source.find("\r\n") == source.npos)
    Expect(pr.steps == base.steps && pr.wrong == base.wrong && pr.peak == base.peak,
           "LF-only control");
  if (reply == std::string(512, 'Z'))
    Expect(!old.proposed && !base.proposed && !pr.proposed, "unrelated answer");
}

void rules() {
  after_tests::LineNumbers();
  after_tests::Views();
  Expect(!after_tests::failures, "Lab87 checks");
  for (int mask = 0; mask < 64; ++mask) {
    std::string source, raw, lf, json, raw_json;
    for (int i = 0; i < 6; ++i) {
      auto win = (mask >> i) & 1;
      auto line = std::string("  \tWert_") + std::to_string(i) + "\rX";
      auto escaped = std::string("  \\tWert_") + std::to_string(i) + "\\rX";
      source += std::to_string(98 + i) + "→" + line + (win ? "\r\n" : "\n");
      raw += line + (win ? "\r\n" : "\n");
      raw_json += escaped + (win ? "\\r\\n" : "\\n");
      lf += line + "\n";
      json += escaped + "\\n";
    }
    auto v = p::ViewsOf(source);
    Expect(v.plain == (mask ? Lines{raw, lf} : Lines{lf}) &&
           v.json == (mask ? Lines{raw_json, json} : Lines{json}) &&
           p::WithoutLineNumbers(source) == v.plain, "mixed endings");
  }
  Expect(p::ViewsOf("1→x\r\n2→y\r\n").plain.empty(), "two lines");
  Expect(p::ViewsOf("1 → x\n3 → y\n5 → z").plain == Lines{" x\n y\n z"},
         "ambiguous spaced arrows");
  for (unsigned sep : {256u, 257u}) {
    auto part = bytes("1: first row\r\n2: second row\r\n");
    part.push_back(sep);
    auto tail = bytes("3: third row\r\n");
    part.insert(part.end(), tail.begin(), tail.end());
    meter::start();
    p::PromptViews v(part, tokenizer<p::PromptViews>());
    v.Wait();
    Expect(v.ready() && v.tokens() && v.Find(History{'r','o','w','\r','\n','t','h'}, {},
           5, 7, false).tokens.empty(), "crossed control boundary");
  }
}

// A fixed-size candidate list may lose the oldest, sole matching occurrence.
// Each independent numbered block has exactly one key in each rendering.
template<class V> bool visible(unsigned decoys, bool auxiliary) {
  constexpr bool patch = std::is_same_v<V, p::PromptViews>;
  using Index = std::conditional_t<patch, p::PromptLookup<int>, b::PromptLookup<int>>;
  std::string prefix = "wanted_unique_context_ABCD";
  Ids input;
  History src, q(prefix.begin(), prefix.end());
  for (unsigned i = 0; i <= decoys; ++i) {
    std::string t = "1| " + (i ? std::string("other_ABCDbad") : prefix + "good") +
                    "\r\n2| row two\r\n3| row three\r\n";
    auto ids = bytes(t);
    input.insert(input.end(), ids.begin(), ids.end());
    input.push_back(256);
    auto lines = patch ? p::WithoutLineNumbers(t) : b::WithoutLineNumbers(t);
    for (const auto& line : lines) {
      src.insert(src.end(), line.begin(), line.end());
      src.push_back(-1);
    }
  }
  if (auxiliary) {
    Index index;
    index.Extend(src);
    auto hit = index.FindIn(src, q, {}, 16, [](std::size_t) { return true; });
    if (hit.length) Expect(src.at(hit.start) == 'g', "wrong auxiliary source");
    return hit.length != 0;
  }
  meter::start();
  V views(input, tokenizer<V>());
  views.Wait();
  Expect(views.ready(), "candidate fixture failed");
  auto copy = views.Find(q, {}, 16, 7, false);
  if (copy.match) Expect(copy.tokens.front() == 'g', "wrong view source");
  return copy.match != 0;
}

void limits() {
  for (bool aux : {false, true}) {
    unsigned stop = aux ? 16 : 256;
    for (unsigned n : {stop / 2 - 1, stop / 2, stop / 2 + 1, stop - 1, stop}) {
      bool base = visible<b::PromptViews>(n, aux), pr = visible<p::PromptViews>(n, aux);
      Expect(base == (n < stop) && pr == (2 * n < stop), "candidate boundary");
    }
  }
  // With the final line nearly finished, CRLF has one more following ID.
  // More remaining IDs outrank recency even when the expected answer is LF.
  auto input = bytes("1: abc\r\n2: def\r\n3: uniquely-long-final-label\r\n");
  std::string s = "uniquely-long-final-label";
  History q(s.begin(), s.end());
  meter::start();
  p::PromptViews v(input, tokenizer<p::PromptViews>());
  v.Wait();
  Expect(v.Find(q, {}, 16, 1, false).tokens == History{'\n'}, "equal length tie");
  Expect(v.Find(q, {}, 16, 2, false).tokens == History{'\r','\n'}, "longer continuation");
}

void cap() {
  using V = p::PromptViews;
  static_assert(V::kPromptMax == 262144);
  std::string src = "1| a long example\r\n2| a second line\r\n3| final row\r\n";
  auto prompt = bytes(src);
  prompt.push_back(256);
  auto retained = [&](std::size_t n) {
    auto input = prompt;
    input.resize(n, 'x');
    meter::start();
    V views(input, tokenizer<V>());
    views.Wait();
    Expect(views.ready(), "truncation build");
    return views.tokens();
  };
  auto exact = retained(V::kPromptMax);
  Expect(exact && retained(V::kPromptMax - 1) == exact &&
         retained(V::kPromptMax + 1) < exact &&
         retained(V::kPromptMax + prompt.size()) == 0, "prompt suffix");
  std::size_t peak = 0;
  {
    meter::start();
    V views(prompt, tokenizer<V>());
    views.Wait();
    peak = meter::peak;
    Expect(peak && views.tokens() == exact, "meter not active");
  }
  for (auto budget : {peak - 1, peak, peak + 1}) {
    meter::start(budget);
    V views(prompt, tokenizer<V>());
    views.Wait();
    Expect(meter::peak <= budget && views.ready() == (budget >= peak), "allocation guard");
    if (budget < peak) {
      Expect(meter::refused == 1 && !views.tokens() &&
             views.Find(History{'l','o','n','g'}, {}, 4, 3, false).tokens.empty(),
             "partial index exposed");
      std::fprintf(stderr, "limit=%zu refused=1 retained=%zu\n", budget, meter::live.load());
    }
  }
  meter::drain();
}

int main() try {
  rules();
  limits();
  cap();
  std::puts("case,arm,input,target,positions,index_bytes,peak_bytes,steps,proposed,accepted,wrong");
  std::string plain, raw, windows, win, shown, shown_lf, json, keep, edit;
  for (int i = 0; i < 96; ++i) {
    auto mark = std::to_string(i + 1) + "→";
    auto row = "    file_" + std::to_string(i * 5741 + 31009) + " = val_" +
               std::to_string(i * 3989 + 173) + ";";
    auto end = i % 3 ? "\r\n" : "\n";
    plain += row + "\n";
    windows += row + "\r\n";
    raw += row + end;
    win += mark + row + "\r\n";
    shown += mark + row + end;
    shown_lf += mark + row + "\n";
    json += row + "\\r\\n";
    keep += mark + row + "\\n";
    edit += row + (i % 5 ? "\n" : " // local\n");
  }
  compare("LF", shown_lf, plain, false, 0);
  compare("windows", win, windows, false, 1);
  compare("windowsJSON", win, json, true, 1);
  compare("normalized", win, plain, false, 0);
  compare("mixed", shown, raw, false, 1);
  compare("unnumbered", raw, plain, false, -1);
  compare("keepNumbersJSON", shown, keep, true, -1);
  compare("edits", shown, edit, false, 0);
  compare("unrelated", shown, std::string(512, 'Z'), false, 0);
  // Stress the ratio between input and tokenized views. A byte 0x01
  // expands to six characters in JSON. No user text or model involved.
  std::string pressure;
  while (pressure.size() < 262144) pressure += std::string(62, '\1') + "\r\n";
  compare("pressure", pressure, std::string(512, 'Z'), false, 0);
  meter::drain();
  return 0;
} catch (const std::exception& e) {
  std::fprintf(stderr, "FAIL %s\n", e.what());
  return 1;
}
