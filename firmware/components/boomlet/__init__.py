"""boomlet: the boomlet32 player's behaviour in one place.

ESPHome's own components do the hardware and the audio. This component decides what the cards,
buttons and knob do, where music comes from (the microSD card or Music Assistant), and what the
screen shows. The YAML file only wires pins to it.
"""

from esphome import automation
import esphome.codegen as cg
from esphome.components import (
    binary_sensor,
    font,
    media_player,
    sensor,
    switch,
    text_sensor,
)
import esphome.config_validation as cv
from esphome.const import CONF_ID

from ..airplay.media_source import AirplayMediaSource
from ..sd_music import SDMusic
from ..usb_audio.media_source import UsbAudioMediaSource
from ..access import Access

CODEOWNERS = []
DEPENDENCIES = ["media_player", "display"]
AUTO_LOAD = ["sensor", "text_sensor", "binary_sensor", "switch"]

CONF_LOCAL_PLAYER = "local_player"
CONF_GROUP_PLAYER = "group_player"
CONF_SD_MUSIC = "sd_music"
CONF_AIRPLAY = "airplay"
CONF_USB_AUDIO = "usb_audio"
CONF_ACCESS = "access"
CONF_RESET_BUTTON = "reset_button"
CONF_ONLINE = "online"
CONF_TITLE = "title"
CONF_ARTIST = "artist"
CONF_ALBUM = "album"
CONF_PROGRESS = "progress"
CONF_DURATION = "duration"
CONF_BATTERY = "battery"
CONF_CHARGING = "charging"
CONF_IP_ADDRESS = "ip_address"
CONF_AMP_SWITCH = "amp_switch"
CONF_FONT_SMALL = "font_small"
CONF_FONT_MEDIUM = "font_medium"
CONF_SCREEN_TIMEOUT = "screen_timeout"
CONF_AMP_TIMEOUT = "amp_timeout"
CONF_PAUSE_ON_CARD_REMOVED = "pause_on_card_removed"
CONF_RESUME_SAME_CARD = "resume_same_card"
CONF_ON_ONLINE_CARD = "on_online_card"
CONF_ON_SCREEN = "on_screen"
CONF_SLEEP_AFTER = "sleep_after"
CONF_ON_SLEEP = "on_sleep"

boomlet_ns = cg.esphome_ns.namespace("boomlet")
Boomlet = boomlet_ns.class_("Boomlet", cg.Component)

CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(Boomlet),
        # The speaker_source player that makes the sound.
        cv.Required(CONF_LOCAL_PLAYER): cv.use_id(media_player.MediaPlayer),
        # The Sendspin group player: play, pause and skip go to Music Assistant through it.
        cv.Optional(CONF_GROUP_PLAYER): cv.use_id(media_player.MediaPlayer),
        cv.Optional(CONF_SD_MUSIC): cv.use_id(SDMusic),
        cv.Optional(CONF_AIRPLAY): cv.use_id(AirplayMediaSource),
        # Adds "USB speaker" to the menu.
        cv.Optional(CONF_USB_AUDIO): cv.use_id(UsbAudioMediaSource),
        # The player's own password (components/access): shown on the second Info page.
        cv.Optional(CONF_ACCESS): cv.use_id(Access),
        # Held from the moment the power is switched on, for ten seconds, this button makes the
        # player forget everything stored on it. Needs access.
        cv.Optional(CONF_RESET_BUTTON): cv.use_id(binary_sensor.BinarySensor),
        # On when Home Assistant and Music Assistant can both be reached.
        cv.Optional(CONF_ONLINE): cv.use_id(binary_sensor.BinarySensor),
        cv.Optional(CONF_TITLE): cv.use_id(text_sensor.TextSensor),
        cv.Optional(CONF_ARTIST): cv.use_id(text_sensor.TextSensor),
        cv.Optional(CONF_ALBUM): cv.use_id(text_sensor.TextSensor),
        cv.Optional(CONF_PROGRESS): cv.use_id(sensor.Sensor),
        cv.Optional(CONF_DURATION): cv.use_id(sensor.Sensor),
        cv.Optional(CONF_BATTERY): cv.use_id(sensor.Sensor),
        cv.Optional(CONF_CHARGING): cv.use_id(binary_sensor.BinarySensor),
        cv.Optional(CONF_IP_ADDRESS): cv.use_id(text_sensor.TextSensor),
        # Switched on while there is sound and off again after amp_timeout of silence.
        cv.Optional(CONF_AMP_SWITCH): cv.use_id(switch.Switch),
        cv.Required(CONF_FONT_SMALL): cv.use_id(font.Font),
        cv.Required(CONF_FONT_MEDIUM): cv.use_id(font.Font),
        cv.Optional(
            CONF_SCREEN_TIMEOUT, default="120s"
        ): cv.positive_time_period_milliseconds,
        cv.Optional(
            CONF_AMP_TIMEOUT, default="30s"
        ): cv.positive_time_period_milliseconds,
        cv.Optional(CONF_PAUSE_ON_CARD_REMOVED, default=True): cv.boolean,
        cv.Optional(CONF_RESUME_SAME_CARD, default=True): cv.boolean,
        # A card with no folder on the microSD card: x is the id to give Home Assistant.
        cv.Optional(CONF_ON_ONLINE_CARD): automation.validate_automation(single=True),
        # The screen should turn on (x true) or off (x false).
        cv.Optional(CONF_ON_SCREEN): automation.validate_automation(single=True),
        # After this long with nothing playing, no button pressed and no USB power, on_sleep runs.
        cv.Optional(CONF_SLEEP_AFTER): cv.positive_time_period_milliseconds,
        cv.Optional(CONF_ON_SLEEP): automation.validate_automation(single=True),
    }
).extend(cv.COMPONENT_SCHEMA)

_POINTERS = (
    CONF_LOCAL_PLAYER,
    CONF_GROUP_PLAYER,
    CONF_SD_MUSIC,
    CONF_AIRPLAY,
    CONF_USB_AUDIO,
    CONF_ACCESS,
    CONF_RESET_BUTTON,
    CONF_ONLINE,
    CONF_TITLE,
    CONF_ARTIST,
    CONF_ALBUM,
    CONF_PROGRESS,
    CONF_DURATION,
    CONF_BATTERY,
    CONF_CHARGING,
    CONF_IP_ADDRESS,
    CONF_AMP_SWITCH,
    CONF_FONT_SMALL,
    CONF_FONT_MEDIUM,
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    for key in _POINTERS:
        if key in config:
            item = await cg.get_variable(config[key])
            cg.add(getattr(var, f"set_{key}")(item))
    cg.add(var.set_screen_timeout(config[CONF_SCREEN_TIMEOUT]))
    cg.add(var.set_amp_timeout(config[CONF_AMP_TIMEOUT]))
    cg.add(var.set_pause_on_card_removed(config[CONF_PAUSE_ON_CARD_REMOVED]))
    cg.add(var.set_resume_same_card(config[CONF_RESUME_SAME_CARD]))
    if CONF_ON_ONLINE_CARD in config:
        await automation.build_automation(
            var.get_online_card_trigger(),
            [(cg.std_string, "x")],
            config[CONF_ON_ONLINE_CARD],
        )
    if CONF_SLEEP_AFTER in config:
        cg.add(var.set_sleep_after(config[CONF_SLEEP_AFTER]))
    if CONF_ON_SLEEP in config:
        await automation.build_automation(
            var.get_sleep_trigger(), [], config[CONF_ON_SLEEP]
        )
    if CONF_ON_SCREEN in config:
        await automation.build_automation(
            var.get_screen_trigger(), [(bool, "x")], config[CONF_ON_SCREEN]
        )
