# Ortho RX — experimental ESP32-P4 SDIO host engine

Independent of Portall, LVGL, display controllers, audio and games. The same
host driver can serve any application using ESP-Hosted Wi-Fi over SDIO on a
dual-core ESP32-P4. The official compatible coprocessor firmware is unchanged.
The tested combination is P4 + C6, ESP-Hosted 3.1.0, ESP-IDF 6.1.1, SDIO 4-bit
40 MHz. Other coprocessors, buses, IDF versions and applications are not yet
hardware-qualified.

## ESPHome

Merge into your existing configuration (keep your board-specific esp32_hosted,
wifi and esp32 settings):

```yaml
external_components:
  - source:
      type: git
      url: https://github.com/youkorr/esp-hosted-mcu.git
      ref: experimental-ortho-rx-external
      path: tools/esphome
    components: [ortho_rx]
    refresh: 0s

ortho_rx:
  single_copy: true
  affinity: core0
  memory: sram_preferred
  staging_slots: 2
  diagnostics: false
  update_interval: 10s
```

All shown values are defaults. `ortho_rx:` is sufficient. No Portall or LVGL
component is needed. This is an opt-in replacement of the ESP-Hosted host
dependency, not a second Wi-Fi driver. Streaming RX is selected automatically.

| Setting | Values | Meaning |
| --- | --- | --- |
| single_copy | true / false | direct STA/AP payload copy or legacy copy path |
| affinity | scheduler / core0 / split | unpinned / all SDIO workers on core 0 / read-write core 0, drain-Wi-Fi core 1 |
| memory | existing / sram_preferred | existing allocator / prefer internal DMA RAM, fallback if needed |
| staging_slots | 1–8 | reusable SDIO staging slots; 2 recommended |
| diagnostics | true / false | compile in experimental timing, counters and periodic logs (default false) |
| update_interval | time | snapshot interval, default 10s |

Diagnostics are compiled out by default: no added per-packet timing calls,
telemetry atomics or periodic experimental log output. The standard
ESP-Hosted warnings and errors remain unchanged. Enable diagnostics: true
for native ESPHome snapshots (ortho_rx) and driver logs (ortho_rx.sdio).
Set framework.log_level: INFO for those reports. Internal SDK flags retain
their historical names to minimize changes to the tested data path.
SRAM preference is not a guarantee; check sram_mask.
The tested profile uses two slots; larger rings and split affinity need
hardware validation. No TCP, JPEG, graphics, application priorities, bus speed
or C6 firmware changes are made by this component.

Remove portall_hosted_override and its manual SDK options before using this
component; conflicting options are rejected. Also remove any separate
framework.components override for espressif/esp_hosted. Clean build files
when switching. To roll back remove ortho_rx and clean/rebuild with the
original dependency configuration.

## Native ESP-IDF

The underlying driver can already be used without ESPHome. Pin the
espressif/esp_hosted dependency to Git repository
https://github.com/youkorr/esp-hosted-mcu.git at
2893e61beaaed4bc44ddfeb5c3f8855d175f437a (use a project-local dependency
override if another component requests the registry version).
Use an existing ESP-Hosted SDIO streaming example/configuration and set:

```text
CONFIG_ESP_HOSTED_HOST_SDIO_RX_STREAMING_MODE=y
CONFIG_PORTALL_P4_RX_ENGINE=y
CONFIG_PORTALL_P4_SDIO_AFFINITY=1
CONFIG_PORTALL_P4_RX_SRAM=1
CONFIG_ESP_HOSTED_HOST_SDIO_RX_STAGING_SLOTS=2
# CONFIG_ORTHO_RX_DIAGNOSTICS is not set
```

The ESPHome wrapper is not required. This is not yet a separately published
registry component or an upstream Espressif release. Native IDF integration
must be compiled and validated in the target application.

## Testing

CI compiles minimal ESPHome Wi-Fi configurations without Portall or LVGL:
legacy path, recommended SRAM profile, split affinity with four slots.
It checks the selected SDK options, pinned driver files and presence or absence of ELF diagnostics.
Compilation is not hardware validation. For hardware tests compare the same
workload, TCP/UDP throughput, memory pressure, latency and error counters.
Report SDK version, board, coprocessor firmware, SDIO settings, profile and logs.
The engine removes one host-side allocation and copy for eligible packets;
it is not end-to-end zero-copy. AXI GDMA and L2 changes are not included.

See [driver diagnostics](../../portall-p4-diag/README.md) for counter semantics.
