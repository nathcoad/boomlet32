"""usb_audio: the player as a USB speaker.

Plugged into a computer or phone, the player shows up as a sound output and plays what is sent to
it. The USB socket is taken over only when enable() is called (the player's menu does that), so
until then it serves flashing and logs as usual.

Uses Espressif's usb_device_uac component, which brings TinyUSB with it. Do not combine with
ESPHome's own `tinyusb:` component: both would claim the socket.
"""

from esphome import automation
import esphome.codegen as cg
from esphome.components import esp32, media_source
from esphome.components.esp32 import (
    VARIANT_ESP32S2,
    VARIANT_ESP32S3,
    add_idf_component,
    add_idf_sdkconfig_option,
)
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_NAME
from esphome.core import CORE

AUTO_LOAD = ["audio"]
DEPENDENCIES = ["esp32"]
CONFLICTS_WITH = ["tinyusb", "usb_host"]

CONF_APPLE_HOSTS = "apple_hosts"
CONF_ON_ENABLED = "on_enabled"
CONF_ENABLE_AT_START = "enable_at_start"

usb_audio_ns = cg.esphome_ns.namespace("usb_audio")
UsbAudioMediaSource = usb_audio_ns.class_(
    "UsbAudioMediaSource", cg.Component, media_source.MediaSource
)

CONFIG_SCHEMA = cv.All(
    media_source.media_source_schema(UsbAudioMediaSource).extend(
        {
            # The name the computer or phone shows. Defaults to the device's friendly name.
            cv.Optional(CONF_NAME): cv.All(cv.string_strict, cv.Length(min=1, max=31)),
            # Macs (and, it is assumed, iPhones and iPads) want the speed feedback in another
            # number format than Windows, Linux and Android. It is fixed when the firmware is built.
            cv.Optional(CONF_APPLE_HOSTS, default=True): cv.boolean,
            # True takes the USB socket at every start: no flashing or logs over USB at all then.
            cv.Optional(CONF_ENABLE_AT_START, default=False): cv.boolean,
            # Runs when the socket has been taken over as a USB speaker.
            cv.Optional(CONF_ON_ENABLED): automation.validate_automation(single=True),
        }
    ).extend(cv.COMPONENT_SCHEMA),
    esp32.only_on_variant(supported=[VARIANT_ESP32S2, VARIANT_ESP32S3]),
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await media_source.register_media_source(var, config)
    cg.add(var.set_enable_at_start(config[CONF_ENABLE_AT_START]))
    if CONF_ON_ENABLED in config:
        await automation.build_automation(
            var.get_enabled_trigger(), [], config[CONF_ON_ENABLED]
        )

    add_idf_component(name="espressif/usb_device_uac", ref="1.3.2")
    name = config.get(CONF_NAME, CORE.friendly_name or CORE.name)[:31]
    add_idf_sdkconfig_option("CONFIG_UAC_TUSB_MANUFACTURER", "boomlet32")
    add_idf_sdkconfig_option("CONFIG_UAC_TUSB_PRODUCT", name)
    add_idf_sdkconfig_option("CONFIG_UAC_TUSB_SERIAL_NUM", "boomlet32")
    add_idf_sdkconfig_option("CONFIG_UAC_SPEAKER_CHANNEL_NUM", 2)
    add_idf_sdkconfig_option("CONFIG_UAC_MIC_CHANNEL_NUM", 0)
    add_idf_sdkconfig_option("CONFIG_UAC_SAMPLE_RATE", 48000)
    add_idf_sdkconfig_option("CONFIG_UAC_SUPPORT_MACOS", config[CONF_APPLE_HOSTS])
