"""The player's own password: made at first start, kept on the player, shown on its screen.

Firmware that is published ready-made cannot hold a password, because everyone's player would
share it. With this component each player makes a random one the first time it starts and keeps
it. It is the password of the web page (sd_music takes it from here) and of the Wi-Fi network the
player starts by itself. It can be changed from the web page, and a factory reset makes a new one.

A fixed `password:` can be given instead, for firmware you build for yourself.
"""

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_PASSWORD

CODEOWNERS = []
DEPENDENCIES = ["esp32"]

CONF_OWN_NETWORK = "own_network"

access_ns = cg.esphome_ns.namespace("access")
Access = access_ns.class_("Access", cg.Component)

CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(Access),
        # Fixed password instead of one made on the player.
        cv.Optional(CONF_PASSWORD): cv.All(cv.string_strict, cv.Length(min=8, max=32)),
        # Also make it the password of the network the player starts by itself (wifi: ap:).
        cv.Optional(CONF_OWN_NETWORK, default=True): cv.boolean,
    }
).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    if CONF_PASSWORD in config:
        cg.add(var.set_fixed_password(config[CONF_PASSWORD]))
    cg.add(var.set_own_network(config[CONF_OWN_NETWORK]))
