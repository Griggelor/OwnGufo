struct { void* dst; const void* src; std::size_t n; } pending;
int fault, phase, copies, syncs, base_pos, reject, forced, start_score;
std::vector<int> input(33024), seen(33024);
int hipMemcpyAsync(void* dst, const void* src, std::size_t n, int kind, int stream) {
  assert(!pending.n && kind == 2 && stream == 17 && n && n <= 2048);
  pending = {dst, src, n};
  ++copies;
  return fault == 1 && copies == 2;
}
int hipStreamSynchronize(int stream) {
  assert(stream == 17 && pending.n);
  std::memcpy(pending.dst, pending.src, pending.n);
  pending = {};
  ++syncs;
  return fault == 2 && syncs == 2;
}
int hipPeekAtLastError() { return phase && phase == fault; }
void Check(int code, const char* msg) {
  assert(!pending.n);
  if (code) throw std::runtime_error(msg);
}
namespace hipk {
constexpr int kFilterSlots80=128, kFilterStart80=16384-128;
struct FilterSlot80 { int index; int error{}; };
bool IndexerTopKFiltered(int,const float*,const float*,float,const short*,int kv,int pos,
                         int n,int k,float* score,std::size_t,int*,int* count,FilterSlot80* task) {
  const int begin = pos - base_pos;
  assert(kv == pos+n && k == 2048 && count == counts.data()+begin && task);
  if (begin == reject) return false;
  std::copy_n(input.data()+begin, n, count);
  const unsigned flag = begin == forced || std::count(count,count+n,0);
  std::memcpy(score+kFilterStart80+task->index, &flag, sizeof(flag));
  return true;
}
void IndexerScoresMma(int,const float* iq,const float* iw,float,const short*,int kv,
                      int pos,int n,float* score,int ld) {
  assert(!pending.n && pos+n == kv && ld>=kv);
  start_score = pos-base_pos;
  assert(iq == q.get()+start_score*512 && iw == weights.data()+start_score*4);
  std::fill_n(score+kFilterStart80,128,-1.0f);
  phase=3;
}
template<class... Args> void IndexerScores(Args...) { std::abort(); }
int TopKScratchBytes(int,int) { return 16; }
void TopK(int,float*,int,int pos,int n,int k,int* sel,int* count,void* scratch) {
  const int first = pos-base_pos;
  assert(first == start_score && sel == choices.get()+first*2048 && count == counts.data()+first);
  assert(!scratch || n==1);
  phase=4;
  for (int i=0;i<n;++i) {
    assert(!seen[first+i]++);
    count[i]=k;
  }
}
}
struct Scratch {
  // @stats
  bool prefill=true;
  int tree_mode=0;
  std::size_t score_floats=67108864;
  float *iq=q.get(), *iw=weights.data(), *score=storage.data();
  int *sel=choices.get(), *count=counts.data();
} sc;
struct {const short* idx=nullptr;} m;
void run(int rows) {
  int st=17,p0=base_pos;
  float w_scale=1;
  std::size_t n_kv=p0+rows;
  // @reset
  // @loop
  if (rows==32768) {
    // @trace
  }
}
void test(int n, std::vector<int> failed, std::vector<int> whole, int reads, int partial,
          int pos=49152, int denied=-1, int force=-1, int invalid=-1) {
  copies=syncs=phase=0;
  base_pos=pos;
  reject=denied;
  forced=force;
  const int width=pos>=393216 ? 256:512;
  std::fill(input.begin(),input.end(),2048);
  std::fill(counts.begin(),counts.end(),-1);
  std::fill(seen.begin(),seen.end(),0);
  std::vector<int> expected(seen);
  for (int i:failed) input.at(i)=0, expected.at(i)=1;
  if (invalid>=0) input.at(invalid)=2047;
  for (int i:whole) std::fill_n(expected.begin()+i,std::min(n-i,width),1);
  run(n);
  assert(!pending.n && copies==syncs && copies==reads+(denied==0 && n<=width ? 0:(n+128*width-1)/(128*width)));
  assert(seen==expected && counts[n]==-1 && std::count(counts.begin(),counts.end(),2048)==n);
  auto work=std::count(expected.begin(),expected.end(),1);
  assert(sc.dense_rows==work && sc.fallback_rows==work && sc.filtered_rows==n-work);
  assert(sc.filter80.reads84==reads && sc.filter80.selective84==partial);
}
int main() {
  unsetenv("OWNGUFO_PREFILL80");
  test(32768,{512+33},{},1,1);
  assert(sc.filter80.retained84==511);
  test(32768,{},{},0,0);
  test(33,{0,1,16,31,32},{},1,1);
  test(1,{0},{0},0,0);
  test(2,{1},{},1,1);
  test(8,{0,2,4,6},{},1,1);
  test(9,{0,1,2,3,4},{0},1,0);
  test(512,{0,2,4,6,8},{0},1,0);
  test(512,{1},{0},1,0,49152,-1,-1,511);
  test(512,{},{0},1,0,49152,-1,0);
  test(515,{513},{0},1,1,49152,0);
  test(256,{},{0},0,0,49152,0);
  test(2560,{0,512,1024,1536,2048},{2048},4,4);
  test(33023,{255,32768,33022},{},2,2,393216);
  for (fault=1;fault<=4;++fault) {
    bool threw=false;
    try { test(512,{33},{},1,1); }
    catch (const std::runtime_error&) { threw=true; }
    assert(threw && !pending.n && syncs==2 && !sc.filter80.selective84);
    if (fault<4) assert(!seen[33]);
  }
  fault=0;
  test(512,{511},{},1,1);
  std::puts("PASS selective84");
}
