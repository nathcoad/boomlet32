// Checks components/sd_music/track_logic.h and web_auth.h and components/boomlet/places.h on a computer. Run it through test_track_logic.py.
//
//   track_logic_main            the built-in checks
//   track_logic_main FILE.mp3   also: starting inside a real MP3 file lands on a real frame

#include "password_logic.h"
#include "places.h"
#include "track_logic.h"
#include "web_auth.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <vector>

using namespace esphome::sd_music;

static int failures = 0;

#define CHECK(what) \
  do { \
    if (!(what)) { \
      printf("FAIL line %d: %s\n", __LINE__, #what); \
      failures++; \
    } \
  } while (0)

static bool near(double a, double b, double tolerance) { return a > b - tolerance && a < b + tolerance; }

// A pretend player: it reads ahead until `buffer` bytes are waiting, and plays `rate` bytes a second.
struct Pretend {
  uint32_t size, rate, buffer;
  uint32_t from{0};
  double decoded{0};  // true position
  Feed feed{};

  Pretend(uint32_t size, uint32_t rate, uint32_t buffer) : size(size), rate(rate), buffer(buffer) {}

  void start(uint32_t at) {
    from = at;
    decoded = at;
    feed = Feed();
    feed.size = size;
    feed.from = at;
    feed.sent = at;
    feed.buffer = buffer;
  }
  // one step of dt ms; returns false when the track has finished
  bool step(uint32_t dt, bool playing) {
    if (playing) {
      decoded += rate * dt / 1000.0;
      if (decoded > feed.sent)
        decoded = feed.sent;
      feed.play_ms += dt;
    }
    uint32_t want = static_cast<uint32_t>(decoded) + buffer;
    if (want > size)
      want = size;
    if (want > feed.sent)
      feed.sent = want;  // the card is far faster than the music
    if (feed.sent >= size && !feed.eof) {
      feed.eof = true;
      feed.eof_play_ms = feed.play_ms;
    }
    return decoded < size;
  }
};

static void check_position() {
  // 4 MB at 128 kbit/s with the player's 224 kB in hand: the estimate stays within a second of
  // the truth from the first byte to the last, and the place to carry on is 5 s before it.
  Pretend p{4000000, 16000, 224000};
  p.start(0);
  double worst = 0;
  while (p.step(100, true)) {
    const double error = (static_cast<double>(played_bytes(p.feed)) - p.decoded) / p.rate;
    if (error > worst)
      worst = error;
    if (-error > worst)
      worst = -error;
    if (p.feed.play_ms == 120000) {
      const Resume r = resume_point(p.feed, 0, true);
      CHECK(near(r.offset, p.decoded - 5 * 16000, 16000));
      CHECK(near(r.elapsed_ms, 115000, 1000));
      CHECK(resume_point(p.feed, 0, false).offset == 0);  // a format that cannot start inside
    }
  }
  printf("  whole file: worst error %.2f s\n", worst);
  CHECK(worst < 1.0);
  CHECK(played_bytes(p.feed) == p.size || near(played_bytes(p.feed), p.size, 16000));

  // A quieter rate (64 kbit/s): the rate is measured, not assumed.
  Pretend q{2000000, 8000, 224000};
  q.start(0);
  worst = 0;
  while (q.step(100, true)) {
    const double error = (static_cast<double>(played_bytes(q.feed)) - q.decoded) / q.rate;
    if (error > worst)
      worst = error;
    if (-error > worst)
      worst = -error;
  }
  printf("  64 kbit/s file: worst error %.2f s\n", worst);
  CHECK(worst < 1.5);

  // Paused: the clock and the estimate both stand still.
  Pretend r{4000000, 16000, 224000};
  r.start(0);
  for (int i = 0; i < 300; i++)
    r.step(100, true);
  const uint32_t before = played_bytes(r.feed);
  for (int i = 0; i < 600; i++)
    r.step(100, false);
  CHECK(played_bytes(r.feed) == before);

  // Stopped in the first ten seconds: the track starts again from its beginning.
  Pretend s{4000000, 16000, 224000};
  s.start(0);
  for (int i = 0; i < 80; i++)
    s.step(100, true);
  CHECK(resume_point(s.feed, 0, true).offset == 0);

  // Carried on at 1 MB, stopped again 2 s later: the same place, not further back each time.
  Pretend t{4000000, 16000, 224000};
  t.start(1000000);
  for (int i = 0; i < 20; i++)
    t.step(100, true);
  Resume again = resume_point(t.feed, 60000, true);
  CHECK(again.offset == 1000000);
  CHECK(again.elapsed_ms == 60000);
  // ... and a minute later it has moved on, with the time counted from where it carried on
  for (int i = 0; i < 600; i++)
    t.step(100, true);
  again = resume_point(t.feed, 60000, true);
  CHECK(near(again.offset, t.decoded - 5 * 16000, 16000));
  CHECK(near(again.elapsed_ms, 60000 + 62000 - 5000, 1000));

  // A file smaller than the buffer is read in one go; nothing is known but the clock.
  Pretend u{100000, 16000, 224000};
  u.start(0);
  u.step(100, true);
  CHECK(u.feed.eof);
  CHECK(played_bytes(u.feed) <= 1600 + 16000);
  for (int i = 0; i < 30; i++)
    u.step(100, true);
  CHECK(near(played_bytes(u.feed), u.decoded, 16000));
  CHECK(played_fraction(u.feed) <= 1.0f);
}

static std::vector<uint8_t> frame(uint8_t b1, uint8_t b2, uint8_t fill) {
  const uint8_t header[4] = {0xFF, b1, b2, 0x00};
  std::vector<uint8_t> out(mp3_frame_length(header), fill);
  out[0] = 0xFF;
  out[1] = b1;
  out[2] = b2;
  out[3] = 0x00;
  return out;
}

static void check_mp3() {
  // MPEG 1 layer III, 128 kbit/s, 44.1 kHz: 417 bytes, 418 with padding
  const uint8_t plain[4] = {0xFF, 0xFB, 0x90, 0x00};
  const uint8_t padded[4] = {0xFF, 0xFB, 0x92, 0x00};
  CHECK(mp3_frame_length(plain) == 417);
  CHECK(mp3_frame_length(padded) == 418);
  // MPEG 2 layer III, 64 kbit/s, 22.05 kHz: 208 bytes
  const uint8_t v2[4] = {0xFF, 0xF3, 0x80, 0x00};
  CHECK(mp3_frame_length(v2) == 208);
  // not headers: layer I, a bit rate that does not exist, a sample rate that does not exist
  const uint8_t layer1[4] = {0xFF, 0xFF, 0x90, 0x00};
  const uint8_t no_rate[4] = {0xFF, 0xFB, 0xF0, 0x00};
  const uint8_t no_sample[4] = {0xFF, 0xFB, 0x9C, 0x00};
  CHECK(mp3_frame_length(layer1) == 0);
  CHECK(mp3_frame_length(no_rate) == 0);
  CHECK(mp3_frame_length(no_sample) == 0);

  // The tail of a frame that holds something looking like a header, then real frames.
  std::vector<uint8_t> data(300, 0x55);
  data[40] = 0xFF;
  data[41] = 0xFB;
  data[42] = 0x90;  // a header by its bits, but no frame follows 417 bytes on
  const size_t first = data.size();
  for (int i = 0; i < 6; i++) {
    const auto f = frame(0xFB, i % 2 ? 0x92 : 0x90, 0x55);
    data.insert(data.end(), f.begin(), f.end());
  }
  CHECK(find_mp3_frame(data.data(), data.size()) == static_cast<int>(first));
  CHECK(find_mp3_frame(data.data(), 200) == -1);
  CHECK(find_mp3_frame(data.data(), 3) == -1);

  // ID3v2 tag sizes
  const uint8_t tag[10] = {'I', 'D', '3', 4, 0, 0, 0, 0, 0x02, 0x01};
  CHECK(id3v2_size(tag, 10) == 10 + 257);
  const uint8_t footer[10] = {'I', 'D', '3', 4, 0, 0x10, 0, 0x01, 0, 0};
  CHECK(id3v2_size(footer, 10) == 10 + 16384 + 10);
  CHECK(id3v2_size(plain, 4) == 0);
  const uint8_t none[10] = {0xFF, 0xFB, 0x90, 0, 0, 0, 0, 0, 0, 0};
  CHECK(id3v2_size(none, 10) == 0);
}

static void check_titles() {
  CHECK(track_title("01 - The Wolf.mp3") == "The Wolf");
  CHECK(track_title("01_the_wolf.mp3") == "the wolf");
  CHECK(track_title("1. Intro.flac") == "Intro");
  CHECK(track_title("07 Seven Seas.mp3") == "Seven Seas");
  CHECK(track_title("3 Little Pigs.mp3") == "3 Little Pigs");
  CHECK(track_title("10 Green Bottles.mp3") == "10 Green Bottles");
  CHECK(track_title("01.mp3") == "01");
  CHECK(track_title("Chapter 2.mp3") == "Chapter 2");
  CHECK(track_title("12-Finale.ogg") == "Finale");
  CHECK(track_title("no extension") == "no extension");
  CHECK(track_title(".hidden") == ".hidden");
}

static void check_password() {
  // the worked example in RFC 7617
  CHECK(basic_auth_value("Aladdin", "open sesame") == "Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ==");
  CHECK(base64_encode("") == "");
  CHECK(base64_encode("a") == "YQ==");
  CHECK(base64_encode("ab") == "YWI=");
  CHECK(base64_encode("abc") == "YWJj");
  const std::string expected = basic_auth_value("boomlet", "correct horse");
  CHECK(auth_matches(expected, expected));
  CHECK(!auth_matches("", expected));
  CHECK(!auth_matches(basic_auth_value("boomlet", "correct hors"), expected));
  CHECK(!auth_matches(basic_auth_value("boomlet", "correct horse "), expected));
  CHECK(!auth_matches(basic_auth_value("Boomlet", "correct horse"), expected));
  CHECK(!auth_matches(expected + "x", expected));
  CHECK(!auth_matches(expected.substr(0, expected.size() - 1), expected));
  CHECK(!auth_matches("Bearer " + expected.substr(6), expected));
}

static void check_places() {
  using esphome::boomlet::Places;
  Places<3> table;
  CHECK(table.find("04-AA") == -1);
  CHECK(table.put("", 1, 2, 3, 4) == -1);
  CHECK(table.put(std::string(40, 'A'), 1, 2, 3, 4) == -1);  // too long to store

  const int a = table.put("04-AA", 2, 5000, 1200, 75);
  const int b = table.put("04-BB", 0, 9000, 0, 0);
  const int c = table.put("04-CC", 7, 100, 50, 3);
  CHECK(a != b && b != c && a != c);
  CHECK(table.find("04-AA") == a);
  CHECK(table.slot(a).track == 2 && table.slot(a).size == 5000 && table.slot(a).offset == 1200 &&
        table.slot(a).elapsed_s == 75);

  // the same card again keeps its slot and takes the new place
  CHECK(table.put("04-AA", 3, 6000, 10, 1) == a);
  CHECK(table.slot(a).track == 3 && table.slot(a).size == 6000);

  // a fourth card takes the slot of the one used longest ago, which is now BB
  const int d = table.put("04-DD", 1, 1, 1, 1);
  CHECK(d == b);
  CHECK(table.find("04-BB") == -1);
  CHECK(table.find("04-AA") == a && table.find("04-CC") == c);

  // forgetting a card frees its slot, and the next new card uses it
  CHECK(table.clear("04-CC") == c);
  CHECK(table.clear("04-CC") == -1);
  CHECK(table.find("04-CC") == -1);
  CHECK(table.put("04-EE", 0, 0, 0, 0) == c);
  CHECK(table.find("04-AA") == a && table.find("04-DD") == d);

  // what flash gives back after a restart works the same way
  Places<3> again;
  for (int i = 0; i < 3; i++)
    again.slot(i) = table.slot(i);
  CHECK(again.find("04-AA") == a);
  CHECK(again.put("04-FF", 0, 0, 0, 0) == a);  // AA is now the one used longest ago
}

// Starting anywhere inside a real file must land on a frame that is really there.
static void check_file(const char *path) {
  FILE *file = fopen(path, "rb");
  if (file == nullptr) {
    printf("FAIL: cannot open %s\n", path);
    failures++;
    return;
  }
  std::vector<uint8_t> data;
  uint8_t chunk[65536];
  size_t got;
  while ((got = fread(chunk, 1, sizeof(chunk), file)) > 0)
    data.insert(data.end(), chunk, chunk + got);
  fclose(file);

  std::set<size_t> real;
  size_t pos = id3v2_size(data.data(), data.size());
  while (pos + 4 <= data.size()) {
    const uint32_t length = mp3_frame_length(data.data() + pos);
    if (length == 0)
      break;
    real.insert(pos);
    pos += length;
  }
  printf("  %s: %zu bytes, %zu frames\n", path, data.size(), real.size());
  CHECK(real.size() > 100);
  CHECK(pos + 4 > data.size() || data.size() - pos < 4096);  // walked (nearly) the whole file

  int tried = 0, wrong = 0;
  for (size_t start = *real.begin() + 1; start + 8192 < data.size(); start += 7919) {
    const int found = find_mp3_frame(data.data() + start, 8192);
    tried++;
    if (found < 0 || real.count(start + static_cast<size_t>(found)) == 0)
      wrong++;
  }
  printf("  %d starting places tried, %d landed off a frame\n", tried, wrong);
  CHECK(tried > 20);
  CHECK(wrong == 0);
}

static void check_made_password() {
  using esphome::access::make_password;
  using esphome::access::password_ok;
  std::set<std::string> seen;
  uint32_t state = 12345;
  for (int round = 0; round < 2000; round++) {
    uint8_t bytes[20];
    for (auto &b : bytes) {
      state = state * 1664525u + 1013904223u;
      b = static_cast<uint8_t>(state >> 24);
    }
    const std::string made = make_password(bytes, sizeof(bytes));
    CHECK(made.size() == 11 && made[5] == '-');
    CHECK(password_ok(made));
    for (const char c : made)
      CHECK(c == '-' || (std::string("01lio").find(c) == std::string::npos && (islower(c) || isdigit(c))));
    seen.insert(made);
  }
  CHECK(seen.size() == 2000);  // no repeats from different random bytes
  CHECK(!password_ok("short7"));
  CHECK(!password_ok(std::string(33, 'a')));
  CHECK(!password_ok("has:colon1"));
  CHECK(!password_ok(" leading1"));
  CHECK(!password_ok("trailing1 "));
  CHECK(!password_ok(std::string("tab\there1")));
  CHECK(password_ok("eight888"));
  CHECK(password_ok("with space inside"));
  CHECK(password_ok(std::string(32, 'z')));
}

int main(int argc, char **argv) {
  printf("a password made on the player\n");
  check_made_password();
  printf("position and resume\n");
  check_position();
  printf("MP3 frames and tags\n");
  check_mp3();
  printf("titles\n");
  check_titles();
  printf("web page password\n");
  check_password();
  printf("places per card\n");
  check_places();
  if (argc > 1) {
    printf("a real MP3 file\n");
    check_file(argv[1]);
  }
  if (failures != 0) {
    printf("%d check(s) FAILED\n", failures);
    return 1;
  }
  printf("all checks passed\n");
  return 0;
}
