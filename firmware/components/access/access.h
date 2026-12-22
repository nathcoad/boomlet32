#pragma once

#include "esphome/core/component.h"
#include "esphome/core/preferences.h"

#include <string>

namespace esphome::access {

class Access final : public Component {
 public:
  void setup() override;
  void dump_config() override;
  // Before Wi-Fi, so that the player's own network starts with this password.
  float get_setup_priority() const override { return setup_priority::WIFI + 10.0f; }

  void set_fixed_password(const std::string &password) { this->fixed_ = password; }
  void set_own_network(bool own_network) { this->own_network_ = own_network; }

  /// The password in force.
  const std::string &password() const { return this->password_; }
  /// Goes up each time the password changes, so that users of it can tell.
  uint32_t version() const { return this->version_; }
  /// False for a fixed password, which only a new build changes.
  bool can_change() const { return this->fixed_.empty(); }
  /// Store a new password. The player's own network takes it at the next start.
  bool set_password(const std::string &password);
  /// Forget everything stored on the player (Wi-Fi details, password, places in tracks, settings)
  /// and start again. Does not return.
  void factory_reset();

 protected:
  struct Stored {
    char password[36];
  };
  void apply_to_network_();

  std::string fixed_;
  std::string password_;
  bool own_network_{true};
  bool generated_now_{false};
  uint32_t version_{1};
  ESPPreferenceObject pref_;
};

}  // namespace esphome::access
