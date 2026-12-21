#pragma once

// Each card's place in its music, for carrying on later. Nothing from ESP-IDF or ESPHome is used
// here, so tools/sd-music-test runs it on a computer.

#include <cstdint>
#include <cstring>
#include <string>

namespace esphome::boomlet {

/// One card's place. Stored in flash as it is, so its layout must not change without a new
/// name for the stored values (see Boomlet::setup).
struct Place {
  char uid[32];        ///< the card, "" for an empty slot
  uint32_t stamp;      ///< larger = used more recently
  uint32_t size;       ///< file size of the track, to notice changed files
  uint32_t offset;     ///< byte to carry on from
  uint32_t elapsed_s;  ///< time into the track at that byte
  uint16_t track;      ///< index of the track in its folder
  uint16_t spare;
};

/// A small table of places. When it is full, the card that was used longest ago makes way.
template<int N> class Places {
 public:
  static constexpr int SIZE = N;

  /// The slot holding this card's place, or -1.
  int find(const std::string &uid) const {
    if (uid.empty())
      return -1;
    for (int i = 0; i < N; i++) {
      if (uid == this->slots_[i].uid)
        return i;
    }
    return -1;
  }

  /// Note a card's place. @return the slot written, which the caller saves; -1 if uid is unusable
  int put(const std::string &uid, uint16_t track, uint32_t size, uint32_t offset, uint32_t elapsed_s) {
    if (uid.empty() || uid.size() >= sizeof(Place::uid))
      return -1;
    int slot = this->find(uid);
    if (slot < 0) {
      slot = 0;
      for (int i = 0; i < N; i++) {
        if (this->slots_[i].uid[0] == 0) {
          slot = i;
          break;
        }
        if (this->slots_[i].stamp < this->slots_[slot].stamp)
          slot = i;
      }
    }
    Place &place = this->slots_[slot];
    memset(&place, 0, sizeof(place));
    strncpy(place.uid, uid.c_str(), sizeof(place.uid) - 1);
    place.stamp = this->newest_() + 1;
    place.track = track;
    place.size = size;
    place.offset = offset;
    place.elapsed_s = elapsed_s;
    return slot;
  }

  /// Forget a card's place. @return the slot emptied, which the caller saves; -1 if it had none
  int clear(const std::string &uid) {
    const int slot = this->find(uid);
    if (slot >= 0)
      memset(&this->slots_[slot], 0, sizeof(Place));
    return slot;
  }

  Place &slot(int i) { return this->slots_[i]; }
  const Place &slot(int i) const { return this->slots_[i]; }

 protected:
  uint32_t newest_() const {
    uint32_t newest = 0;
    for (int i = 0; i < N; i++) {
      if (this->slots_[i].uid[0] != 0 && this->slots_[i].stamp > newest)
        newest = this->slots_[i].stamp;
    }
    return newest;
  }

  Place slots_[N]{};
};

}  // namespace esphome::boomlet
