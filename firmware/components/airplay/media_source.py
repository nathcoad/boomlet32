import logging
from pathlib import Path

import esphome.codegen as cg
from esphome.components import media_source, socket
from esphome.components.esp32 import include_builtin_idf_component
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_NAME, CONF_PORT
from esphome.core import CORE

AUTO_LOAD = ["audio"]
DEPENDENCIES = ["esp32", "network", "mdns"]

CONF_RSA_KEY_FILE = "rsa_key_file"
# Used when rsa_key_file is not given and this file is there, next to the YAML file.
DEFAULT_KEY_FILE = "airplay-key.pem"

_LOGGER = logging.getLogger(__name__)

airplay_ns = cg.esphome_ns.namespace("airplay_source")
AirplayMediaSource = airplay_ns.class_(
    "AirplayMediaSource", cg.Component, media_source.MediaSource
)


def _key_file(value):
    path = Path(CORE.relative_config_path(cv.string(value)))
    if not path.is_file():
        raise cv.Invalid(f"No such file: {path}")
    text = path.read_text(encoding="ascii", errors="replace")
    if "BEGIN RSA PRIVATE KEY" not in text:
        raise cv.Invalid(
            "The file must hold an RSA private key in PEM form (BEGIN RSA PRIVATE KEY)"
        )
    return str(path)


CONFIG_SCHEMA = cv.All(
    media_source.media_source_schema(AirplayMediaSource).extend(
        {
            # The name phones show. Defaults to the device's friendly name, read on the device
            # because name_add_mac_suffix only completes it there.
            cv.Optional(CONF_NAME): cv.string_strict,
            cv.Optional(CONF_PORT, default=5000): cv.port,
            # For senders that refuse to send unencrypted audio, which includes iPhones: the RSA
            # private key of the original AirPort Express, which this project does not include.
            # Without this option a file called airplay-key.pem next to the YAML file is used if
            # it is there; tools/fetch-airplay-key.py writes it. See the README.
            cv.Optional(CONF_RSA_KEY_FILE): _key_file,
        }
    ).extend(cv.COMPONENT_SCHEMA),
    cv.only_on_esp32,
    # ESPHome sizes the chip's pool of network connections from what each component says it
    # needs. Unsaid, the pool is too small and connections are refused once everything runs.
    socket.consume_sockets(1, "airplay", socket.SocketType.TCP_LISTEN),
    socket.consume_sockets(3, "airplay"),  # RaopServer::MAX_CONNECTIONS
    socket.consume_sockets(3, "airplay", socket.SocketType.UDP),  # audio, control, timing
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await media_source.register_media_source(var, config)
    if CONF_NAME in config:
        cg.add(var.set_name(config[CONF_NAME]))
    cg.add(var.set_port(config[CONF_PORT]))
    key_file = config.get(CONF_RSA_KEY_FILE)
    if key_file is None:
        default = Path(CORE.relative_config_path(DEFAULT_KEY_FILE))
        if default.is_file():
            key_file = _key_file(DEFAULT_KEY_FILE)
    if key_file is not None:
        pem = Path(key_file).read_text(encoding="ascii")
        cg.add(var.set_rsa_key(pem))
        _LOGGER.info("AirPlay: this firmware contains the key in %s", key_file)
    else:
        _LOGGER.warning(
            "AirPlay: no key file, so iPhones will not connect "
            "(see tools/fetch-airplay-key.py and the README)"
        )
    include_builtin_idf_component("mbedtls")
