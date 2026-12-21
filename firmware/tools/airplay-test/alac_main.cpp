// Decodes a list of ALAC packets with the firmware's decoder and writes the samples.
// Input file: 6 x uint32 (frame length, sample size, history mult, initial history, k modifier,
// channels), then for each packet a uint32 length and the bytes. Output: 16-bit samples.
#include "../../components/airplay/alac.h"

#include <cstdio>
#include <vector>

int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  FILE *in = fopen(argv[1], "rb");
  FILE *out = fopen(argv[2], "wb");
  if (in == nullptr || out == nullptr)
    return 2;
  uint32_t p[6];
  if (fread(p, 4, 6, in) != 6)
    return 2;
  airplay::AlacDecoder decoder;
  if (!decoder.configure(p[0], p[1], p[2], p[3], p[4], p[5]))
    return 3;
  std::vector<int16_t> pcm(p[0] * p[5]);
  std::vector<uint8_t> packet;
  uint32_t len;
  int index = 0;
  while (fread(&len, 4, 1, in) == 1) {
    packet.resize(len);
    if (fread(packet.data(), 1, len, in) != len)
      return 2;
    const int n = decoder.decode(packet.data(), len, pcm.data());
    if (n < 0) {
      fprintf(stderr, "packet %d: damaged\n", index);
      return 1;
    }
    fwrite(pcm.data(), 2, static_cast<size_t>(n) * p[5], out);
    index++;
  }
  fclose(out);
  return 0;
}
