// The same embedding with the verification ids passed by value. Write each
// id once for MtpFollow and the alternate-row fixup, both on this stream.
// No block consumes dst during this launch. All threads read launch args.
void EmbedVerify79(hipStream_t s, const Q8Matrix& w, const std::int32_t* src,
                   int rows, float* streams, std::int32_t* dst) {
  static_assert(kVerifyIds79 <= MtpIds::kMax);
  if (rows < 1 || rows > kVerifyIds79 || w.k != kRowDim)
    throw std::logic_error("nemochonk: invalid inline verification shape");
  MtpIds args{};
  for (int i = 0; i < rows; ++i) args.id[i] = src[i];
  EmbedVerifyKernel79<<<rows, 256, 0, s>>>(w.qs, w.d, w.ldq, args, dst, streams, 3);
}
