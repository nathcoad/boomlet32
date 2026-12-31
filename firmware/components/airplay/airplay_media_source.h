#pragma once

#include "esphome/core/defines.h"

#ifdef USE_ESP32

#include "esphome/components/media_source/media_source.h"
#include "esphome/core/component.h"
#include "raop.h"

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

#include <string>

namespace esphome::airplay_source {

/// An AirPlay 1 receiver as a source for a speaker_source media player. The receiver itself
/// (raop.cpp) runs in its own task; this class starts it, announces it on the network and passes
/// its audio and state to the media player.
class AirplayMediaSource final : public Component, public media_source::MediaSource {
 public:
  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::AFTER_WIFI; }

  // The name phones show. Left empty, it is the device's friendly name.
  void set_name(const std::string &name) { this->name_ = name; }
  void set_port(uint16_t port) { this->port_ = port; }
  void set_rsa_key(const std::string &pem) { this->rsa_key_ = pem; }

  // MediaSource
  bool play_uri(const std::string &uri) override;
  void handle_command(media_source::MediaSourceCommand command) override;
  bool can_handle(const std::string &uri) const override;
  void notify_volume_changed(float volume) override { this->server_.set_reported_volume(volume); }

  /// A phone is sending audio right now.
  bool is_streaming() const { return this->server_.audio_active(); }
  /// Title, artist, album and position as the phone last gave them.
  airplay::Metadata metadata() { return this->server_.metadata(); }

 protected:
  static void task_(void *arg);
  bool advertise_();

  airplay::RaopServer server_;
  airplay::Crypto *crypto_{nullptr};
  TaskHandle_t task_handle_{nullptr};
  std::string name_;
  std::string rsa_key_;
  uint16_t port_{5000};
  bool advertised_{false};
  uint32_t last_advertise_try_ms_{0};
  bool pending_start_{false};
  uint32_t pending_since_ms_{0};
};

}  // namespace esphome::airplay_source

#endif  // USE_ESP32
