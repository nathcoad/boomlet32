#include "usb_audio_media_source.h"

#ifdef USE_ESP32

#include "esphome/core/application.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <usb_device_uac.h>

#include <cmath>
#include <cstring>

// Two things usb_device_uac (1.3.2) has no setting for are reached through its own symbols.
// Its table of USB names: 2 is the product, 3 the serial number, 5 the speaker, which is the one
// a Mac shows in its list of outputs.
extern "C" const char *string_desc_arr[];
// Its handler for the host's "set volume", declared with the eight bytes of a USB control request.
extern "C" bool tud_audio_set_req_entity_cb(uint8_t rhport, const void *request, uint8_t *data);

namespace esphome::usb_audio {

static const char *const TAG = "usb_audio";
static constexpr char URI_PREFIX[] = "usbaudio://";
static constexpr uint32_t STREAM_GAP_MS = 400;     // no audio for this long: the host has stopped
static constexpr uint32_t WRITE_TIMEOUT_MS = 20;
static constexpr uint32_t SAMPLE_RATE = 48000;     // must match CONFIG_UAC_SAMPLE_RATE (media_source.py)

void UsbAudioMediaSource::setup() {
  this->main_task_ = xTaskGetCurrentTaskHandle();
  if (this->usb_name_.empty())
    this->usb_name_ = App.get_friendly_name().empty() ? App.get_name().c_str() : App.get_friendly_name().c_str();
  this->usb_serial_ = App.get_name().c_str();
  if (this->enable_at_start_)
    this->enable();
}

void UsbAudioMediaSource::dump_config() {
  ESP_LOGCONFIG(TAG,
                "USB speaker:\n"
                "  Name: %s\n"
                "  Format: 16 bit, 2 channels, %u Hz\n"
                "  Enabled: %s",
                this->usb_name_.c_str(), static_cast<unsigned>(SAMPLE_RATE),
                this->enabled_ ? "yes (no flashing or logs over USB until restart)" : "no (enable it from the menu)");
}

bool UsbAudioMediaSource::enable() {
  this->set_aside_ = false;
  if (this->enabled_)
    return true;
  string_desc_arr[2] = this->usb_name_.c_str();
  string_desc_arr[3] = this->usb_serial_.c_str();
  string_desc_arr[5] = this->usb_name_.c_str();
  uac_device_config_t config = {};
  config.output_cb = output_cb_;
  config.set_mute_cb = mute_cb_;
  config.set_volume_cb = volume_cb_;
  config.cb_ctx = this;
  ESP_LOGI(TAG, "Taking over the USB socket as a USB speaker. Logs over USB stop here.");
  const esp_err_t err = uac_device_init(&config);
  if (err != ESP_OK) {
    ESP_LOGE(TAG, "USB speaker did not start: %s", esp_err_to_name(err));
    this->status_set_error();
    return false;
  }
  this->enabled_ = true;
  this->tell_usb_volume_();
  this->enabled_trigger_.trigger();
  return true;
}

void UsbAudioMediaSource::notify_volume_changed(float volume) {
  this->player_volume_ = volume;
  if (!this->enabled_)
    return;
  if (!this->is_streaming())
    this->host_volume_.store(-1);  // changed on the player after the computer's slider: this one counts
  this->tell_usb_volume_();
}

// A computer asks for the volume when it finds the speaker, and shows that on its slider.
// usb_device_uac answers 100 % until the computer has set something else, so the slider would be
// wrong and the first touch of it a jump in loudness. Its answer is the last volume set, so the
// player's volume is set the way a computer would do it.
void UsbAudioMediaSource::tell_usb_volume_() {
  const int db = static_cast<int>(lroundf(this->player_volume_ * 50.0f)) - 50;  // 0 to 100 % is -50 to 0 dB there
  const int16_t value = static_cast<int16_t>(db * 256);
  for (uint8_t channel = 0; channel <= 2; channel++) {
    const uint8_t request[8] = {0x21, 0x01 /* current value */, channel, 0x02 /* volume */,
                                0x00, 0x02 /* speaker's feature unit */, sizeof(value), 0x00};
    uint8_t data[sizeof(value)];
    memcpy(data, &value, sizeof(value));
    tud_audio_set_req_entity_cb(0, request, data);
  }
}

bool UsbAudioMediaSource::is_streaming() const {
  return this->seen_audio_.load() && millis() - this->last_audio_ms_.load() < STREAM_GAP_MS;
}

// Called from the USB speaker task with whole 16-bit stereo frames.
esp_err_t UsbAudioMediaSource::output_cb_(uint8_t *buf, size_t len, void *ctx) {
  auto *self = static_cast<UsbAudioMediaSource *>(ctx);
  self->last_audio_ms_.store(millis());
  self->seen_audio_.store(true);
  if (self->playing_.load() && self->has_listener())
    self->write_output(buf, len, WRITE_TIMEOUT_MS, audio::AudioStreamInfo(16, 2, SAMPLE_RATE));
  return ESP_OK;  // audio that cannot be taken is dropped: the host does not wait
}

void UsbAudioMediaSource::mute_cb_(uint32_t mute, void *ctx) {
  static_cast<UsbAudioMediaSource *>(ctx)->host_mute_.store(mute != 0 ? 1 : 0);
}

void UsbAudioMediaSource::volume_cb_(uint32_t volume, void *ctx) {
  auto *self = static_cast<UsbAudioMediaSource *>(ctx);
  if (xTaskGetCurrentTaskHandle() == self->main_task_)
    return;  // from tell_usb_volume_(), not from the computer
  self->host_volume_.store(volume > 100 ? 100 : static_cast<int>(volume));
}

void UsbAudioMediaSource::loop() {
  if (!this->enabled_)
    return;
  const uint32_t now = millis();
  const bool active = this->is_streaming();
  const auto state = this->get_state();
  if (!active)
    this->set_aside_ = false;

  if (active && !this->set_aside_ && state == media_source::MediaSourceState::IDLE) {
    if (!this->pending_start_) {
      // ask the media player to switch to this source; it answers with play_uri()
      this->pending_start_ = true;
      this->pending_since_ms_ = now;
      this->request_play_uri_("usbaudio://host");
    } else if (now - this->pending_since_ms_ > 3000) {
      this->pending_start_ = false;  // no answer: ask again
    }
  } else if (!active && state != media_source::MediaSourceState::IDLE) {
    this->playing_.store(false);
    this->set_state_(media_source::MediaSourceState::IDLE);
  }

  // The host's own volume slider and mute button. Moved while nothing plays, they wait until it does.
  if (!active || this->set_aside_)
    return;
  const int volume = this->host_volume_.exchange(-1);
  if (volume >= 0)
    this->request_volume_(volume / 100.0f);
  const int mute = this->host_mute_.exchange(-1);
  if (mute >= 0)
    this->request_mute_(mute == 1);
}

bool UsbAudioMediaSource::can_handle(const std::string &uri) const { return uri.starts_with(URI_PREFIX); }

bool UsbAudioMediaSource::play_uri(const std::string &uri) {
  if (!this->can_handle(uri) || !this->has_listener() || !this->enabled_)
    return false;
  if (this->get_state() != media_source::MediaSourceState::IDLE)
    return false;
  this->pending_start_ = false;
  this->set_state_(media_source::MediaSourceState::PLAYING);
  this->playing_.store(true);
  return true;
}

void UsbAudioMediaSource::handle_command(media_source::MediaSourceCommand command) {
  switch (command) {
    case media_source::MediaSourceCommand::STOP:
    case media_source::MediaSourceCommand::PAUSE:
      // The media player may send a stop just before the play_uri() we asked for: ignore that one.
      if (this->pending_start_)
        break;
      // A computer cannot be told to stop from here. Its audio is set aside until it stops by
      // itself for a moment, so whatever took over is not interrupted again at once.
      this->set_aside_ = true;
      this->playing_.store(false);
      if (this->get_state() != media_source::MediaSourceState::IDLE)
        this->set_state_(media_source::MediaSourceState::IDLE);
      break;
    default:
      break;
  }
}

}  // namespace esphome::usb_audio

#endif  // USE_ESP32
