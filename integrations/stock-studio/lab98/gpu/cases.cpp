  static std::int32_t ids[80]{};
  static float x[768*8], h[4096*80], y[768*80];
  static bool init = false;
  if (!init) {
    std::fill_n(x, 768*8, 1.0f);
    std::memset(values, 0x11, sizeof(values));
    std::memset(scales, 1, sizeof(scales));
    init = true;
  }
  loads = 0;
  MoeUp(0, up88, x, ids, h, rows);
  const bool raw = b.up_exps.table;
  const int bits = raw ? 0 : gpu88_.mx;
  const int q = rows == 1 ? bits % 4 : (bits / 4) % 4;
  assert(loads == q);
  assert(gpu88_.used == ((rows == 1 ? 51 : 60) & bits));
  loads = 0;
  std::fill_n(h, 4096*80, 1.0f);
  MoeDownSlots(0, down88, h, ids, y, rows);
  assert(loads == bits / 16);
}

void events(int id) {
  using P = Engine::Gpu88;
  P p;
  int time[P::Count]{};
  for (int i = 0; i < P::Count; ++i) p.ev[i] = &time[i];
  int origin = 0;
  int* start[] = {&origin};
  p.Mark(P::Begin, 1);
  assert(!p.marked[P::Begin]);
  p.active = p.pending = true;
  p.rows = 1;
  p.prev = 7; p.keep = p.replay = 5;
  p.mx = 63; p.used = 51;
  p.e2 = p.route = p.hold = 1;
  p.ffn = "moe"; p.mixer = "all";
  p.pos = 128000;
  p.Mark(P::EmbedEnd, 50);
  p.Mark(P::Begin, 100);
  p.Mark(P::HC, 150);
  p.Mark(P::Mixed, 500);
  p.Mark(P::FFN, 550);
  p.Mark(P::Join, 700);
  p.Mark(P::Joined, 750);
  p.Mark(P::Exit, 800);
  p.Mark(P::End, 900);
  if (id == 1 || id == 2) {
    p.mixer = "mqa"; p.hold = 0; p.splits = 32;
    p.rows = 3; p.pos = 65536; p.used = 60;
    p.idx = 1; p.dsa = "filtered";
    p.Mark(P::Index, 180);
    p.Mark(P::Indexed, 255);
    p.Mark(P::WaitIdx, 245);
    p.Mark(P::JoinedIdx, 270);
    p.Mark(P::Keys, 320);
    p.Mark(P::Attended, 420);
  }
  if (id == 2 || id == 3 || id == 4) {
    p.ffn = "dense"; p.route = p.e2 = p.used = p.hold = p.idx = 0;
    p.replay = 0; p.settled = 5;
    if (id == 2) { p.rows = 2; p.pos = 2046; p.dsa = "dense"; }
    else if (id == 3) { p.rows = 8; p.mixer = "fused"; }
    else { p.rows = 7; p.mixer = "mega"; }
  } else {
    p.Mark(P::Router, id == 6 ? 70 : 220);
    p.Mark(P::Routed, 300);
    p.Mark(P::Latent, 380);
    if (id != 5) p.Mark(P::Up, 420);
    p.Mark(P::Down, 520);
    p.Mark(P::Done, 720);
  }
  p.Read(start, 1000, 100);
  p.Read(start, 1000, 100);  // single consumption
}

void groups();
void shapes();
int main() {
  groups();
  shapes();
  unsetenv("OWNGUFO_GPU88");
  for (const char* mask : {"-1","01","64","999","3x"," 4","5 ",""}) {
    Engine e;
    setenv("OWNGUFO_MX88", mask, 1);
    bool rejected = false;
    try { init(&e); } catch (const std::invalid_argument&) { rejected = true; }
    assert(rejected);
  }
  const void* table[] = {values};
  for (int mask = 0; mask < 64; ++mask) {
    Engine e;
    setenv("OWNGUFO_MX88", std::to_string(mask).c_str(), 1);
    init(&e);
    assert(e.gpu88_.mx == mask);
    e.gpu88_.active = true;
    for (int r = 1; r <= 8; ++r) {
      Block b;
      b.up_exps.qs = b.down_exps.qs = values;
      b.up_exps.e = b.down_exps.e = scales;
      b.down_exps.pairs = true;
      run(e.gpu88_, b, r);
      b.up_exps.e2 = reinterpret_cast<const uint2*>(scales);
      run(e.gpu88_, b, r);
      b.up_exps.table = b.down_exps.table = table;
      run(e.gpu88_, b, r);
    }
  }
  for (int id = 0; id < 7; ++id) events(id);
}
