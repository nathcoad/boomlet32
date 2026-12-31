#include "airplay_media_source.h"

#ifdef USE_ESP32

#include "esphome/components/network/util.h"
#include "esphome/core/application.h"
#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"

#include <esp_heap_caps.h>
#include <esp_random.h>
#include <mbedtls/aes.h>
#include <mbedtls/pk.h>
#include <mbedtls/rsa.h>
#include <mdns.h>

#include <cstring>

namespace esphome::airplay_source {

static const char *const TAG = "airplay";
static constexpr char URI_PREFIX[] = "airplay://";
static constexpr uint32_t TASK_STACK = 8192;

static int random_bytes(void *, unsigned char *out, size_t length) {
  esp_fill_random(out, length);
  return 0;
}

// Decryption with the chip's own crypto library. Only built into the receiver when a key is given.
class MbedCrypto final : public airplay::Crypto {
 public:
  bool load(const std::string &pem) {
    mbedtls_pk_init(&this->pk_);
    mbedtls_aes_init(&this->aes_);
    const int err = mbedtls_pk_parse_key(&this->pk_, reinterpret_cast<const unsigned char *>(pem.c_str()),
                                         pem.size() + 1, nullptr, 0, random_bytes, nullptr);
    if (err != 0 || mbedtls_pk_get_type(&this->pk_) != MBEDTLS_PK_RSA) {
      ESP_LOGE(TAG, "The RSA key could not be read (%d)", err);
      return false;
    }
    return true;
  }

  bool unwrap_key(const uint8_t *wrapped, size_t length, uint8_t key[16]) override {
    mbedtls_rsa_context *rsa = mbedtls_pk_rsa(this->pk_);
    if (length != mbedtls_rsa_get_len(rsa))
      return false;
    mbedtls_rsa_set_padding(rsa, MBEDTLS_RSA_PKCS_V21, MBEDTLS_MD_SHA1);
    uint8_t out[64];
    size_t out_len = 0;
    if (mbedtls_rsa_rsaes_oaep_decrypt(rsa, random_bytes, nullptr, nullptr, 0, &out_len, wrapped, out, sizeof(out)) !=
            0 ||
        out_len != 16)
      return false;
    memcpy(key, out, 16);
    this->have_aes_key_ = false;
    return true;
  }

  bool sign(const uint8_t *data, size_t length, std::vector<uint8_t> &signature) override {
    mbedtls_rsa_context *rsa = mbedtls_pk_rsa(this->pk_);
    mbedtls_rsa_set_padding(rsa, MBEDTLS_RSA_PKCS_V15, MBEDTLS_MD_NONE);
    signature.resize(mbedtls_rsa_get_len(rsa));
    return mbedtls_rsa_pkcs1_sign(rsa, random_bytes, nullptr, MBEDTLS_MD_NONE, length, data, signature.data()) == 0;
  }

  void decrypt(const uint8_t key[16], const uint8_t iv[16], const uint8_t *in, uint8_t *out, size_t length) override {
    if (!this->have_aes_key_ || memcmp(key, this->aes_key_, 16) != 0) {
      mbedtls_aes_setkey_dec(&this->aes_, key, 128);
      memcpy(this->aes_key_, key, 16);
      this->have_aes_key_ = true;
    }
    uint8_t iv_copy[16];
    memcpy(iv_copy, iv, 16);
    mbedtls_aes_crypt_cbc(&this->aes_, MBEDTLS_AES_DECRYPT, length, iv_copy, in, out);
  }

 protected:
  mbedtls_pk_context pk_;
  mbedtls_aes_context aes_;
  uint8_t aes_key_[16]{};
  bool have_aes_key_{false};
};

static void *alloc_external(size_t size) {
  void *p = heap_caps_malloc(size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  return p != nullptr ? p : heap_caps_malloc(size, MALLOC_CAP_8BIT);
}

void AirplayMediaSource::setup() {
  if (this->name_.empty()) {
    this->name_ = App.get_friendly_name().empty() ? App.get_name().c_str() : App.get_friendly_name().c_str();
  }
  uint8_t mac[6];
  get_mac_address_raw(mac);
  this->server_.set_mac(mac);
  this->server_.set_allocator(alloc_external, heap_caps_free);
  this->server_.set_log([](const std::string &line) { ESP_LOGD(TAG, "%s", line.c_str()); });
  if (!this->rsa_key_.empty()) {
    auto *crypto = new MbedCrypto();  // NOLINT(cppcoreguidelines-owning-memory) lives as long as the device runs
    if (crypto->load(this->rsa_key_)) {
      this->crypto_ = crypto;
      this->server_.set_crypto(crypto);
    }
  }
  // Called from the receiver's task. May wait up to timeout_ms.
  this->server_.set_audio_callback([this](const uint8_t *pcm, size_t bytes, uint32_t timeout_ms) -> size_t {
    if (!this->has_listener() || this->get_state() != media_source::MediaSourceState::PLAYING) {
      vTaskDelay(pdMS_TO_TICKS(timeout_ms));
      return 0;
    }
    return this->write_output(pcm, bytes, timeout_ms, audio::AudioStreamInfo(16, 2, 44100));
  });
  if (xTaskCreate(task_, "airplay", TASK_STACK, this, 5, &this->task_handle_) != pdPASS) {
    ESP_LOGE(TAG, "Could not start the receiver task");
    this->mark_failed();
  }
}

void AirplayMediaSource::task_(void *arg) {
  auto *self = static_cast<AirplayMediaSource *>(arg);
  bool listening = false;
  for (;;) {
    if (!listening) {
      listening = network::is_connected() && self->server_.start(self->port_);
      if (!listening) {
        vTaskDelay(pdMS_TO_TICKS(500));
        continue;
      }
    }
    self->server_.poll(20);
  }
}

bool AirplayMediaSource::advertise_() {
  // Phones look for a service called "<address>@<name>" of type _raop._tcp.
  uint8_t mac[6];
  get_mac_address_raw(mac);
  char instance[80];
  snprintf(instance, sizeof(instance), "%02X%02X%02X%02X%02X%02X@%s", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5],
           this->name_.c_str());
  // "am" is the model. It is the device's own name, not a fixed word, because Music Assistant passes
  // it on to Home Assistant, which tells two players apart by it.
  mdns_txt_item_t txt[] = {
      {"txtvers", "1"},   {"ch", "2"},     {"cn", "1"},       {"et", this->crypto_ != nullptr ? "0,1" : "0"},
      {"md", "0,2"},      {"pw", "false"}, {"sr", "44100"},   {"ss", "16"},
      {"tp", "UDP"},      {"vn", "65537"}, {"vs", "105.1"},   {"am", App.get_name().c_str()},
      {"sf", "0x4"},      {"da", "true"},  {"sv", "false"},   {"sm", "false"},
  };
  const esp_err_t err = mdns_service_add(instance, "_raop", "_tcp", this->port_, txt, sizeof(txt) / sizeof(txt[0]));
  if (err != ESP_OK) {
    ESP_LOGD(TAG, "Not announced yet (%s)", esp_err_to_name(err));
    return false;
  }
  ESP_LOGI(TAG, "Announced as \"%s\"", this->name_.c_str());
  return true;
}

void AirplayMediaSource::loop() {
  const uint32_t now = millis();
  if (!this->advertised_ && network::is_connected() && now - this->last_advertise_try_ms_ > 2000) {
    this->last_advertise_try_ms_ = now;
    this->advertised_ = this->advertise_();
  }

  const bool active = this->server_.audio_active();
  const auto state = this->get_state();
  if (active && state == media_source::MediaSourceState::IDLE) {
    if (!this->pending_start_) {
      // ask the media player to switch to this source; it answers with play_uri()
      this->pending_start_ = true;
      this->pending_since_ms_ = now;
      this->request_play_uri_("airplay://current");
    } else if (now - this->pending_since_ms_ > 3000) {
      this->pending_start_ = false;  // no answer: ask again
    }
  } else if (!active && state != media_source::MediaSourceState::IDLE) {
    this->set_state_(media_source::MediaSourceState::IDLE);
  }

  const float volume = this->server_.take_volume();
  if (volume >= 0.0f && active)
    this->request_volume_(volume);
}

void AirplayMediaSource::dump_config() {
  ESP_LOGCONFIG(TAG,
                "AirPlay receiver:\n"
                "  Name: %s\n"
                "  Port: %u\n"
                "  Encrypted audio: %s",
                this->name_.c_str(), this->port_, this->crypto_ != nullptr ? "accepted" : "not accepted (no key)");
}

bool AirplayMediaSource::can_handle(const std::string &uri) const { return uri.starts_with(URI_PREFIX); }

bool AirplayMediaSource::play_uri(const std::string &uri) {
  if (!this->can_handle(uri) || !this->has_listener() || this->is_failed())
    return false;
  if (this->get_state() != media_source::MediaSourceState::IDLE)
    return false;
  this->pending_start_ = false;
  this->set_state_(media_source::MediaSourceState::PLAYING);
  return true;
}

void AirplayMediaSource::handle_command(media_source::MediaSourceCommand command) {
  switch (command) {
    case media_source::MediaSourceCommand::STOP:
    case media_source::MediaSourceCommand::PAUSE:
      // The media player may send a stop just before the play_uri() we asked for: ignore that one.
      if (this->pending_start_)
        break;
      // A phone cannot be told to pause from here, so the session is ended: the phone sees the
      // speaker go away and stops.
      this->server_.kick();
      if (this->get_state() != media_source::MediaSourceState::IDLE)
        this->set_state_(media_source::MediaSourceState::IDLE);
      break;
    default:
      break;
  }
}

}  // namespace esphome::airplay_source

#endif  // USE_ESP32
