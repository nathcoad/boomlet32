#include "sd_music.h"

#ifdef USE_ESP32

#include "track_logic.h"
#include "web_auth.h"
#include "web_page.h"

#include "esphome/core/application.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"

#include <driver/gpio.h>
#include <driver/sdmmc_host.h>
#include <driver/sdspi_host.h>
#include <driver/spi_common.h>
#include <esp_ota_ops.h>
#include <esp_vfs_fat.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <lwip/sockets.h>

#include <dirent.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace esphome::sd_music {

static const char *const TAG = "sd_music";

static constexpr const char *MOUNT_POINT = "/sd";
static constexpr const char *CARDS_FILE = "/sd/cards.txt";
static constexpr size_t FILE_CHUNK = 8192;
static constexpr size_t UPLOAD_CHUNK = 16384;
static constexpr size_t MAX_PATH = 240;
static constexpr uint32_t ENQUEUE_INTERVAL_MS = 60;  // the player's command queue holds 20 entries
// A paused song keeps its connection open with nothing moving, so the audio server must wait.
static constexpr int AUDIO_SEND_WAIT_S = 12 * 60 * 60;
// Besides its own buffer the player holds a transfer buffer and the two ends of the connection.
static constexpr uint32_t PLAYER_BUFFER_EXTRA = 24 * 1024;
static constexpr uint32_t PREVIOUS_RESTARTS_AFTER_MS = 5000;
static constexpr uint32_t FINISHED_AFTER_IDLE_MS = 3000;
static constexpr uint32_t WRONG_PASSWORD_WAIT_MS = 1000;

// ---------- small helpers ----------

static int hex_value(char c) {
  if (c >= '0' && c <= '9')
    return c - '0';
  if (c >= 'a' && c <= 'f')
    return c - 'a' + 10;
  if (c >= 'A' && c <= 'F')
    return c - 'A' + 10;
  return -1;
}

static std::string url_decode(const std::string &in) {
  std::string out;
  out.reserve(in.size());
  for (size_t i = 0; i < in.size(); i++) {
    if (in[i] == '%' && i + 2 < in.size() && hex_value(in[i + 1]) >= 0 && hex_value(in[i + 2]) >= 0) {
      out.push_back(static_cast<char>(hex_value(in[i + 1]) * 16 + hex_value(in[i + 2])));
      i += 2;
    } else if (in[i] == '+') {
      out.push_back(' ');
    } else {
      out.push_back(in[i]);
    }
  }
  return out;
}

static std::string url_encode_path(const std::string &in) {
  static const char *const HEX = "0123456789ABCDEF";
  std::string out;
  out.reserve(in.size() * 3);
  for (unsigned char c : in) {
    if (isalnum(c) || c == '/' || c == '-' || c == '_' || c == '.' || c == '~') {
      out.push_back(static_cast<char>(c));
    } else {
      out.push_back('%');
      out.push_back(HEX[c >> 4]);
      out.push_back(HEX[c & 0x0F]);
    }
  }
  return out;
}

static std::string json_escape(const std::string &in) {
  std::string out;
  out.reserve(in.size() + 8);
  for (unsigned char c : in) {
    if (c == '"' || c == '\\') {
      out.push_back('\\');
      out.push_back(static_cast<char>(c));
    } else if (c < 0x20) {
      char buf[8];
      snprintf(buf, sizeof(buf), "\\u%04x", c);
      out += buf;
    } else {
      out.push_back(static_cast<char>(c));
    }
  }
  return out;
}

static std::string lower_ext(const std::string &name) {
  size_t dot = name.rfind('.');
  if (dot == std::string::npos)
    return "";
  std::string ext = name.substr(dot + 1);
  for (auto &c : ext)
    c = static_cast<char>(tolower(static_cast<unsigned char>(c)));
  return ext;
}

static bool is_audio(const std::string &name) {
  const std::string ext = lower_ext(name);
  return ext == "mp3" || ext == "flac" || ext == "wav" || ext == "ogg" || ext == "opus";
}

static const char *content_type(const std::string &name) {
  const std::string ext = lower_ext(name);
  if (ext == "mp3")
    return "audio/mpeg";
  if (ext == "flac")
    return "audio/flac";
  if (ext == "wav")
    return "audio/wav";
  if (ext == "ogg" || ext == "opus")
    return "audio/ogg";
  if (ext == "txt")
    return "text/plain";
  return "application/octet-stream";
}

// A path on the card as the web page gives it: starts with "/", no "..", no backslash.
static bool safe_path(const std::string &path) {
  if (path.empty() || path[0] != '/' || path.size() > MAX_PATH)
    return false;
  if (path.find('\\') != std::string::npos || path.find("/../") != std::string::npos)
    return false;
  if (path.size() >= 3 && path.compare(path.size() - 3, 3, "/..") == 0)
    return false;
  for (unsigned char c : path) {
    if (c < 0x20)
      return false;
  }
  return true;
}

static std::string full_path(const std::string &path) {
  std::string out = MOUNT_POINT;
  if (path != "/")
    out += path;
  while (out.size() > strlen(MOUNT_POINT) && out.back() == '/')
    out.pop_back();
  return out;
}

// "Track 2" sorts before "Track 10"; case is ignored.
static bool natural_less(const std::string &a, const std::string &b) {
  size_t i = 0, j = 0;
  while (i < a.size() && j < b.size()) {
    if (isdigit(static_cast<unsigned char>(a[i])) && isdigit(static_cast<unsigned char>(b[j]))) {
      unsigned long x = 0, y = 0;
      while (i < a.size() && isdigit(static_cast<unsigned char>(a[i])))
        x = x * 10 + static_cast<unsigned long>(a[i++] - '0');
      while (j < b.size() && isdigit(static_cast<unsigned char>(b[j])))
        y = y * 10 + static_cast<unsigned long>(b[j++] - '0');
      if (x != y)
        return x < y;
    } else {
      int x = tolower(static_cast<unsigned char>(a[i]));
      int y = tolower(static_cast<unsigned char>(b[j]));
      if (x != y)
        return x < y;
      i++;
      j++;
    }
  }
  return a.size() - i < b.size() - j;
}

static std::string normalise_uid(const std::string &uid) {
  std::string out;
  for (unsigned char c : uid) {
    if (isxdigit(c) || c == '-')
      out.push_back(static_cast<char>(toupper(c)));
  }
  return out;
}

// The part of the request path after a prefix, decoded, without the query string.
static std::string path_after(httpd_req_t *req, const char *prefix) {
  std::string uri = req->uri;
  size_t query = uri.find('?');
  if (query != std::string::npos)
    uri.resize(query);
  size_t n = strlen(prefix);
  if (uri.compare(0, n, prefix) != 0)
    return "";
  return url_decode(uri.substr(n - 1));  // keep the leading "/"
}

static std::string query_value(httpd_req_t *req, const char *key) {
  size_t len = httpd_req_get_url_query_len(req);
  if (len == 0 || len > 1024)
    return "";
  std::string query(len + 1, '\0');
  if (httpd_req_get_url_query_str(req, query.data(), len + 1) != ESP_OK)
    return "";
  std::string value(len + 1, '\0');
  if (httpd_query_key_value(query.c_str(), key, value.data(), len + 1) != ESP_OK)
    return "";
  value.resize(strlen(value.c_str()));
  return url_decode(value);
}

static esp_err_t send_text(httpd_req_t *req, const char *status, const char *text) {
  httpd_resp_set_status(req, status);
  httpd_resp_set_type(req, "text/plain");
  return httpd_resp_sendstr(req, text);
}

static esp_err_t send_json(httpd_req_t *req, const std::string &json) {
  httpd_resp_set_type(req, "application/json");
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  return httpd_resp_send(req, json.c_str(), static_cast<ssize_t>(json.size()));
}

static bool from_this_device(httpd_req_t *req) {
  int fd = httpd_req_to_sockfd(req);
  struct sockaddr_storage addr;
  socklen_t len = sizeof(addr);
  if (getpeername(fd, reinterpret_cast<struct sockaddr *>(&addr), &len) != 0)
    return false;
  if (addr.ss_family == AF_INET) {
    auto *in = reinterpret_cast<struct sockaddr_in *>(&addr);
    return (ntohl(in->sin_addr.s_addr) >> 24) == 127;
  }
#if LWIP_IPV6
  if (addr.ss_family == AF_INET6) {
    auto *in6 = reinterpret_cast<struct sockaddr_in6 *>(&addr);
    const auto *b = reinterpret_cast<const uint8_t *>(&in6->sin6_addr);
    bool zeros = true;
    for (int i = 0; i < 10; i++)
      zeros = zeros && b[i] == 0;
    if (zeros && b[10] == 0xFF && b[11] == 0xFF)
      return b[12] == 127;  // IPv4 address carried in an IPv6 one
    for (int i = 10; i < 15; i++)
      zeros = zeros && b[i] == 0;
    return zeros && b[15] == 1;  // ::1
  }
#endif
  return false;
}

static bool make_parent_dirs(const std::string &full) {
  // full is "/sd/a/b/file": create "/sd/a" then "/sd/a/b"
  size_t pos = strlen(MOUNT_POINT) + 1;
  while ((pos = full.find('/', pos)) != std::string::npos) {
    const std::string dir = full.substr(0, pos);
    struct stat st;
    if (stat(dir.c_str(), &st) != 0 && mkdir(dir.c_str(), 0775) != 0)
      return false;
    pos++;
  }
  return true;
}

static bool remove_tree(const std::string &full, int depth) {
  struct stat st;
  if (stat(full.c_str(), &st) != 0)
    return false;
  if (!S_ISDIR(st.st_mode))
    return unlink(full.c_str()) == 0;
  if (depth > 4)
    return false;
  std::vector<std::string> names;
  if (DIR *dir = opendir(full.c_str())) {
    while (struct dirent *ent = readdir(dir))
      names.emplace_back(ent->d_name);
    closedir(dir);
  }
  for (const auto &name : names) {
    if (name == "." || name == "..")
      continue;
    if (!remove_tree(full + "/" + name, depth + 1))
      return false;
  }
  return rmdir(full.c_str()) == 0;
}

static const char *state_name(media_player::MediaPlayerState state) {
  switch (state) {
    case media_player::MEDIA_PLAYER_STATE_PLAYING:
      return "playing";
    case media_player::MEDIA_PLAYER_STATE_PAUSED:
      return "paused";
    case media_player::MEDIA_PLAYER_STATE_ANNOUNCING:
      return "announcing";
    default:
      return "idle";
  }
}

// ---------- component ----------

void SDMusic::dump_config() {
  ESP_LOGCONFIG(TAG,
                "SD music:\n"
                "  Bus: %s (CLK GPIO%d, CMD/MOSI GPIO%d, D0/MISO GPIO%d, CS GPIO%d)\n"
                "  Card: %s\n"
                "  Web page port: %u\n"
                "  Audio port (this device only): %u\n"
                "  Web page password: %s\n"
                "  Player's buffer: %u bytes",
                this->mode_ == BusMode::SDMMC ? "SDMMC, 1 data line" : "SPI", this->clk_pin_, this->cmd_pin_,
                this->d0_pin_, this->cs_pin_, this->is_mounted() ? "mounted" : "NOT mounted", this->web_port_,
                this->audio_port_, this->web_auth_.empty() ? "NONE: anyone on the network can use the page" : "set",
                static_cast<unsigned>(this->player_buffer_));
  if (this->is_mounted()) {
    uint64_t total = 0, free_bytes = 0;
    if (esp_vfs_fat_info(MOUNT_POINT, &total, &free_bytes) == ESP_OK) {
      ESP_LOGCONFIG(TAG, "  Size: %llu MB, free: %llu MB", total / (1024 * 1024), free_bytes / (1024 * 1024));
    }
    std::lock_guard<std::mutex> lock(this->mutex_);
    ESP_LOGCONFIG(TAG, "  Cards with a folder: %u", static_cast<unsigned>(this->cards_.size()));
  }
}

void SDMusic::setup() {
  if (this->mount_()) {
    this->load_cards_();
  } else {
    // Keep going: the web page still starts and says the card is missing.
    this->status_set_warning();
  }
  if (!this->start_servers_()) {
    this->mark_failed();
  }
}

bool SDMusic::mount_() {
  esp_vfs_fat_sdmmc_mount_config_t mount_config = {};
  mount_config.format_if_mount_failed = false;
  mount_config.max_files = 6;
  mount_config.allocation_unit_size = 16 * 1024;

  esp_err_t err;
  if (this->mode_ == BusMode::SDMMC) {
    // DAT3 doubles as chip select; held high it keeps the card in SD mode.
    gpio_reset_pin(static_cast<gpio_num_t>(this->cs_pin_));
    gpio_set_direction(static_cast<gpio_num_t>(this->cs_pin_), GPIO_MODE_OUTPUT);
    gpio_set_level(static_cast<gpio_num_t>(this->cs_pin_), 1);

    sdmmc_host_t host = SDMMC_HOST_DEFAULT();
    sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
    slot.width = 1;
    slot.clk = static_cast<gpio_num_t>(this->clk_pin_);
    slot.cmd = static_cast<gpio_num_t>(this->cmd_pin_);
    slot.d0 = static_cast<gpio_num_t>(this->d0_pin_);
    slot.flags |= SDMMC_SLOT_FLAG_INTERNAL_PULLUP;
    err = esp_vfs_fat_sdmmc_mount(MOUNT_POINT, &host, &slot, &mount_config, &this->card_);
  } else {
    sdmmc_host_t host = SDSPI_HOST_DEFAULT();
    spi_bus_config_t bus = {};
    bus.mosi_io_num = this->cmd_pin_;
    bus.miso_io_num = this->d0_pin_;
    bus.sclk_io_num = this->clk_pin_;
    bus.quadwp_io_num = -1;
    bus.quadhd_io_num = -1;
    bus.max_transfer_sz = 4000;
    err = spi_bus_initialize(static_cast<spi_host_device_t>(host.slot), &bus, SDSPI_DEFAULT_DMA);
    if (err != ESP_OK) {
      ESP_LOGE(TAG, "SPI bus failed: %s", esp_err_to_name(err));
      return false;
    }
    sdspi_device_config_t device = SDSPI_DEVICE_CONFIG_DEFAULT();
    device.gpio_cs = static_cast<gpio_num_t>(this->cs_pin_);
    device.host_id = static_cast<spi_host_device_t>(host.slot);
    err = esp_vfs_fat_sdspi_mount(MOUNT_POINT, &host, &device, &mount_config, &this->card_);
  }

  if (err != ESP_OK) {
    this->card_ = nullptr;
    ESP_LOGE(TAG, "Card not mounted: %s. Is a FAT32 card fitted?", esp_err_to_name(err));
    return false;
  }
  ESP_LOGI(TAG, "Card mounted: %s, %llu MB", this->card_->cid.name,
           (static_cast<uint64_t>(this->card_->csd.capacity) * this->card_->csd.sector_size) / (1024 * 1024));
  return true;
}

bool SDMusic::start_servers_() {
  // Web page
  {
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = this->web_port_;
    // Every web server on the chip needs its own control port. ESPHome's web server uses 32768
    // and the Sendspin player 32769; taking either stops that one from starting.
    config.ctrl_port = 32771;
    config.uri_match_fn = httpd_uri_match_wildcard;
    config.stack_size = 8192;
    config.max_uri_handlers = 8;
    config.max_open_sockets = 4;
    config.lru_purge_enable = true;
    config.recv_wait_timeout = 20;
    config.send_wait_timeout = 20;
    if (httpd_start(&this->web_server_, &config) != ESP_OK) {
      ESP_LOGE(TAG, "Web page server did not start");
      return false;
    }
    const httpd_uri_t routes[] = {
        {.uri = "/", .method = HTTP_GET, .handler = SDMusic::handle_page_, .user_ctx = this},
        {.uri = "/api/*", .method = HTTP_GET, .handler = SDMusic::handle_api_get_, .user_ctx = this},
        {.uri = "/api/*", .method = HTTP_POST, .handler = SDMusic::handle_api_post_, .user_ctx = this},
        {.uri = "/file/*", .method = HTTP_GET, .handler = SDMusic::handle_file_get_, .user_ctx = this},
        {.uri = "/file/*", .method = HTTP_PUT, .handler = SDMusic::handle_file_put_, .user_ctx = this},
        {.uri = "/file/*", .method = HTTP_DELETE, .handler = SDMusic::handle_file_delete_, .user_ctx = this},
        {.uri = "/firmware", .method = HTTP_PUT, .handler = SDMusic::handle_firmware_put_, .user_ctx = this},
    };
    for (const auto &route : routes)
      httpd_register_uri_handler(this->web_server_, &route);
  }
  // Audio, for the player in this device only. It has its own task so that a song being read
  // (or held open while paused) does not block the web page.
  {
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = this->audio_port_;
    config.ctrl_port = 32772;
    config.uri_match_fn = httpd_uri_match_wildcard;
    config.stack_size = 6144;
    config.max_uri_handlers = 2;
    config.max_open_sockets = 3;
    config.lru_purge_enable = true;
    config.send_wait_timeout = AUDIO_SEND_WAIT_S;
    if (httpd_start(&this->audio_server_, &config) != ESP_OK) {
      ESP_LOGE(TAG, "Audio server did not start");
      return false;
    }
    const httpd_uri_t route = {
        .uri = "/sd/*", .method = HTTP_GET, .handler = SDMusic::handle_audio_get_, .user_ctx = this};
    httpd_register_uri_handler(this->audio_server_, &route);
  }
  return true;
}

void SDMusic::loop() {
  // Requests from the web page run here, in the main loop.
  std::vector<std::function<void()>> todo;
  const uint32_t tick = millis();
  {
    std::lock_guard<std::mutex> lock(this->mutex_);
    todo.swap(this->pending_);
    // the clock of the track that is playing runs only while there is sound
    if (this->cur_valid_) {
      if (this->player_->state == media_player::MEDIA_PLAYER_STATE_PLAYING)
        this->cur_play_ms_ += tick - this->last_tick_ms_;
      if (!this->cur_eof_noted_ && this->eof_.load()) {
        this->cur_eof_noted_ = true;
        this->cur_eof_play_ms_ = this->cur_play_ms_;
      }
      // The folder has finished: its last track was read to the end and the player has been idle
      // for a while (it is idle for a moment between tracks too).
      if (this->cur_eof_noted_ && this->enqueue_.empty() &&
          this->player_->state == media_player::MEDIA_PLAYER_STATE_IDLE) {
        if (this->idle_since_ms_ == 0)
          this->idle_since_ms_ = tick == 0 ? 1 : tick;
        if (tick - this->idle_since_ms_ > FINISHED_AFTER_IDLE_MS)
          this->cur_valid_ = false;
      } else {
        this->idle_since_ms_ = 0;
      }
    }
  }
  this->last_tick_ms_ = tick;
  for (auto &fn : todo)
    fn();

  // The rest of a folder is handed to the player one track at a time.
  if (!this->enqueue_.empty() && millis() - this->last_enqueue_ms_ >= ENQUEUE_INTERVAL_MS) {
    this->last_enqueue_ms_ = millis();
    auto call = this->player_->make_call();
    call.set_command(media_player::MEDIA_PLAYER_COMMAND_ENQUEUE);
    call.set_media_url(this->enqueue_.front());
    call.perform();
    this->enqueue_.pop_front();
  }
}

void SDMusic::run_in_loop_(std::function<void()> &&fn) {
  std::lock_guard<std::mutex> lock(this->mutex_);
  this->pending_.push_back(std::move(fn));
}

bool SDMusic::list_dir_(const std::string &path, std::vector<Entry> &out) {
  const std::string full = full_path(path);
  DIR *dir = opendir(full.c_str());
  if (dir == nullptr)
    return false;
  while (struct dirent *ent = readdir(dir)) {
    const std::string name = ent->d_name;
    if (name.empty() || name[0] == '.' || name == "System Volume Information")
      continue;
    struct stat st;
    if (stat((full + "/" + name).c_str(), &st) != 0)
      continue;
    out.push_back({name, S_ISDIR(st.st_mode), static_cast<uint32_t>(st.st_size)});
  }
  closedir(dir);
  std::sort(out.begin(), out.end(), [](const Entry &a, const Entry &b) {
    if (a.dir != b.dir)
      return a.dir;
    return natural_less(a.name, b.name);
  });
  return true;
}

bool SDMusic::play_folder(const std::string &folder, const ResumePoint *resume) {
  if (!this->is_mounted() || !safe_path(folder))
    return false;
  std::vector<Entry> entries;
  if (!this->list_dir_(folder, entries)) {
    ESP_LOGW(TAG, "No such folder: %s", folder.c_str());
    return false;
  }
  std::vector<Entry> tracks;
  for (const auto &entry : entries) {
    if (!entry.dir && is_audio(entry.name))
      tracks.push_back(entry);
  }
  if (tracks.empty()) {
    ESP_LOGW(TAG, "No audio files in %s", folder.c_str());
    return false;
  }
  size_t index = 0;
  uint32_t offset = 0, elapsed_ms = 0;
  // Carry on only if the track is still the file it was: same place in the folder, same size.
  if (resume != nullptr && resume->track < tracks.size() && tracks[resume->track].size == resume->size &&
      resume->offset < resume->size) {
    index = resume->track;
    offset = resume->offset;
    elapsed_ms = resume->elapsed_s * 1000;
  }
  ESP_LOGI(TAG, "Playing %s: %u tracks, from track %u at byte %u", folder.c_str(),
           static_cast<unsigned>(tracks.size()), static_cast<unsigned>(index + 1), static_cast<unsigned>(offset));
  {
    std::lock_guard<std::mutex> lock(this->mutex_);
    this->now_folder_ = folder;
    this->tracks_.swap(tracks);
  }
  return this->play_from_(index, offset, elapsed_ms);
}

// Starts the track at index and lines up the ones after it. The player's own list only ever holds
// the tracks from here on, so going back is done here (skip) and not by the player.
bool SDMusic::play_from_(size_t index, uint32_t offset, uint32_t elapsed_ms) {
  if (index >= this->tracks_.size())
    return false;
  const uint32_t generation = this->generation_.fetch_add(1) + 1;
  const std::string folder = this->now_folder_ == "/" ? "" : this->now_folder_;  // only the main loop writes it
  char base[40];
  snprintf(base, sizeof(base), "http://127.0.0.1:%u/sd", this->audio_port_);
  std::deque<std::string> urls;
  for (size_t i = index; i < this->tracks_.size(); i++) {
    char query[72];
    if (i == index && offset > 0) {
      snprintf(query, sizeof(query), "?g=%u&i=%u&from=%u&t=%u", static_cast<unsigned>(generation),
               static_cast<unsigned>(i), static_cast<unsigned>(offset), static_cast<unsigned>(elapsed_ms));
    } else {
      snprintf(query, sizeof(query), "?g=%u&i=%u", static_cast<unsigned>(generation), static_cast<unsigned>(i));
    }
    urls.push_back(std::string(base) + url_encode_path(folder + "/" + this->tracks_[i].name) + query);
  }
  {
    // Shown at once; the audio server fills in the rest when the player asks for the file.
    std::lock_guard<std::mutex> lock(this->mutex_);
    this->cur_valid_ = true;
    this->cur_index_ = static_cast<uint16_t>(index);
    this->cur_size_ = this->tracks_[index].size;
    this->cur_from_ = offset;
    this->cur_base_ms_ = elapsed_ms;
    this->cur_play_ms_ = 0;
    this->cur_eof_play_ms_ = 0;
    this->cur_eof_noted_ = false;
    this->sent_.store(offset);
    this->eof_.store(false);
  }
  auto call = this->player_->make_call();
  call.set_media_url(urls.front());
  call.perform();
  urls.pop_front();
  this->enqueue_.swap(urls);
  this->last_enqueue_ms_ = millis();
  return true;
}

bool SDMusic::skip(int dir) {
  size_t index;
  uint32_t into_ms;
  {
    std::lock_guard<std::mutex> lock(this->mutex_);
    if (!this->cur_valid_)
      return false;
    index = this->cur_index_;
    into_ms = this->cur_base_ms_ + this->cur_play_ms_;
  }
  if (dir > 0) {
    if (index + 1 >= this->tracks_.size())
      return false;  // nothing after the last track
    return this->play_from_(index + 1, 0, 0);
  }
  if (index > 0 && into_ms <= PREVIOUS_RESTARTS_AFTER_MS)
    index--;
  return this->play_from_(index, 0, 0);
}

void SDMusic::stop() {
  this->enqueue_.clear();
  this->generation_.fetch_add(1);  // what the audio server is still sending no longer counts
  {
    std::lock_guard<std::mutex> lock(this->mutex_);
    this->cur_valid_ = false;
  }
  auto call = this->player_->make_call();
  call.set_command(media_player::MEDIA_PLAYER_COMMAND_STOP);
  call.perform();
}

TrackStatus SDMusic::track_status() {
  TrackStatus out;
  std::lock_guard<std::mutex> lock(this->mutex_);
  if (!this->cur_valid_ || this->cur_index_ >= this->tracks_.size())
    return out;
  Feed feed;
  feed.size = this->cur_size_;
  feed.from = this->cur_from_;
  feed.sent = this->sent_.load();
  feed.eof = this->cur_eof_noted_;
  feed.play_ms = this->cur_play_ms_;
  feed.eof_play_ms = this->cur_eof_play_ms_;
  feed.buffer = this->player_buffer_ + PLAYER_BUFFER_EXTRA;
  out.valid = true;
  out.name = this->tracks_[this->cur_index_].name;
  out.index = this->cur_index_;
  out.count = static_cast<uint16_t>(this->tracks_.size());
  out.elapsed_s = (this->cur_base_ms_ + this->cur_play_ms_) / 1000;
  out.fraction = played_fraction(feed);
  return out;
}

bool SDMusic::resume_point(ResumePoint &out) {
  std::lock_guard<std::mutex> lock(this->mutex_);
  if (!this->cur_valid_ || this->cur_index_ >= this->tracks_.size())
    return false;
  Feed feed;
  feed.size = this->cur_size_;
  feed.from = this->cur_from_;
  feed.sent = this->sent_.load();
  feed.eof = this->cur_eof_noted_;
  feed.play_ms = this->cur_play_ms_;
  feed.eof_play_ms = this->cur_eof_play_ms_;
  feed.buffer = this->player_buffer_ + PLAYER_BUFFER_EXTRA;
  // Only MP3 can be picked up part-way through; other formats carry on from the start of the track.
  const bool mp3 = lower_ext(this->tracks_[this->cur_index_].name) == "mp3";
  const Resume resume = sd_music::resume_point(feed, this->cur_base_ms_, mp3);
  out.track = this->cur_index_;
  out.size = this->cur_size_;
  out.offset = resume.offset;
  out.elapsed_s = resume.elapsed_ms / 1000;
  return true;
}

std::string SDMusic::folder_for_card(const std::string &uid) {
  std::lock_guard<std::mutex> lock(this->mutex_);
  auto it = this->cards_.find(normalise_uid(uid));
  return it == this->cards_.end() ? "" : it->second;
}

bool SDMusic::play_card(const std::string &uid, const ResumePoint *resume) {
  const std::string key = normalise_uid(uid);
  {
    std::lock_guard<std::mutex> lock(this->mutex_);
    this->last_card_ = key;
  }
  const std::string folder = this->folder_for_card(key);
  if (folder.empty())
    return false;
  return this->play_folder(folder, resume);
}

void SDMusic::load_cards_() {
  std::lock_guard<std::mutex> lock(this->mutex_);
  this->cards_.clear();
  FILE *file = fopen(CARDS_FILE, "r");
  if (file == nullptr)
    return;
  char line[MAX_PATH + 64];
  while (fgets(line, sizeof(line), file) != nullptr) {
    std::string text = line;
    while (!text.empty() && (text.back() == '\n' || text.back() == '\r'))
      text.pop_back();
    size_t eq = text.find('=');
    if (text.empty() || text[0] == '#' || eq == std::string::npos)
      continue;
    const std::string uid = normalise_uid(text.substr(0, eq));
    const std::string folder = text.substr(eq + 1);
    if (!uid.empty() && safe_path(folder))
      this->cards_[uid] = folder;
  }
  fclose(file);
}

// Caller holds mutex_.
bool SDMusic::save_cards_() {
  FILE *file = fopen(CARDS_FILE, "w");
  if (file == nullptr)
    return false;
  fputs("# card number=folder, one per line. Edited by the player's web page.\n", file);
  for (const auto &[uid, folder] : this->cards_)
    fprintf(file, "%s=%s\n", uid.c_str(), folder.c_str());
  return fclose(file) == 0;
}

// ---------- web page server ----------

void SDMusic::set_web_login(const std::string &user, const std::string &password) {
  this->web_auth_ = basic_auth_value(user, password);
}

bool SDMusic::allowed_(httpd_req_t *req) {
  if (this->access_ != nullptr && this->access_version_ != this->access_->version()) {
    this->access_version_ = this->access_->version();
    this->web_auth_ = basic_auth_value(this->web_user_, this->access_->password());
  }
  if (this->web_auth_.empty())
    return true;
  std::string given;
  const size_t len = httpd_req_get_hdr_value_len(req, "Authorization");
  if (len > 0 && len < 256) {
    given.resize(len + 1);
    if (httpd_req_get_hdr_value_str(req, "Authorization", given.data(), len + 1) == ESP_OK) {
      given.resize(len);
    } else {
      given.clear();
    }
  }
  if (auth_matches(given, this->web_auth_))
    return true;
  if (!given.empty()) {
    ESP_LOGW(TAG, "Wrong password for the web page");
    vTaskDelay(pdMS_TO_TICKS(WRONG_PASSWORD_WAIT_MS));  // slows down guessing
  }
  httpd_resp_set_status(req, "401 Unauthorized");
  httpd_resp_set_hdr(req, "WWW-Authenticate", "Basic realm=\"boomlet32\", charset=\"UTF-8\"");
  httpd_resp_set_type(req, "text/plain");
  httpd_resp_sendstr(req, "Password needed");
  return false;
}

esp_err_t SDMusic::handle_page_(httpd_req_t *req) {
  if (!static_cast<SDMusic *>(req->user_ctx)->allowed_(req))
    return ESP_OK;
  httpd_resp_set_type(req, "text/html; charset=utf-8");
  return httpd_resp_send(req, WEB_PAGE, HTTPD_RESP_USE_STRLEN);
}

esp_err_t SDMusic::handle_api_get_(httpd_req_t *req) {
  auto *self = static_cast<SDMusic *>(req->user_ctx);
  if (!self->allowed_(req))
    return ESP_OK;
  const std::string what = path_after(req, "/api/");

  if (what == "/status") {
    uint64_t total = 0, free_bytes = 0;
    if (self->is_mounted())
      esp_vfs_fat_info(MOUNT_POINT, &total, &free_bytes);
    std::string json = "{\"mounted\":";
    json += self->is_mounted() ? "true" : "false";
    json += ",\"total_mb\":" + std::to_string(total / (1024 * 1024));
    json += ",\"free_mb\":" + std::to_string(free_bytes / (1024 * 1024));
    json += ",\"state\":\"";
    json += state_name(self->player_->state);
    json += "\",\"volume\":" + std::to_string(static_cast<int>(self->player_->volume * 100.0f + 0.5f));
    const TrackStatus track = self->track_status();
    if (track.valid) {
      json += ",\"track\":\"" + json_escape(track_title(track.name)) + "\"";
      json += ",\"track_number\":" + std::to_string(track.index + 1);
      json += ",\"track_count\":" + std::to_string(track.count);
      json += ",\"elapsed_s\":" + std::to_string(track.elapsed_s);
      json += ",\"percent\":" + std::to_string(static_cast<int>(track.fraction * 100.0f));
    }
    std::lock_guard<std::mutex> lock(self->mutex_);
    json += ",\"folder\":\"" + json_escape(self->now_folder_) + "\"";
    json += ",\"last_card\":\"" + json_escape(self->last_card_) + "\"";
    json += std::string(",\"can_change_password\":") +
            (self->access_ != nullptr && self->access_->can_change() ? "true" : "false");
    json += ",\"firmware\":\"" + json_escape(esp_app_get_description()->version) + "\"";
    char built[Application::BUILD_TIME_STR_SIZE];
    App.get_build_time_string(built);
    json += ",\"built\":\"" + json_escape(built) + "\"";
    json += ",\"cards\":{";
    bool first = true;
    for (const auto &[uid, folder] : self->cards_) {
      if (!first)
        json += ",";
      first = false;
      json += "\"" + json_escape(uid) + "\":\"" + json_escape(folder) + "\"";
    }
    json += "}}";
    return send_json(req, json);
  }

  if (what == "/list") {
    const std::string path = query_value(req, "path");
    if (!self->is_mounted())
      return send_text(req, "503 Service Unavailable", "No card");
    if (!safe_path(path))
      return send_text(req, "400 Bad Request", "Bad path");
    std::vector<Entry> entries;
    if (!self->list_dir_(path, entries))
      return send_text(req, "404 Not Found", "No such folder");
    std::string json = "[";
    for (size_t i = 0; i < entries.size(); i++) {
      if (i > 0)
        json += ",";
      json += "{\"name\":\"" + json_escape(entries[i].name) + "\",\"dir\":";
      json += entries[i].dir ? "true" : "false";
      json += ",\"size\":" + std::to_string(entries[i].size) + "}";
    }
    json += "]";
    return send_json(req, json);
  }

  return send_text(req, "404 Not Found", "Unknown request");
}

esp_err_t SDMusic::handle_api_post_(httpd_req_t *req) {
  auto *self = static_cast<SDMusic *>(req->user_ctx);
  if (!self->allowed_(req))
    return ESP_OK;
  const std::string what = path_after(req, "/api/");

  if (what == "/play") {
    const std::string path = query_value(req, "path");
    if (!safe_path(path))
      return send_text(req, "400 Bad Request", "Bad path");
    self->run_in_loop_([self, path]() { self->play_folder(path); });
    return send_text(req, "200 OK", "ok");
  }

  if (what == "/password") {
    // The new password is the body of the request, as plain text.
    if (self->access_ == nullptr || !self->access_->can_change())
      return send_text(req, "400 Bad Request", "This player's password is fixed in its firmware");
    char body[access::PASSWORD_MAX + 2];
    if (req->content_len == 0 || req->content_len > access::PASSWORD_MAX)
      return send_text(req, "400 Bad Request", "A password is 8 to 32 characters");
    size_t have = 0;
    while (have < req->content_len) {
      const int got = httpd_req_recv(req, body + have, req->content_len - have);
      if (got <= 0)
        return ESP_FAIL;
      have += static_cast<size_t>(got);
    }
    if (!self->access_->set_password(std::string(body, have)))
      return send_text(req, "400 Bad Request",
                       "A password is 8 to 32 letters, digits or signs, without a colon or a space at either end");
    return send_text(req, "200 OK", "ok");
  }

  if (what == "/cmd") {
    const std::string name = query_value(req, "c");
    media_player::MediaPlayerCommand command;
    if (name == "play") {
      command = media_player::MEDIA_PLAYER_COMMAND_PLAY;
    } else if (name == "pause") {
      command = media_player::MEDIA_PLAYER_COMMAND_PAUSE;
    } else if (name == "stop") {
      command = media_player::MEDIA_PLAYER_COMMAND_STOP;
    } else if (name == "next") {
      command = media_player::MEDIA_PLAYER_COMMAND_NEXT;
    } else if (name == "prev") {
      command = media_player::MEDIA_PLAYER_COMMAND_PREVIOUS;
    } else if (name == "volup") {
      command = media_player::MEDIA_PLAYER_COMMAND_VOLUME_UP;
    } else if (name == "voldown") {
      command = media_player::MEDIA_PLAYER_COMMAND_VOLUME_DOWN;
    } else {
      return send_text(req, "400 Bad Request", "Unknown command");
    }
    self->run_in_loop_([self, command]() {
      if (command == media_player::MEDIA_PLAYER_COMMAND_STOP) {
        self->stop();
        return;
      }
      // within a folder from the card, going back and forth is this component's business
      if (command == media_player::MEDIA_PLAYER_COMMAND_NEXT && self->skip(1))
        return;
      if (command == media_player::MEDIA_PLAYER_COMMAND_PREVIOUS && self->skip(-1))
        return;
      auto call = self->player_->make_call();
      call.set_command(command);
      call.perform();
    });
    return send_text(req, "200 OK", "ok");
  }

  if (what == "/mkdir") {
    const std::string path = query_value(req, "path");
    if (!self->is_mounted() || !safe_path(path) || path == "/")
      return send_text(req, "400 Bad Request", "Bad path");
    const std::string full = full_path(path);
    if (!make_parent_dirs(full) || mkdir(full.c_str(), 0775) != 0)
      return send_text(req, "500 Internal Server Error", "Could not make the folder");
    return send_text(req, "200 OK", "ok");
  }

  if (what == "/card") {
    // uid with a folder assigns it; uid with no folder removes it.
    const std::string uid = normalise_uid(query_value(req, "uid"));
    const std::string folder = query_value(req, "folder");
    if (uid.empty() || (!folder.empty() && !safe_path(folder)))
      return send_text(req, "400 Bad Request", "Bad card or folder");
    std::lock_guard<std::mutex> lock(self->mutex_);
    if (folder.empty()) {
      self->cards_.erase(uid);
    } else {
      self->cards_[uid] = folder;
    }
    if (!self->save_cards_())
      return send_text(req, "500 Internal Server Error", "Could not save the card list");
    return send_text(req, "200 OK", "ok");
  }

  return send_text(req, "404 Not Found", "Unknown request");
}

esp_err_t SDMusic::send_file_(httpd_req_t *req, const std::string &path, const Tracked *tracked) {
  if (!this->is_mounted())
    return send_text(req, "503 Service Unavailable", "No card");
  if (!safe_path(path))
    return send_text(req, "400 Bad Request", "Bad path");
  FILE *file = fopen(full_path(path).c_str(), "rb");
  if (file == nullptr)
    return send_text(req, "404 Not Found", "No such file");
  auto *buffer = static_cast<char *>(malloc(FILE_CHUNK));
  if (buffer == nullptr) {
    fclose(file);
    return send_text(req, "500 Internal Server Error", "Out of memory");
  }

  if (tracked != nullptr) {
    uint32_t size = 0;
    if (fseek(file, 0, SEEK_END) == 0)
      size = static_cast<uint32_t>(ftell(file));
    // Carrying on inside an MP3 file: not inside the tag at its start, and from the first place
    // where two frames follow each other, so the decoder starts on real sound.
    uint32_t from = 0;
    if (tracked->from > 0 && tracked->from < size && lower_ext(path) == "mp3") {
      rewind(file);
      const size_t head = fread(buffer, 1, 10, file);
      if (tracked->from >= id3v2_size(reinterpret_cast<const uint8_t *>(buffer), head) &&
          fseek(file, tracked->from, SEEK_SET) == 0) {
        const size_t got = fread(buffer, 1, FILE_CHUNK, file);
        const int frame = find_mp3_frame(reinterpret_cast<const uint8_t *>(buffer), got);
        if (frame >= 0)
          from = tracked->from + static_cast<uint32_t>(frame);
      }
    }
    fseek(file, from, SEEK_SET);
    if (tracked->generation == this->generation_.load()) {
      std::lock_guard<std::mutex> lock(this->mutex_);
      this->cur_valid_ = true;
      this->cur_index_ = tracked->index;
      this->cur_size_ = size;
      this->cur_from_ = from;
      this->cur_base_ms_ = from > 0 ? tracked->base_ms : 0;
      this->cur_play_ms_ = 0;
      this->cur_eof_play_ms_ = 0;
      this->cur_eof_noted_ = false;
      this->sent_.store(from);
      this->eof_.store(false);
    }
  }

  httpd_resp_set_type(req, content_type(path));
  esp_err_t result = ESP_OK;
  size_t count;
  while ((count = fread(buffer, 1, FILE_CHUNK, file)) > 0) {
    if (httpd_resp_send_chunk(req, buffer, static_cast<ssize_t>(count)) != ESP_OK) {
      result = ESP_FAIL;  // the other end went away, for example the player skipped the track
      // If no newer start has replaced this one, the player was stopped or something else took
      // over: the card's track is no longer what is playing.
      if (tracked != nullptr && tracked->generation == this->generation_.load()) {
        std::lock_guard<std::mutex> lock(this->mutex_);
        this->cur_valid_ = false;
      }
      break;
    }
    if (tracked != nullptr && tracked->generation == this->generation_.load())
      this->sent_.fetch_add(static_cast<uint32_t>(count));
  }
  if (result == ESP_OK) {
    httpd_resp_send_chunk(req, nullptr, 0);
    if (tracked != nullptr && tracked->generation == this->generation_.load())
      this->eof_.store(true);
  }
  free(buffer);
  fclose(file);
  return result;
}

esp_err_t SDMusic::handle_file_get_(httpd_req_t *req) {
  auto *self = static_cast<SDMusic *>(req->user_ctx);
  if (!self->allowed_(req))
    return ESP_OK;
  return self->send_file_(req, path_after(req, "/file/"));
}

esp_err_t SDMusic::handle_audio_get_(httpd_req_t *req) {
  auto *self = static_cast<SDMusic *>(req->user_ctx);
  if (!from_this_device(req))
    return send_text(req, "403 Forbidden", "Only for the player itself");
  // Requests made by play_from_ say which start and which track they belong to.
  const std::string generation = query_value(req, "g");
  if (generation.empty())
    return self->send_file_(req, path_after(req, "/sd/"));
  Tracked tracked;
  tracked.generation = static_cast<uint32_t>(strtoul(generation.c_str(), nullptr, 10));
  tracked.index = static_cast<uint16_t>(strtoul(query_value(req, "i").c_str(), nullptr, 10));
  tracked.from = static_cast<uint32_t>(strtoul(query_value(req, "from").c_str(), nullptr, 10));
  tracked.base_ms = static_cast<uint32_t>(strtoul(query_value(req, "t").c_str(), nullptr, 10));
  return self->send_file_(req, path_after(req, "/sd/"), &tracked);
}

esp_err_t SDMusic::handle_file_put_(httpd_req_t *req) {
  auto *self = static_cast<SDMusic *>(req->user_ctx);
  if (!self->allowed_(req))
    return ESP_FAIL;  // closes the connection, so an upload is not read to its end first
  const std::string path = path_after(req, "/file/");
  if (!self->is_mounted())
    return send_text(req, "503 Service Unavailable", "No card");
  if (!safe_path(path) || path.back() == '/')
    return send_text(req, "400 Bad Request", "Bad path");
  const std::string full = full_path(path);
  if (!make_parent_dirs(full))
    return send_text(req, "500 Internal Server Error", "Could not make the folder");
  FILE *file = fopen(full.c_str(), "wb");
  if (file == nullptr)
    return send_text(req, "500 Internal Server Error", "Could not create the file");
  auto *buffer = static_cast<char *>(malloc(UPLOAD_CHUNK));
  if (buffer == nullptr) {
    fclose(file);
    unlink(full.c_str());
    return send_text(req, "500 Internal Server Error", "Out of memory");
  }
  size_t remaining = req->content_len;
  bool ok = true;
  int timeouts = 0;
  while (remaining > 0) {
    int got = httpd_req_recv(req, buffer, std::min(remaining, UPLOAD_CHUNK));
    if (got == HTTPD_SOCK_ERR_TIMEOUT && ++timeouts < 3)
      continue;
    if (got <= 0 || fwrite(buffer, 1, static_cast<size_t>(got), file) != static_cast<size_t>(got)) {
      ok = false;
      break;
    }
    timeouts = 0;
    remaining -= static_cast<size_t>(got);
  }
  free(buffer);
  if (fclose(file) != 0)
    ok = false;
  if (!ok) {
    unlink(full.c_str());
    ESP_LOGW(TAG, "Upload of %s failed", path.c_str());
    return send_text(req, "500 Internal Server Error", "Upload failed. Is the card full?");
  }
  ESP_LOGI(TAG, "Uploaded %s (%u bytes)", path.c_str(), static_cast<unsigned>(req->content_len));
  return send_text(req, "200 OK", "ok");
}

// A new firmware, sent as the body of the request: the file ESPHome calls firmware.ota.bin. It is
// written to the spare half of the flash, checked, and started with a restart; the half that is
// running now is untouched until then, so a failed or cut-off upload changes nothing.
esp_err_t SDMusic::handle_firmware_put_(httpd_req_t *req) {
  auto *self = static_cast<SDMusic *>(req->user_ctx);
  if (!self->allowed_(req))
    return ESP_FAIL;
  const esp_partition_t *target = esp_ota_get_next_update_partition(nullptr);
  if (target == nullptr)
    return send_text(req, "500 Internal Server Error", "This player has no room for an update");
  if (req->content_len < 100000 || req->content_len > target->size)
    return send_text(req, "400 Bad Request", "That is not a firmware file for this player");
  auto *buffer = static_cast<char *>(malloc(UPLOAD_CHUNK));
  if (buffer == nullptr)
    return send_text(req, "500 Internal Server Error", "Out of memory");
  esp_ota_handle_t handle = 0;
  bool begun = false, ok = true;
  const char *problem = "The upload was cut off";
  size_t remaining = req->content_len;
  int timeouts = 0;
  while (remaining > 0) {
    const int got = httpd_req_recv(req, buffer, std::min(remaining, UPLOAD_CHUNK));
    if (got == HTTPD_SOCK_ERR_TIMEOUT && ++timeouts < 3)
      continue;
    if (got <= 0) {
      ok = false;
      break;
    }
    timeouts = 0;
    if (!begun) {
      // Every ESP32 program starts with this byte. A wrong file is refused before anything is erased.
      if (static_cast<uint8_t>(buffer[0]) != 0xE9) {
        free(buffer);
        return send_text(req, "400 Bad Request", "That is not a firmware file (use firmware.ota.bin)");
      }
      if (esp_ota_begin(target, OTA_WITH_SEQUENTIAL_WRITES, &handle) != ESP_OK) {
        free(buffer);
        // In a build with ESPHome's own updater, a firmware that has just been put on is on trial
        // for its first minute or so, and no other may be written until it has passed.
        esp_ota_img_states_t running_state = ESP_OTA_IMG_UNDEFINED;
        if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &running_state) == ESP_OK &&
            running_state == ESP_OTA_IMG_PENDING_VERIFY)
          return send_text(req, "503 Service Unavailable",
                           "The player was updated a moment ago and is still checking that firmware. Try again in a minute.");
        return send_text(req, "500 Internal Server Error", "Could not start the update");
      }
      begun = true;
    }
    if (esp_ota_write(handle, buffer, static_cast<size_t>(got)) != ESP_OK) {
      ok = false;
      problem = "Could not write the update";
      break;
    }
    remaining -= static_cast<size_t>(got);
  }
  free(buffer);
  if (!ok) {
    if (begun)
      esp_ota_abort(handle);
    ESP_LOGW(TAG, "Firmware upload failed: %s", problem);
    return send_text(req, "500 Internal Server Error", problem);
  }
  // esp_ota_end checks the file's own checksum.
  if (esp_ota_end(handle) != ESP_OK)
    return send_text(req, "400 Bad Request", "The file is damaged or not for this chip; nothing was changed");
  if (esp_ota_set_boot_partition(target) != ESP_OK)
    return send_text(req, "500 Internal Server Error", "Could not switch to the new firmware");
  ESP_LOGI(TAG, "New firmware received (%u bytes): restarting", static_cast<unsigned>(req->content_len));
  const esp_err_t sent = send_text(req, "200 OK", "ok");
  self->run_in_loop_([self]() {
    self->stop();
    App.safe_reboot();
  });
  return sent;
}

esp_err_t SDMusic::handle_file_delete_(httpd_req_t *req) {
  auto *self = static_cast<SDMusic *>(req->user_ctx);
  if (!self->allowed_(req))
    return ESP_OK;
  const std::string path = path_after(req, "/file/");
  if (!self->is_mounted())
    return send_text(req, "503 Service Unavailable", "No card");
  if (!safe_path(path) || path == "/")
    return send_text(req, "400 Bad Request", "Bad path");
  if (!remove_tree(full_path(path), 0))
    return send_text(req, "500 Internal Server Error", "Could not delete it");
  ESP_LOGI(TAG, "Deleted %s", path.c_str());
  return send_text(req, "200 OK", "ok");
}

}  // namespace esphome::sd_music

#endif  // USE_ESP32
