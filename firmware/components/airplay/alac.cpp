#include "alac.h"

#include <cstring>

// The bit layout and arithmetic follow the published description of the format; every step was
// checked by decoding files made with Apple's own encoder and comparing the samples.

namespace airplay {

static constexpr int RICE_THRESHOLD = 8;

static inline int32_t sign_extend(int32_t value, int bits) {
  return static_cast<int32_t>(static_cast<uint32_t>(value) << (32 - bits)) >> (32 - bits);
}

static inline int sign_only(int32_t v) { return v < 0 ? -1 : (v > 0 ? 1 : 0); }

static inline int count_leading_zeros(uint32_t v) { return v == 0 ? 32 : __builtin_clz(v); }

bool AlacDecoder::configure(uint32_t frame_length, uint8_t sample_size, uint8_t history_mult, uint8_t initial_history,
                            uint8_t k_modifier, uint8_t channels) {
  if (sample_size != 16 || channels < 1 || channels > 2 || frame_length == 0 || frame_length > 4096)
    return false;
  this->frame_length_ = frame_length;
  this->sample_size_ = sample_size;
  this->history_mult_ = history_mult;
  this->initial_history_ = initial_history;
  this->k_modifier_ = k_modifier;
  this->channels_ = channels;
  for (int ch = 0; ch < 2; ch++) {
    this->error_[ch].assign(frame_length, 0);
    this->pcm_[ch].assign(frame_length, 0);
  }
  return true;
}

uint32_t AlacDecoder::read_bits_(int count) {
  uint32_t value = 0;
  for (int i = 0; i < count; i++) {
    uint32_t bit = 0;
    if (this->bit_pos_ < this->in_bits_) {
      bit = (this->in_[this->bit_pos_ >> 3] >> (7 - (this->bit_pos_ & 7))) & 1;
    } else {
      this->overrun_ = true;
    }
    this->bit_pos_++;
    value = (value << 1) | bit;
  }
  return value;
}

int32_t AlacDecoder::decode_value_(int read_sample_size, int k, uint32_t k_mask) {
  int32_t x = 0;
  // a run of ones, ended by a zero, gives the high part
  while (x <= RICE_THRESHOLD && this->read_bit_())
    x++;
  if (x > RICE_THRESHOLD) {
    // too long for a code: the value follows as it is
    x = static_cast<int32_t>(this->read_bits_(read_sample_size));
  } else if (k != 1) {
    const int extra = static_cast<int>(this->read_bits_(k));
    x *= static_cast<int32_t>(((1u << k) - 1) & k_mask);
    if (extra > 1) {
      x += extra - 1;
    } else {
      this->unread_bits_(1);
    }
  }
  return x;
}

void AlacDecoder::rice_decode_(int32_t *out, int count, int read_sample_size, int history_mult) {
  int32_t history = this->initial_history_;
  int sign_modifier = 0;
  const uint32_t k_mask = (1u << this->k_modifier_) - 1;
  for (int i = 0; i < count; i++) {
    int k = 31 - this->k_modifier_ - count_leading_zeros(static_cast<uint32_t>((history >> 9) + 3));
    k = k < 0 ? k + this->k_modifier_ : this->k_modifier_;
    int32_t decoded = this->decode_value_(read_sample_size, k, 0xFFFFFFFF);
    decoded += sign_modifier;
    int32_t value = (decoded + 1) / 2;
    if (decoded & 1)
      value = -value;
    out[i] = value;
    sign_modifier = 0;

    history += decoded * history_mult - ((history * history_mult) >> 9);
    if (decoded > 0xFFFF)
      history = 0xFFFF;

    // a run of zeros is sent as its length
    if (history < 128 && i + 1 < count) {
      sign_modifier = 1;
      k = count_leading_zeros(static_cast<uint32_t>(history)) + ((history + 16) / 64) - 24;
      int32_t run = this->decode_value_(16, k, k_mask);
      if (run > 0) {
        if (run > count - i - 1)
          run = count - i - 1;
        memset(&out[i + 1], 0, static_cast<size_t>(run) * sizeof(int32_t));
        i += run;
      }
      if (run > 0xFFFF)
        sign_modifier = 0;
      history = 0;
    }
    if (this->overrun_)
      return;
  }
}

void AlacDecoder::predict_(const int32_t *error, int32_t *out, int count, int read_sample_size, int16_t *coefs,
                           int coef_count, int quant) {
  if (count <= 0)
    return;
  out[0] = error[0];
  if (coef_count == 0) {
    memcpy(out + 1, error + 1, static_cast<size_t>(count - 1) * sizeof(int32_t));
    return;
  }
  if (coef_count == 31) {
    // each sample is the one before plus the error
    for (int i = 0; i < count - 1; i++)
      out[i + 1] = sign_extend(out[i] + error[i + 1], read_sample_size);
    return;
  }
  // warm-up samples
  for (int i = 0; i < coef_count && i + 1 < count; i++)
    out[i + 1] = sign_extend(out[i] + error[i + 1], read_sample_size);

  // the rest: an adaptive filter over the previous coef_count samples
  for (int i = coef_count + 1; i < count; i++) {
    int32_t *base = out + (i - coef_count - 1);  // base[0] .. base[coef_count] are known
    int32_t error_val = error[i];
    int32_t sum = 0;
    for (int j = 0; j < coef_count; j++)
      sum += (base[coef_count - j] - base[0]) * coefs[j];
    int32_t value = (1 << (quant - 1)) + sum;
    value >>= quant;
    value += base[0] + error_val;
    base[coef_count + 1] = sign_extend(value, read_sample_size);

    if (error_val > 0) {
      for (int n = coef_count - 1; n >= 0 && error_val > 0; n--) {
        int32_t val = base[0] - base[coef_count - n];
        const int sign = sign_only(val);
        coefs[n] -= sign;
        val *= sign;
        error_val -= (val >> quant) * (coef_count - n);
      }
    } else if (error_val < 0) {
      for (int n = coef_count - 1; n >= 0 && error_val < 0; n--) {
        int32_t val = base[0] - base[coef_count - n];
        const int sign = -sign_only(val);
        coefs[n] -= sign;
        val *= sign;
        error_val -= (val >> quant) * (coef_count - n);
      }
    }
  }
}

int AlacDecoder::decode(const uint8_t *in, size_t in_len, int16_t *out) {
  if (this->frame_length_ == 0)
    return -1;
  this->in_ = in;
  this->in_bits_ = in_len * 8;
  this->bit_pos_ = 0;
  this->overrun_ = false;

  const int channels = static_cast<int>(this->read_bits_(3)) + 1;
  if (channels != this->channels_)
    return -1;
  this->read_bits_(4);
  this->read_bits_(12);
  const bool has_size = this->read_bits_(1) != 0;
  const int wasted_bytes = static_cast<int>(this->read_bits_(2));
  const bool not_compressed = this->read_bits_(1) != 0;
  uint32_t count = this->frame_length_;
  if (has_size)
    count = this->read_bits_(32);
  if (count == 0 || count > this->frame_length_ || wasted_bytes != 0)
    return -1;  // "wasted bytes" only occur above 16 bits

  int shift = 0, left_weight = 0;
  if (!not_compressed) {
    const int read_sample_size = this->sample_size_ + channels - 1;
    shift = static_cast<int>(this->read_bits_(8));
    left_weight = static_cast<int>(this->read_bits_(8));
    int quant[2] = {0, 0}, rice_modifier[2] = {0, 0}, coef_count[2] = {0, 0};
    int16_t coefs[2][32];
    for (int ch = 0; ch < channels; ch++) {
      this->read_bits_(4);  // prediction type; 0 is the only one in use
      quant[ch] = static_cast<int>(this->read_bits_(4));
      rice_modifier[ch] = static_cast<int>(this->read_bits_(3));
      coef_count[ch] = static_cast<int>(this->read_bits_(5));
      for (int i = 0; i < coef_count[ch]; i++)
        coefs[ch][i] = static_cast<int16_t>(this->read_bits_(16));
    }
    for (int ch = 0; ch < channels; ch++) {
      this->rice_decode_(this->error_[ch].data(), static_cast<int>(count), read_sample_size,
                         rice_modifier[ch] * this->history_mult_ / 4);
      if (this->overrun_)
        return -1;
      if (quant[ch] == 0 && coef_count[ch] != 0 && coef_count[ch] != 31)
        return -1;
      this->predict_(this->error_[ch].data(), this->pcm_[ch].data(), static_cast<int>(count), read_sample_size,
                     coefs[ch], coef_count[ch], quant[ch]);
    }
  } else {
    for (uint32_t i = 0; i < count; i++) {
      for (int ch = 0; ch < channels; ch++)
        this->pcm_[ch][i] = sign_extend(static_cast<int32_t>(this->read_bits_(this->sample_size_)), this->sample_size_);
    }
    if (this->overrun_)
      return -1;
  }

  if (channels == 2) {
    const int32_t *a = this->pcm_[0].data(), *b = this->pcm_[1].data();
    if (left_weight != 0) {
      for (uint32_t i = 0; i < count; i++) {
        const int32_t right = a[i] - ((b[i] * left_weight) >> shift);
        const int32_t left = right + b[i];
        out[i * 2] = static_cast<int16_t>(left);
        out[i * 2 + 1] = static_cast<int16_t>(right);
      }
    } else {
      for (uint32_t i = 0; i < count; i++) {
        out[i * 2] = static_cast<int16_t>(a[i]);
        out[i * 2 + 1] = static_cast<int16_t>(b[i]);
      }
    }
  } else {
    for (uint32_t i = 0; i < count; i++)
      out[i] = static_cast<int16_t>(this->pcm_[0][i]);
  }
  return static_cast<int>(count);
}

}  // namespace airplay
