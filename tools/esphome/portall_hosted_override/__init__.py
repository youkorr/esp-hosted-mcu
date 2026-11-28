"""Force the instrumented ESP-Hosted dependency across the IDF graph."""
from pathlib import Path

from esphome.components import esp32
import esphome.config_validation as cv

DEPENDENCIES = ["esp32_hosted"]
CONFIG_SCHEMA = cv.Schema({})


async def to_code(config):
    source = Path(__file__).resolve().parent
    for filename in ("CMakeLists.txt", "idf_component.yml"):
        esp32.add_extra_build_file(
            f"components/portall_hosted_override/{filename}", source / filename
        )
