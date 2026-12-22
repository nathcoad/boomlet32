#pragma once

// AirPlay 1 ("RAOP") receiver: the network side. A phone connects by RTSP over TCP, describes the
// audio, and then sends Apple Lossless packets by UDP. This class answers the RTSP requests,
// collects the packets in order, decodes them and hands the samples to a callback.
//
// Plain C++ over BSD sockets, with no ESP-IDF or ESPHome code, so that it can be run and tested
// on a computer (tools/airplay-test). Everything happens inside poll(): call it over and over
// from one thread or task. The few values other threads may read are atomics or behind a mutex.

#include "alac.h"

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <mutex>
#include <string>
#include <vector>

namespace airplay {

/// Decryption for senders that insist on it. Needs the RSA key of the original AirPort Express,
/// which is not part of this project; without it the receiver offers unencrypted audio only.
class Crypto {
 public:
  virtual ~Crypto() = default;
  /// Recover the 16-byte audio key from the sender's "rsaaeskey" value.
  virtual bool unwrap_key(const uint8_t *wrapped, size_t length, uint8_t key[16]) = 0;
  /// Sign a challenge (the sender checks it is talking to a real receiver). Returns the raw signature.
  virtual bool sign(const uint8_t *data, size_t length, std::vector<uint8_t> &signature) = 0;
  /// AES-128-CBC decrypt whole 16-byte blocks. @param iv is not changed.
  virtual void decrypt(const uint8_t key[16], const uint8_t iv[16], const uint8_t *in, uint8_t *out,
                       size_t length) = 0;
};

struct Metadata {
  std::string title, artist, album;
  float position_s{0}, duration_s{0};
};

class RaopServer {
 public:
  /// Samples for the loudspeaker: 16-bit stereo at 44100 Hz. Return how many bytes were taken;
  /// the call may wait up to timeout_ms. What is not taken is offered again.
  using AudioCallback = std::function<size_t(const uint8_t *pcm, size_t bytes, uint32_t timeout_ms)>;

  ~RaopServer();

  void set_audio_callback(AudioCallback cb) { this->audio_cb_ = std::move(cb); }
  void set_crypto(Crypto *crypto) { this->crypto_ = crypto; }
  // Called with one line for each request from a sender and each answer to it.
  void set_log(std::function<void(const std::string &)> log) { this->log_ = std::move(log); }
  /// The 6-byte address used in the advertised name; also part of a signed challenge.
  void set_mac(const uint8_t mac[6]);
  /// Memory for the packet store (about 380 KB). Defaults to malloc and free.
  void set_allocator(void *(*alloc)(size_t), void (*release)(void *)) {
    this->alloc_ = alloc;
    this->release_ = release;
  }

  /// Open the listening socket. @return false if the port cannot be opened
  bool start(uint16_t port);
  void stop();
  /// Do pending work: accept, read requests, collect packets, decode and hand over audio.
  /// Returns after at most about wait_ms when there is nothing to do.
  void poll(uint32_t wait_ms);

  // --- safe to call from another thread ---
  /// A sender is connected and audio has arrived in the last few seconds.
  bool audio_active() const { return this->audio_active_.load(); }
  /// A sender has a session open (it may be paused).
  bool session_open() const { return this->session_open_.load(); }
  /// End the session; the sender sees the speaker go away. Takes effect in the next poll().
  void kick() { this->kick_.store(true); }
  /// A volume the sender asked for, 0..1, or a negative number if none since the last call.
  float take_volume() { return this->volume_request_.exchange(-1.0f); }
  /// The volume to report when the sender asks, 0..1.
  void set_reported_volume(float volume) { this->reported_volume_.store(volume); }
  Metadata metadata();

 protected:
  static constexpr int MAX_CONNECTIONS = 3;
  static constexpr int SLOTS = 256;         // packets kept, 8 ms each
  static constexpr int SLOT_BYTES = 1472;   // the largest packet body that fits an Ethernet frame
  static constexpr int START_FILL = 64;     // packets collected before playing starts (about 0.5 s)
  static constexpr int HIGH_FILL = 176;     // more than this waiting: the sender runs faster than we play

  struct Connection {
    int fd{-1};
    std::string in;          // bytes received and not yet handled
    size_t discard{0};       // bytes of an oversized body (cover art) still to throw away
    uint8_t peer[16]{};      // the sender's address, for the challenge
    size_t peer_len{0};
    uint8_t local[16]{};
    size_t local_len{0};
    uint32_t last_ms{0};     // when it was opened or last sent something
  };
  struct Slot {
    uint16_t length{0};
    bool present{false};
  };

  void accept_();
  void read_connection_(Connection &c);
  void close_connection_(Connection &c);
  void handle_request_(Connection &c, const std::string &head, const std::string &body);
  void reply_(Connection &c, const std::string &cseq, const char *status, const std::string &extra_headers,
              const std::string &body = "");
  bool handle_announce_(const std::string &body);
  bool handle_setup_(Connection &c, const std::string &transport, std::string &reply_transport);
  void handle_parameter_(const std::string &content_type, const std::string &body);
  void parse_dmap_(const uint8_t *data, size_t length);
  std::string apple_response_(Connection &c, const std::string &challenge);

  void end_session_();
  void close_udp_();
  void flush_audio_(bool have_seq, uint16_t seq);
  void read_udp_(int fd, bool control);
  void audio_packet_(const uint8_t *packet, size_t length);
  void request_resend_(uint16_t first, uint16_t count);
  void send_timing_request_();
  bool pump_audio_();

  AudioCallback audio_cb_;
  std::function<void(const std::string &)> log_;
  Crypto *crypto_{nullptr};
  void *(*alloc_)(size_t){nullptr};
  void (*release_)(void *){nullptr};
  uint8_t mac_[6]{};

  int listen_fd_{-1};
  Connection connections_[MAX_CONNECTIONS];
  int owner_{-1};  // the connection whose session is playing

  // session
  AlacDecoder decoder_;
  bool announced_{false};
  bool encrypted_{false};
  uint8_t aes_key_[16]{};
  uint8_t aes_iv_[16]{};
  int audio_fd_{-1}, control_fd_{-1}, timing_fd_{-1};
  uint8_t sender_addr_[28]{};  // sockaddr storage for the sender
  size_t sender_addr_len_{0};
  uint16_t sender_control_port_{0}, sender_timing_port_{0};
  uint32_t last_timing_ms_{0};

  // packets
  uint8_t *store_{nullptr};
  Slot slots_[SLOTS];
  bool started_{false};      // next_seq_ is valid
  bool playing_{false};      // enough was collected and audio is being handed over
  uint16_t next_seq_{0};     // the packet to play next
  uint16_t highest_seq_{0};  // the newest packet seen
  bool flush_gate_{false};   // drop packets older than flush_seq_ (stragglers from before a flush)
  uint16_t flush_seq_{0};
  uint32_t gap_since_ms_{0};  // when the packet to play was first found missing, 0 = it is not
  uint32_t last_packet_ms_{0};

  // decoded audio not yet taken by the callback
  std::vector<int16_t> pcm_;
  size_t pcm_bytes_{0}, pcm_offset_{0};
  std::vector<uint8_t> scratch_;

  std::atomic<bool> audio_active_{false};
  std::atomic<bool> session_open_{false};
  std::atomic<bool> kick_{false};
  std::atomic<float> volume_request_{-1.0f};
  std::atomic<float> reported_volume_{0.5f};
  std::mutex metadata_mutex_;
  Metadata metadata_;
};

/// Milliseconds since some fixed moment.
uint32_t now_ms();

std::string base64_encode(const uint8_t *data, size_t length, bool pad);
std::vector<uint8_t> base64_decode(const std::string &text);

}  // namespace airplay
