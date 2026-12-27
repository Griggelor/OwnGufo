// Each threshold block owns an entire row. Stage eight values per lane
// before overwriting any of this row's sample or publishing split counts.
  static_assert(kTopKThreads == 1024);
  __shared__ unsigned seeded[16];
  const int tid84 = threadIdx.x;
  if (tid84 < 16) seeded[tid84] = 0;
  const int last84 = (pos84 & ~15);
  unsigned ord[8];
#pragma unroll
  for (int j=0; j<8; ++j) {
    const int i = j*1024 + tid84;
    ord[j] = OrderedKey(sr[i < 4096 ? i : i+8192]);
  }
  __syncthreads();
  auto* dst84 = reinterpret_cast<uint2*>(score + static_cast<std::size_t>(t)*ld_sample);
#pragma unroll
  for (int j=0; j<8; ++j) {
    const int i = j*1024 + tid84;
    const int key84 = i < 4096 ? i : last84-8192+i;
    // The local range may cross a 512-key boundary in the middle of
    // a wave. Reserve independently in each 16-lane half.
    {
      const int sp = (key84/512)%16;
      const bool pass84 = (i < 4096 || InTail84(key84/512, pos84)) && ord[j] >= s_prefix;
      const unsigned mask84 = static_cast<unsigned>(__ballot(pass84));
      const int hi84 = lane >> 4;
      const unsigned half84 = (mask84 >> (hi84*16)) & 65535u;
      unsigned off84 = 0;
      if ((lane&15)==0 && half84)
        off84 = atomicAdd(&seeded[sp],static_cast<unsigned>(__popc(half84)));
      off84 = __shfl(off84,hi84*16,kWave);
      off84 += __popc(half84 & ((1u<<(lane&15))-1u));
      if (pass84 && off84 < static_cast<unsigned>(cap84))
        dst84[static_cast<std::size_t>(sp)*cap84+off84]=make_uint2(ord[j],key84);
    }
  }
  __syncthreads();
  if (tid84 < 16) cand_count_out[t*16+tid84] = seeded[tid84];
