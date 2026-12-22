#pragma once

#include "esphome/core/defines.h"

#ifdef USE_ESP32

#include "esphome/components/access/access.h"
#include "esphome/components/access/password_logic.h"
#include "esphome/components/media_player/media_player.h"
#include "esphome/core/component.h"

#include <esp_http_server.h>
#include <sdmmc_cmd.h>

#include <atomic>
#include <deque>
#include <functional>
#include <map>
#include <mutex>
#include <string>
#include <vector>

namespace esphome::sd_music {

enum class BusMode : uint8_t { SDMMC, SPI };

struct Entry {
  std::string name;
  bool dir;
  uint32_t size;
};

/// The track that is playing from the card, for the screen and the web page.
struct TrackStatus {
  bool valid{false};     ///< false if nothing has been started from the card
  std::string name;      ///< file name, e.g. "01 - The Wolf.mp3"
  uint16_t index{0};     ///< 0 for the first track of the folder
  uint16_t count{0};     ///< tracks in the folder
  uint32_t elapsed_s{0}; ///< time into the track
  float fraction{0};     ///< how far through the file, 0 to 1 (an estimate, see track_logic.h)
};

/// Enough to carry on a track later, even after the power has been off.
struct ResumePoint {
  uint16_t track{0};      ///< index of the track in its folder
  uint32_t size{0};       ///< the track's file size: if it differs later, the files have changed
  uint32_t offset{0};     ///< byte to carry on from
  uint32_t elapsed_s{0};  ///< time into the track at that byte
};

class SDMusic final : public Component {
 public:
  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::AFTER_WIFI; }

  void set_mode(BusMode mode) { this->mode_ = mode; }
  void set_pins(int clk, int cmd, int d0, int cs) {
    this->clk_pin_ = clk;
    this->cmd_pin_ = cmd;
    this->d0_pin_ = d0;
    this->cs_pin_ = cs;
  }
  void set_ports(uint16_t web, uint16_t audio) {
    this->web_port_ = web;
    this->audio_port_ = audio;
  }
  void set_media_player(media_player::MediaPlayer *player) { this->player_ = player; }
  /// Name and password the web page asks for. Not called = the page is open to the network.
  void set_web_login(const std::string &user, const std::string &password);
  /// Take the password from the access component instead; the page can then change it.
  void set_access(access::Access *access, const std::string &user) {
    this->access_ = access;
    this->web_user_ = user;
  }
  /// Bytes the player's HTTP source keeps in hand (its buffer_size). Used to estimate how far the
  /// decoder is behind what has been read from the card.
  void set_player_buffer(uint32_t bytes) { this->player_buffer_ = bytes; }

  bool is_mounted() const { return this->card_ != nullptr; }

  /// Start playing every audio file in a folder, in name order. Main loop only.
  /// @param folder path on the card, e.g. "/Stories/Three Pigs"
  /// @param resume carry on from here instead of starting the first track; ignored if it no longer
  ///   fits the folder's files
  /// @return false if the card is not mounted or the folder holds no audio files
  bool play_folder(const std::string &folder, const ResumePoint *resume = nullptr);

  /// A card was scanned. Remembers it for the web page and plays its folder if it has one.
  /// Main loop only.
  /// @return true if the card has a folder and playback was started
  bool play_card(const std::string &uid, const ResumePoint *resume = nullptr);

  /// Go to the next track (dir 1) or back (dir -1) in the folder that is playing. Going back
  /// restarts the track if it is more than 5 s in, and goes to the one before otherwise.
  /// Main loop only. @return false if there is nothing to go to
  bool skip(int dir);

  /// Stop the card's music and forget the tracks that were lined up. Main loop only.
  void stop();

  /// The track that is playing and how far in it is.
  TrackStatus track_status();

  /// Where the track that is playing could carry on later. Main loop only.
  /// @return false if nothing has been started from the card
  bool resume_point(ResumePoint &out);

  /// The folder assigned to a card, or "" if it has none.
  std::string folder_for_card(const std::string &uid);

  /// The folder that was last started, e.g. "/Stories/Three Pigs", or "" if none has been.
  std::string now_folder() {
    std::lock_guard<std::mutex> lock(this->mutex_);
    return this->now_folder_;
  }

 protected:
  bool mount_();
  bool start_servers_();
  void load_cards_();
  bool save_cards_();
  bool list_dir_(const std::string &path, std::vector<Entry> &out);
  void run_in_loop_(std::function<void()> &&fn);

  /// True if the request may go ahead. Otherwise the reply asking for the password has been sent.
  bool allowed_(httpd_req_t *req);
  static esp_err_t handle_page_(httpd_req_t *req);
  static esp_err_t handle_api_get_(httpd_req_t *req);
  static esp_err_t handle_api_post_(httpd_req_t *req);
  static esp_err_t handle_file_get_(httpd_req_t *req);
  static esp_err_t handle_file_put_(httpd_req_t *req);
  static esp_err_t handle_file_delete_(httpd_req_t *req);
  static esp_err_t handle_firmware_put_(httpd_req_t *req);
  static esp_err_t handle_audio_get_(httpd_req_t *req);
  struct Tracked {
    uint32_t generation;
    uint16_t index;
    uint32_t from;
    uint32_t base_ms;
  };
  esp_err_t send_file_(httpd_req_t *req, const std::string &path, const Tracked *tracked = nullptr);
  bool play_from_(size_t index, uint32_t offset, uint32_t elapsed_ms);

  media_player::MediaPlayer *player_{nullptr};
  sdmmc_card_t *card_{nullptr};
  httpd_handle_t web_server_{nullptr};
  httpd_handle_t audio_server_{nullptr};

  // Shared between the main loop and the web server task; guarded by mutex_.
  std::mutex mutex_;
  std::map<std::string, std::string> cards_;
  std::string last_card_;
  std::string now_folder_;
  std::vector<std::function<void()>> pending_;
  std::vector<Entry> tracks_;  // the audio files of now_folder_, in playing order; written by the main loop
  bool cur_valid_{false};      // the fields below describe a track
  uint16_t cur_index_{0};
  uint32_t cur_size_{0};
  uint32_t cur_from_{0};         // byte the track was started at
  uint32_t cur_base_ms_{0};      // time into the track that byte stands for
  uint32_t cur_play_ms_{0};      // time the player has been playing it since
  uint32_t cur_eof_play_ms_{0};  // cur_play_ms_ when the last byte was handed over
  bool cur_eof_noted_{false};

  // Written by the audio server's task as it hands a file over.
  std::atomic<uint32_t> sent_{0};
  std::atomic<bool> eof_{false};
  // Counts starts of a folder or track. Requests carry it, so one for an earlier start is not
  // mistaken for the track that is playing.
  std::atomic<uint32_t> generation_{0};

  // Main loop only.
  std::deque<std::string> enqueue_;
  uint32_t last_enqueue_ms_{0};
  uint32_t last_tick_ms_{0};
  uint32_t idle_since_ms_{0};  // when the player was first seen idle with the last track read, 0 = it is not
  uint32_t player_buffer_{50000};
  std::string web_auth_;  // the Authorization header a browser sends for the right password; "" = no password
  access::Access *access_{nullptr};
  std::string web_user_;
  uint32_t access_version_{0};  // the access password web_auth_ was made from

  int clk_pin_{-1};
  int cmd_pin_{-1};
  int d0_pin_{-1};
  int cs_pin_{-1};
  uint16_t web_port_{8080};
  uint16_t audio_port_{8081};
  BusMode mode_{BusMode::SDMMC};
};

}  // namespace esphome::sd_music

#endif  // USE_ESP32
