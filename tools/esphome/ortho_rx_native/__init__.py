"""Select the exact upstream Ortho RX candidate, with an A/B flag."""
from pathlib import Path
import esphome.codegen as cg
from esphome.components import esp32
import esphome.config_validation as cv

DEPENDENCIES = ["esp32_hosted"]
CONFIG_SCHEMA = cv.Schema({
    cv.Required("single_copy"): cv.boolean,
})

async def to_code(config):
    source = Path(__file__).resolve().parent
    for filename in ("CMakeLists.txt", "idf_component.yml"):
        esp32.add_extra_build_file(f"components/ortho_rx_native/{filename}", source / filename)
    esp32.add_idf_sdkconfig_option("CONFIG_ESP_HOSTED_HOST_SDIO_RX_SINGLE_COPY", config["single_copy"])
    esp32.add_idf_sdkconfig_option("CONFIG_ESP_HOSTED_HOST_SDIO_RX_STREAMING_MODE", True)
