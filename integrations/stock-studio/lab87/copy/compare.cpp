#include <atomic>
#include <thread>
#include <cstdio>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

void Expect(bool ok, const char* message) {
  if (!ok)
    throw std::runtime_error(message);
}

#include "before.inc"
#include "after.inc"

using Lines = std::vector<std::string>;
using Ids = std::vector<std::uint32_t>;
using History = std::vector<std::int32_t>;

Ids Bytes(const std::string& text) {
  Ids ids;
  for (unsigned char c : text)
    ids.push_back(c);
  return ids;
}

void Rules() {
  before_tests::LineNumbers();
  before_tests::Views();
  after_tests::LineNumbers();
  after_tests::Views();
  Expect(!before_tests::failures && !after_tests::failures, "upstream checks");
  auto mixed = after::text::ViewsOf("one\r\ntwo\nthree\rX\r\nfour");
  Expect(mixed.plain == Lines{"one\ntwo\nthree\rX\nfour"}, "missing LF view");
  Expect(mixed.json == Lines{"one\\ntwo\\nthree\\rX\\nfour"}, "original JSON");
  auto windows = after::text::ViewsOf("1 → 2\r\n2 → 3\r\n");
  Expect(windows.plain == Lines{"1 → 2\n2 → 3\n"}, "prose arrows in CRLF");
  auto numbered = after::text::ViewsOf("1| a\n2| b\ntext\r\nline\n3: x\r\n4: y\nfoo\nbar");
  Expect(numbered.plain == Lines{"a\nb\n", "text\nline\n", "x\ny\n"}, "local CRLF scope");
  auto arrows = after::text::ViewsOf("  00009→  x\r\n\t10→\t\"y\"\n11→");
  Expect(arrows.plain == Lines{"  00009→  x\n\t10→\t\"y\"\n11→", "  x\n\t\"y\"\n"},
         "number width or indentation");
  Expect(arrows.json.size() == 2 && arrows.json.front() == "  x\\n\\t\\\"y\\\"\\n",
         "JSON escaping");
  auto gap = after::text::ViewsOf("9→a\n10→b\n12→c\n13→d");
  Expect(gap.plain == Lines{"a\nb\n", "c\nd"}, "do not bridge missing lines");
  for (const auto& text : Lines{"1→x\n", "Ich gehe → rechts.\nUnd dann → links.\n",
                                "1 → 2\n2 → 3\n", "A1→B\nA2→C\n", "2→x\n1→y\n",
                                "3→x\n3→y\n", "8→x\n10→y\n", "1→x\n\n2→y\n",
                                "12345678→a\n12345679→b\n", "1->a\n2->b\n",
                                "1⇒a\n2⇒b\n", "1\xe2\x86\n2\xe2\x86\n",
                                "1| already\r\n2| handled\n", "single\r\n"}) {
    const auto old = before::text::ViewsOf(text);
    const auto now = after::text::ViewsOf(text);
    Expect(old.plain == now.plain && old.json == now.json, "changed negative control");
  }
  for (auto separator : {256u, 257u}) {
    auto prompt = Bytes("1→left");
    prompt.push_back(separator);
    const auto rest = Bytes("2→right\n");
    prompt.insert(prompt.end(), rest.begin(), rest.end());
    after::text::CopyViews views(prompt, std::make_shared<after::text::Tokenizer>());
    views.Wait();
    Expect(views.ready() && views.tokens() == 0, "joined across control or image");
  }
}

// An independent line generator knows which plain bytes and JSON escapes must
// survive. Never call the transformation under test to construct a target.
void Matrix() {
  for (unsigned endings = 0; endings < 64; ++endings) {
    for (int first : {0, 8, 98, 9999994}) {
      std::string source, plain, json;
      for (int i = 0; i < 6; ++i) {
        source += " " + std::to_string(first+i) + "→\t\"ß\\\"";
        source += (endings >> i) & 1 ? "\r\n" : "\n";
        plain += "\t\"ß\\\"\n";
        json += R"(\t\"ß\\\"\n)";
      }
      auto old = before::text::ViewsOf(source);
      auto now = after::text::ViewsOf(source);
      Expect(old.plain.empty() && old.json.size() == 1, "wrong reference");
      Expect(now.plain.size() == (endings ? 2u : 1u) && now.plain.back() == plain &&
             now.json == Lines{json, old.json.front()}, "generated mixed EOL oracle");
    }
  }
}

struct Counts { std::size_t steps = 0, accepted = 0, wrong = 0; };

// Replay only the view lookup, outside the tree. Each step accepts a matching
// prefix, then appends one target byte if available, including after a miss.
template<class V>
Counts Replay(const V& views, const std::string& reply, bool json) {
  const auto target = Bytes(reply);
  History history;
  Counts c;
  while (history.size() < target.size()) {
    const auto i = history.size();
    auto copy = views.Find(history, target[i], 16, 15, json);
    Expect(copy.tokens.size() <= 15 && (copy.tokens.empty() || copy.match >= 16), "lookup bounds");
    ++c.steps;
    history.push_back(target[i]);
    for (auto id : copy.tokens) {
      if (history.size() == target.size())
        break;
      if (std::uint32_t(id) != target[history.size()]) {
        ++c.wrong;
        break;
      }
      history.push_back(id);
      ++c.accepted;
    }
  }
  Expect(c.steps + c.accepted == target.size() &&
         std::equal(history.begin(), history.end(), target.begin(), target.end(),
                    [](int a, unsigned b) { return unsigned(a) == b; }), "emission drift");
  return c;
}

void Case(const char* label, const std::string& source, const std::string& target,
          bool json, int direction) {
  auto p = Bytes(source);
  before::text::CopyViews a(p, std::make_shared<before::text::Tokenizer>());
  after::text::CopyViews b(p, std::make_shared<after::text::Tokenizer>());
  a.Wait();
  b.Wait();
  Expect(a.ready() && b.ready(), "build");
  auto x = Replay(a, target, json), y = Replay(b, target, json);
  std::printf("%s source=%zu target=%zu index=%zu/%zu steps=%zu/%zu accepted=%zu/%zu wrong=%zu/%zu\n",
              label, p.size(), target.size(), a.tokens(), b.tokens(), x.steps, y.steps,
              x.accepted, y.accepted, x.wrong, y.wrong);
  if (direction > 0)
    Expect(y.steps < x.steps && y.accepted > x.accepted, "missing gain");
  if (direction == 0)
    Expect(x.steps == y.steps && x.wrong == y.wrong, "control drift");
}

int main() try {
  Rules();
  Matrix();
  std::mt19937 rng(2664);
  std::string plain, mixed, arrow, arrowLF, marked, json, arrowJSON, edited;
  for (int i = 0; i < 3200; ++i) {
    std::string tag;
    for (int j = 0; j < 24; ++j)
      tag += char('a' + rng() % 26);
    auto prefix = "   " + std::to_string(i + 1) + "→";
    auto row = tag + "(\"x\");";
    auto escaped = tag + "(\\\"x\\\");\\n";
    auto end = i % 3 ? "\r\n" : "\n";
    plain += row + "\n";
    json += escaped;
    arrowJSON += prefix + escaped;
    mixed += row + end;
    arrow += prefix + row + end;
    arrowLF += prefix + row + "\n";
    marked += "12| " + row + end;
    edited += (i % 5 == 0 ? tag.substr(0, 15) + "_changed" : row) + "\n";
  }
  Case("LF", plain, plain, false, 0);
  Case("mixed", mixed, plain, false, 1);
  Case("mixedJSON", mixed, json, true, 0);
  Case("bar", marked, plain, false, 0);
  Case("arrowLF", arrowLF, plain, false, 1);
  Case("arrowMixed", arrow, plain, false, 1);
  Case("arrowJSON", arrow, json, true, 1);
  Case("keepNumbers", arrow, arrowJSON, true, 0);
  Case("edited", arrow, edited, false, 1);
  Case("unrelated", arrow, std::string(4096, 'Z'), false, 0);
  return 0;
} catch (const std::exception& e) {
  std::fprintf(stderr, "FAIL %s\n", e.what());
  return 1;
}
