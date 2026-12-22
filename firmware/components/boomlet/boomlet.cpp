#include "boomlet.h"

#ifdef USE_ESP32

#include "esphome/components/sd_music/track_logic.h"
#include "esphome/core/application.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"

#include <cmath>
#include <esp_system.h>
#include <cstring>

namespace esphome::boomlet {

static const char *const TAG = "boomlet";

static constexpr uint32_t CARD_GONE_MS = 1500;       // a card not seen for this long has been taken out
static constexpr uint32_t CARD_PUSH_QUIET_MS = 3000;  // the slot switch also clicks as a card goes in
static constexpr uint32_t ONLINE_WAIT_MS = 30000;     // a card waits this long for the network after a start
static constexpr uint32_t RESUME_WAIT_MS = 6000;      // Music Assistant gets this long to carry on the old queue
static constexpr uint32_t REPORT_WAIT_MS = 15000;     // and this long to start a card that was reported
static constexpr uint32_t SKIP_INTERVAL_MS = 300;
static constexpr uint32_t VIEW_TIMEOUT_MS = 15000;    // the menu closes by itself
static constexpr uint32_t MESSAGE_MS = 2500;
static constexpr float VOLUME_STEP = 0.05f;
static constexpr uint32_t PLACE_SAVE_MS = 20000;      // how often the place in a track is noted while it plays
static constexpr size_t TITLE_CHARS = 16;             // what fits on the screen in the medium font
static constexpr uint32_t SCROLL_STEP_MS = 350;

// Menu lines by what they do. "USB speaker" is only there if the firmware has one.
static constexpr uint32_t RESET_HOLD_MS = 10000;
static constexpr int MENU_SLEEP = 0, MENU_USB = 1, MENU_INFO = 2, MENU_BACK = 3;
static const char *const MENU_LABELS[] = {"Sleep timer", "USB speaker", "Info", "Back"};
static constexpr int MENU_ROWS = 3;  // lines that fit on the screen
static constexpr uint32_t SLEEP_MINUTES[] = {0, 15, 30, 45, 60};
static constexpr int SLEEP_COUNT = 5;

// 0 means "not set" in the timestamps below, so a real time is never stored as 0.
static uint32_t now_nonzero() {
  const uint32_t now = millis();
  return now == 0 ? 1 : now;
}

// The card whose music was last started, kept across deep sleep and power-off so the same card
// carries on with Music Assistant's queue instead of starting over. (Places in microSD music are
// kept per card, see places.h.)
struct StartedCard {
  char uid[32];
};

// A long title moves along one letter at a time, resting at each end.
static std::string scrolled(const std::string &text, size_t width, uint32_t now) {
  if (text.size() <= width)
    return text;
  const uint32_t extra = static_cast<uint32_t>(text.size() - width);
  const uint32_t rest = 4;  // steps spent at each end
  const uint32_t step = (now / SCROLL_STEP_MS) % (extra + 2 * rest);
  const uint32_t start = step < rest ? 0 : (step - rest > extra ? extra : step - rest);
  return text.substr(start, width);
}

static std::string last_part(const std::string &path) {
  const size_t pos = path.find_last_of('/');
  return pos == std::string::npos ? path : path.substr(pos + 1);
}

static std::string parent_part(const std::string &path) {
  const size_t pos = path.find_last_of('/');
  if (pos == std::string::npos || pos == 0)
    return "";
  return last_part(path.substr(0, pos));
}

void Boomlet::setup() {
  this->started_pref_ = global_preferences->make_preference<StartedCard>(fnv1_hash("boomlet_started_card"));
  StartedCard stored{};
  if (this->started_pref_.load(&stored)) {
    stored.uid[sizeof(stored.uid) - 1] = 0;
    this->last_started_uid_ = stored.uid;
  }
  for (int i = 0; i < PLACE_SLOTS; i++) {
    this->place_prefs_[i] = global_preferences->make_preference<Place>(fnv1_hash("boomlet_place_v1") + i);
    Place place{};
    if (this->place_prefs_[i].load(&place)) {
      place.uid[sizeof(place.uid) - 1] = 0;
      this->places_.slot(i) = place;
    }
  }
  this->screen_active_ms_ = millis();
  this->screen_trigger_.trigger(true);
  // Only a real switch-on counts for the factory reset, not waking from sleep (which a press of
  // the same button does) and not a restart.
  this->reset_watch_ =
      this->access_ != nullptr && this->reset_button_ != nullptr && esp_reset_reason() == ESP_RST_POWERON;
}

void Boomlet::dump_config() {
  ESP_LOGCONFIG(TAG,
                "boomlet:\n"
                "  Music Assistant player: %s\n"
                "  microSD music: %s\n"
                "  Pause when the card is taken out: %s\n"
                "  Same card resumes: %s\n"
                "  Screen off after: %u s",
                YESNO(this->group_ != nullptr), YESNO(this->sd_ != nullptr), YESNO(this->pause_on_card_removed_),
                YESNO(this->resume_same_card_), static_cast<unsigned>(this->screen_timeout_ms_ / 1000));
}

bool Boomlet::playing_() const { return this->local_->state == media_player::MEDIA_PLAYER_STATE_PLAYING; }

media_player::MediaPlayer *Boomlet::target_() const {
  // Music Assistant is steered through the group player. Files and a phone's audio are this
  // player's own business: for a phone, pause and stop end its session.
  return this->source_ == Source::MUSIC_ASSISTANT && this->group_ != nullptr ? this->group_ : this->local_;
}

bool Boomlet::online_ready_() const { return this->online_ != nullptr && this->online_->state; }

void Boomlet::remember_started_(const std::string &uid) {
  if (uid == this->last_started_uid_)
    return;
  this->last_started_uid_ = uid;
  StartedCard stored{};
  strncpy(stored.uid, uid.c_str(), sizeof(stored.uid) - 1);
  this->started_pref_.save(&stored);
}

// Notes where the card's microSD music has got to, so that card can carry on there later, even
// after the power has been off. ESPHome writes saved values to flash about once a minute;
// write_now does it at once.
void Boomlet::save_place_(bool write_now) {
  if (this->sd_ == nullptr || this->source_ != Source::CARD_FILES || this->place_uid_.empty())
    return;
  sd_music::ResumePoint place;
  if (!this->sd_->resume_point(place))
    return;
  this->place_saved_ms_ = millis();
  const int had = this->places_.find(this->place_uid_);
  const bool same = had >= 0 && this->places_.slot(had).track == place.track &&
                    this->places_.slot(had).size == place.size && this->places_.slot(had).offset == place.offset;
  if (!same) {
    const int slot = this->places_.put(this->place_uid_, place.track, place.size, place.offset, place.elapsed_s);
    if (slot >= 0)
      this->place_prefs_[slot].save(&this->places_.slot(slot));
  }
  if (write_now)
    global_preferences->sync();
}

void Boomlet::forget_place_(const std::string &uid) {
  const int slot = this->places_.clear(uid);
  if (slot >= 0)
    this->place_prefs_[slot].save(&this->places_.slot(slot));
}

void Boomlet::command_(media_player::MediaPlayer *player, media_player::MediaPlayerCommand cmd) {
  if (player == nullptr)
    return;
  auto call = player->make_call();
  call.set_command(cmd);
  call.perform();
}

// ---------------------------------------------------------------- cards

void Boomlet::card_seen(const std::string &uid, const std::string &tag_id) {
  this->card_missed_ms_ = 0;
  if (this->card_in_ && uid == this->card_uid_)
    return;  // the same card, read again
  this->card_in_ = true;
  this->card_uid_ = uid;
  this->card_tag_id_ = tag_id.empty() ? uid : tag_id;
  this->card_in_ms_ = millis();
  this->card_anim_until_ms_ = millis() + 1500;
  this->wake_screen_();
  ESP_LOGI(TAG, "Card %s", uid.c_str());
  this->start_card_();
}

void Boomlet::card_missed() {
  if (this->card_in_ && this->card_missed_ms_ == 0)
    this->card_missed_ms_ = now_nonzero();
}

void Boomlet::card_gone_() {
  ESP_LOGI(TAG, "Card taken out");
  this->card_in_ = false;
  this->card_missed_ms_ = 0;
  this->card_pending_ = false;
  this->resume_check_ms_ = 0;
  this->card_uid_.clear();
  this->card_tag_id_.clear();
  if (!this->pause_on_card_removed_ || !this->playing_())
    return;
  this->command_(this->target_(), media_player::MEDIA_PLAYER_COMMAND_PAUSE);
}

void Boomlet::start_card_() {
  if (!this->allowed_) {
    // noticed, but started only when playback is allowed again and someone asks for it
    this->card_pending_ = true;
    this->card_pending_ms_ = 0;
    return;
  }
  this->card_pending_ = false;

  const bool has_folder = this->sd_ != nullptr && !this->sd_->folder_for_card(this->card_uid_).empty();
  if (!has_folder) {
    if (this->sd_ != nullptr)
      this->sd_->play_card(this->card_uid_);  // starts nothing; the web page shows it as the last card
    this->start_online_card_();
    return;
  }

  // Music on the microSD card. Whatever Music Assistant was playing makes way for it.
  if (this->source_ == Source::MUSIC_ASSISTANT && this->playing_() && this->group_ != nullptr)
    this->command_(this->group_, media_player::MEDIA_PLAYER_COMMAND_PAUSE);

  const bool resume = this->resume_same_card_ && this->source_ == Source::CARD_FILES &&
                      this->card_uid_ == this->last_started_uid_ &&
                      this->local_->state == media_player::MEDIA_PLAYER_STATE_PAUSED;
  // A card that was played before, whether or not other cards or the power switch came in
  // between, carries on at the place noted for it. sd_music starts the folder afresh if its
  // files have changed.
  sd_music::ResumePoint place;
  bool has_place = false;
  const int slot = this->resume_same_card_ ? this->places_.find(this->card_uid_) : -1;
  if (slot >= 0) {
    const Place &noted = this->places_.slot(slot);
    place.track = noted.track;
    place.size = noted.size;
    place.offset = noted.offset;
    place.elapsed_s = noted.elapsed_s;
    has_place = true;
  }
  if (resume) {
    this->command_(this->local_, media_player::MEDIA_PLAYER_COMMAND_PLAY);
  } else if (!this->sd_->play_card(this->card_uid_, has_place ? &place : nullptr)) {
    this->message_ = "No music in folder";
    this->message_until_ms_ = millis() + MESSAGE_MS;
    return;
  }
  this->source_ = Source::CARD_FILES;
  this->place_uid_ = this->card_uid_;
  this->remember_started_(this->card_uid_);
  this->local_started_ms_ = millis();
  this->files_idle_ms_ = 0;
  this->starting_until_ms_ = millis() + 5000;
}

void Boomlet::start_online_card_() {
  if (!this->online_ready_()) {
    // Just after power-on the network is not up yet, and a report sent now would be lost. The card
    // waits; loop() starts it if the network arrives in time, a press of play starts it later.
    this->card_pending_ = true;
    this->card_pending_ms_ = now_nonzero();
    this->message_ = "Waiting for Wi-Fi";
    this->message_until_ms_ = millis() + MESSAGE_MS;
    return;
  }
  if (this->source_ == Source::CARD_FILES && this->sd_ != nullptr) {
    this->save_place_(false);  // the card that was playing keeps its place
    this->sd_->stop();
    this->place_uid_.clear();
  } else if (this->source_ == Source::CARD_FILES || this->source_ == Source::AIRPLAY ||
             this->source_ == Source::USB) {
    this->command_(this->local_, media_player::MEDIA_PLAYER_COMMAND_STOP);
  }
  this->source_ = Source::MUSIC_ASSISTANT;
  this->starting_until_ms_ = millis() + 5000;

  // The card that was playing last carries on where it stopped: the server is asked to play on,
  // and only if nothing is playing a few seconds later is the card reported afresh.
  if (this->resume_same_card_ && this->group_ != nullptr && this->card_uid_ == this->last_started_uid_) {
    this->command_(this->group_, media_player::MEDIA_PLAYER_COMMAND_PLAY);
    this->resume_check_ms_ = now_nonzero();
    return;
  }
  this->remember_started_(this->card_uid_);
  this->report_check_ms_ = now_nonzero();
  this->online_card_trigger_.trigger(this->card_tag_id_);
}

void Boomlet::card_pushed() {
  this->wake_screen_();
  if (this->card_pending_ && this->card_in_) {
    this->start_card_();
    return;
  }
  // A push on a card that is playing skips to the next track. Not while the card is still going in.
  if (this->card_in_ && this->playing_() && millis() - this->card_in_ms_ > CARD_PUSH_QUIET_MS)
    this->skip_(1);
}

// ---------------------------------------------------------------- buttons and knob

void Boomlet::button(Button which, bool pressed) {
  this->wake_screen_();
  if (which == Button::KNOB) {
    if (pressed) {
      this->knob_down_ = true;
      this->knob_used_ = false;
      this->knob_down_ms_ = millis();
    } else if (this->knob_down_) {
      this->knob_down_ = false;
      if (!this->knob_used_)
        this->menu_press_();
    }
    return;
  }
  if (!pressed)
    return;
  if (this->view_ != View::PLAYER) {
    // any other button leaves the menu; stop does nothing more than that
    this->view_ = View::PLAYER;
    if (which == Button::STOP)
      return;
  }
  switch (which) {
    case Button::PLAY:
      this->play_pause_();
      break;
    case Button::STOP:
      this->stop_();
      break;
    case Button::PREVIOUS:
      this->skip_(-1);
      break;
    case Button::NEXT:
      this->skip_(1);
      break;
    default:
      break;
  }
}

void Boomlet::knob_turned(int dir) {
  this->wake_screen_();
  if (this->knob_down_)
    this->knob_used_ = true;
  if (this->view_ != View::PLAYER) {
    this->menu_turn_(dir);
  } else {
    this->volume_step_(dir);
  }
}

void Boomlet::play_pause_() {
  if (!this->allowed_) {
    this->message_ = "Asleep";
    this->message_until_ms_ = millis() + MESSAGE_MS;
    return;
  }
  if (this->card_in_ && (this->card_pending_ || this->source_ == Source::NONE)) {
    this->start_card_();
    return;
  }
  if (this->source_ == Source::USB) {
    // a computer cannot be told to pause from here: the button mutes and unmutes instead
    this->usb_mute_(!this->usb_muted_);
    this->message_ = this->usb_muted_ ? "Muted" : "Sound on";
    this->message_until_ms_ = millis() + MESSAGE_MS;
    return;
  }
  // Decided from what this player is doing, not from the group player's state: after the server
  // changes connection that state can say idle while music plays.
  auto *target = this->target_();
  if (this->playing_()) {
    this->command_(target, media_player::MEDIA_PLAYER_COMMAND_PAUSE);
  } else {
    this->starting_until_ms_ = millis() + 5000;
    this->command_(target, media_player::MEDIA_PLAYER_COMMAND_PLAY);
  }
}

void Boomlet::stop_() {
  if (this->source_ == Source::USB) {
    this->usb_mute_(true);  // as for play/pause: the computer goes on sending
    this->message_ = "Muted";
    this->message_until_ms_ = millis() + MESSAGE_MS;
    return;
  }
  if (this->source_ == Source::CARD_FILES && this->sd_ != nullptr) {
    this->sd_->stop();
    this->forget_place_(this->place_uid_);  // stop means: from the beginning next time
    this->place_uid_.clear();
  } else {
    auto *target = this->target_();
    this->command_(target, media_player::MEDIA_PLAYER_COMMAND_STOP);
  }
  this->source_ = Source::NONE;
  this->starting_until_ms_ = 0;
  this->resume_check_ms_ = 0;
  this->remember_started_("");  // the same card starts from the beginning next time
}

void Boomlet::skip_(int dir) {
  if (!this->allowed_ || millis() - this->last_skip_ms_ < SKIP_INTERVAL_MS)
    return;
  if (this->source_ == Source::USB) {
    this->message_ = "Skip on the device";  // a USB speaker cannot steer what plays into it
    this->message_until_ms_ = millis() + MESSAGE_MS;
    return;
  }
  if (this->source_ == Source::AIRPLAY) {
    this->message_ = "Skip on the phone";  // this receiver cannot steer the phone
    this->message_until_ms_ = millis() + MESSAGE_MS;
    return;
  }
  this->last_skip_ms_ = millis();
  this->skip_anim_dir_ = dir;
  this->skip_anim_until_ms_ = millis() + 1000;
  if (this->source_ == Source::CARD_FILES && this->sd_ != nullptr) {
    // sd_music knows the whole folder; the player's own list only holds the tracks still to come
    this->sd_->skip(dir);
    this->local_started_ms_ = millis();
    this->files_idle_ms_ = 0;
    return;
  }
  auto *target = this->target_();
  this->command_(target, dir > 0 ? media_player::MEDIA_PLAYER_COMMAND_NEXT
                                 : media_player::MEDIA_PLAYER_COMMAND_PREVIOUS);
}

void Boomlet::volume_step_(int dir) {
  if (dir > 0) {
    // stop at the limit, so the volume never jumps above it even briefly
    if (this->local_->volume + VOLUME_STEP - 0.005f < this->volume_limit_) {
      this->command_(this->local_, media_player::MEDIA_PLAYER_COMMAND_VOLUME_UP);
    } else {
      this->volume_limit_hit_ms_ = now_nonzero();
    }
  } else {
    this->command_(this->local_, media_player::MEDIA_PLAYER_COMMAND_VOLUME_DOWN);
  }
}

// ---------------------------------------------------------------- menu

int Boomlet::menu_count_() const { return this->usb_ != nullptr ? 4 : 3; }

int Boomlet::menu_action_(int index) const {
  if (this->usb_ != nullptr)
    return index;
  return index == 0 ? MENU_SLEEP : (index == 1 ? MENU_INFO : MENU_BACK);
}

void Boomlet::usb_mute_(bool mute) {
  this->usb_muted_ = mute;
  this->command_(this->local_, mute ? media_player::MEDIA_PLAYER_COMMAND_MUTE : media_player::MEDIA_PLAYER_COMMAND_UNMUTE);
}

void Boomlet::menu_press_() {
  this->view_active_ms_ = millis();
  switch (this->view_) {
    case View::PLAYER:
      this->view_ = View::MENU;
      this->menu_index_ = 0;
      break;
    case View::MENU:
      if (this->menu_action_(this->menu_index_) == MENU_USB) {
        // Takes over the USB socket until the next restart. Chosen again, it listens again after
        // a card or a phone took over.
        const bool was_on = this->usb_->enabled();
        this->message_ = this->usb_->enable() ? (was_on ? "USB speaker is on" : "USB speaker on") : "USB did not start";
        this->message_until_ms_ = millis() + MESSAGE_MS;
        this->view_ = View::PLAYER;
      } else if (this->menu_action_(this->menu_index_) == MENU_SLEEP) {
        this->view_ = View::SLEEP_TIMER;
        this->sleep_choice_ = 0;
        if (this->sleep_at_ms_ != 0) {
          // start from the choice nearest to the time that is left
          const uint32_t left_min = (this->sleep_at_ms_ - millis()) / 60000 + 1;
          for (int i = 1; i < SLEEP_COUNT; i++) {
            if (SLEEP_MINUTES[i] >= left_min) {
              this->sleep_choice_ = i;
              break;
            }
          }
        }
      } else if (this->menu_action_(this->menu_index_) == MENU_INFO) {
        this->view_ = View::INFO;
      } else {
        this->view_ = View::PLAYER;
      }
      break;
    case View::SLEEP_TIMER:
      this->set_sleep_timer_(SLEEP_MINUTES[this->sleep_choice_]);
      this->view_ = View::PLAYER;
      break;
    case View::INFO:
      this->view_ = View::PLAYER;
      this->info_page_ = 0;
      break;
  }
}

void Boomlet::menu_turn_(int dir) {
  this->view_active_ms_ = millis();
  if (this->view_ == View::INFO) {
    // a second page with the password, if the player has one of its own
    if (this->access_ != nullptr)
      this->info_page_ = 1 - this->info_page_;
  } else if (this->view_ == View::MENU) {
    this->menu_index_ = (this->menu_index_ + dir + this->menu_count_()) % this->menu_count_();
  } else if (this->view_ == View::SLEEP_TIMER) {
    this->sleep_choice_ = clamp(this->sleep_choice_ + dir, 0, SLEEP_COUNT - 1);
  }
}

void Boomlet::set_sleep_timer_(uint32_t minutes) {
  char text[24];
  if (minutes == 0) {
    this->sleep_at_ms_ = 0;
    snprintf(text, sizeof(text), "Sleep timer off");
  } else {
    this->sleep_at_ms_ = millis() + minutes * 60000;
    if (this->sleep_at_ms_ == 0)
      this->sleep_at_ms_ = 1;
    snprintf(text, sizeof(text), "Sleep in %u min", static_cast<unsigned>(minutes));
  }
  this->message_ = text;
  this->message_until_ms_ = millis() + MESSAGE_MS;
}

// ---------------------------------------------------------------- loop

void Boomlet::loop() {
  const uint32_t now = millis();

  // Factory reset: the button held without a break from switch-on for RESET_HOLD_MS.
  if (this->reset_watch_) {
    if (now > 1500 && !this->reset_button_->state) {
      this->reset_watch_ = false;
      this->message_until_ms_ = 0;
    } else if (now > RESET_HOLD_MS) {
      this->reset_watch_ = false;
      this->access_->factory_reset();
    } else if (now > 3000) {
      this->message_ = "Hold to reset " + std::to_string((RESET_HOLD_MS - now) / 1000 + 1);
      this->message_until_ms_ = now + 500;
      this->wake_screen_();
    }
  }
  const auto state = this->local_->state;
  const bool playing = state == media_player::MEDIA_PLAYER_STATE_PLAYING;

  // the card has not been seen for a while: it is out
  if (this->card_missed_ms_ != 0 && now - this->card_missed_ms_ > CARD_GONE_MS)
    this->card_gone_();

  // a card that was waiting for the network
  if (this->card_pending_ && this->card_pending_ms_ != 0 && this->card_in_ && this->allowed_) {
    if (this->online_ready_()) {
      this->start_card_();
    } else if (now - this->card_pending_ms_ > ONLINE_WAIT_MS) {
      this->card_pending_ms_ = 0;  // stays pending: a press of play tries again
      this->message_ = "No music for card";
      this->message_until_ms_ = now + MESSAGE_MS;
    }
  }

  // "play on" was sent for the same card and nothing came of it: report the card afresh
  if (this->resume_check_ms_ != 0 && now - this->resume_check_ms_ > RESUME_WAIT_MS) {
    this->resume_check_ms_ = 0;
    if (!playing && this->card_in_ && this->allowed_) {
      this->report_check_ms_ = now_nonzero();
      this->online_card_trigger_.trigger(this->card_tag_id_);
    }
  }
  // A card Home Assistant has no entry for starts nothing. If it still counted as started, putting
  // it in again would "resume", which plays on whatever the previous card left in the queue.
  if (this->report_check_ms_ != 0 && now - this->report_check_ms_ > REPORT_WAIT_MS) {
    this->report_check_ms_ = 0;
    if (!playing && this->source_ == Source::MUSIC_ASSISTANT) {
      ESP_LOGW(TAG, "Card %s started nothing; it will be reported again next time", this->last_started_uid_.c_str());
      this->remember_started_("");
    }
  }

  // Where is the music from? A phone says so itself. Files are only ever started here, so anything
  // else that plays came from Music Assistant. A folder that has finished leaves the player idle.
  const bool phone = this->airplay_ != nullptr && this->airplay_->is_streaming();
  const bool usb = this->usb_ != nullptr && this->usb_->is_playing();
  if (this->usb_muted_ && !usb) {
    this->usb_mute_(false);  // the mute was for the USB speaker only
  }
  if (phone && playing) {
    this->source_ = Source::AIRPLAY;
  } else if (this->source_ == Source::AIRPLAY) {
    this->source_ = Source::NONE;
  } else if (usb && playing) {
    this->source_ = Source::USB;
  } else if (this->source_ == Source::USB) {
    this->source_ = Source::NONE;
  } else if (this->source_ == Source::CARD_FILES) {
    if (state == media_player::MEDIA_PLAYER_STATE_IDLE && now - this->local_started_ms_ > 5000) {
      if (this->files_idle_ms_ == 0)
        this->files_idle_ms_ = now_nonzero();
      if (now - this->files_idle_ms_ > 3000) {
        // the folder has played to its end: its card starts from the beginning next time
        this->source_ = Source::NONE;
        this->forget_place_(this->place_uid_);
        this->place_uid_.clear();
        this->remember_started_("");
      }
    } else {
      this->files_idle_ms_ = 0;
    }
  } else if (playing) {
    // a folder started from the web page is the card's music too
    const bool files = this->sd_ != nullptr && this->sd_->track_status().valid;
    this->source_ = files ? Source::CARD_FILES : Source::MUSIC_ASSISTANT;
    if (files) {
      this->local_started_ms_ = now;
      this->place_uid_.clear();  // not started by a card: no card's place to note
    }
  }

  // The place in the microSD music is noted every so often while it plays, and written at once
  // when it stops playing (pause, card taken out, sleep timer), which is also what precedes sleep.
  const bool files_playing = playing && this->source_ == Source::CARD_FILES;
  if (files_playing && now - this->place_saved_ms_ > PLACE_SAVE_MS)
    this->save_place_(false);
  if (this->files_were_playing_ && !files_playing && state == media_player::MEDIA_PLAYER_STATE_PAUSED)
    this->save_place_(true);
  this->files_were_playing_ = files_playing;

  // not allowed: pause whatever started, wherever it was started from
  if (!this->allowed_ && playing && now - this->last_block_ms_ > 1000) {
    this->last_block_ms_ = now;
    this->command_(this->local_, media_player::MEDIA_PLAYER_COMMAND_PAUSE);
  }
  // the volume limit also caps what the server asks for
  if (this->local_->volume > this->volume_limit_ + 0.005f) {
    auto call = this->local_->make_call();
    call.set_volume(this->volume_limit_);
    call.perform();
  }

  // sleep timer
  if (this->sleep_at_ms_ != 0 && static_cast<int32_t>(now - this->sleep_at_ms_) >= 0) {
    this->sleep_at_ms_ = 0;
    if (playing) {
      auto *target = this->target_();
      this->command_(target, media_player::MEDIA_PLAYER_COMMAND_PAUSE);
    }
    this->message_ = "Goodnight";
    this->message_until_ms_ = now + MESSAGE_MS;
    this->wake_screen_();
  }

  // amplifier power: on while there is sound, off after a spell of silence
  if (playing || state == media_player::MEDIA_PLAYER_STATE_ANNOUNCING) {
    this->last_sound_ms_ = now;
    this->had_sound_ = true;
    this->wake_screen_();
  }
  if (this->amp_ != nullptr) {
    const bool want = this->had_sound_ && now - this->last_sound_ms_ < this->amp_timeout_ms_;
    if (want != this->amp_->state) {
      if (want) {
        this->amp_->turn_on();
      } else {
        this->amp_->turn_off();
      }
    }
  }

  // the menu closes by itself
  if (this->view_ != View::PLAYER && now - this->view_active_ms_ > VIEW_TIMEOUT_MS)
    this->view_ = View::PLAYER;

  // Deep sleep: nothing playing, nothing touched and no USB power for sleep_after. On USB power
  // there is nothing to save, and the player stays reachable for updates and uploads.
  const bool on_usb = this->charging_ != nullptr && this->charging_->state;
  // The time of the last activity can be a millisecond later than "now", which was read at the
  // top of this function: while music plays it is set afresh just above. Taken as an unsigned
  // difference that is 49 days of idleness, and the player went to sleep as soon as music started.
  const uint32_t idle_ms =
      static_cast<int32_t>(now - this->screen_active_ms_) < 0 ? 0 : now - this->screen_active_ms_;
  if (this->sleep_after_ms_ != 0 && !this->sleep_asked_ && !on_usb && idle_ms > this->sleep_after_ms_) {
    this->sleep_asked_ = true;
    ESP_LOGI(TAG, "Idle for %u s: going to sleep", static_cast<unsigned>(this->sleep_after_ms_ / 1000));
    this->sleep_trigger_.trigger();
  }

  // screen off after a while without activity
  const bool on = idle_ms < this->screen_timeout_ms_;
  if (on != this->screen_on_) {
    this->screen_on_ = on;
    this->screen_trigger_.trigger(on);
  }
}

// ---------------------------------------------------------------- screen (128 x 64, one colour)

void Boomlet::draw_top_line_(display::Display &it, uint32_t now) {
  const auto state = this->local_->state;
  if (!this->allowed_) {
    it.print(0, 0, this->font_medium_, "Asleep");
  } else if (state == media_player::MEDIA_PLAYER_STATE_PLAYING) {
    it.filled_triangle(0, 0, 0, 14, 12, 7);  // play arrow
    for (int i = 0; i < 3; i++) {            // bouncing bars
      const int h = 3 + static_cast<int>(5.5f * (1.0f + sinf(now / 180.0f + i * 2.1f)));  // 3..14 px
      it.filled_rectangle(20 + i * 6, 15 - h, 4, h);
    }
  } else if (state == media_player::MEDIA_PLAYER_STATE_PAUSED) {
    it.filled_rectangle(0, 0, 4, 15);
    it.filled_rectangle(8, 0, 4, 15);
  } else if (state != media_player::MEDIA_PLAYER_STATE_ANNOUNCING && now < this->starting_until_ms_) {
    // asked to play; the music needs a moment: hollow arrow and running dots
    it.triangle(0, 0, 0, 14, 12, 7);
    const int n = 1 + (now / 300) % 3;
    for (int i = 0; i < n; i++)
      it.filled_rectangle(20 + i * 7, 6, 4, 4);
  } else {
    it.print(0, 0, this->font_medium_, "Ready");
  }

  // battery: outline with a fill, a bolt-ish mark while charging
  if (this->battery_ != nullptr && this->battery_->has_state() && !std::isnan(this->battery_->state)) {
    const float level = clamp(this->battery_->state, 0.0f, 100.0f);
    it.rectangle(56, 3, 18, 9);
    it.filled_rectangle(74, 5, 2, 5);
    it.filled_rectangle(58, 5, static_cast<int>(level * 14.0f / 100.0f + 0.5f), 5);
    if (this->charging_ != nullptr && this->charging_->state)
      it.print(79, 2, this->font_small_, "+");
  }

  if (this->volume_limit_hit_ms_ != 0 && now - this->volume_limit_hit_ms_ < 1500) {
    it.print(128, 2, this->font_small_, display::TextAlign::TOP_RIGHT, "Max");
  } else {
    it.printf(128, 2, this->font_small_, display::TextAlign::TOP_RIGHT, "%.0f%%", this->local_->volume * 100.0f);
  }
}

bool Boomlet::draw_animation_(display::Display &it, uint32_t now) {
  // card read: rings spreading from a card for 1.5 s
  if (now < this->card_anim_until_ms_) {
    const float t = 1.0f - (this->card_anim_until_ms_ - now) / 1500.0f;  // 0..1
    it.fill(display::COLOR_OFF);
    it.filled_rectangle(56, 26, 16, 12);
    it.rectangle(54, 24, 20, 16);
    for (int k = 0; k < 3; k++) {
      const int r = static_cast<int>(fmodf(t * 36.0f + k * 12.0f, 36.0f)) + 12;
      it.circle(64, 32, r);
    }
    return true;
  }

  // play / pause: a big symbol pops up with rings, so a small child sees the press worked
  const bool playing_now = this->playing_();
  if (playing_now != this->was_playing_) {
    this->was_playing_ = playing_now;
    this->pp_play_ = playing_now;
    // a track change may stop and start the music: the skip symbol already said what happened
    const bool skipping = this->skip_anim_until_ms_ != 0 && now < this->skip_anim_until_ms_ + 2500;
    this->pp_until_ms_ = skipping ? 0 : now + 1200;
  }
  // next / previous: two big arrows and a bar slide across for 1 s
  if (now < this->skip_anim_until_ms_) {
    const float t = 1.0f - (this->skip_anim_until_ms_ - now) / 1000.0f;
    const int d = this->skip_anim_dir_;
    const int cx = 64 + d * static_cast<int>(t * 24.0f - 12.0f);
    it.fill(display::COLOR_OFF);
    it.filled_triangle(cx - d * 22, 14, cx - d * 22, 50, cx - d * 2, 32);
    it.filled_triangle(cx - d * 2, 14, cx - d * 2, 50, cx + d * 18, 32);
    it.filled_rectangle(d > 0 ? cx + 20 : cx - 25, 14, 5, 37);
    return true;
  }
  if (now < this->pp_until_ms_) {
    const float t = 1.0f - (this->pp_until_ms_ - now) / 1200.0f;
    const float k = t < 0.2f ? 0.5f + 2.5f * t : 1.0f;  // pops from half size to full
    it.fill(display::COLOR_OFF);
    if (this->pp_play_) {
      it.filled_triangle(64 - static_cast<int>(13 * k), 32 - static_cast<int>(18 * k), 64 - static_cast<int>(13 * k),
                         32 + static_cast<int>(18 * k), 64 + static_cast<int>(17 * k), 32);
    } else {
      it.filled_rectangle(64 - static_cast<int>(15 * k), 32 - static_cast<int>(17 * k), static_cast<int>(11 * k),
                          static_cast<int>(34 * k));
      it.filled_rectangle(64 + static_cast<int>(4 * k), 32 - static_cast<int>(17 * k), static_cast<int>(11 * k),
                          static_cast<int>(34 * k));
    }
    for (int j = 0; j < 2; j++) {
      const int r = 28 + static_cast<int>(fmodf(t * 40.0f + j * 20.0f, 40.0f));
      it.circle(64, 32, r);
    }
    return true;
  }
  return false;
}

void Boomlet::draw_menu_(display::Display &it) {
  if (this->view_ == View::MENU) {
    // three lines fit; with four the list moves so the chosen line stays in view
    const int count = this->menu_count_();
    const int first = clamp(this->menu_index_ - 1, 0, count - MENU_ROWS);
    for (int row = 0; row < MENU_ROWS; row++) {
      const int i = first + row;
      const int y = 4 + row * 20;
      const char *label = MENU_LABELS[this->menu_action_(i)];
      if (i == this->menu_index_) {
        it.filled_rectangle(0, y - 2, 128, 19);
        it.print(6, y, this->font_medium_, display::COLOR_OFF, label, display::COLOR_ON);
      } else {
        it.print(6, y, this->font_medium_, label);
      }
    }
    return;
  }
  // sleep timer: the chosen time, large, with marks for the five choices
  it.print(64, 2, this->font_small_, display::TextAlign::TOP_CENTER, "Sleep timer");
  const uint32_t minutes = SLEEP_MINUTES[this->sleep_choice_];
  if (minutes == 0) {
    it.print(64, 24, this->font_medium_, display::TextAlign::TOP_CENTER, "Off");
  } else {
    it.printf(64, 24, this->font_medium_, display::TextAlign::TOP_CENTER, "%u min", static_cast<unsigned>(minutes));
  }
  for (int i = 0; i < SLEEP_COUNT; i++) {
    const int x = 24 + i * 20;
    if (i == this->sleep_choice_) {
      it.filled_rectangle(x - 4, 52, 8, 8);
    } else {
      it.rectangle(x - 2, 54, 4, 4);
    }
  }
}

void Boomlet::draw_info_(display::Display &it) {
  if (this->info_page_ == 1 && this->access_ != nullptr) {
    it.print(0, 0, this->font_small_, "Password (web page");
    it.print(0, 13, this->font_small_, "and own Wi-Fi):");
    it.print(64, 28, this->font_medium_, display::TextAlign::TOP_CENTER, this->access_->password().c_str());
    it.printf(0, 52, this->font_small_, "%s", App.get_name().c_str());
    return;
  }
  if (this->battery_ != nullptr && this->battery_->has_state() && !std::isnan(this->battery_->state)) {
    const bool charging = this->charging_ != nullptr && this->charging_->state;
    it.printf(0, 0, this->font_small_, "Battery %.0f%%%s", this->battery_->state, charging ? " charging" : "");
  } else {
    it.print(0, 0, this->font_small_, "Battery -");
  }
  const std::string ip = this->ip_ != nullptr ? this->ip_->state : "";
  it.printf(0, 13, this->font_small_, "%s", ip.empty() ? "No Wi-Fi" : ip.c_str());
  it.printf(0, 26, this->font_small_, "Music server %s", this->online_ready_() ? "yes" : "no");
  it.printf(0, 39, this->font_small_, "Memory card %s",
            this->sd_ != nullptr && this->sd_->is_mounted() ? "yes" : "no");
  if (this->sleep_at_ms_ != 0) {
    it.printf(0, 52, this->font_small_, "Sleep in %u min",
              static_cast<unsigned>((this->sleep_at_ms_ - millis()) / 60000 + 1));
  }
}

void Boomlet::draw(display::Display &it) {
  const uint32_t now = millis();
  it.fill(display::COLOR_OFF);

  if (this->view_ == View::MENU || this->view_ == View::SLEEP_TIMER) {
    this->draw_menu_(it);
    return;
  }
  if (this->view_ == View::INFO) {
    this->draw_info_(it);
    return;
  }
  if (this->draw_animation_(it, now))
    return;

  this->draw_top_line_(it, now);

  if (now < this->message_until_ms_) {
    it.print(64, 30, this->font_medium_, display::TextAlign::TOP_CENTER, this->message_.c_str());
    return;
  }

  std::string line1, title, line3;
  bool show_bar = false;
  float bar = -1.0f;  // 0 to 1 when the source says itself how far the track is
  if (this->source_ == Source::CARD_FILES && this->sd_ != nullptr) {
    const std::string folder = this->sd_->now_folder();
    const sd_music::TrackStatus track = this->sd_->track_status();
    if (track.valid) {
      // folder above, track name in the middle, "3/12  1:05" below
      line1 = last_part(folder);
      title = sd_music::track_title(track.name);
      char text[32];
      snprintf(text, sizeof(text), "%u/%u  %u:%02u", static_cast<unsigned>(track.index + 1),
               static_cast<unsigned>(track.count), static_cast<unsigned>(track.elapsed_s / 60),
               static_cast<unsigned>(track.elapsed_s % 60));
      line3 = text;
      show_bar = true;
      bar = track.fraction;
    } else {
      title = last_part(folder);
      line3 = parent_part(folder);
    }
  } else if (this->source_ == Source::AIRPLAY && this->airplay_ != nullptr) {
    const auto meta = this->airplay_->metadata();
    line1 = meta.artist;
    title = meta.title.empty() ? "AirPlay" : meta.title;
    line3 = meta.album;
  } else if (this->source_ == Source::USB) {
    title = "USB speaker";
    line3 = this->usb_muted_ ? "Muted" : "";
  } else if (this->source_ == Source::MUSIC_ASSISTANT) {
    if (this->artist_ != nullptr)
      line1 = this->artist_->state;
    if (this->title_ != nullptr)
      title = this->title_->state;
    if (this->album_ != nullptr)
      line3 = this->album_->state;
    show_bar = true;
  }
  if (title.empty())
    title = this->card_in_ ? "Press play" : "Put a card in";

  it.print(0, 18, this->font_small_, line1.substr(0, 21).c_str());
  it.print(0, 31, this->font_medium_, scrolled(title, TITLE_CHARS, now).c_str());
  it.print(0, 47, this->font_small_, line3.substr(0, 21).c_str());
  if (this->sleep_at_ms_ != 0) {
    it.printf(128, 18, this->font_small_, display::TextAlign::TOP_RIGHT, "zz %u",
              static_cast<unsigned>((this->sleep_at_ms_ - now) / 60000 + 1));
  }

  if (show_bar && (bar >= 0.0f || (this->progress_ != nullptr && this->duration_ != nullptr))) {
    int width = 0;
    if (bar >= 0.0f) {
      width = clamp(static_cast<int>(bar * 126.0f), 0, 126);
    } else {
      const float duration = this->duration_->state;
      const float progress = this->progress_->state;
      if (!std::isnan(duration) && duration > 0 && !std::isnan(progress))
        width = clamp(static_cast<int>(progress * 126.0f / duration), 0, 126);
    }
    it.rectangle(0, 61, 128, 3);
    it.filled_rectangle(1, 62, width, 1);
  }
}

}  // namespace esphome::boomlet

#endif  // USE_ESP32
