"""Opt-in, bounded LAN TCP benchmark independent of the display application."""
import ipaddress
import re
from urllib.parse import urlsplit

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


def https_endpoint(value):
    value = cv.string_strict(value).rstrip("/")
    try:
        u = urlsplit(value)
        if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError()
        _ = u.port
    except ValueError as exc:
        raise cv.Invalid("Expected an HTTPS base URL without credentials, query or fragment") from exc
    return value


def validate_mode(config):
    if config["mode"] == "internet":
        if "key" in config or "peer" in config:
            raise cv.Invalid("Internet mode does not use a PST1 key or LAN peer")
    else:
        if "key" not in config:
            raise cv.Invalid("LAN mode requires a 64-digit hex key")
        if any(k in config for k in ("endpoint", "download_bytes", "upload_bytes")):
            raise cv.Invalid("Internet options require mode: internet")
    return config


def count_sockets(config):
    config = socket.consume_sockets(1, "lan_speedtest")(config)
    if config["mode"] == "local" and "peer" not in config:
        config = socket.consume_sockets(1, "lan_speedtest", socket.SocketType.TCP_LISTEN)(config)
    return config


CONFIG_SCHEMA = cv.All(
    cv.Schema({
        cv.GenerateID(): cv.declare_id(SpeedTest),
        cv.Optional(CONF_PORT, default=5201): cv.port,
        cv.Optional("key"): key,
        cv.Optional("mode", default="local"): cv.one_of("local", "internet", lower=True),
        cv.Optional("endpoint"): https_endpoint,
        cv.Optional("download_bytes"): cv.int_range(min=1000000, max=25000000),
        cv.Optional("upload_bytes"): cv.int_range(min=1000000, max=25000000),
        cv.Optional("peer"): peer_ipv4,
    }).extend(cv.COMPONENT_SCHEMA),
    esp32.only_on_variant(supported="ESP32P4"),
    validate_mode,
    count_sockets,
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(var.set_port(config[CONF_PORT]))
    if config["mode"] == "internet":
        esp32.request_http_client()
        esp32.require_certificate_bundle()
        cg.add_define("USE_LAN_SPEEDTEST_INTERNET")
        cg.add(var.set_internet(config.get("endpoint", "https://speed.cloudflare.com"),
                                config.get("download_bytes", 20000000),
                                config.get("upload_bytes", 12000000)))
    else:
        cg.add(var.set_key(config["key"]))
    if "peer" in config:
        cg.add(var.set_peer(config["peer"]))
