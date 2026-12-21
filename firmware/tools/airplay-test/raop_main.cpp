// Runs the firmware's AirPlay receiver on a computer and writes what it would play to a file.
// Usage: raop_main <port> <output.pcm>. Stops when a sender's session has ended.
#include "../../components/airplay/raop.h"

#include <cstdio>
#include <cstdlib>

int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  FILE *out = fopen(argv[2], "wb");
  airplay::RaopServer server;
  const uint8_t mac[6] = {2, 0, 0, 0, 0, 1};
  server.set_mac(mac);
  server.set_audio_callback([out](const uint8_t *pcm, size_t bytes, uint32_t) { return fwrite(pcm, 1, bytes, out); });
  if (!server.start(static_cast<uint16_t>(atoi(argv[1])))) {
    fprintf(stderr, "cannot listen\n");
    return 2;
  }
  printf("listening\n");
  fflush(stdout);
  bool was_open = false;
  float volume = -1;
  airplay::Metadata last;
  for (;;) {
    server.poll(20);
    const float v = server.take_volume();
    if (v >= 0)
      volume = v;
    const airplay::Metadata m = server.metadata();
    if (!m.title.empty())
      last = m;
    if (server.session_open()) {
      was_open = true;
    } else if (was_open) {
      break;
    }
  }
  fclose(out);
  printf("volume=%.3f\ntitle=%s\nartist=%s\nalbum=%s\nduration=%.1f\n", volume, last.title.c_str(), last.artist.c_str(),
         last.album.c_str(), last.duration_s);
  return 0;
}
