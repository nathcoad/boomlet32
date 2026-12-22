#include "raop.h"

#include <arpa/inet.h>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <netinet/in.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <unistd.h>

namespace airplay {

static constexpr size_t MAX_BODY = 32768;        // larger bodies (cover art) are thrown away
static constexpr size_t MAX_HEAD = 8192;
static constexpr uint32_t GAP_WAIT_MS = 100;     // how long to wait for a resent packet
static constexpr uint32_t ACTIVE_MS = 3000;      // no packets for this long: the audio has stopped
static constexpr uint32_t TIMING_INTERVAL_MS = 3000;
static constexpr uint32_t WRITE_WAIT_MS = 20;
static constexpr uint32_t STALL_MS = 250;        // no packets for this long: play out what is left

uint32_t now_ms() {
  using namespace std::chrono;
  return static_cast<uint32_t>(duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count());
}

static uint32_t now_nonzero() {
  const uint32_t now = now_ms();
  return now == 0 ? 1 : now;
}

// ---------------------------------------------------------------- small helpers

static const char B64[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

std::string base64_encode(const uint8_t *data, size_t length, bool pad) {
  std::string out;
  for (size_t i = 0; i < length; i += 3) {
    const uint32_t b0 = data[i], b1 = i + 1 < length ? data[i + 1] : 0, b2 = i + 2 < length ? data[i + 2] : 0;
    const uint32_t v = (b0 << 16) | (b1 << 8) | b2;
    out += B64[(v >> 18) & 63];
    out += B64[(v >> 12) & 63];
    if (i + 1 < length) {
      out += B64[(v >> 6) & 63];
    } else if (pad) {
      out += '=';
    }
    if (i + 2 < length) {
      out += B64[v & 63];
    } else if (pad) {
      out += '=';
    }
  }
  return out;
}

std::vector<uint8_t> base64_decode(const std::string &text) {
  std::vector<uint8_t> out;
  uint32_t acc = 0;
  int bits = 0;
  for (const char c : text) {
    const char *pos = c == 0 ? nullptr : strchr(B64, c);
    if (pos == nullptr)
      continue;  // padding, spaces, line ends
    acc = (acc << 6) | static_cast<uint32_t>(pos - B64);
    bits += 6;
    if (bits >= 8) {
      bits -= 8;
      out.push_back(static_cast<uint8_t>(acc >> bits));
    }
  }
  return out;
}

static bool same_no_case(const std::string &a, const char *b) {
  const size_t n = strlen(b);
  if (a.size() != n)
    return false;
  for (size_t i = 0; i < n; i++) {
    if (tolower(static_cast<unsigned char>(a[i])) != tolower(static_cast<unsigned char>(b[i])))
      return false;
  }
  return true;
}

// The value of a header line in a request head, or "".
static std::string header(const std::string &head, const char *name) {
  size_t pos = head.find("\r\n");
  while (pos != std::string::npos) {
    const size_t start = pos + 2;
    const size_t end = head.find("\r\n", start);
    const std::string line = head.substr(start, end == std::string::npos ? std::string::npos : end - start);
    const size_t colon = line.find(':');
    if (colon != std::string::npos && same_no_case(line.substr(0, colon), name)) {
      size_t v = colon + 1;
      while (v < line.size() && line[v] == ' ')
        v++;
      return line.substr(v);
    }
    pos = end;
  }
  return "";
}

// The number after "key=" in a text such as "seq=123;rtptime=456". Returns false if absent.
static bool keyed_number(const std::string &text, const char *key, uint32_t &value) {
  const std::string k = std::string(key) + "=";
  size_t pos = 0;
  while ((pos = text.find(k, pos)) != std::string::npos) {
    if (pos == 0 || text[pos - 1] == ';' || text[pos - 1] == ' ') {
      value = static_cast<uint32_t>(strtoul(text.c_str() + pos + k.size(), nullptr, 10));
      return true;
    }
    pos += k.size();
  }
  return false;
}

static int udp_socket(uint16_t &port) {
  const int fd = socket(AF_INET, SOCK_DGRAM, 0);
  if (fd < 0)
    return -1;
  sockaddr_in addr{};
  addr.sin_family = AF_INET;
  addr.sin_addr.s_addr = htonl(INADDR_ANY);
  addr.sin_port = 0;
  socklen_t len = sizeof(addr);
  if (bind(fd, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) != 0 ||
      getsockname(fd, reinterpret_cast<sockaddr *>(&addr), &len) != 0) {
    close(fd);
    return -1;
  }
  port = ntohs(addr.sin_port);
  return fd;
}

// ---------------------------------------------------------------- set-up and tear-down

RaopServer::~RaopServer() {
  this->stop();
  if (this->store_ != nullptr)
    (this->release_ != nullptr ? this->release_ : free)(this->store_);
}

void RaopServer::set_mac(const uint8_t mac[6]) { memcpy(this->mac_, mac, 6); }

bool RaopServer::start(uint16_t port) {
  if (this->listen_fd_ >= 0)
    return true;
  const int fd = socket(AF_INET, SOCK_STREAM, 0);
  if (fd < 0)
    return false;
  int yes = 1;
  setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
  sockaddr_in addr{};
  addr.sin_family = AF_INET;
  addr.sin_addr.s_addr = htonl(INADDR_ANY);
  addr.sin_port = htons(port);
  if (bind(fd, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) != 0 || listen(fd, 2) != 0) {
    close(fd);
    return false;
  }
  this->listen_fd_ = fd;
  return true;
}

void RaopServer::stop() {
  for (auto &c : this->connections_)
    this->close_connection_(c);
  this->end_session_();
  if (this->listen_fd_ >= 0) {
    close(this->listen_fd_);
    this->listen_fd_ = -1;
  }
}

void RaopServer::close_udp_() {
  for (int *fd : {&this->audio_fd_, &this->control_fd_, &this->timing_fd_}) {
    if (*fd >= 0)
      close(*fd);
    *fd = -1;
  }
}

void RaopServer::flush_audio_(bool have_seq, uint16_t seq) {
  for (auto &slot : this->slots_)
    slot.present = false;
  this->started_ = false;
  this->playing_ = false;
  this->gap_since_ms_ = 0;
  this->pcm_bytes_ = this->pcm_offset_ = 0;
  this->flush_gate_ = have_seq;
  this->flush_seq_ = seq;
}

void RaopServer::end_session_() {
  this->close_udp_();
  this->announced_ = false;
  this->encrypted_ = false;
  this->flush_audio_(false, 0);
  this->owner_ = -1;
  this->session_open_.store(false);
  this->audio_active_.store(false);
  std::lock_guard<std::mutex> lock(this->metadata_mutex_);
  this->metadata_ = Metadata();
}

void RaopServer::close_connection_(Connection &c) {
  if (c.fd < 0)
    return;
  if (this->owner_ >= 0 && &c == &this->connections_[this->owner_])
    this->end_session_();
  if (this->log_)
    this->log_("connection closed in place " + std::to_string(static_cast<int>(&c - this->connections_)));
  close(c.fd);
  c.fd = -1;
  c.in.clear();
  c.discard = 0;
}

Metadata RaopServer::metadata() {
  std::lock_guard<std::mutex> lock(this->metadata_mutex_);
  return this->metadata_;
}

// ---------------------------------------------------------------- RTSP

void RaopServer::accept_() {
  sockaddr_in peer{};
  socklen_t peer_len = sizeof(peer);
  const int fd = accept(this->listen_fd_, reinterpret_cast<sockaddr *>(&peer), &peer_len);
  if (fd < 0)
    return;
  // A sender that tries the receiver out can leave connections open without using them. With all
  // places taken, the one quiet for longest makes way, but never the one that is playing.
  Connection *place = nullptr;
  for (auto &c : this->connections_) {
    if (c.fd < 0) {
      place = &c;
      break;
    }
  }
  if (place == nullptr) {
    for (auto &c : this->connections_) {
      const bool playing = this->owner_ >= 0 && &c == &this->connections_[this->owner_];
      if (!playing && (place == nullptr || now_ms() - c.last_ms > now_ms() - place->last_ms))
        place = &c;
    }
    if (place != nullptr) {
      if (this->log_)
        this->log_("all places taken: closing the connection in place " +
                   std::to_string(static_cast<int>(place - this->connections_)));
      this->close_connection_(*place);
    }
  }
  for (auto &c : this->connections_) {
    if (&c != place)
      continue;
    c.fd = fd;
    c.in.clear();
    c.discard = 0;
    c.last_ms = now_ms();
    if (this->log_) {
      const uint8_t *a = reinterpret_cast<const uint8_t *>(&peer.sin_addr);
      this->log_("connection opened in place " + std::to_string(static_cast<int>(&c - this->connections_)) + " from " +
                 std::to_string(a[0]) + "." + std::to_string(a[1]) + "." + std::to_string(a[2]) + "." +
                 std::to_string(a[3]));
    }
    memcpy(c.peer, &peer.sin_addr, 4);
    c.peer_len = 4;
    sockaddr_in local{};
    socklen_t local_len = sizeof(local);
    getsockname(fd, reinterpret_cast<sockaddr *>(&local), &local_len);
    memcpy(c.local, &local.sin_addr, 4);
    c.local_len = 4;
    return;
  }
  close(fd);  // all places taken
}

void RaopServer::read_connection_(Connection &c) {
  char buffer[2048];
  const ssize_t n = recv(c.fd, buffer, sizeof(buffer), MSG_DONTWAIT);
  if (n == 0 || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK)) {
    this->close_connection_(c);
    return;
  }
  if (n < 0)
    return;
  c.last_ms = now_ms();
  size_t offset = 0;
  if (c.discard > 0) {
    offset = c.discard < static_cast<size_t>(n) ? c.discard : static_cast<size_t>(n);
    c.discard -= offset;
  }
  c.in.append(buffer + offset, static_cast<size_t>(n) - offset);

  while (c.fd >= 0) {
    const size_t end = c.in.find("\r\n\r\n");
    if (end == std::string::npos) {
      if (c.in.size() > MAX_HEAD)
        this->close_connection_(c);
      return;
    }
    const std::string head = c.in.substr(0, end + 2);
    const size_t length = static_cast<size_t>(strtoul(header(head, "Content-Length").c_str(), nullptr, 10));
    const size_t have = c.in.size() - (end + 4);
    if (length > MAX_BODY) {
      // cover art and the like: answer, and let the body go by unread
      this->handle_request_(c, head, "");
      if (c.fd < 0)
        return;
      if (have >= length) {
        c.in.erase(0, end + 4 + length);
      } else {
        c.discard = length - have;
        c.in.clear();
      }
      continue;
    }
    if (have < length)
      return;
    const std::string body = c.in.substr(end + 4, length);
    c.in.erase(0, end + 4 + length);
    this->handle_request_(c, head, body);
  }
}

void RaopServer::reply_(Connection &c, const std::string &cseq, const char *status, const std::string &extra_headers,
                        const std::string &body) {
  std::string out = std::string("RTSP/1.0 ") + status + "\r\n";
  out += "CSeq: " + cseq + "\r\n";
  out += "Server: AirTunes/105.1\r\n";
  out += "Audio-Jack-Status: connected; type=analog\r\n";
  out += extra_headers;
  if (!body.empty())
    out += "Content-Length: " + std::to_string(body.size()) + "\r\n";
  out += "\r\n";
  out += body;
  if (this->log_)
    this->log_(std::string("  answer ") + status);
  size_t sent = 0;
  while (sent < out.size()) {
    const ssize_t n = send(c.fd, out.data() + sent, out.size() - sent, 0);
    if (n <= 0) {
      this->close_connection_(c);
      return;
    }
    sent += static_cast<size_t>(n);
  }
}

std::string RaopServer::apple_response_(Connection &c, const std::string &challenge) {
  if (this->crypto_ == nullptr)
    return "";
  std::vector<uint8_t> data = base64_decode(challenge);
  data.insert(data.end(), c.local, c.local + c.local_len);
  data.insert(data.end(), this->mac_, this->mac_ + 6);
  if (data.size() < 32)
    data.resize(32, 0);
  std::vector<uint8_t> signature;
  if (!this->crypto_->sign(data.data(), data.size(), signature))
    return "";
  return base64_encode(signature.data(), signature.size(), false);
}

bool RaopServer::handle_announce_(const std::string &body) {
  unsigned frame_length = 0, version = 0, bits = 0, pb = 0, mb = 0, kb = 0, channels = 0;
  bool lossless = false, have_format = false;
  std::vector<uint8_t> wrapped, iv;
  size_t pos = 0;
  while (pos < body.size()) {
    size_t end = body.find('\n', pos);
    if (end == std::string::npos)
      end = body.size();
    std::string line = body.substr(pos, end - pos);
    if (!line.empty() && line.back() == '\r')
      line.pop_back();
    pos = end + 1;
    if (line.rfind("a=rtpmap:", 0) == 0) {
      lossless = line.find("AppleLossless") != std::string::npos;
    } else if (line.rfind("a=fmtp:", 0) == 0) {
      have_format = sscanf(line.c_str() + 7, "%*u %u %u %u %u %u %u %u", &frame_length, &version, &bits, &pb, &mb, &kb,
                           &channels) == 7;
    } else if (line.rfind("a=rsaaeskey:", 0) == 0) {
      wrapped = base64_decode(line.substr(12));
    } else if (line.rfind("a=aesiv:", 0) == 0) {
      iv = base64_decode(line.substr(8));
    }
  }
  if (!lossless || !have_format)
    return false;
  if (!this->decoder_.configure(frame_length, static_cast<uint8_t>(bits), static_cast<uint8_t>(pb),
                                static_cast<uint8_t>(mb), static_cast<uint8_t>(kb), static_cast<uint8_t>(channels)))
    return false;
  if (frame_length * channels * 2 > 8192)
    return false;
  this->encrypted_ = false;
  if (!wrapped.empty()) {
    if (this->crypto_ == nullptr || iv.size() != 16 ||
        !this->crypto_->unwrap_key(wrapped.data(), wrapped.size(), this->aes_key_))
      return false;  // the sender wants encryption and we cannot do it
    memcpy(this->aes_iv_, iv.data(), 16);
    this->encrypted_ = true;
  }
  this->pcm_.assign(frame_length * 2, 0);
  this->scratch_.assign(SLOT_BYTES, 0);
  this->announced_ = true;
  return true;
}

bool RaopServer::handle_setup_(Connection &c, const std::string &transport, std::string &reply_transport) {
  uint32_t control = 0, timing = 0;
  keyed_number(transport, "control_port", control);
  keyed_number(transport, "timing_port", timing);
  this->sender_control_port_ = static_cast<uint16_t>(control);
  this->sender_timing_port_ = static_cast<uint16_t>(timing);

  sockaddr_in sender{};
  sender.sin_family = AF_INET;
  memcpy(&sender.sin_addr, c.peer, 4);
  memcpy(this->sender_addr_, &sender, sizeof(sender));
  this->sender_addr_len_ = sizeof(sender);

  if (this->store_ == nullptr) {
    this->store_ = static_cast<uint8_t *>(
        (this->alloc_ != nullptr ? this->alloc_ : malloc)(static_cast<size_t>(SLOTS) * SLOT_BYTES));
    if (this->store_ == nullptr)
      return false;
  }
  this->close_udp_();
  uint16_t audio_port = 0, control_port = 0, timing_port = 0;
  this->audio_fd_ = udp_socket(audio_port);
  this->control_fd_ = udp_socket(control_port);
  this->timing_fd_ = udp_socket(timing_port);
  if (this->audio_fd_ < 0 || this->control_fd_ < 0 || this->timing_fd_ < 0) {
    this->close_udp_();
    return false;
  }
  this->flush_audio_(false, 0);
  char text[128];
  snprintf(text, sizeof(text), "RTP/AVP/UDP;unicast;mode=record;server_port=%u;control_port=%u;timing_port=%u",
           audio_port, control_port, timing_port);
  reply_transport = text;
  return true;
}

void RaopServer::parse_dmap_(const uint8_t *data, size_t length) {
  size_t pos = 0;
  while (pos + 8 <= length) {
    const uint32_t size = (static_cast<uint32_t>(data[pos + 4]) << 24) | (data[pos + 5] << 16) | (data[pos + 6] << 8) |
                          data[pos + 7];
    if (size > length - pos - 8)
      return;
    const uint8_t *item = data + pos + 8;
    if (memcmp(data + pos, "mlit", 4) == 0) {
      this->parse_dmap_(item, size);
    } else {
      std::string *target = nullptr;
      if (memcmp(data + pos, "minm", 4) == 0) {
        target = &this->metadata_.title;
      } else if (memcmp(data + pos, "asar", 4) == 0) {
        target = &this->metadata_.artist;
      } else if (memcmp(data + pos, "asal", 4) == 0) {
        target = &this->metadata_.album;
      }
      if (target != nullptr)
        target->assign(reinterpret_cast<const char *>(item), size < 120 ? size : 120);
    }
    pos += 8 + size;
  }
}

void RaopServer::handle_parameter_(const std::string &content_type, const std::string &body) {
  if (content_type == "application/x-dmap-tagged") {
    std::lock_guard<std::mutex> lock(this->metadata_mutex_);
    this->parse_dmap_(reinterpret_cast<const uint8_t *>(body.data()), body.size());
    return;
  }
  if (content_type != "text/parameters")
    return;
  if (body.rfind("volume:", 0) == 0) {
    // -30 (quietest) to 0 (loudest) decibels; -144 is mute
    const float db = strtof(body.c_str() + 7, nullptr);
    float volume = db <= -100.0f ? 0.0f : (db + 30.0f) / 30.0f;
    volume = volume < 0.0f ? 0.0f : (volume > 1.0f ? 1.0f : volume);
    this->volume_request_.store(volume);
  } else if (body.rfind("progress:", 0) == 0) {
    unsigned long start = 0, current = 0, end = 0;
    if (sscanf(body.c_str() + 9, " %lu/%lu/%lu", &start, &current, &end) == 3) {
      std::lock_guard<std::mutex> lock(this->metadata_mutex_);
      this->metadata_.position_s = static_cast<uint32_t>(current - start) / 44100.0f;
      this->metadata_.duration_s = static_cast<uint32_t>(end - start) / 44100.0f;
    }
  }
}

void RaopServer::handle_request_(Connection &c, const std::string &head, const std::string &body) {
  const std::string method = head.substr(0, head.find(' '));
  const std::string cseq = header(head, "CSeq");
  const int index = static_cast<int>(&c - this->connections_);

  if (this->log_) {
    // The request line and the headers that decide what the sender wants. Key material in an
    // ANNOUNCE body is left out: only the names of its lines are logged.
    std::string line = "request " + head.substr(0, head.find("\r\n"));
    // Every header by name; the value too, except for the ones that identify the sender.
    size_t at_header = head.find("\r\n");
    while (at_header != std::string::npos && at_header + 2 < head.size()) {
      at_header += 2;
      size_t end = head.find("\r\n", at_header);
      if (end == std::string::npos)
        end = head.size();
      const std::string one = head.substr(at_header, end - at_header);
      const size_t colon = one.find(':');
      if (colon != std::string::npos) {
        const std::string name = one.substr(0, colon);
        const bool show = name == "CSeq" || name == "Content-Type" || name == "Content-Length" || name == "Transport" ||
                          name == "User-Agent" || name == "X-Apple-ProtocolVersion" || name == "Range" ||
                          name == "RTP-Info" || name == "Session";
        line += " | " + (show ? one : name);
      }
      at_header = end;
    }
    line += " (place " + std::to_string(index) + ")";
    if (method == "ANNOUNCE" || method == "POST") {
      line += " | body " + std::to_string(body.size()) + " bytes:";
      size_t at = 0;
      while (method == "ANNOUNCE" && at < body.size()) {
        size_t end = body.find('\n', at);
        if (end == std::string::npos)
          end = body.size();
        std::string sdp = body.substr(at, end - at);
        const size_t colon = sdp.find(':');
        if (sdp.rfind("a=rsaaeskey", 0) == 0 || sdp.rfind("a=aesiv", 0) == 0 || sdp.rfind("a=fpaeskey", 0) == 0)
          sdp = sdp.substr(0, colon);
        while (!sdp.empty() && (sdp.back() == '\r' || sdp.back() == ' '))
          sdp.pop_back();
        line += " [" + sdp + "]";
        at = end + 1;
      }
    }
    this->log_(line);
  }

  if (method == "OPTIONS") {
    std::string extra = "Public: ANNOUNCE, SETUP, RECORD, PAUSE, FLUSH, TEARDOWN, OPTIONS, GET_PARAMETER, SET_PARAMETER\r\n";
    const std::string challenge = header(head, "Apple-Challenge");
    if (!challenge.empty()) {
      const std::string response = this->apple_response_(c, challenge);
      if (!response.empty())
        extra += "Apple-Response: " + response + "\r\n";
    }
    this->reply_(c, cseq, "200 OK", extra);
  } else if (method == "ANNOUNCE") {
    if (this->owner_ >= 0 && this->owner_ != index)
      this->close_connection_(this->connections_[this->owner_]);  // a new sender takes over
    this->end_session_();
    if (!this->handle_announce_(body)) {
      this->reply_(c, cseq, "415 Unsupported Media Type", "");
      return;
    }
    this->owner_ = index;
    this->reply_(c, cseq, "200 OK", "");
  } else if (this->owner_ != index && method != "GET_PARAMETER" && method != "TEARDOWN") {
    // everything below belongs to a session
    this->reply_(c, cseq, method == "SETUP" || method == "RECORD" || method == "FLUSH" || method == "SET_PARAMETER"
                              ? "455 Method Not Valid In This State"
                              : "501 Not Implemented",
                 "");
  } else if (method == "SETUP") {
    std::string transport;
    if (!this->announced_ || !this->handle_setup_(c, header(head, "Transport"), transport)) {
      this->reply_(c, cseq, "500 Internal Server Error", "");
      return;
    }
    this->reply_(c, cseq, "200 OK", "Transport: " + transport + "\r\nSession: 1\r\n");
  } else if (method == "RECORD") {
    this->session_open_.store(true);
    // how far behind the sender our sound is, in samples: what we collect plus the player's own buffers
    this->reply_(c, cseq, "200 OK", "Audio-Latency: 26460\r\n");
  } else if (method == "FLUSH") {
    uint32_t seq = 0;
    const bool have_seq = keyed_number(header(head, "RTP-Info"), "seq", seq);
    this->flush_audio_(have_seq, static_cast<uint16_t>(seq));
    this->reply_(c, cseq, "200 OK", "");
  } else if (method == "SET_PARAMETER") {
    this->handle_parameter_(header(head, "Content-Type"), body);
    this->reply_(c, cseq, "200 OK", "");
  } else if (method == "GET_PARAMETER") {
    if (body.find("volume") != std::string::npos) {
      char text[40];
      const float volume = this->reported_volume_.load();
      snprintf(text, sizeof(text), "volume: %.6f\r\n", volume <= 0.0f ? -144.0f : volume * 30.0f - 30.0f);
      this->reply_(c, cseq, "200 OK", "Content-Type: text/parameters\r\n", text);
    } else {
      this->reply_(c, cseq, "200 OK", "");
    }
  } else if (method == "TEARDOWN") {
    this->reply_(c, cseq, "200 OK", "Connection: close\r\n");
    if (c.fd >= 0)
      this->close_connection_(c);
  } else {
    this->reply_(c, cseq, "501 Not Implemented", "");
  }
}

// ---------------------------------------------------------------- audio packets

void RaopServer::request_resend_(uint16_t first, uint16_t count) {
  if (this->control_fd_ < 0 || this->sender_control_port_ == 0 || count == 0)
    return;
  if (count > 64)
    count = 64;
  const uint8_t packet[8] = {0x80, 0xD5, 0x00, 0x01, static_cast<uint8_t>(first >> 8), static_cast<uint8_t>(first),
                             static_cast<uint8_t>(count >> 8), static_cast<uint8_t>(count)};
  sockaddr_in to{};
  memcpy(&to, this->sender_addr_, sizeof(to));
  to.sin_port = htons(this->sender_control_port_);
  sendto(this->control_fd_, packet, sizeof(packet), 0, reinterpret_cast<sockaddr *>(&to), sizeof(to));
}

void RaopServer::send_timing_request_() {
  if (this->timing_fd_ < 0 || this->sender_timing_port_ == 0)
    return;
  // Senders expect to be asked the time now and then. The answer is not used: this receiver plays
  // as the packets come and does not keep in step with other speakers.
  uint8_t packet[32] = {0x80, 0xD2, 0x00, 0x07};
  const uint32_t now = now_ms();
  const uint32_t seconds = now / 1000, fraction = (now % 1000) * 4294967u;
  for (int i = 0; i < 4; i++) {
    packet[24 + i] = static_cast<uint8_t>(seconds >> (24 - 8 * i));
    packet[28 + i] = static_cast<uint8_t>(fraction >> (24 - 8 * i));
  }
  sockaddr_in to{};
  memcpy(&to, this->sender_addr_, sizeof(to));
  to.sin_port = htons(this->sender_timing_port_);
  sendto(this->timing_fd_, packet, sizeof(packet), 0, reinterpret_cast<sockaddr *>(&to), sizeof(to));
}

void RaopServer::audio_packet_(const uint8_t *packet, size_t length) {
  if (length <= 12 || length - 12 > static_cast<size_t>(SLOT_BYTES) || this->store_ == nullptr)
    return;
  const uint16_t seq = static_cast<uint16_t>((packet[2] << 8) | packet[3]);
  const uint8_t *payload = packet + 12;
  const size_t size = length - 12;

  if (!this->started_) {
    if (this->flush_gate_ && static_cast<int16_t>(seq - this->flush_seq_) < 0)
      return;  // sent before the flush
    this->started_ = true;
    this->flush_gate_ = false;
    this->next_seq_ = seq;
    this->highest_seq_ = static_cast<uint16_t>(seq - 1);
  }
  int offset = static_cast<int16_t>(seq - this->next_seq_);
  if (offset < 0)
    return;  // too late, already played or skipped
  if (offset >= SLOTS) {
    // far ahead of what is being played: start again from here
    for (auto &slot : this->slots_)
      slot.present = false;
    this->playing_ = false;
    this->gap_since_ms_ = 0;
    this->next_seq_ = seq;
    this->highest_seq_ = static_cast<uint16_t>(seq - 1);
  }
  const int ahead = static_cast<int16_t>(seq - this->highest_seq_);
  if (ahead > 1)
    this->request_resend_(static_cast<uint16_t>(this->highest_seq_ + 1), static_cast<uint16_t>(ahead - 1));
  if (ahead > 0)
    this->highest_seq_ = seq;

  Slot &slot = this->slots_[seq % SLOTS];
  uint8_t *dest = this->store_ + static_cast<size_t>(seq % SLOTS) * SLOT_BYTES;
  if (this->encrypted_) {
    const size_t whole = size & ~static_cast<size_t>(15);
    this->crypto_->decrypt(this->aes_key_, this->aes_iv_, payload, dest, whole);
    memcpy(dest + whole, payload + whole, size - whole);
  } else {
    memcpy(dest, payload, size);
  }
  slot.length = static_cast<uint16_t>(size);
  slot.present = true;
  this->last_packet_ms_ = now_nonzero();
  this->audio_active_.store(true);
}

void RaopServer::read_udp_(int fd, bool control) {
  uint8_t packet[1600];
  for (int i = 0; i < 32; i++) {
    const ssize_t n = recvfrom(fd, packet, sizeof(packet), MSG_DONTWAIT, nullptr, nullptr);
    if (n <= 0)
      return;
    if (n < 4)
      continue;
    const uint8_t type = packet[1] & 0x7F;
    if (!control && type == 0x60) {
      this->audio_packet_(packet, static_cast<size_t>(n));
    } else if (control && type == 0x56 && n > 16) {
      this->audio_packet_(packet + 4, static_cast<size_t>(n) - 4);  // a resent packet, wrapped
    }
  }
}

bool RaopServer::pump_audio_() {
  // first hand over what is already decoded
  if (this->pcm_bytes_ > this->pcm_offset_) {
    const size_t taken = this->audio_cb_
                             ? this->audio_cb_(reinterpret_cast<const uint8_t *>(this->pcm_.data()) + this->pcm_offset_,
                                               this->pcm_bytes_ - this->pcm_offset_, WRITE_WAIT_MS)
                             : this->pcm_bytes_ - this->pcm_offset_;
    this->pcm_offset_ += taken;
    if (this->pcm_bytes_ > this->pcm_offset_)
      return taken > 0;
  }
  if (!this->started_)
    return false;
  int fill = static_cast<int16_t>(this->highest_seq_ - this->next_seq_) + 1;
  if (!this->playing_) {
    // Wait until enough is collected, unless the sender has stopped sending: then what is left
    // is the end of the music and is played out.
    const bool stalled = fill > 0 && now_ms() - this->last_packet_ms_ > STALL_MS;
    if (fill < START_FILL && !stalled)
      return false;
    this->playing_ = true;
  }
  if (fill <= 0) {
    this->playing_ = false;  // ran dry: collect again before carrying on
    return false;
  }
  if (fill > HIGH_FILL) {
    // the sender's clock runs faster than ours: drop the oldest to get back to the usual distance
    while (fill > START_FILL) {
      this->slots_[this->next_seq_ % SLOTS].present = false;
      this->next_seq_++;
      fill--;
    }
  }

  Slot &slot = this->slots_[this->next_seq_ % SLOTS];
  const size_t frame_bytes = static_cast<size_t>(this->decoder_.frame_length()) * 4;
  int frames = -1;
  if (slot.present) {
    const uint8_t *data = this->store_ + static_cast<size_t>(this->next_seq_ % SLOTS) * SLOT_BYTES;
    if (this->decoder_.channels() == 2) {
      frames = this->decoder_.decode(data, slot.length, this->pcm_.data());
    } else {
      // one channel: decode, then copy it to both loudspeakers
      frames = this->decoder_.decode(data, slot.length, this->pcm_.data());
      for (int i = frames - 1; i >= 0; i--)
        this->pcm_[i * 2] = this->pcm_[i * 2 + 1] = this->pcm_[i];
    }
    slot.present = false;
  } else {
    const uint32_t now = now_nonzero();
    if (this->gap_since_ms_ == 0) {
      this->gap_since_ms_ = now;
      this->request_resend_(this->next_seq_, 1);
      return false;
    }
    if (now - this->gap_since_ms_ < GAP_WAIT_MS)
      return false;
  }
  this->gap_since_ms_ = 0;
  this->next_seq_++;
  if (frames < 0) {
    // lost or damaged: a packet's worth of silence keeps the timing
    memset(this->pcm_.data(), 0, frame_bytes);
    frames = static_cast<int>(this->decoder_.frame_length());
  }
  this->pcm_bytes_ = static_cast<size_t>(frames) * 4;
  this->pcm_offset_ = 0;
  return true;
}

// ---------------------------------------------------------------- the loop

void RaopServer::poll(uint32_t wait_ms) {
  if (this->kick_.exchange(false) && this->owner_ >= 0)
    this->close_connection_(this->connections_[this->owner_]);
  if (this->listen_fd_ < 0)
    return;

  // hand over audio while it goes; the callback's own wait paces this
  bool busy = false;
  for (int i = 0; i < 4 && this->pump_audio_(); i++)
    busy = true;

  fd_set fds;
  FD_ZERO(&fds);
  int max_fd = this->listen_fd_;
  FD_SET(this->listen_fd_, &fds);
  for (auto &c : this->connections_) {
    if (c.fd >= 0) {
      FD_SET(c.fd, &fds);
      max_fd = c.fd > max_fd ? c.fd : max_fd;
    }
  }
  for (const int fd : {this->audio_fd_, this->control_fd_, this->timing_fd_}) {
    if (fd >= 0) {
      FD_SET(fd, &fds);
      max_fd = fd > max_fd ? fd : max_fd;
    }
  }
  if (busy) {
    wait_ms = 0;
  } else if (this->playing_ && wait_ms > 4) {
    wait_ms = 4;
  }
  timeval timeout{};
  timeout.tv_sec = wait_ms / 1000;
  timeout.tv_usec = static_cast<int>(wait_ms % 1000) * 1000;
  const int ready = select(max_fd + 1, &fds, nullptr, nullptr, &timeout);

  if (ready > 0) {
    if (this->audio_fd_ >= 0 && FD_ISSET(this->audio_fd_, &fds))
      this->read_udp_(this->audio_fd_, false);
    if (this->control_fd_ >= 0 && FD_ISSET(this->control_fd_, &fds))
      this->read_udp_(this->control_fd_, true);
    if (this->timing_fd_ >= 0 && FD_ISSET(this->timing_fd_, &fds)) {
      uint8_t packet[64];
      while (recvfrom(this->timing_fd_, packet, sizeof(packet), MSG_DONTWAIT, nullptr, nullptr) > 0) {
      }
    }
    for (auto &c : this->connections_) {
      if (c.fd >= 0 && FD_ISSET(c.fd, &fds))
        this->read_connection_(c);
    }
    if (FD_ISSET(this->listen_fd_, &fds))
      this->accept_();
  }

  const uint32_t now = now_ms();
  if (this->audio_active_.load() && now - this->last_packet_ms_ > ACTIVE_MS)
    this->audio_active_.store(false);
  if (this->owner_ >= 0 && this->timing_fd_ >= 0 && now - this->last_timing_ms_ > TIMING_INTERVAL_MS) {
    this->last_timing_ms_ = now;
    this->send_timing_request_();
  }
}

}  // namespace airplay
