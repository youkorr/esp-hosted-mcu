# Ortho RX V3 — dual-core SDIO RX with coalesced wakes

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
      ref: experimental-ortho-rx-v3
      path: tools/esphome
    components: [ortho_rx]
    refresh: 0s

ortho_rx:
  single_copy: true
  affinity: split
  memory: sram_preferred
  staging_slots: 3
  coalesced_wake: true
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
| staging_slots | 1–8 | reusable SDIO staging slots; 3 in V2 (experimental) |
| coalesced_wake | true / false | binary wake, drain until empty; false restores counting wake |
| diagnostics | true / false | compile in experimental timing, counters and periodic logs (default false) |
| update_interval | time | snapshot interval, default 10s |

Diagnostics are compiled out by default: no added per-packet timing calls,
telemetry atomics or periodic experimental log output. The standard
ESP-Hosted warnings and errors remain unchanged. Enable diagnostics: true
for native ESPHome snapshots (ortho_rx) and driver logs (ortho_rx.sdio).
Set framework.log_level: INFO for those reports. Internal SDK flags retain
their historical names to minimize changes to the tested data path.
SRAM preference is not a guarantee; check sram_mask.
V2 selects the existing split-affinity pipeline and three reusable staging slots.
Core 0 runs SDIO read/write; core 1 runs drain and Wi-Fi handoff. The third
slot allows two published batches while reserving one slot for the producer.
V3 adds an opt-in binary consumer wake with an atomic active flag and an
empty/recheck handshake. It suppresses redundant semaphore posts/takes when
packets are queued, keeping priority queues, ownership, copy path and wire
protocol unchanged. Native Kconfig defaults off. No memory pool, GDMA or
zero-copy experiment is included: Wi-Fi remote can retain and free payloads. SRAM is preferred, not guaranteed; the extra
slot costs one negotiated staging allocation. V2 needs hardware validation.
For rollback, use experimental-ortho-rx-external, affinity: core0 and
staging_slots: 2, then clean/rebuild. No TCP, JPEG, graphics, application priorities, bus speed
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
4aad4bb37eb2f752c2c28a12c7f8e9770ecf47c4 (use a project-local dependency
override if another component requests the registry version).
Use an existing ESP-Hosted SDIO streaming example/configuration and set:

```text
CONFIG_ESP_HOSTED_HOST_SDIO_RX_STREAMING_MODE=y
CONFIG_PORTALL_P4_RX_ENGINE=y
CONFIG_PORTALL_P4_SDIO_AFFINITY=2
CONFIG_PORTALL_P4_RX_SRAM=1
CONFIG_ESP_HOSTED_HOST_SDIO_RX_STAGING_SLOTS=3
CONFIG_ORTHO_RX_COALESCED_WAKE=y
# CONFIG_ORTHO_RX_DIAGNOSTICS is not set
```

The ESPHome wrapper is not required. This is not yet a separately published
registry component or an upstream Espressif release. Native IDF integration
must be compiled and validated in the target application.

## Testing

V3 CI compiles the minimal ESPHome Wi-Fi configuration without Portall or LVGL,
using the component defaults (split affinity, three SRAM-preferred slots,
single-copy and coalesced wakes on, diagnostics off).
It checks the selected SDK options, pinned driver files and presence or absence of ELF diagnostics.
Compilation is not hardware validation. For hardware tests compare the same
workload, TCP/UDP throughput, memory pressure, latency and error counters.
Report SDK version, board, coprocessor firmware, SDIO settings, profile and logs.
The engine removes one host-side allocation and copy for eligible packets;
it is not end-to-end zero-copy. AXI GDMA and L2 changes are not included.

See [driver diagnostics](../../portall-p4-diag/README.md) for counter semantics.

## Single hardware acceptance run

Use the same Guition firmware configuration as the baseline except for Ortho RX
V2 (keep Portall, Bluetooth and wake word enabled). Clean build, verify boot,
run the LAN TCP speedtest from Unraid with display traffic idle, then play the
usual video and check audio, Bluetooth, wake-word detection, network recovery
and available internal RAM. Compare with the existing Unraid baseline
(32.66 Mbit/s mean RX, 33.54 peak; 14.95 mean TX). One run is an initial acceptance check, not proof of a stable performance gain.
Compare the existing V2 workload (44.78 FPS mean, 52.9 peak) with the same video,
quality, resolution and rate limits. 55 sustained FPS is an aspirational target,
not a claim. The bounded wake model tests queue publication and wake races,
not the full FreeRTOS implementation, SDIO hardware or timing.
