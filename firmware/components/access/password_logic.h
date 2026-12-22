#pragma once

// The parts of the player's password that need no hardware, so they can be tested on a computer
// (tools/sd-music-test/test_track_logic.py).

#include <cstddef>
#include <cstdint>
#include <string>

namespace esphome::access {

inline constexpr size_t PASSWORD_MIN = 8;
inline constexpr size_t PASSWORD_MAX = 32;

/// A password from random bytes: "xxxxx-xxxxx", letters and digits that are not mistaken for each
/// other on a small screen (no 0 o 1 l i). 31 symbols, 10 places: about 49 bits.
inline std::string make_password(const uint8_t *random_bytes, size_t count) {
  static const char ALPHABET[] = "abcdefghjkmnpqrstuvwxyz23456789";  // 31
  std::string out;
  for (size_t i = 0; i < 10; i++) {
    // two bytes a symbol keeps the unevenness of the remainder negligible
    const uint16_t value = static_cast<uint16_t>(random_bytes[(2 * i) % count] << 8 | random_bytes[(2 * i + 1) % count]);
    if (i == 5)
      out += '-';
    out += ALPHABET[value % 31];
  }
  return out;
}

/// What may be set as a password: 8 to 32 printable ASCII characters, no colon (the name and
/// password travel as "name:password") and no space at either end.
inline bool password_ok(const std::string &password) {
  if (password.size() < PASSWORD_MIN || password.size() > PASSWORD_MAX)
    return false;
  if (password.front() == ' ' || password.back() == ' ')
    return false;
  for (const char c : password) {
    if (c < 0x20 || c > 0x7E || c == ':')
      return false;
  }
  return true;
}

}  // namespace esphome::access
