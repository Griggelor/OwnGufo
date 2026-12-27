// One 16K sample. The dispatch checks this exact shape. Unit-stride
  // lanes read each key once. Keep it through both histogram passes.
  static_assert(kTopKThreads==1024);
  unsigned held85[16];
#pragma unroll
  for (int j=0;j<16;++j) {
    const unsigned key=OrderedKey(sr[threadIdx.x+j*1024]);
    held85[j]=key;
    atomicAdd(&hist12[key>>20],1u);
  }
