#pragma once

// The arithmetic behind "which track, how far in, where to carry on". Nothing from ESP-IDF or
// ESPHome is used here, so tools/sd-music-test runs it on a computer.

#include <cctype>
#include <cstddef>
#include <cstdint>
#include <string>

namespace esphome::sd_music {

/// Used for the playing rate until enough of a track has played to measure it: 128 kbit/s.
static constexpr uint32_t GUESS_BYTES_PER_S = 16000;
/// A track carries on this much before the place it stopped.
static constexpr uint32_t RESUME_REWIND_MS = 5000;
/// A track that had played for less than this starts again from its beginning.
static constexpr uint32_t RESUME_MIN_PLAYED_MS = 10000;
/// The rate is measured only once this much has played.
static constexpr uint32_t RATE_MIN_PLAYED_MS = 5000;

/// What the audio server knows about the track it is handing to the player.
struct Feed {
  uint32_t size{0};         ///< file size in bytes
  uint32_t from{0};         ///< byte the player was started at (0 unless it is carrying on)
  uint32_t sent{0};         ///< first byte not yet handed over
  bool eof{false};          ///< the whole file has been handed over
  uint32_t play_ms{0};      ///< how long the player has been playing this track, this time
  uint32_t eof_play_ms{0};  ///< play_ms when the last byte was handed over
  uint32_t buffer{0};       ///< bytes the player keeps between the server and the decoder
};

/// The byte the decoder has reached, estimated.
/// The player reads ahead until its buffer is full, so while the file is being read the decoder is
/// one buffer behind the server. After the last byte has gone the buffer drains at the rate the
/// track played at so far (a guess for a file that fitted in the buffer whole).
inline uint32_t played_bytes(const Feed &f) {
  if (!f.eof) {
    const uint32_t behind = f.sent > f.buffer ? f.sent - f.buffer : 0;
    return behind > f.from ? behind : f.from;
  }
  const uint32_t at_eof_raw = f.size > f.buffer ? f.size - f.buffer : 0;
  const uint32_t at_eof = at_eof_raw > f.from ? at_eof_raw : f.from;
  uint64_t rate = GUESS_BYTES_PER_S;
  if (at_eof > f.from && f.eof_play_ms >= RATE_MIN_PLAYED_MS)
    rate = static_cast<uint64_t>(at_eof - f.from) * 1000 / f.eof_play_ms;
  const uint32_t since = f.play_ms > f.eof_play_ms ? f.play_ms - f.eof_play_ms : 0;
  const uint64_t now = at_eof + rate * since / 1000;
  return now > f.size ? f.size : static_cast<uint32_t>(now);
}

/// Bytes played per second of this track so far, or the guess if too little has played to tell.
inline uint32_t bytes_per_second(const Feed &f) {
  const uint32_t played = played_bytes(f);
  if (f.play_ms < RATE_MIN_PLAYED_MS || played <= f.from)
    return GUESS_BYTES_PER_S;
  const uint64_t rate = static_cast<uint64_t>(played - f.from) * 1000 / f.play_ms;
  return rate == 0 ? GUESS_BYTES_PER_S : static_cast<uint32_t>(rate);
}

/// How far through the file the decoder is, 0 to 1.
inline float played_fraction(const Feed &f) {
  if (f.size == 0)
    return 0.0f;
  return static_cast<float>(played_bytes(f)) / static_cast<float>(f.size);
}

struct Resume {
  uint32_t offset{0};      ///< byte to start the file at
  uint32_t elapsed_ms{0};  ///< time into the track that byte stands for, for the screen
};

/// Where a track should carry on after a break.
/// @param base_ms time into the track that f.from stood for
/// @param can_start_inside false for formats that only decode from their first byte
inline Resume resume_point(const Feed &f, uint32_t base_ms, bool can_start_inside) {
  Resume out;
  if (!can_start_inside)
    return out;
  if (f.from == 0 && f.play_ms < RESUME_MIN_PLAYED_MS)
    return out;
  const uint32_t played = played_bytes(f);
  const uint64_t back = static_cast<uint64_t>(bytes_per_second(f)) * RESUME_REWIND_MS / 1000;
  if (played > f.from && played - f.from > back) {
    out.offset = static_cast<uint32_t>(played - back);
    const uint32_t total = base_ms + f.play_ms;
    out.elapsed_ms = total > RESUME_REWIND_MS ? total - RESUME_REWIND_MS : 0;
  } else {
    // too little has played since the last start to go back from: the same place again
    out.offset = f.from;
    out.elapsed_ms = base_ms;
  }
  return out;
}

/// Size of the ID3v2 tag at the start of an MP3 file, 0 if there is none.
/// @param head the first bytes of the file; 10 are needed
inline uint32_t id3v2_size(const uint8_t *head, size_t len) {
  if (len < 10 || head[0] != 'I' || head[1] != 'D' || head[2] != '3')
    return 0;
  if ((head[6] | head[7] | head[8] | head[9]) & 0x80)
    return 0;  // not a tag: its size bytes never have the top bit set
  const uint32_t body = (static_cast<uint32_t>(head[6]) << 21) | (static_cast<uint32_t>(head[7]) << 14) |
                        (static_cast<uint32_t>(head[8]) << 7) | head[9];
  return 10 + body + ((head[5] & 0x10) ? 10 : 0);
}

/// Length in bytes of the MPEG layer III frame whose 4-byte header is at h, 0 if h is no header.
inline uint32_t mp3_frame_length(const uint8_t *h) {
  static const uint16_t KBPS_V1[16] = {0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0};
  static const uint16_t KBPS_V2[16] = {0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0};
  static const uint32_t RATE_V1[4] = {44100, 48000, 32000, 0};
  if (h[0] != 0xFF || (h[1] & 0xE0) != 0xE0)
    return 0;
  const uint8_t version = (h[1] >> 3) & 3;  // 3 = MPEG 1, 2 = MPEG 2, 0 = MPEG 2.5
  const uint8_t layer = (h[1] >> 1) & 3;    // 1 = layer III
  if (version == 1 || layer != 1)
    return 0;
  const uint32_t kbps = version == 3 ? KBPS_V1[h[2] >> 4] : KBPS_V2[h[2] >> 4];
  uint32_t rate = RATE_V1[(h[2] >> 2) & 3];
  if (kbps == 0 || rate == 0)
    return 0;
  if (version == 2)
    rate /= 2;
  if (version == 0)
    rate /= 4;
  const uint32_t padding = (h[2] >> 1) & 1;
  return (version == 3 ? 144u : 72u) * kbps * 1000 / rate + padding;
}

/// The first place in data where an MP3 frame starts and another of the same kind follows it.
/// One header alone is not trusted: its bit pattern also turns up inside the sound itself.
/// @return index into data, or -1 if there is none
inline int find_mp3_frame(const uint8_t *data, size_t len) {
  for (size_t i = 0; i + 4 <= len; i++) {
    const uint32_t length = mp3_frame_length(data + i);
    if (length == 0 || i + length + 4 > len)
      continue;
    const uint8_t *next = data + i + length;
    if (mp3_frame_length(next) != 0 && next[1] == data[i + 1] && (next[2] & 0x0C) == (data[i + 2] & 0x0C))
      return static_cast<int>(i);
  }
  return -1;
}

/// A file name as a title for the screen: no extension, no track number in front, no underscores.
/// "01 - The Wolf.mp3" and "01_the_wolf.mp3" lose their number; "3 Little Pigs.mp3" keeps its 3,
/// because a number without a leading zero or punctuation after it may be part of the name.
inline std::string track_title(const std::string &file_name) {
  std::string name = file_name;
  const size_t dot = name.rfind('.');
  if (dot != std::string::npos && dot > 0)
    name.resize(dot);
  for (auto &c : name) {
    if (c == '_')
      c = ' ';
  }
  size_t digits = 0;
  while (digits < name.size() && isdigit(static_cast<unsigned char>(name[digits])))
    digits++;
  if (digits > 0 && digits < name.size()) {
    size_t rest = digits;
    bool punctuation = false;
    while (rest < name.size() && (name[rest] == ' ' || name[rest] == '.' || name[rest] == '-')) {
      punctuation = punctuation || name[rest] != ' ';
      rest++;
    }
    const bool separated = rest > digits;
    const bool numbered = punctuation || name[0] == '0' || file_name[digits] == '_';
    if (separated && numbered && rest < name.size())
      name.erase(0, rest);
  }
  return name;
}

}  // namespace esphome::sd_music
