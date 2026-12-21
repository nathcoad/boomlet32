from pathlib import Path

import esphome.codegen as cg
from esphome.components import media_source
from esphome.components.esp32 import include_builtin_idf_component
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_NAME, CONF_PORT
from esphome.core import CORE

AUTO_LOAD = ["audio"]
DEPENDENCIES = ["esp32", "network", "mdns"]

CONF_RSA_KEY_FILE = "rsa_key_file"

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
            # The name phones show. Defaults to the device's friendly name.
            cv.Optional(CONF_NAME): cv.string_strict,
            cv.Optional(CONF_PORT, default=5000): cv.port,
            # Only for senders that refuse to send unencrypted audio: the RSA private key of the
            # original AirPort Express, which this project does not include. See the README.
            cv.Optional(CONF_RSA_KEY_FILE): _key_file,
        }
    ).extend(cv.COMPONENT_SCHEMA),
    cv.only_on_esp32,
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await media_source.register_media_source(var, config)
    cg.add(var.set_name(config.get(CONF_NAME, CORE.friendly_name or CORE.name)))
    cg.add(var.set_port(config[CONF_PORT]))
    if CONF_RSA_KEY_FILE in config:
        pem = Path(config[CONF_RSA_KEY_FILE]).read_text(encoding="ascii")
        cg.add(var.set_rsa_key(pem))
    include_builtin_idf_component("mbedtls")
