"""CPU-only adversarial test of index80.cpp. Run: python -B lab80/edge_r1.py

Build a temporary translation unit in memory. Keep simulate's codec, interval,
fallback, selection and causal loops. Replace random queries and observe IDs
before its internal oracle. Inspired by ROCm/plasm #185, without emulating
its GPU workgroups, FP8 inputs, or radix buckets. Requires g++ with _Float16.
"""
from pathlib import Path
import subprocess
import tempfile


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"index80.cpp drift: {old}")
    return source.replace(old, new)


PROBE = r"""
constexpr float poison = 0x1p90f;
enum class Fault { none, future, tail, ties };
Fault fault = Fault::none;
struct Detected { Fault cause; };
long long checked_rows=0, checked_ids=0, checked_padding=0;

// Independent construction. Positions 61*j are 2040 guaranteed winners,
// plus the last visible peaks. Only 5..8 earliest tied IDs fit. No float
// comparison, ordered(), choose(), score() or threshold from the candidate.
void observe(int n,int batch,int row,const std::vector<int>& ids,
             const std::vector<float>& truth,const std::vector<float>& mid,
             const std::vector<float>& exact) {
  const int visible=batch==1 ? n : n-3+row;
  for (int i=visible;i<n;++i) {
    if (truth[i]!=poison || mid[i]!=poison || exact[i]!=poison)
      throw Detected{Fault::tail};
  }
  std::vector<int> expected;
  for (int j=0;j<2040;++j) expected.push_back(61*j);
  for (int i=n-3;i<visible;++i) expected.push_back(i);
  for (int j=0;expected.size()<2048;++j) expected.push_back(61*7*j+1);
  std::sort(expected.begin(),expected.end());
  if (ids!=expected) throw Detected{
      std::any_of(ids.begin(),ids.end(),[&](int i){return i>=visible;})
      ? Fault::future : Fault::ties};
  ++checked_rows;
  checked_ids+=ids.size();
  checked_padding+=3*(n-visible);
}
"""

DRIVER = r"""
int main() {
  static_assert(K==2048);
  assert(std::fegetround()==FE_TONEAREST);
  for(int n:{130000,131109}) {
    std::vector<Key> keys(n);
    for(int i=1;i<n-3;i+=61*7) keys[i][0]=Half(1);
    for(int j=0;j<2040;++j) keys[61*j][0]=Half(2);
    for(int i=n-3;i<n;++i) keys[i][0]=Half(16+i-(n-3));
    for(int batch:{1,4}) {
      std::mt19937 seed(8060);
      simulate<0>(keys,"edge",seed,batch);
      simulate<4>(keys,"edge",seed,batch);
      simulate<6>(keys,"edge",seed,batch);
      simulate<8>(keys,"edge",seed,batch);
    }
    if(n==131109) {
      for(Fault f:{Fault::future,Fault::tail,Fault::ties}) {
        fault=f;
        try {
          simulate<6>(keys,"edge",std::mt19937(8060),4);
          throw std::logic_error("undetected mutation");
        } catch(Detected e) {
          if(e.cause!=f) throw std::logic_error("wrong mutation signal");
        }
      }
    }
  }
  assert(checked_rows==40 && checked_ids==81920 && checked_padding==144);
  std::cout<<"PASS rows="<<checked_rows<<" ids="<<checked_ids
           <<" poisoned_slots="<<checked_padding<<" mutations=3\n";
}
"""


def instrument():
    source = Path(__file__).with_name("index80.cpp").read_text(encoding="utf-8")
    source, sep, _ = source.partition("int main() {")
    if not sep:
        raise ValueError("missing index80 main")
    source = once(source, "U ordered(float s)", PROBE + "\nU ordered(float s)")
    source = once(source, "x==y ? a<b", "x==y ? (fault==Fault::ties ? a>b : a<b)")
    source = once(source, 'if(kind=="zero") w.fill(0);', """
    q={}; q[0][0]=Half(1);
    w={1,0,0,0};
    for(int h=0;h<Heads;++h) lengths[h]=up(norm(q[h])*1.000001);
    """)
    source = once(source, "mid(n),truth(n)", "mid(n,poison),truth(n,poison)")
    source = once(source, "exact(n);", "exact(n,poison);")
    # Future mutation exposes the first hidden spike to the full scoring loop.
    # Restore overwritten padding only for this mutation to isolate the ID check.
    source = once(source, "int prefix=n-queries+r+1;", """
    int prefix=n-queries+r+1;
    const int original=prefix;
    if(fault==Fault::future && prefix<n) ++prefix;
    """)
    return once(source, "assert(in.size()==K && in==valid);", """
    if(fault==Fault::future && original<n)
      truth[original]=mid[original]=exact[original]=poison;
    if(fault==Fault::tail && original<n) mid[original]=0;
    observe(n,queries,r,in,truth,mid,exact);
    assert(in.size()==K && in==valid);
    """) + DRIVER


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "edge_r1"
        subprocess.run(["g++", "-std=c++20", "-O3", "-march=native", "-ffp-contract=off",
                        "-x", "c++", "-", "-o", str(exe)], input=instrument(), text=True, check=True)
        subprocess.run([str(exe)], check=True)
