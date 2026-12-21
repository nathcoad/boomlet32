#pragma once

// Apple Lossless (ALAC) decoder for the audio an AirPlay sender transmits: 16-bit, one or two
// channels. Plain C++ with no platform code, so it can be built and checked on a computer
// (see tools/airplay-test in the firmware folder).

#include <cstddef>
#include <cstdint>
#include <vector>

namespace airplay {

class AlacDecoder {
 public:
  /// Set up from the numbers an AirPlay sender gives in its "fmtp" line.
  /// @param frame_length samples per channel in a full packet, normally 352
  /// @param sample_size bits per sample; only 16 is supported
  /// @param history_mult, initial_history, k_modifier tuning values of the entropy coder
  /// @param channels 1 or 2
  /// @return false if the format is not one this decoder handles
  bool configure(uint32_t frame_length, uint8_t sample_size, uint8_t history_mult, uint8_t initial_history,
                 uint8_t k_modifier, uint8_t channels);

  /// Decode one packet.
  /// @param in the packet, @param in_len its length in bytes
  /// @param out interleaved 16-bit samples; room for frame_length * channels samples is needed
  /// @return samples per channel decoded, or -1 if the packet is damaged
  int decode(const uint8_t *in, size_t in_len, int16_t *out);

  uint32_t frame_length() const { return this->frame_length_; }
  uint8_t channels() const { return this->channels_; }

 protected:
  uint32_t read_bits_(int count);
  int read_bit_() { return static_cast<int>(this->read_bits_(1)); }
  void unread_bits_(int count) { this->bit_pos_ -= count; }
  int32_t decode_value_(int read_sample_size, int k, uint32_t k_mask);
  void rice_decode_(int32_t *out, int count, int read_sample_size, int history_mult);
  void predict_(const int32_t *error, int32_t *out, int count, int read_sample_size, int16_t *coefs, int coef_count,
                int quant);

  const uint8_t *in_{nullptr};
  size_t in_bits_{0};
  size_t bit_pos_{0};
  bool overrun_{false};

  uint32_t frame_length_{0};
  uint8_t sample_size_{16};
  uint8_t history_mult_{40};
  uint8_t initial_history_{10};
  uint8_t k_modifier_{14};
  uint8_t channels_{2};

  std::vector<int32_t> error_[2];
  std::vector<int32_t> pcm_[2];
};

}  // namespace airplay
