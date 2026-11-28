# Portall P4 SDIO RX diagnostics

Experimental branch from experimental-sdio-next at d2d24a23. The existing
PSRAM-first copy policy is preserved. No deliberate change to SDIO frequency,
queue sizes, task priorities, Wi-Fi, lwIP, or the C6 firmware.

Reports at INFO tag portall.p4 from three existing transport workers,
approximately every 10 seconds during activity. Each worker owns its local
counters; no shared diagnostic mutex, new worker, per-packet log or buffer.
First sample includes startup; discard it. The windows are independent,
not synchronized. An idle or blocked worker may report late or not at all.

- read: ms, slots (configured staging slots), n successful SDIO reads,
  B logical bytes read (including framing, before staging drops), us/max_us
  elapsed time inside data reads (including driver waits, not bus occupancy),
  slot_wait, slot_us/slot_max_us staging waits, drops staging overruns,
  read_err failed data reads. Register and buffer-allocation failures are
  not included in read_err.
- drain: n batches, B bytes presented to demultiplexing, us/max_us elapsed
  for validation, per-frame allocation/copies and queue insertion together;
  fail nonzero batch returns (not every packet drop).
- wifi: n and B payloads offered to network handoff, alloc_us/alloc_max_us
  allocation time, fallback generic malloc attempts (also if no PSRAM),
  alloc_fail failed allocation, copy_us/copy_max_us memcpy time, deliver_us/
  deliver_max_us elapsed network callback time, deliver_err nonzero callback
  returns. Payloads counted before allocation, not all necessarily delivered.

All times are wall-clock microseconds, including preemption, not CPU cycles.
Aggregate durations across workers can overlap. Do not sum them as CPU load.
Timing/log overhead must be assessed against the original branch. Some errors
are only reported after a subsequent successful iteration. The counters do
not prove which packets TCP actually received.

Test with unchanged Portall 4.63.0, P4 ESPHome/IDF 6.1.1, original C6,
TCP 128 KiB, quality 90, fps 60 and max_rate 4500. Compare the same clip
and duration, retain the addon and P4 logs. Then compare with instrumented
C6 if safe recovery is available. Return to experimental-sdio-next to remove
P4 instrumentation. No C6 flashing is needed for this first comparison.

The dedicated CI is a minimal P4 ESPHome compile smoke test using the current
ESPHome dev container and IDF 6.1.1, not the complete Guition configuration.
No physical validation is implied by compilation.

## ESPHome dependency override

The native ESP-IDF dependency graph can contain both a Git fork and registry
esp_hosted 3.1.0. Simply setting framework.components ref is not sufficient
in the observed ESPHome dev build. Remove that entry for espressif/esp_hosted
and use the project-local manifest helper instead:

```yaml
external_components:
  - source:
      type: git
      url: https://github.com/youkorr/esp-hosted-mcu.git
      ref: experimental-p4-dualcore
      path: tools/esphome
    components: [portall_hosted_override]
    refresh: 0s
portall_hosted_override:
```

Merge into the existing external_components list. Set framework.log_level:
INFO so IDF native diagnostic messages are compiled in. Clean build files
when switching the override on or off. Removing the helper and cleaning
the build restores the normal dependency resolution; restore the original
framework component reference if desired, but verify the selected driver.
The helper pins the exact instrumented driver commit 65e0b39, not a moving
branch. The CI verifies byte-for-byte source identity and the ELF tag.

## Dual-core experiment

This branch adds CONFIG_PORTALL_P4_SDIO_AFFINITY, an ESP32-P4-only integer
Kconfig setting. The default 0 leaves the scheduler free. Value 1 pins all
four SDIO workers to core 0; value 2 pins read/write to core 0 and drain /
Wi-Fi handoff to core 1. Portall's JPEG and draw tasks remain on core 1;
Portall sockets, lwIP and audio keep their existing affinity and priority.
No task or queue is added. The worker creation wrapper preserves stack
allocation and teardown semantics. No bus clock or TCP setting is changed.

Add this key inside the existing esp32.framework.sdkconfig_options map:

```yaml
CONFIG_PORTALL_P4_SDIO_AFFINITY: "0"
```

Clean and compile for each of 0, 1, 2; keep all other settings identical.
The boot line portall.p4 affinity confirms the compiled profile. read,
drain, wifi reports add core0/core1 activity samples at a single point per
successful read, completed drain batch, or offered Wi-Fi payload; these are
not CPU utilization, task residency or cycle counts. Compare identical clip
and duration, report FPS, audio glitches, TCP retransmissions and the P4
counters. Reject a profile with watchdog, boot, audio or transport regressions.
No C6 firmware update is required. Return to the validated diagnostic branch
for rollback, clean build files. CI matrix verifies source identity, selected
Kconfig value and ELF diagnostic strings, not hardware performance.


## Ortho RX placement experiment

Branch `experimental-sdio-ortho-rx` is based on the dualcore build. Keep the official C6 firmware and existing Portall settings. The project-local external override pins driver b996f0bc2880341a8a5c542b3a12a5f9fc677611. Set affinity 1 for both A/B runs, change only:

```yaml
esp32:
  framework:
    log_level: INFO
    sdkconfig_options:
      CONFIG_PORTALL_P4_SDIO_AFFINITY: "1"
      CONFIG_PORTALL_P4_RX_SRAM: "0"
```

Use 0 for the original allocator, 1 to try SRAM first for aligned streaming staging slots only. With profile 1 the internal DMA free-space guard is 96 KiB, advisory only; fallback uses the original allocator, which may itself use SRAM. No new queue, slot, protocol, DMA transaction, Wi-Fi buffer, ownership or C6 change. Actual placement is logged for each successful negotiated staging grow (`ortho_rx stage=... memory=SRAM/external dma_free=... dma_min=... dma_largest=...`); heap quantities are bytes, minimum is lifetime minimum. The boot profile log alone does not establish placement. Existing read/drain/wifi reports retain activity-driven timing. Compare same clip and exact settings, including audio, record internal heap, JPEG latency and TCP throughput. If both variants allocate the same memory, the experiment is inconclusive. Stop if memory pressure or instability increases. Clean build files when changing the profile. CI checks source provenance, sdkconfig and ELF strings; no hardware performance claim. Neither the mempool nor the per-packet copies have been changed yet. Return to 0 or the previous branch to roll back.
