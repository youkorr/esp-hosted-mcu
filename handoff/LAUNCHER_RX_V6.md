# Ortho RX V6 — ESP32-P4 Launcher integration handoff

For Gil. Network transport only; no Launcher UI, display, PAPP/game, audio, Bluetooth stack, or C6 firmware modifications are included in this branch's handoff.

## Source and provenance

The complete ESP-Hosted 3.1.0 source is pinned to [a6589d3ae5d36affa0c9eb171c0c752a031c8dbd](https://github.com/youkorr/esp-hosted-mcu/commit/a6589d3ae5d36affa0c9eb171c0c752a031c8dbd), the base used in the BT14 Launcher tests. Upstream license and source headers are retained.

* [SDIO driver](../host/mcu/eh_host_mcu_transport/src/eh_host_bus_sdio.c)
* [Kconfig options](../host/mcu/eh_host_mcu_transport/Kconfig.host.sdio)
* [Minimal single-copy RX patch](https://github.com/youkorr/esp-hosted-mcu/commit/4a8c4161297441dd9e27a3885827f208ed2a5ff0) (separate upstream-oriented 3.1.0 branch; not the entire V6 profile; do not cherry-pick on top of V6).
* [Launcher integration reference, tested experimental branch](https://github.com/youkorr/ESP32_P4_Launcher/blob/8b63b7ff47d8de5e7fe2d2219e4cf8f7e2df12cd/tools/prepare_launcher_042_ortho.py). This script also contains unrelated Bluetooth and update changes; **do not run it wholesale** in official Launcher.
* [HP04 variant with TX02/03/04](https://github.com/youkorr/esp-hosted-mcu/tree/handoff/gil-ortho-rx-tx-hp04) is the intended performance-reference variant. See its separate driver commit.

## What RX does

Validated STA/AP Wi-Fi payloads are copied directly from reusable SDIO staging into a heap allocation owned by the Wi-Fi consumer. This is single-copy, not zero-copy. Prefer PSRAM for the owned payload, fall back to malloc; if direct allocation/enqueue fails, try the original path. Never expose a borrowed staging buffer to Wi-Fi. RPC, BT and other interface types retain the legacy path. The SRAM preference applies to DMA staging slots, not to all payloads. Queue ownership and cleanup are essential.

V6 also offers independent optional SDIO worker affinity, SRAM-first staging (96 KiB free-space guard, not a reservation), chained reads, lazy NEW_PACKET clearing with recheck, and opportunistic ACK batching (up to four already queued pure IPv4 TCP ACKs in negotiated SW_AGGR mode). No new C6 wire protocol is introduced by these optimizations.

## Integration strategy

Start from an isolated official Launcher branch. Launcher 0.42 used ESP-Hosted 2.12.13; this source is 3.1.0 (IDF >=5.5). It is **not** a drop-in replacement of only the SDIO C file in 2.x. Keep the existing PAPP ABI, games, UI, native USB/HID/storage, audio and board BSP. First verify the 3.x host API migration, esp_wifi_remote compatibility, C6 handshake and baseline behavior with all Ortho options disabled. Do not copy the Bluetooth experiments. The tested Launcher branch contains compatibility changes outside the RX engine; use it as a reference only. Keep C6 firmware unchanged for the initial A/B comparison and record its actual version. Do not automatically flash a different C6 image.

For a local checkout, put the entire driver under the Launcher repository root as espressif__esp_hosted, initialize its submodules recursively, and in boards/<board>/board/idf_component.yml replace the old espressif/esp_hosted dependency with:

```yaml
  espressif/esp_hosted:
    version: "*"
    override_path: "../../../espressif__esp_hosted"
```

Use a clean checkout/build for each configuration. The tested 3.x migration renames CONFIG_ESP_HOSTED_SDIO_HOST_INTERFACE to CONFIG_ESP_HOSTED_HOST_TRANSPORT_BUS_SDIO, removes the old MEMPOOL_PREFER_SPIRAM option, migrates SDIO PIN_, GPIO_RESET_SLAVE, RX_Q_SIZE and TX_Q_SIZE names to HOST_SDIO_PIN_, HOST_RESET_GPIO, HOST_SDIO_RX_Q_SIZE and HOST_SDIO_TX_Q_SIZE respectively. For existing hosted BLE, inspect HOST_FEAT_BT and the 3.x HCI byte-pipe adapter; do not replace the official USB Bluetooth stack. Review any ESP-NOW/RPC compatibility separately. Preserve all board-specific pins, revision, flash/PSRAM, power and reset policies. The Tab5 test also used a 50 ms reset pulse and the tested 3.x reset configuration; verify against actual hardware rather than generalizing this to every board.

### Staged enablement

1. Enable CONFIG_PORTALL_P4_RX_ENGINE=y alone (requires P4 and streaming mode); leave optional tuning off for first attribution.
2. Test SRAM staging and worker affinity separately.
3. Enable chain=4, then lazy clear, then ACK batching individually.
4. Only then consider the separate HP04 TX source commit and optional lwIP tuning. Compare with identical board, C6 version, AP, position, audio state and test conditions.

The included sdkconfig fragment documents the measured HP04 profile's requested settings. It is not a universal board config. Confirm every resolved Kconfig value. The optional LWIP settings can consume more memory; do not blindly copy into low-memory builds.

## Diagnostics

With CONFIG_ORTHO_RX_DIAGNOSTICS=y on P4:
```c
extern void portall_ortho_rx_snapshot(uint32_t out[8]);
extern void portall_ortho_rx_reads(uint32_t out[2]);
```
RX snapshot: enabled, direct packets, fallback attempts, direct payload bytes, wire bytes, ready mask, SRAM mask, SRAM policy. Reads: total reads, chained reads. Individual counters are atomic, snapshots are not transactional; compute uint32_t interval deltas. A nonzero fallback is not necessarily a PSRAM transfer or packet loss. Keep diagnostics off for production until needed.

## Measured results (reference only)

Native TCP LAN, 4 MiB each direction, IDF 5.5.6, V6 + TX02/03/04 + HP network profile, no application audio, BT14 experimental Launcher:
| Board / state | RX Mbps | TX Mbps |
|---|---:|---:|
| Tab5 V1, dongle removed | 39.017 | 37.702 |
| Waveshare 7B, dongle removed, 32 KiB DMA reserved | 38.348 | 33.554 |
| Tab5 V1, Bluetooth active | 14.315 | 12.414 |
| Waveshare 7B, Bluetooth active (two runs) | 19.692 / 17.896 | 6.207 / 3.941 |

All measured RX staging masks were 0x7, zero direct-path fallbacks, zero TX allocation failures. These are whole-profile results, not an isolated RX-only performance claim. The Bluetooth throughput issue remains open and must not be presented as fixed. Build references: [Waveshare](https://github.com/youkorr/ESP32_P4_Launcher/actions/runs/48303151047), [Tab5](https://github.com/youkorr/ESP32_P4_Launcher/actions/runs/48333758163).

Validate stock vs RX-only vs V6 vs HP04: TCP both directions, UDP, Wi-Fi reconnect, RPC/ESP-NOW, C6 BLE, USB Bluetooth HID/A2DP, game launch/exit, audio, free/largest/minimum internal DMA and PSRAM, sustained transfers and fallback/error counters. Repeat runs on each board. No firmware or new integration CI is claimed for this handoff branch.
