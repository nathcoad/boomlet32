#pragma once

#include "esphome/core/defines.h"

#ifdef USE_ESP32

#include "esphome/components/media_source/media_source.h"
#include "esphome/core/automation.h"
#include "esphome/core/component.h"

#include <esp_err.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

#include <atomic>
#include <string>

namespace esphome::usb_audio {

/// The player as a USB speaker, as a source for a speaker_source media player.
///
/// The ESP32-S3 has one USB socket for two jobs: its built-in serial port for flashing and logs,
/// and USB devices made in software such as this one. Nothing is taken over until enable() is
/// called; from then until the next restart the socket is a USB speaker only.
class UsbAudioMediaSource final : public Component, public media_source::MediaSource {
 public:
  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::LATE; }

  /// The name the computer or phone shows; the player's own name if this is not called.
  void set_usb_name(const std::string &v) { this->usb_name_ = v; }
  void set_enable_at_start(bool v) { this->enable_at_start_ = v; }
  Trigger<> *get_enabled_trigger() { return &this->enabled_trigger_; }

  /// Take over the USB socket as a USB speaker. Main loop only.
  /// Called again while enabled, it starts listening again after another source took over.
  /// @return false if the USB driver could not be started
  bool enable();
  bool enabled() const { return this->enabled_; }
  /// The computer or phone is sending audio right now (silence counts: it is sent as audio too).
  bool is_streaming() const;
  /// Its audio is what the media player is playing.
  bool is_playing() const { return this->playing_.load(); }

  // MediaSource
  bool play_uri(const std::string &uri) override;
  void handle_command(media_source::MediaSourceCommand command) override;
  bool can_handle(const std::string &uri) const override;
  void notify_volume_changed(float volume) override;

 protected:
  static esp_err_t output_cb_(uint8_t *buf, size_t len, void *ctx);
  static void mute_cb_(uint32_t mute, void *ctx);
  static void volume_cb_(uint32_t volume, void *ctx);
  void tell_usb_volume_();

  Trigger<> enabled_trigger_;
  std::string usb_name_;    // these two are read by the USB task after enable()
  std::string usb_serial_;
  TaskHandle_t main_task_{nullptr};
  float player_volume_{0.5f};
  bool enable_at_start_{false};
  bool enabled_{false};
  bool pending_start_{false};
  uint32_t pending_since_ms_{0};
  // Another source took over while the host kept sending: its audio is dropped until it stops
  // for a moment or enable() is called again.
  bool set_aside_{false};

  // Written by the USB tasks.
  std::atomic<uint32_t> last_audio_ms_{0};
  std::atomic<bool> seen_audio_{false};
  std::atomic<int> host_volume_{-1};  // 0 to 100, -1 = nothing new
  std::atomic<int> host_mute_{-1};    // 0 or 1, -1 = nothing new
  std::atomic<bool> playing_{false};  // mirror of the state, for the USB task
};

}  // namespace esphome::usb_audio

#endif  // USE_ESP32
