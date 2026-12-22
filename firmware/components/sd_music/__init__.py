"""sd_music: play folders of music from a microSD card and manage the card from a web page.

The card is mounted as a FAT filesystem. Two small HTTP servers are started:
  - a loopback-only one that hands audio files to ESPHome's own audio_http media source, so the
    existing decoder, playlist and resampler are used unchanged;
  - one for people: a page to browse, upload, delete, start a folder and assign NFC cards.
"""

import esphome.codegen as cg
from esphome.components import media_player, socket
from esphome.components.access import Access
from esphome.components.esp32 import (
    add_idf_sdkconfig_option,
    include_builtin_idf_component,
    require_vfs_dir,
)
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_MODE
from esphome import pins

CODEOWNERS = []
DEPENDENCIES = ["esp32", "media_player", "network"]

CONF_CLK_PIN = "clk_pin"
CONF_CMD_PIN = "cmd_pin"
CONF_D0_PIN = "d0_pin"
CONF_CS_PIN = "cs_pin"
CONF_MEDIA_PLAYER = "media_player"
CONF_WEB_PORT = "web_port"
CONF_AUDIO_PORT = "audio_port"
CONF_PLAYER_BUFFER_SIZE = "player_buffer_size"
CONF_WEB_USERNAME = "web_username"
CONF_WEB_PASSWORD = "web_password"

def _need_folders(config):
    # ESPHome switches off folder functions (opendir, mkdir, rmdir) unless a component asks.
    require_vfs_dir()
    return config


sd_music_ns = cg.esphome_ns.namespace("sd_music")
SDMusic = sd_music_ns.class_("SDMusic", cg.Component)
BusMode = sd_music_ns.enum("BusMode", is_class=True)
MODES = {"sdmmc": BusMode.SDMMC, "spi": BusMode.SPI}

CONF_ACCESS = "access"
AUTO_LOAD = ["access"]


def _one_password(config):
    if CONF_WEB_PASSWORD in config and CONF_ACCESS in config:
        raise cv.Invalid("Give web_password or access, not both")
    return config


CONFIG_SCHEMA = cv.All(
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(SDMusic),
            # sdmmc: one data line, about twice as fast, needs the socket wired straight to the chip.
            # spi: slower, works through the one-way level shifters found on many breakout boards.
            cv.Optional(CONF_MODE, default="sdmmc"): cv.enum(MODES, lower=True),
            cv.Required(CONF_CLK_PIN): pins.internal_gpio_output_pin_number,
            cv.Required(CONF_CMD_PIN): pins.internal_gpio_output_pin_number,  # MOSI
            cv.Required(CONF_D0_PIN): pins.internal_gpio_input_pin_number,  # MISO
            cv.Required(CONF_CS_PIN): pins.internal_gpio_output_pin_number,  # CS / DAT3
            cv.Required(CONF_MEDIA_PLAYER): cv.use_id(media_player.MediaPlayer),
            cv.Optional(CONF_WEB_PORT, default=8080): cv.port,
            cv.Optional(CONF_AUDIO_PORT, default=8081): cv.port,
            # The buffer_size of the audio_http source that plays the files. The player reads that
            # far ahead, so it is taken off what has been read to tell how far a track has played.
            # With a password the web page asks for it (the browser's own name-and-password box).
            # Without one, anyone on the same network can use the page.
            cv.Optional(CONF_WEB_USERNAME, default="boomlet"): cv.All(
                cv.string_strict, cv.Length(min=1, max=32)
            ),
            cv.Optional(CONF_WEB_PASSWORD): cv.All(
                cv.string_strict, cv.Length(min=8, max=64)
            ),
            # Instead of web_password: take the password from the access component, which makes
            # one on the player and lets the page change it.
            cv.Optional(CONF_ACCESS): cv.use_id(Access),
            cv.Optional(CONF_PLAYER_BUFFER_SIZE, default=50000): cv.int_range(
                min=0, max=4000000
            ),
        }
    ).extend(cv.COMPONENT_SCHEMA),
    cv.only_on_esp32,
    _need_folders,
    _one_password,
    # ESPHome sizes the chip's pool of network connections from what each component says it
    # needs. Two web servers: each listens, and each has a small UDP control socket.
    socket.consume_sockets(2, "sd_music", socket.SocketType.TCP_LISTEN),
    socket.consume_sockets(2, "sd_music", socket.SocketType.UDP),
    # Up to 4 browsers on the page, and both ends of the player's own connection for the audio.
    socket.consume_sockets(6, "sd_music"),
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(var.set_mode(config[CONF_MODE]))
    cg.add(
        var.set_pins(
            config[CONF_CLK_PIN],
            config[CONF_CMD_PIN],
            config[CONF_D0_PIN],
            config[CONF_CS_PIN],
        )
    )
    cg.add(var.set_ports(config[CONF_WEB_PORT], config[CONF_AUDIO_PORT]))
    cg.add(var.set_player_buffer(config[CONF_PLAYER_BUFFER_SIZE]))
    if CONF_WEB_PASSWORD in config:
        cg.add(var.set_web_login(config[CONF_WEB_USERNAME], config[CONF_WEB_PASSWORD]))
    if CONF_ACCESS in config:
        cg.add(var.set_access(await cg.get_variable(config[CONF_ACCESS]), config[CONF_WEB_USERNAME]))
    player = await cg.get_variable(config[CONF_MEDIA_PLAYER])
    cg.add(var.set_media_player(player))

    # ESPHome leaves these parts of ESP-IDF out of the build unless something asks for them.
    for name in (
        "fatfs",
        "sdmmc",
        "wear_levelling",
        "esp_driver_sdmmc",
        "esp_driver_sdspi",
        "esp_http_server",
        "app_update",
    ):
        include_builtin_idf_component(name)

    add_idf_sdkconfig_option("CONFIG_FATFS_LFN_HEAP", True)
    add_idf_sdkconfig_option("CONFIG_FATFS_MAX_LFN", 255)
    add_idf_sdkconfig_option("CONFIG_FATFS_API_ENCODING_UTF_8", True)
    add_idf_sdkconfig_option("CONFIG_HTTPD_MAX_URI_LEN", 1024)
    add_idf_sdkconfig_option("CONFIG_HTTPD_MAX_REQ_HDR_LEN", 1024)
    add_idf_sdkconfig_option("CONFIG_LWIP_NETIF_LOOPBACK", True)
