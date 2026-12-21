// Plays an MP3 file from the middle with the decoder the firmware uses (ESPHome's microMP3) and
// compares the sound with the same file decoded from its beginning. Run through test_mp3_resume.py.
//
// The starting byte is chosen exactly as the firmware's audio server chooses it (track_logic.h).

#include "micro_mp3/mp3_decoder.h"
#include "track_logic.h"

#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace esphome::sd_music;

struct Decoded {
  std::vector<int16_t> pcm;  // interleaved
  int channels{0};
  int rate{0};
  int errors{0};
  bool fatal{false};
};

// Feeds the decoder in pieces of 4096 bytes, as it gets them from the network.
static Decoded decode(const std::vector<uint8_t> &data, size_t from) {
  Decoded out;
  micro_mp3::Mp3Decoder decoder;
  std::vector<int16_t> buffer(micro_mp3::MP3_MIN_OUTPUT_BUFFER_BYTES / sizeof(int16_t));
  size_t pos = from;
  while (pos < data.size()) {
    size_t len = data.size() - pos;
    if (len > 4096)
      len = 4096;
    size_t consumed = 0, samples = 0;
    const micro_mp3::Mp3Result result =
        decoder.decode(data.data() + pos, len, reinterpret_cast<uint8_t *>(buffer.data()),
                       buffer.size() * sizeof(int16_t), consumed, samples);
    pos += consumed;
    if (result == micro_mp3::MP3_STREAM_INFO_READY || result == micro_mp3::MP3_STREAM_INFO_CHANGED) {
      out.channels = decoder.get_channels();
      out.rate = static_cast<int>(decoder.get_sample_rate());
      continue;
    }
    if (result == micro_mp3::MP3_DECODE_ERROR) {
      out.errors++;
      if (consumed == 0)
        pos++;
      continue;
    }
    if (result < 0) {
      out.fatal = true;
      break;
    }
    if (samples > 0)
      out.pcm.insert(out.pcm.end(), buffer.begin(), buffer.begin() + samples * out.channels);
    if (result == micro_mp3::MP3_NEED_MORE_DATA && consumed == 0 && len < 4096)
      break;  // the end of the file holds no whole frame
  }
  return out;
}

int main(int argc, char **argv) {
  if (argc < 2) {
    printf("usage: mp3_resume_main FILE.mp3\n");
    return 2;
  }
  FILE *file = fopen(argv[1], "rb");
  if (file == nullptr) {
    printf("FAIL: cannot open %s\n", argv[1]);
    return 1;
  }
  std::vector<uint8_t> data;
  uint8_t chunk[65536];
  size_t got;
  while ((got = fread(chunk, 1, sizeof(chunk), file)) > 0)
    data.insert(data.end(), chunk, chunk + got);
  fclose(file);

  const Decoded whole = decode(data, 0);
  if (whole.fatal || whole.channels == 0 || whole.pcm.size() < 100000) {
    printf("FAIL: the file did not decode from its beginning\n");
    return 1;
  }
  const size_t per_second = static_cast<size_t>(whole.rate) * whole.channels;
  printf("  %zu bytes, %.1f s, %d Hz, %d channel(s), tag %u bytes\n", data.size(),
         static_cast<double>(whole.pcm.size()) / per_second, whole.rate, whole.channels,
         static_cast<unsigned>(id3v2_size(data.data(), data.size())));

  int failures = 0;
  const double places[] = {0.0005, 0.11, 0.25, 0.37, 0.5, 0.63, 0.75, 0.9};
  for (double place : places) {
    // what the audio server does with "?from=asked"
    const uint32_t asked = static_cast<uint32_t>(data.size() * place) + 1;
    uint32_t from = 0;
    if (asked >= id3v2_size(data.data(), data.size())) {
      const size_t len = data.size() - asked > 8192 ? 8192 : data.size() - asked;
      const int frame = find_mp3_frame(data.data() + asked, len);
      if (frame >= 0)
        from = asked + static_cast<uint32_t>(frame);
    }
    const Decoded part = decode(data, from);

    // Find where the part's sound lies in the whole: take a second of it from half a second in
    // and look for those samples around the place expected.
    const size_t skip = per_second / 2;
    bool found = false;
    size_t at = 0;
    if (!part.fatal && part.pcm.size() > skip + per_second * 2) {
      // Started near the beginning, the part can be longer than the whole: only a decode from the
      // first byte sees the encoder's note of how much silence to cut from the two ends.
      const size_t expect = whole.pcm.size() > part.pcm.size() ? whole.pcm.size() - part.pcm.size() : 0;
      const size_t lo = expect > per_second * 3 ? expect - per_second * 3 : 0;
      const size_t hi = expect + per_second * 3;
      for (size_t start = lo; start <= hi; start++) {
        bool same = true;
        for (size_t i = 0; i < per_second && same; i++) {
          const size_t w = start + skip + i;
          same = w < whole.pcm.size() && whole.pcm[w] == part.pcm[skip + i];
        }
        if (same) {
          found = true;
          at = start;
          break;
        }
      }
    }
    // The same search the other way round, for a part that starts before the whole's first sample.
    bool part_leads = false;
    if (!found && !part.fatal && part.pcm.size() > skip + per_second * 2) {
      for (size_t lead = 1; lead <= per_second / 4 && !found; lead++) {
        bool same = true;
        for (size_t i = 0; i < per_second && same; i++)
          same = whole.pcm[skip + i] == part.pcm[skip + lead + i];
        if (same) {
          found = true;
          part_leads = true;
          at = lead;
        }
      }
    }
    // From half a second in to the end, every sample must be the one the whole file gave.
    size_t compared = 0, different = 0;
    int loudest_start = 0, loudest_whole = 0;
    if (found) {
      for (size_t i = skip; i < whole.pcm.size(); i++) {
        // at is where the part lies in the whole, or (part_leads) the whole in the part
        const size_t w = part_leads ? i : at + i;
        const size_t p = part_leads ? at + i : i;
        if (w >= whole.pcm.size() || p >= part.pcm.size())
          break;
        compared++;
        if (part.pcm[p] != whole.pcm[w])
          different++;
      }
      for (size_t i = 0; i < skip; i++) {
        if (abs(part.pcm[i]) > loudest_start)
          loudest_start = abs(part.pcm[i]);
      }
      for (int16_t sample : whole.pcm) {
        if (abs(sample) > loudest_whole)
          loudest_whole = abs(sample);
      }
    }
    const bool ok = found && different == 0 && part.errors <= 2 && loudest_start <= loudest_whole + 2000;
    printf("  from byte %7u (asked %7u): %d decode error(s), %zu samples compared, %zu differ, "
           "first half second peaks at %d of %d  %s\n",
           static_cast<unsigned>(from), static_cast<unsigned>(asked), part.errors, compared, different, loudest_start,
           loudest_whole, ok ? "ok" : "FAIL");
    if (!ok)
      failures++;
  }
  if (failures != 0) {
    printf("%d starting place(s) FAILED\n", failures);
    return 1;
  }
  printf("all starting places passed\n");
  return 0;
}
