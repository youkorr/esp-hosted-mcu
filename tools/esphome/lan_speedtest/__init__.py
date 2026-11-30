"""Opt-in, bounded LAN TCP benchmark independent of the display application."""
import ipaddress
import re

import esphome.codegen as cg
from esphome.components import esp32, socket
import esphome.config_validation as cv
from esphome.const import CONF_ID, CONF_PORT

DEPENDENCIES = ["network"]
AUTO_LOAD = ["socket"]
ns = cg.esphome_ns.namespace("lan_speedtest")
SpeedTest = ns.class_("SpeedTest", cg.Component)


def key(value):
    value = cv.string_strict(value)
    if not re.fullmatch(r"[a-fA-F0-9]{64}", value):
        raise cv.Invalid("Use a 64-digit hex key (openssl rand -hex 32)")
    return value


def peer_ipv4(value):
    value = cv.string_strict(value)
    try:
        addr = ipaddress.IPv4Address(value)
    except ValueError as exc:
        raise cv.Invalid("Expected a numeric IPv4 address for the PST1 peer") from exc
    if addr.is_unspecified or addr.is_loopback or addr.is_multicast or int(addr) == 0xffffffff:
        raise cv.Invalid("Expected a remote unicast IPv4 address")
    return str(addr)


def count_sockets(config):
    config = socket.consume_sockets(1, "lan_speedtest")(config)
    if "peer" not in config:
        config = socket.consume_sockets(1, "lan_speedtest", socket.SocketType.TCP_LISTEN)(config)
    return config


CONFIG_SCHEMA = cv.All(
    cv.Schema({
        cv.GenerateID(): cv.declare_id(SpeedTest),
        cv.Optional(CONF_PORT, default=5201): cv.port,
        cv.Required("key"): key,
        cv.Optional("peer"): peer_ipv4,
    }).extend(cv.COMPONENT_SCHEMA),
    esp32.only_on_variant(supported="ESP32P4"),
    count_sockets,
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(var.set_port(config[CONF_PORT]))
    cg.add(var.set_key(config["key"]))
    if "peer" in config:
        cg.add(var.set_peer(config["peer"]))
