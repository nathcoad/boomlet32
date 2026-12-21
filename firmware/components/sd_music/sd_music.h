#pragma once

#include "esphome/core/defines.h"

#ifdef USE_ESP32

#include "esphome/components/media_player/media_player.h"
#include "esphome/core/component.h"

#include <esp_http_server.h>
#include <sdmmc_cmd.h>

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

  bool is_mounted() const { return this->card_ != nullptr; }

  /// Start playing every audio file in a folder, in name order. Main loop only.
  /// @param folder path on the card, e.g. "/Stories/Three Pigs"
  /// @return false if the card is not mounted or the folder holds no audio files
  bool play_folder(const std::string &folder);

  /// A card was scanned. Remembers it for the web page and plays its folder if it has one.
  /// Main loop only.
  /// @return true if the card has a folder and playback was started
  bool play_card(const std::string &uid);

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

  static esp_err_t handle_page_(httpd_req_t *req);
  static esp_err_t handle_api_get_(httpd_req_t *req);
  static esp_err_t handle_api_post_(httpd_req_t *req);
  static esp_err_t handle_file_get_(httpd_req_t *req);
  static esp_err_t handle_file_put_(httpd_req_t *req);
  static esp_err_t handle_file_delete_(httpd_req_t *req);
  static esp_err_t handle_audio_get_(httpd_req_t *req);
  esp_err_t send_file_(httpd_req_t *req, const std::string &path);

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

  // Main loop only.
  std::deque<std::string> enqueue_;
  uint32_t last_enqueue_ms_{0};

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
