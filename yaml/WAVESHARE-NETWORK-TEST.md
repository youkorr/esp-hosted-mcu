# Waveshare 7B — LVGL + independent TCP test

One dashboard, no Portall, no cloud, no page change during LVGL bench. The A/B and graphical V4 YAMLs keep the same graphics configuration. GT911 uses the existing board I2C pins GPIO7/8, default address 0x5D; physical touch operation is not yet verified. HA buttons provide a second control path.

## Setup — server-initiated, like Portall
- Add wifi_ssid, wifi_password, api_encryption_key and lan_speedtest_key (64 hex) to secrets.yaml. No URL or HTTP component is required.
- The panel only listens on authenticated TCP port 5201. Keep this port on the trusted LAN; do not expose it to the Internet.
- On the LAN machine run `python3 lan_speedtest.py IP_WAVESHARE --runs 3` and enter the same key. For Unraid without Python, use the existing Docker image:

```sh
docker run --rm -it --network host \
  -v /mnt/user/appdata/ortho-speedtest:/app:ro \
  python:3.12-slim python /app/lan_speedtest.py 192.168.1.18 --runs 3
```

- RX/TX/RTT appear automatically on the dashboard after each verified test. The LVGL bench button is unchanged. There is no panel-initiated network test button in these profiles.
- The HTTP trigger is not used by the server-initiated profiles; the optional button variant below supports `--serve`. Stop any previous ortho-speedtest server before use. The direct TCP invocation also works with the previous Python script.
- Use the same client machine, radio conditions and benchmark profile when comparing devices. No network-engine settings have changed.

## Benchmark
Use the A/B YAML with single_copy false then true; full V4 is the separate YAML. Clean build between profiles. Keep C6 firmware, radio conditions, host, graphics state and workload identical. "LVGL bench" redraws the SAME active network page for 60 s; its displayed FPS is a theoretical render-rate estimate from ms/frame, not measured display cadence. The network numbers are measured TCP payload throughput. Do not compare this new graphical workload directly with the former cards page. No direct equivalence to Espressif iperf. Run the network test independently first, then during LVGL stress. All tests require a LAN peer; the panel cannot measure its own Wi-Fi throughput alone.

## Diagnostic SRAM / watchdog

No camera is configured. Both YAMLs using graphics Ortho set camera_ram: 0 instead of reserving 80 KiB of dedicated camera staging SRAM. Keep the same two-core rendering and native DSI path to avoid changing several hardware variables at once. The V4 profile temporarily enables RX diagnostics every 2 s. The LAN service logs SRAM/DMA free, minimum and largest blocks and worker stack watermark at phase transitions, not inside the hot packet loop. These diagnostics may modestly affect measurements; disable them for final throughput comparisons. CI ELF artifacts describe CI builds only; decode hardware crashes with the exact ELF from the user's local ESPHome compilation. A memory-pressure hypothesis is not proof of the watchdog cause. Keep WDT enabled.

## Isolate the graphics engine

Use `waveshare-lvgl-standard-ortho-v4.yaml` to test the same V4 network profile with stock ESPHome LVGL rendering. It omits the lvgl_ortho component, retains the same pinned MIPI DSI driver and three panel framebuffers, and sets rotation: 180 under lvgl. The dashboard, LAN peer, SDIO clock, diagnostics and ACK batching are unchanged. This intentionally changes the graphics path including its SRAM use and rotation/flush behavior; it does not eliminate the LCD or LVGL entirely. Compare three runs with the LVGL bench idle, then optionally repeat under stress. No XIP change in this experiment. All four YAMLs have the same ESPHome device name: use Clean Build Files before switching. If RX remains low, next isolate the display entirely or use the official-driver A/B.

## Optional touchscreen / Home Assistant Speedtest button

Use `waveshare-lvgl-ortho-v4-button.yaml` (same graphics and V4 settings as the original). The YAML defines `speedtest_server: "192.168.1.158"` and `speedtest_control_port: "5202"` in substitutions; adjust the Unraid IP there if necessary. No extra URL secret is needed. Start the optional authenticated HTTP peer on the LAN machine with `python3 lan_speedtest.py --serve`, or on Unraid:

```sh
docker run --rm -it --name ortho-speedtest --network host \
  -v /mnt/user/appdata/ortho-speedtest:/app:ro \
  python:3.12-slim python /app/lan_speedtest.py --serve
```

Enter the same 64-hex key. Leave the peer running; press Lancer Speedtest on the Waveshare or Lancer le test reseau in HA. HTTP only triggers the unchanged TCP measurement; duplicate concurrent requests are rejected and failed starts/timeouts are displayed. Keep ports 5201/5202 on the trusted LAN. If using a downloaded script from the server-only revision, refresh it from the branch first. The original profiles still work without the URL, HTTP component or persistent server.
