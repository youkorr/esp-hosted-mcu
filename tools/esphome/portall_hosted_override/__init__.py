"""Pin the Ortho RX driver and report native ESPHome diagnostics."""
from pathlib import Path

import esphome.codegen as cg
from esphome.components import esp32
import esphome.config_validation as cv
from esphome.const import CONF_ID

DEPENDENCIES = ["esp32_hosted"]
ns = cg.esphome_ns.namespace("portall_hosted_override")
PortallHostedOverride = ns.class_("PortallHostedOverride", cg.PollingComponent)
CONFIG_SCHEMA = cv.Schema({
    cv.GenerateID(): cv.declare_id(PortallHostedOverride),
}).extend(cv.polling_component_schema("10s"))


async def to_code(config):
    source = Path(__file__).resolve().parent
    for filename in ("CMakeLists.txt", "idf_component.yml"):
        esp32.add_extra_build_file(
            f"components/portall_hosted_override/{filename}", source / filename
        )
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
