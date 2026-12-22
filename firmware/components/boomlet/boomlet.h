#pragma once

#include "esphome/core/defines.h"

#ifdef USE_ESP32

#include "esphome/components/access/access.h"
#include "esphome/components/airplay/airplay_media_source.h"
#include "esphome/components/binary_sensor/binary_sensor.h"
#include "esphome/components/display/display.h"
#include "esphome/components/media_player/media_player.h"
#include "esphome/components/sd_music/sd_music.h"
#include "esphome/components/sensor/sensor.h"
#include "esphome/components/switch/switch.h"
#include "esphome/components/text_sensor/text_sensor.h"
#include "esphome/components/usb_audio/usb_audio_media_source.h"
#include "esphome/core/automation.h"
#include "esphome/core/component.h"
#include "esphome/core/preferences.h"

#include "places.h"

#include <string>

namespace esphome::boomlet {

enum class Button : uint8_t { PLAY, STOP, PREVIOUS, NEXT, KNOB };

/// Where the music that is playing, or was last started, comes from.
enum class Source : uint8_t { NONE, CARD_FILES, MUSIC_ASSISTANT, AIRPLAY, USB };

/// What the screen is showing besides the normal player view.
enum class View : uint8_t { PLAYER, MENU, SLEEP_TIMER, INFO };

/// The boomlet32 player's behaviour. Everything here runs in the main loop.
class Boomlet final : public Component {
 public:
  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::LATE; }

  // --- wiring, set from the configuration ---
  void set_local_player(media_player::MediaPlayer *p) { this->local_ = p; }
  void set_group_player(media_player::MediaPlayer *p) { this->group_ = p; }
  void set_sd_music(sd_music::SDMusic *sd) { this->sd_ = sd; }
  void set_airplay(airplay_source::AirplayMediaSource *a) { this->airplay_ = a; }
  void set_usb_audio(usb_audio::UsbAudioMediaSource *u) { this->usb_ = u; }
  void set_access(access::Access *a) { this->access_ = a; }
  void set_reset_button(binary_sensor::BinarySensor *b) { this->reset_button_ = b; }
  void set_online(binary_sensor::BinarySensor *b) { this->online_ = b; }
  void set_title(text_sensor::TextSensor *t) { this->title_ = t; }
  void set_artist(text_sensor::TextSensor *t) { this->artist_ = t; }
  void set_album(text_sensor::TextSensor *t) { this->album_ = t; }
  void set_progress(sensor::Sensor *s) { this->progress_ = s; }
  void set_duration(sensor::Sensor *s) { this->duration_ = s; }
  void set_battery(sensor::Sensor *s) { this->battery_ = s; }
  void set_charging(binary_sensor::BinarySensor *b) { this->charging_ = b; }
  void set_ip_address(text_sensor::TextSensor *t) { this->ip_ = t; }
  void set_amp_switch(switch_::Switch *s) { this->amp_ = s; }
  void set_font_small(display::BaseFont *f) { this->font_small_ = f; }
  void set_font_medium(display::BaseFont *f) { this->font_medium_ = f; }
  void set_screen_timeout(uint32_t ms) { this->screen_timeout_ms_ = ms; }
  void set_amp_timeout(uint32_t ms) { this->amp_timeout_ms_ = ms; }
  void set_sleep_after(uint32_t ms) { this->sleep_after_ms_ = ms; }
  void set_pause_on_card_removed(bool v) { this->pause_on_card_removed_ = v; }
  void set_resume_same_card(bool v) { this->resume_same_card_ = v; }
  Trigger<std::string> *get_online_card_trigger() { return &this->online_card_trigger_; }
  Trigger<bool> *get_screen_trigger() { return &this->screen_trigger_; }
  Trigger<> *get_sleep_trigger() { return &this->sleep_trigger_; }

  // --- events from the hardware ---
  /// The reader sees a card. Call on every successful read, not only the first.
  /// @param uid the card's serial number as the reader gives it
  /// @param tag_id what Home Assistant should be told; pass uid if the card carries no id of its own
  void card_seen(const std::string &uid, const std::string &tag_id);
  /// The reader no longer sees the card. It counts as gone 1.5 s later unless it is seen again.
  void card_missed();
  /// The switch at the bottom of the card slot closed.
  void card_pushed();
  void button(Button which, bool pressed);
  /// One click of the knob. @param dir 1 clockwise, -1 anticlockwise
  void knob_turned(int dir);

  // --- settings, normally from Home Assistant entities ---
  /// Highest volume the knob or the server may set, 0.1 to 1.0.
  void set_volume_limit(float limit) { this->volume_limit_ = limit; }
  /// False keeps the player quiet: cards and buttons start nothing and anything playing is paused.
  void set_playback_allowed(bool allowed) { this->allowed_ = allowed; }

  /// Draw the screen. Call from the display's lambda.
  void draw(display::Display &it);

  bool card_present() const { return this->card_in_; }
  Source source() const { return this->source_; }

 protected:
  bool playing_() const;
  bool online_ready_() const;
  /// The player that play, pause, stop and skip go to for the music that is playing.
  media_player::MediaPlayer *target_() const;
  void wake_screen_() { this->screen_active_ms_ = millis(); }
  void command_(media_player::MediaPlayer *player, media_player::MediaPlayerCommand cmd);
  void start_card_();
  void start_online_card_();
  void card_gone_();
  void play_pause_();
  void stop_();
  void skip_(int dir);
  void volume_step_(int dir);
  void menu_turn_(int dir);
  void menu_press_();
  int menu_count_() const;
  /// What the menu line at index does: 0 sleep timer, 1 USB speaker, 2 info, 3 back.
  int menu_action_(int index) const;
  void usb_mute_(bool mute);
  void set_sleep_timer_(uint32_t minutes);
  void remember_started_(const std::string &uid);
  void save_place_(bool write_now);
  void forget_place_(const std::string &uid);
  void draw_top_line_(display::Display &it, uint32_t now);
  void draw_menu_(display::Display &it);
  void draw_info_(display::Display &it);
  bool draw_animation_(display::Display &it, uint32_t now);

  media_player::MediaPlayer *local_{nullptr};
  media_player::MediaPlayer *group_{nullptr};
  sd_music::SDMusic *sd_{nullptr};
  airplay_source::AirplayMediaSource *airplay_{nullptr};
  usb_audio::UsbAudioMediaSource *usb_{nullptr};
  access::Access *access_{nullptr};
  binary_sensor::BinarySensor *reset_button_{nullptr};
  bool reset_watch_{false};  // the reset button has been down since the power came on
  int info_page_{0};
  bool usb_muted_{false};  // play/pause muted the USB speaker; undone when USB stops being the source
  binary_sensor::BinarySensor *online_{nullptr};
  binary_sensor::BinarySensor *charging_{nullptr};
  text_sensor::TextSensor *title_{nullptr};
  text_sensor::TextSensor *artist_{nullptr};
  text_sensor::TextSensor *album_{nullptr};
  text_sensor::TextSensor *ip_{nullptr};
  sensor::Sensor *progress_{nullptr};
  sensor::Sensor *duration_{nullptr};
  sensor::Sensor *battery_{nullptr};
  switch_::Switch *amp_{nullptr};
  display::BaseFont *font_small_{nullptr};
  display::BaseFont *font_medium_{nullptr};
  Trigger<std::string> online_card_trigger_;
  Trigger<bool> screen_trigger_;
  Trigger<> sleep_trigger_;
  ESPPreferenceObject started_pref_;

  uint32_t screen_timeout_ms_{120000};
  uint32_t amp_timeout_ms_{30000};
  uint32_t sleep_after_ms_{0};  // 0 = never go to deep sleep
  bool sleep_asked_{false};
  bool pause_on_card_removed_{true};
  bool resume_same_card_{true};
  float volume_limit_{1.0f};
  bool allowed_{true};

  Source source_{Source::NONE};
  View view_{View::PLAYER};
  int menu_index_{0};
  int sleep_choice_{0};
  uint32_t view_active_ms_{0};

  // the card in the slot
  bool card_in_{false};
  std::string card_uid_;
  std::string card_tag_id_;
  uint32_t card_in_ms_{0};
  uint32_t card_missed_ms_{0};  // 0 = the reader sees it
  bool card_pending_{false};    // in the slot but not started yet (not allowed, or nothing reachable)
  uint32_t card_pending_ms_{0};
  std::string last_started_uid_;  // the card whose music was last started, for resuming

  // waiting for Music Assistant to answer a "play" for the same card, before reporting it afresh
  uint32_t resume_check_ms_{0};
  // a card was reported to Home Assistant: if no music follows by this time it does not count as started
  uint32_t report_check_ms_{0};

  // knob
  bool knob_down_{false};
  bool knob_used_{false};  // turned while held: the release is not a click
  uint32_t knob_down_ms_{0};

  // screen
  bool screen_on_{true};
  uint32_t screen_active_ms_{0};
  uint32_t card_anim_until_ms_{0};
  uint32_t skip_anim_until_ms_{0};
  int skip_anim_dir_{1};
  uint32_t starting_until_ms_{0};
  uint32_t volume_limit_hit_ms_{0};
  uint32_t message_until_ms_{0};
  std::string message_;
  bool was_playing_{false};
  bool pp_play_{false};
  uint32_t pp_until_ms_{0};

  uint32_t last_skip_ms_{0};
  uint32_t last_block_ms_{0};
  uint32_t last_sound_ms_{0};
  bool had_sound_{false};
  uint32_t files_idle_ms_{0};  // when the card-files player was first seen idle, 0 = it is not
  uint32_t sleep_at_ms_{0};  // 0 = no sleep timer
  uint32_t local_started_ms_{0};

  // Each card's place in its microSD music, kept across power-off. One stored value per slot,
  // so noting a place writes only that card's slot.
  static constexpr int PLACE_SLOTS = 8;
  Places<PLACE_SLOTS> places_;
  ESPPreferenceObject place_prefs_[PLACE_SLOTS];
  std::string place_uid_;  // the card whose folder is playing; "" if the folder was not started by a card
  uint32_t place_saved_ms_{0};
  bool files_were_playing_{false};
};

}  // namespace esphome::boomlet

#endif  // USE_ESP32
