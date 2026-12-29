// Injected in the temporary candidate only. Input is a normalized, unnumbered
// run. Never replace the original JSON representation of the numbered input.
namespace {
struct Arrow {
  int number = -1;
  std::size_t skip = 0;
};

Arrow Marker(std::string_view line) {
  const auto start = line.find_first_not_of(" \t");
  if (start == line.npos)
    return {};
  std::size_t i = start;
  int number = 0;
  while (i < line.size() && line[i] >= '0' && line[i] <= '9') {
    if (i - start == 7)
      return {};
    number = number * 10 + (line[i++] - '0');
  }
  constexpr std::string_view arrow = "\xe2\x86\x92";
  if (i == start || !line.substr(i).starts_with(arrow))
    return {};
  return {number, i + arrow.size()};
}

void AddExtra(ViewTexts& out, std::string_view run, bool crlf) {
  if (crlf)
    out.plain.emplace_back(run);
  for (std::size_t at = 0; at < run.size();) {
    const auto first = LineAt(run, at);
    auto marker = Marker(first);
    at += first.size();
    if (!marker.skip)
      continue;
    std::string bare;
    while (at < run.size()) {
      const auto next = LineAt(run, at);
      const auto following = Marker(next);
      if (following.number != marker.number + 1)
        break;
      if (bare.empty())
        bare.append(first.substr(marker.skip));
      bare.append(next.substr(following.skip));
      at += next.size();
      marker = following;
    }
    if (!bare.empty()) {
      out.json.push_back(JsonBody(bare));
      out.plain.push_back(std::move(bare));
    }
  }
}
}  // namespace
