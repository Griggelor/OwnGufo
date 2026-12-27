#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <cassert>
#define __device__
#define __forceinline__
using std::min;
using hipStream_t = int;
constexpr int kWave=32;
int fault=0, reads=0;
struct GemmArgs {
  int n, rows, ep, ldy, ldx=2, row0=0, panel=0, cch=0;
  float *y, *cout=nullptr;
  const float *x=nullptr;
};
struct UniformBase {
  float *ptr;
  template<class T> T Load(unsigned off) {return ptr[off/4];}
  void Store(unsigned off,float v) {ptr[off/4]=v;}
};
int Blocks(int n,int width) {return (n+width-1)/width;}
int PanelTiles(GemmArgs,int) {return 1;}
struct Launch {
  int rows, row0, fragments, mode;
  bool full, xh, conv, yh;
  bool operator==(const Launch&) const = default;
};
std::vector<Launch> calls;
template<int M,int N,int A,bool Full,bool XH,bool Conv,bool YH,int Add=-1>
void GemmQ8RegWKernel(GemmArgs g) {
  static_assert(M==8 && N==8);
  calls.push_back({g.rows,g.row0,A,Add,Full,XH,Conv,YH});
}
float input(int row,int col) {
  constexpr float special[] = {-0.f,0.f,1.f,-1.f,1e-20f,-1e20f,1e20f,0.125f};
  return col < 8 ? special[col] : float((row*7+col*13)%173-86)/8.f;
}
// @common
namespace baseline {
// @old
}
namespace candidate {
// @new
}
template<bool XH,bool Conv=false,bool YH=false>
bool check_dispatch(int rows,int ep,bool split) {
  static float x[1024],y[1024];
  GemmArgs g{257,rows,ep,2};
  g.x=x; g.y=y;
  calls.clear();
  baseline::LaunchQ8RegWX<8,8,XH,Conv,YH>(0,g);
  auto expected=calls;
  for(auto& launch:expected)
    if(split && !Conv && !YH && launch.full) launch.mode=(ep==1);
  calls.clear();
  candidate::LaunchQ8RegWX<8,8,XH,Conv,YH>(0,g);
  return calls==expected;
}
bool dispatch(bool split) {
  for(int n: {1,15,16,17,112,113,127,128,129,240,241,255,256,257,32768})
    for(int ep=0;ep<3;++ep)
      if(!check_dispatch<false>(n,ep,split) || !check_dispatch<true>(n,ep,split) ||
         !check_dispatch<true,true>(n,ep,split) || !check_dispatch<false,true>(n,ep,split) ||
         !check_dispatch<true,false,true>(n,ep,split) || !check_dispatch<false,false,true>(n,ep,split))
        return false;
  return true;
}
bool output(bool split) {
  for(int rows: {128,127,65,16,1}) for(int n: {1,31,255,256,257}) for(int ep: {1,2,0}) {
    int ld=n+7;
    std::vector<float> a(129*ld, -3.25f), b=a;
    auto run=[&](auto fn,float *ptr){
      reads=0;
      GemmArgs g{n,rows,ep,ld};
      g.y=ptr;
      for(int r0=0;r0<n;r0+=256) for(int t=0;t<256;++t)
        fn(g,t,r0,rows);
      return reads;
    };
    int before=run(baseline::store<-1>,a.data());
    auto fn=split && rows==128 ? (ep==1 ? candidate::store<1> : candidate::store<0>)
                               : candidate::store<-1>;
    int after=run(fn,b.data());
    if(before!=after || before!=(ep==1 ? Blocks(n,256)*1024 : 0)) return false;
    if(std::memcmp(a.data(),b.data(),a.size()*sizeof(float))) return false;
    for(int i=0;i<129*ld;++i) {
      float want=-3.25f;
      if(i/ld<rows && i%ld<n) {
        float v=input(i/ld,i%ld);
        want=ep==1 ? want+v : ep==2 ? Relu2(v) : v;
      }
      if(std::bit_cast<unsigned>(want)!=std::bit_cast<unsigned>(b[i])) return false;
    }
  }
  return true;
}
int main(int argc,char** argv) {
  bool split=std::atoi(argv[1]);
  assert(candidate::UseQ8Split80()==split);
  assert(dispatch(split) && output(split));
  if(split) for(fault=1;fault<=6;++fault)
    assert(!(fault==4 || fault==5 ? dispatch(split) : output(split)));
  std::puts(split ? "split, six mutations detected" : "baseline dispatch");
}
