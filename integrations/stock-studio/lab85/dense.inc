#include <utility>
// Integer oracle for dense FP16 inputs. All four heads and 128 dimensions
// contribute. Query perturbations must round away in the native half staging.
unsigned mix85(unsigned u) {
  u ^= u>>16; u *= 0x7feb352du; u ^= u>>15; u *= 0x846ca68bu; return u^(u>>16);
}
int coeff85(unsigned u) { return int(mix85(u)%31)-15; }
int query85(int t,int h,int j) { return coeff85(0xa0000000u+t*512+h*128+j); }
int key85(int i,int j) { return coeff85(i*128+j); }
int weight85(int t,int h) { return (h==1?-1:1)*(3+(t+5*h)%11+(h==0?t/11:0)); }

struct Oracle85 {
  int n;
  std::vector<int> scores;
  Oracle85(int end, int rows):n(end),scores(rows*end) {
    require(rows>0 && rows<=64,"dense shape");
    // All products and partial sums fit in 24 significant bits. This is
    // independent of the order of WMMA accumulation and uses no HIP code.
    int queries[64][4][128];
    for(int t=0;t<rows;++t)
      for(int h=0;h<4;++h)
        for(int j=0;j<128;++j) queries[t][h][j]=query85(t,h,j);
    for(int i=0;i<n;++i) {
      int keys[128];
      for(int j=0;j<128;++j) keys[j]=key85(i,j);
      for(int t=0;t<rows;++t) {
        int value=0;
        for(int h=0;h<4;++h) {
          int sum=0;
          for(int j=0;j<128;++j) sum+=keys[j]*queries[t][h][j];
          value+=std::max(0,sum)*weight85(t,h);
        }
        scores[t*n+i]=value;
      }
    }
  }
  float operator()(int row,int key) const { return float(scores[row*n+key])/16384.f; }
  void fill(Buffer<std::uint16_t>& keys,Buffer<float>& q,Buffer<float>& w,int rows) const {
    for(int i=0;i<n;++i)
      for(int j=0;j<128;++j) {
        int v=key85(i,j);
        keys.host[i*128+j]=v ? std::uint16_t(half_bits(v)-(5u<<10)) : 0;
      }
    for(int t=0;t<rows;++t)
      for(int h=0;h<4;++h) {
        w.host[t*4+h]=float(weight85(t,h))/16.f;
        for(int j=0;j<128;++j) {
          int v=query85(t,h,j);
          q.host[t*512+h*128+j]=float(v)/32.f + (v==0?0.f:(j%2?1.f:-1.f)/524288.f);
        }
      }
    keys.upload(); q.upload(); w.upload();
  }
};
