"""G88 Nano. Apply once, after the G87 and G88 sampler overlays."""
from pathlib import Path


def once(src, old, new, n=1):
    if src.count(old) != n:
        raise ValueError(f"G88 GPU expected {n} anchors: {old[:90]}")
    return src.replace(old, new)


def section(src, begin, end, transform):
    if src.count(begin) != 1 or src.count(end) != 1:
        raise ValueError(f"G88 GPU ambiguous region: {begin}")
    a = src.index(begin)
    b = src.index(end, a)
    return src[:a] + transform(src[a:b]) + src[b:]


def mx(src):
    # LoadOnce remains the G83 implementation, including its non-gfx1151 fallback.
    # Specialize at dispatch so the normal loops have no runtime load branches.
    anchor = '/// Dot of one 32-value MXFP4 block'
    src = once(src, anchor, """template<bool Once, class T>
__device__ __forceinline__ T ExpertLoad88(const T* p) {
  if constexpr (Once) return LoadOnce(p);
  return *p;
}

template<class Launch>
inline void Dispatch88(int bits, Launch launch) {
  switch (bits) {
    case 1: launch.template operator()<1>(); break;
    case 2: launch.template operator()<2>(); break;
    case 3: launch.template operator()<3>(); break;
    default: launch.template operator()<0>(); break;
  }
}

""" + anchor)
    for kernel in ('MoeRowDot', 'MoeRowDotGroup', 'MoeUpGroupKernel',
                   'MoeUpKernel', 'MoeDownPairsDot', 'MoeDownGroupKernel'):
        start = ('__device__ inline float' if kernel == 'MoeRowDot' else
                 '__device__ inline void' if 'Dot' in kernel else
                 '__global__ __launch_bounds__')
        pos = src.index(' ' + kernel + '(')
        signature = src[src.rindex('template<', 0, pos):pos]
        src = once(src, signature + ' ' + kernel + '(',
                   once(signature, '>\n' + start, ', int MX = 0>\n' + start)
                   + ' ' + kernel + '(')
    down = '__global__ __launch_bounds__(kMoeDownWaves* kWave) void MoeDownKernel('
    src = once(src, down, 'template<int MX>\n' + down)
    for old, new, n in (
        ('pk = e2[static_cast<std::size_t>(e) * kRows + row];',
         'pk = ExpertLoad88<(MX & 2) != 0>(e2 + static_cast<std::size_t>(e) * kRows + row);', 2),
        ('Mxfp4Dot(q[j],', 'Mxfp4Dot(ExpertLoad88<(MX & 1) != 0>(q + j),', 2),
        ('qv[j] = q[j];', 'qv[j] = ExpertLoad88<(MX & 1) != 0>(q + j);', 1),
        ('*reinterpret_cast<const unsigned*>(ex + i);',
         'ExpertLoad88<(MX & 2) != 0>(reinterpret_cast<const unsigned*>(ex + i));', 2),
        ('const uint4 sc4 = *reinterpret_cast<const uint4*>(\n        ex + Mxfp4PairScale(e, r, 4 * c, kN, kb));',
         'const uint4 sc4 = ExpertLoad88<(MX & 2) != 0>(reinterpret_cast<const uint4*>(\n        ex + Mxfp4PairScale(e, r, 4 * c, kN, kb)));', 1),
        ('? *reinterpret_cast<const unsigned*>(base + j * kN)',
         '? ExpertLoad88<(MX & 1) != 0>(reinterpret_cast<const unsigned*>(base + j * kN))', 1),
        ('kE2, kRaw>(', 'kE2, kRaw, MX>(', 2),
        ('MoeDownPairsDot<1>(', 'MoeDownPairsDot<1, MX>(', 2),
        ('MoeDownPairsDot<M>(', 'MoeDownPairsDot<M, MX>(', 1),
    ):
        src = section(src, anchor, 'void MoeDownSlots(hipStream_t', lambda value: once(value, old, new, n))
    # Scope only resident launches. Streamed kernels keep MX=0.
    for prefix, bits, suffix in (
        ('MoeUpGroupKernel<M, true>', 'up.mx88', 'MoeUpGroupKernel<M, true, false, MX>'),
        ('MoeUpGroupKernel<M, false>', 'up.mx88', 'MoeUpGroupKernel<M, false, false, MX>'),
        ('MoeUpKernel<true>', 'up.mx88', 'MoeUpKernel<true, false, MX>'),
        ('MoeUpKernel<false>', 'up.mx88', 'MoeUpKernel<false, false, MX>'),
        ('MoeDownGroupKernel<M>', 'down.mx88', 'MoeDownGroupKernel<M, MX>'),
        ('MoeDownKernel<<<', 'down.mx88', 'MoeDownKernel<MX><<<'),
    ):
        pos = src.index(prefix)
        call = src[pos:src.index(';', pos) + 1]
        src = once(src, call, 'Dispatch88(' + bits + ', [&]<int MX>() {\n        '
                   + call.replace(prefix, suffix) + '\n      });')
    return src


def attention(src):
    src = once(src, 'const WaitBound& waits) {',
               'const WaitBound& waits, int* splits88) {\n  if (splits88) *splits88 = 0;')
    return once(src, 'scratch, tree_mode, waits))\n    return;',
                'scratch, tree_mode, waits)) {\n    if (splits88) *splits88 = 32;\n    return;\n  }')


def header(src):
    src = once(src, 'const void* const* table{nullptr};', 'const void* const* table{nullptr};\n  int mx88{0};')
    return section(src, 'void Attention(hipStream_t', '/// Router: p = sigmoid',
                   lambda s: once(s, 'const WaitBound& waits = {});',
                                  'const WaitBound& waits = {}, int* splits88 = nullptr);'))


PROFILE = """
  // One solo verification in flight. Pool is reused after its existing fence.
  struct Gpu88 {
    enum Point { EmbedEnd, Begin, HC, Mixed, FFN, Join, Joined, Exit, End,
                 Routed, Latent, Up, Down, Done, Router, Index, Indexed,
                 WaitIdx, JoinedIdx, Keys, Attended, Count };
    hipEvent_t ev[Count]{};
    bool marked[Count]{};
    bool active = false, pending = false;
    int rows = 0, prev = 0, keep = 0, replay = 0, settled = 0;
    int block = 0, next = 0, pos = 0, mx = 0, used = 0;
    int route = 0, hold = 0, e2 = 0, idx = 0, splits = -1;
    const char* mixer = "none";
    const char* ffn = "none";
    const char* dsa = "none";
    void Mark(Point point, hipStream_t stream);
    void Read(hipEvent_t* total, int trunk, int head);
  } gpu88_;
"""

READ = r"""
void Engine::Gpu88::Mark(Point point, hipStream_t stream) {
  if (!active) return;
  Check(hipEventRecord(ev[point], stream), "Nano GPU88 mark");
  marked[point] = true;
}

void Engine::Gpu88::Read(hipEvent_t* total, int trunk, int head) {
  if (!pending) return;
  pending = false;
  bool valid = trunk >= 0 && head >= 0;
  auto us = [&](hipEvent_t a, hipEvent_t b) {
    float ms = -1;
    if (a && b)
      Check(hipEventElapsedTime(&ms, a, b), "Nano GPU88 read");
    if (!(ms >= 0 && ms < 1000000)) {
      valid = false;
      return -1;
    }
    return static_cast<int>(ms * 1000.0F + 0.5F);
  };
  auto at = [&](Point p) { return marked[p] ? ev[p] : nullptr; };
  auto interval = [&](Point a, Point b, bool expected = true) {
    return expected ? us(at(a), at(b)) : -1;
  };
  const int embed = us(total[0], at(EmbedEnd));
  const int duration = interval(Begin, End);
  const int read = interval(Begin, HC);
  const int mix = interval(HC, Mixed);
  const int bridge = interval(Mixed, FFN);
  const int feed = interval(FFN, route ? Join : Exit);
  const int tail = interval(Exit, End);
  const int router = interval(Router, Routed, route);
  const int latent = interval(Routed, Latent, route);
  const int up = interval(Up, Down, route);
  const int down = interval(Down, Done, route);
  const int wait = interval(Join, Joined, route);
  const int fork = interval(HC, Joined, route);
  const int side = interval(Router, Done, route);
  const int index = interval(Index, Indexed, idx);
  const int iwait = interval(WaitIdx, JoinedIdx, idx);
  const int attn = interval(Keys, Attended, splits >= 0);
  const int select = interval(JoinedIdx, Keys, idx);
  // All auxiliary work is joined inside the block. Allow independent rounding.
  if (duration > trunk + 1 || side > fork + 1 || fork > duration + 1 ||
      index > mix + 1 || embed + duration > trunk + 2)
    valid = false;
  std::fprintf(stderr,
      "event=nano_gpu88 rows=%d prev=%d keep=%d replay=%d settled=%d pos=%d block=%d "
      "mixer=%s ffn=%s route=%d hold=%d e2=%d mx=%d used=%d dsa=%s idx=%d splits=%d "
      "trunk_us=%d head_us=%d embed_us=%d block_us=%d read_us=%d mix_us=%d bridge_us=%d "
      "ffn_us=%d tail_us=%d router_us=%d latent_us=%d up_us=%d down_us=%d wait_us=%d "
      "fork_us=%d side_us=%d index_us=%d iwait_us=%d select_us=%d attn_us=%d valid=%d\n",
      rows, prev, keep, replay, settled, pos, block, mixer, ffn, route, hold, e2,
      mx, used, dsa, idx, splits, trunk, head, embed, duration, read, mix, bridge,
      feed, tail, router, latent, up, down, wait, fork, side, index, iwait,
      select, attn, int(valid));
}

"""

INIT = """
    if (::gufo::hip::strict68::Enabled()) {
      if (const char* mask = std::getenv("OWNGUFO_MX88")) {
        const std::string_view value(mask);
        if (value.empty() || value.size() > 2 || value.find_first_not_of("0123456789") !=
            std::string_view::npos || (value.size() == 2 && value[0] == '0') ||
            std::atoi(mask) > 63)
          throw std::invalid_argument("OWNGUFO_MX88 requires decimal 0..63");
        e->gpu88_.mx = std::atoi(mask);
      }
      const char* trace = std::getenv("OWNGUFO_GPU88");
      if (trace && std::string_view(trace) == "1" && e->profile87_[0])
        for (auto& ev : e->gpu88_.ev)
          Check(hipEventCreate(&ev), "Nano GPU88 events");
    }
"""

BEGIN = """
  const bool measure88 = measure87 && gpu88_.ev[0];
  if (measure88) {
    auto& p = gpu88_;
    for (auto& mark : p.marked) mark = false;
    p.pending = true;
    p.rows = rows;
    p.pos = static_cast<int>(pos0);
    p.prev = s.prev88_;
    p.keep = s.keep88_;
    p.replay = sc.replay[0].n;
    p.settled = s.settled88_;
    p.block = p.next;
    p.next = (p.next + 1) % static_cast<int>(blocks_.size());
    p.route = p.hold = p.e2 = p.used = p.idx = 0;
    p.splits = -1;
    p.ffn = p.dsa = p.mixer = "none";
  }
  if (gpu88_.ev[0]) {
    s.prev88_ = s.keep88_ = measure88 && follow ? rows : 0;
    s.settled88_ = 0;
  }
"""


def engine_header(src):
    src = once(src, '  void set_position(std::size_t p) { pos_ = p; }',
               '  void set_position(std::size_t p) { pos_ = p; prev88_ = keep88_ = settled88_ = 0; }')
    src = once(src, '  mutable PendingRollback pending_;',
               '  mutable PendingRollback pending_;\n  int prev88_{}, keep88_{};\n  mutable int settled88_{};')
    return once(src, '  hipEvent_t profile87_[3]{};', '  hipEvent_t profile87_[3]{};\n' + PROFILE)


def mark(point, stream='st'):
    return f'gpu88_.Mark(Gpu88::{point}, {stream});'


def engine(src):
    src = once(src, '  for (auto ev : profile87_)',
               '  for (auto ev : gpu88_.ev)\n    if (ev) (void)hipEventDestroy(ev);\n  for (auto ev : profile87_)')
    src = once(src, '    for (auto& ev : e->cancel_ev_)', INIT + '    for (auto& ev : e->cancel_ev_)')
    src = once(src, '  hipk::GdpSettle(pending_.stream, list);',
               '  hipk::GdpSettle(pending_.stream, list);\n  if (prev88_) settled88_ = list.replay.n;')
    src = once(src, '  KeepRows(s, 0, keep, 0x76543210u);',
               '  KeepRows(s, 0, keep, 0x76543210u);\n  if (gpu88_.ev[0]) { s.prev88_ = verify_rows_; s.keep88_ = keep; }')
    src = once(src, '  if (measure87) Mark87(0);', BEGIN + '  if (measure87) Mark87(0);')
    src = once(src, '  ApplyInputRows(s, sc.streams, 3, pos0, rows);',
               '  ApplyInputRows(s, sc.streams, 3, pos0, rows);\n'
               '  if (measure88) Check(hipEventRecord(gpu88_.ev[Gpu88::EmbedEnd], stream_), "Nano GPU88 embed");\n'
               '  gpu88_.marked[Gpu88::EmbedEnd] = measure88;')
    src = once(src, '    Block(s, sc, il, rows, pos0);', """    if (measure88 && il == gpu88_.block) {
      struct Reset88 {
        Gpu88& p;
        ~Reset88() { p.active = false; }
      } reset{gpu88_};
      gpu88_.active = true;
      gpu88_.Mark(Gpu88::Begin, stream_);
      Block(s, sc, il, rows, pos0);
      gpu88_.Mark(Gpu88::End, stream_);
    } else {
      Block(s, sc, il, rows, pos0);
    }""")
    src = once(src, 'void Engine::Mark87(int i) {', READ + 'void Engine::Mark87(int i) {')
    anchor = '  cost->projection87 = static_cast<int>(head * 1000.0F + 0.5F);'
    src = once(src, anchor, anchor + '\n  gpu88_.Read(profile87_, cost->trunk87, cost->projection87);')
    src = section(src, 'void Engine::MqaMixer(', 'void Engine::BatchMixer(', mqa)
    src = section(src, 'bool Engine::QueueExperts(', 'void Engine::Route(', experts)
    src = section(src, 'void Engine::Block(', 'void Engine::FinalRows(', block)
    anchor = '    Check(hipStreamWaitEvent(st, lat_ev_, 0), "routed experts");'
    return once(src, anchor, '    ' + mark('Join') + '\n' + anchor + '\n    ' + mark('Joined'))


def experts(src):
    src = once(src, '  Route(b, sc, rows, xs, side_);',
               '  ' + mark('Router', 'side_') + '\n  Route(b, sc, rows, xs, side_);\n  ' + mark('Routed', 'side_'))
    src = once(src, '  if (!routes_only) {', '  ' + mark('Latent', 'side_') + '\n  if (!routes_only) {')
    src = once(src, '  hipk::MoeUp(side_, b.up_exps, sc.lat, sc.ids, sc.h, rows);',
               """  auto up88 = b.up_exps;
  auto down88 = b.down_exps;
  if (gpu88_.mx && !up88.table && !down88.table && down88.pairs && rows >= 1 && rows <= 8) {
    up88.mx88 = (gpu88_.mx >> (rows == 1 ? 0 : 2)) & 3;
    down88.mx88 = gpu88_.mx >> 4;
  }
  if (gpu88_.active) {
    gpu88_.e2 = up88.e2 != nullptr;
    gpu88_.used = (up88.mx88 << (rows == 1 ? 0 : 2)) | (down88.mx88 << 4);
  }
  gpu88_.Mark(Gpu88::Up, side_);
  hipk::MoeUp(side_, up88, sc.lat, sc.ids, sc.h, rows);
  gpu88_.Mark(Gpu88::Down, side_);""")
    src = once(src, 'hipk::MoeDown(side_, b.down_exps,', 'hipk::MoeDown(side_, down88,')
    anchor = '  Check(hipEventRecord(lat_ev_, side_), "experts");'
    return once(src, anchor, '  ' + mark('Done', 'side_') + '\n' + anchor)


def block(src):
    anchor = '  if (moe && !f16_reads)'
    src = once(src, anchor, '  ' + mark('HC') + '\n' + anchor)
    anchor = '  sc.experts_held = hold && moe && sc.routed;'
    src = once(src, anchor, anchor + """
  if (gpu88_.active) {
    gpu88_.route = moe && sc.routed;
    gpu88_.hold = sc.experts_held;
    gpu88_.ffn = moe ? "moe" : b.kind.ffn == Ffn::kDense ? "dense" : "none";
    gpu88_.mixer = b.kind.mixer == Mixer::kGdp ? "gdp" : "mqa";
  }""")
    src = once(src, '    mega = hipk::GdpLayerMega(st, a);',
               """    mega = hipk::GdpLayerMega(st, a);
    if (gpu88_.active && mega != hipk::GdpMegaRan::kNo)
      gpu88_.mixer = mega == hipk::GdpMegaRan::kAll ? "all" : "mega";""")
    anchor = '        throw std::logic_error("nemochonk: decode rows out of range");'
    src = once(src, anchor, anchor + '\n      if (gpu88_.active) gpu88_.mixer = "fused";')
    anchor = '  if (b.kind.ffn == Ffn::kNone) {'
    src = once(src, anchor, '  ' + mark('Mixed') + '\n' + anchor + '\n    ' + mark('FFN') + '\n    ' + mark('Exit'))
    anchor = '  if (b.kind.ffn == Ffn::kDense) {'
    src = once(src, anchor, '  ' + mark('FFN') + '\n' + anchor)
    return once(src, '  if (!defer) {', '  ' + mark('Exit') + '\n  if (!defer) {')


def mqa(src):
    anchor = '  if (side) {'
    src = once(src, anchor, '  if (gpu88_.active) { gpu88_.idx = side; gpu88_.dsa = sparse ? "scores" : "dense"; }\n' + anchor)
    for point, prefix in [('Index', '    hipk::GemvDense(idx_side_'), ('Indexed', '    Check(hipEventRecord(idx_ev_')]:
        src = once(src, prefix, '    ' + mark(point, 'idx_side_') + '\n' + prefix)
    src = once(src, '    if (side)\n      Check(hipStreamWaitEvent(st, idx_ev_, 0), "indexer weights");\n    else',
               """    if (side) {
      gpu88_.Mark(Gpu88::WaitIdx, st);
      Check(hipStreamWaitEvent(st, idx_ev_, 0), "indexer weights");
      gpu88_.Mark(Gpu88::JoinedIdx, st);
    } else""")
    anchor = '                   sc.count, sc.tree_mode)) {'
    src = once(src, anchor, anchor + '\n      if (gpu88_.active) gpu88_.dsa = "filtered";')
    anchor = '  if (sc.experts_held) {'
    src = once(src, anchor, '  ' + mark('Keys') + '\n' + anchor)
    return once(src, 'sc.score, sc.tree_mode, waits_);',
                'sc.score, sc.tree_mode, waits_,\n                    gpu88_.active ? &gpu88_.splits : nullptr);\n  ' + mark('Attended'))


def apply(root: Path):
    base = Path(root) / 'src/models/nemochonk_nano'
    transforms = {
        'nemochonk_engine.cpp': engine, 'nemochonk_engine.hpp': engine_header,
        'hip/nemochonk_kernels.hpp': header,
        'hip/nemochonk_kernels.hip': lambda src: section(
            mx(src), 'void Attention(hipStream_t', 'void RouterSelect(hipStream_t', attention),
    }
    out = {}
    for name, edit in transforms.items():
        path = base / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'G88 GPU missing source {name}')
        out[path] = edit(path.read_text(encoding='utf-8'))
    for path, content in out.items():
        path.write_bytes(content.encode('utf-8'))
