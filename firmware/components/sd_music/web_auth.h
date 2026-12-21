#pragma once

// Checking the web page's password. Nothing from ESP-IDF or ESPHome is used here, so
// tools/sd-music-test runs it on a computer.

#include <cstddef>
#include <cstdint>
#include <string>

namespace esphome::sd_music {

/// Base64 of a string, as HTTP "Basic" authentication carries a name and password.
inline std::string base64_encode(const std::string &in) {
  static const char *const ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  std::string out;
  out.reserve((in.size() + 2) / 3 * 4);
  for (size_t i = 0; i < in.size(); i += 3) {
    const uint32_t a = static_cast<uint8_t>(in[i]);
    const uint32_t b = i + 1 < in.size() ? static_cast<uint8_t>(in[i + 1]) : 0;
    const uint32_t c = i + 2 < in.size() ? static_cast<uint8_t>(in[i + 2]) : 0;
    const uint32_t triple = (a << 16) | (b << 8) | c;
    out.push_back(ALPHABET[(triple >> 18) & 63]);
    out.push_back(ALPHABET[(triple >> 12) & 63]);
    out.push_back(i + 1 < in.size() ? ALPHABET[(triple >> 6) & 63] : '=');
    out.push_back(i + 2 < in.size() ? ALPHABET[triple & 63] : '=');
  }
  return out;
}

/// What a browser sends in its Authorization header for this name and password.
inline std::string basic_auth_value(const std::string &user, const std::string &password) {
  return "Basic " + base64_encode(user + ":" + password);
}

/// Whether an Authorization header is the expected one. Every byte is compared whatever the
/// result, so the time taken does not tell how much of a guess was right.
inline bool auth_matches(const std::string &header, const std::string &expected) {
  uint8_t differ = header.size() == expected.size() ? 0 : 1;
  for (size_t i = 0; i < expected.size(); i++) {
    const char given = i < header.size() ? header[i] : 0;
    differ |= static_cast<uint8_t>(given ^ expected[i]);
  }
  return differ == 0;
}

}  // namespace esphome::sd_music
