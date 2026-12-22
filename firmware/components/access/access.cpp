#include "access.h"

#ifdef USE_ESP32

#include "password_logic.h"

#include "esphome/core/application.h"
#include "esphome/core/defines.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"

#ifdef USE_WIFI
#include "esphome/components/wifi/wifi_component.h"
#endif

#include <cstring>
#include <esp_random.h>

namespace esphome::access {

static const char *const TAG = "access";

void Access::setup() {
  if (!this->fixed_.empty()) {
    this->password_ = this->fixed_;
  } else {
    this->pref_ = global_preferences->make_preference<Stored>(fnv1_hash("boomlet_access_v1"));
    Stored stored{};
    if (this->pref_.load(&stored)) {
      stored.password[sizeof(stored.password) - 1] = '\0';
      this->password_ = stored.password;
    }
    if (!password_ok(this->password_)) {
      // The radio is not running yet this early; esp_random then draws on the chip's hardware
      // noise source through the boot loader's seeding, which is what Espressif documents for it.
      uint8_t random_bytes[20];
      esp_fill_random(random_bytes, sizeof(random_bytes));
      this->password_ = make_password(random_bytes, sizeof(random_bytes));
      this->generated_now_ = true;
      Stored fresh{};
      strncpy(fresh.password, this->password_.c_str(), sizeof(fresh.password) - 1);
      this->pref_.save(&fresh);
      global_preferences->sync();
    }
  }
  this->apply_to_network_();
}

void Access::apply_to_network_() {
#if defined(USE_WIFI) && defined(USE_WIFI_AP)
  if (!this->own_network_ || wifi::global_wifi_component == nullptr || !wifi::global_wifi_component->has_ap())
    return;
  // WPA2 takes 8 to 63 characters; ours are 8 to 32.
  wifi::WiFiAP ap = wifi::global_wifi_component->get_ap();
  ap.set_password(this->password_);
  wifi::global_wifi_component->set_ap(ap);
#endif
}

void Access::dump_config() {
  // The password itself is never written to the log.
  ESP_LOGCONFIG(TAG,
                "Access:\n"
                "  Password: %s\n"
                "  Also for the player's own network: %s",
                !this->fixed_.empty() ? "fixed in this build"
                                      : (this->generated_now_ ? "made at this start" : "stored on the player"),
                YESNO(this->own_network_));
}

bool Access::set_password(const std::string &password) {
  if (!this->can_change() || !password_ok(password))
    return false;
  Stored stored{};
  strncpy(stored.password, password.c_str(), sizeof(stored.password) - 1);
  if (!this->pref_.save(&stored))
    return false;
  global_preferences->sync();
  this->password_ = password;
  this->version_++;
  ESP_LOGI(TAG, "Password changed");
  return true;
}

void Access::factory_reset() {
  ESP_LOGW(TAG, "Factory reset: forgetting everything stored on the player");
  global_preferences->reset();
  App.safe_reboot();
}

}  // namespace esphome::access

#endif  // USE_ESP32
