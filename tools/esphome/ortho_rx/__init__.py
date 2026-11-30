"""Application-independent experimental ESP32-P4 SDIO RX configuration."""
from pathlib import Path

import esphome.codegen as cg
from esphome.components import esp32
import esphome.config_validation as cv
import esphome.final_validate as fv
from esphome.const import CONF_ID

DEPENDENCIES = ["esp32_hosted"]
ns = cg.esphome_ns.namespace("ortho_rx")
OrthoRx = ns.class_("OrthoRx", cg.PollingComponent)

AFFINITY = {"scheduler": 0, "core0": 1, "split": 2}
MEMORY = {"existing": 0, "sram_preferred": 1}
OPTIONS = (
    "CONFIG_PORTALL_P4_SDIO_AFFINITY",
    "CONFIG_PORTALL_P4_RX_SRAM",
    "CONFIG_PORTALL_P4_RX_ENGINE",
    "CONFIG_ESP_HOSTED_HOST_SDIO_RX_STAGING_SLOTS",
    "CONFIG_ESP_HOSTED_HOST_SDIO_RX_STREAMING_MODE",
    "CONFIG_ESP_HOSTED_HOST_SDIO_RX_NONE",
    "CONFIG_ESP_HOSTED_HOST_SDIO_RX_MAX_SIZE",
    "CONFIG_ORTHO_RX_DIAGNOSTICS",
    "CONFIG_ORTHO_TX_ACK_BATCH",
    "CONFIG_ORTHO_SDIO_RX_CHAIN",
    "CONFIG_ORTHO_SDIO_RX_LAZY_CLEAR",
)
CONFIG_SCHEMA = cv.All(
    cv.Schema({
        cv.GenerateID(): cv.declare_id(OrthoRx),
        cv.Optional("single_copy", default=True): cv.boolean,
        cv.Optional("affinity", default="split"): cv.one_of(*AFFINITY, lower=True),
        cv.Optional("memory", default="sram_preferred"): cv.one_of(*MEMORY, lower=True),
        cv.Optional("staging_slots", default=3): cv.int_range(min=1, max=8),
        cv.Optional("diagnostics", default=False): cv.boolean,
        cv.Optional("tx_ack_batch", default=True): cv.boolean,
        # V5: SDIO reads taken back to back while the C6 already holds more,
        # instead of one interrupt per read. 0 is V4's behaviour.
        cv.Optional("rx_chain", default=4): cv.int_range(min=0, max=16),
        # V6: the C6's NEW_PACKET interrupt is cleared only once it is empty,
        # so no clear sits between its announcement and the read it waits
        # on. On by default whenever rx_chain is, which it needs.
        cv.Optional("rx_lazy_clear"): cv.boolean,
    }).extend(cv.polling_component_schema("10s")),
    esp32.only_on_variant(supported="ESP32P4"),
    lambda config: _lazy_needs_chain(config),
)

def _lazy_needs_chain(config):
    if config.get("rx_lazy_clear") and config["rx_chain"] == 0:
        raise cv.Invalid("rx_lazy_clear needs rx_chain of 1 or more")
    return config

def _lazy_clear(config):
    return config.get("rx_lazy_clear", config["rx_chain"] > 0)

def _final_validate(config):
    full = fv.full_config.get()
    if "portall_hosted_override" in full:
        raise cv.Invalid("Use ortho_rx instead of portall_hosted_override, not both")
    manual = full.get("esp32", {}).get("framework", {}).get("sdkconfig_options", {})
    conflicts = [key for key in OPTIONS if key in manual]
    if conflicts:
        raise cv.Invalid("Remove SDK options managed by ortho_rx: " + ", ".join(conflicts))
    return config

FINAL_VALIDATE_SCHEMA = _final_validate

async def to_code(config):
    source = Path(__file__).resolve().parent
    for filename in ("CMakeLists.txt", "idf_component.yml"):
        esp32.add_extra_build_file(f"components/ortho_rx/{filename}", source / filename)
    esp32.add_idf_sdkconfig_option(OPTIONS[0], AFFINITY[config["affinity"]])
    esp32.add_idf_sdkconfig_option(OPTIONS[1], MEMORY[config["memory"]])
    esp32.add_idf_sdkconfig_option(OPTIONS[2], config["single_copy"])
    esp32.add_idf_sdkconfig_option(OPTIONS[3], config["staging_slots"])
    esp32.add_idf_sdkconfig_option(OPTIONS[4], True)
    esp32.add_idf_sdkconfig_option("CONFIG_ORTHO_RX_DIAGNOSTICS", config["diagnostics"])
    esp32.add_idf_sdkconfig_option("CONFIG_ORTHO_TX_ACK_BATCH", config["tx_ack_batch"])
    esp32.add_idf_sdkconfig_option("CONFIG_ORTHO_SDIO_RX_CHAIN", config["rx_chain"])
    esp32.add_idf_sdkconfig_option("CONFIG_ORTHO_SDIO_RX_LAZY_CLEAR", _lazy_clear(config))
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
