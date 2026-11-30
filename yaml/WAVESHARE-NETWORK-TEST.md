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
- The HTTP trigger is not used by the server-initiated profiles; the optional button variant below is a direct PST1 client. Stop any previous ortho-speedtest server before use. The direct TCP invocation also works with the previous Python script.
- Use the same client machine, radio conditions and benchmark profile when comparing devices. No network-engine settings have changed.

## Benchmark
Use the A/B YAML with single_copy false then true; full V4 is the separate YAML. Clean build between profiles. Keep C6 firmware, radio conditions, host, graphics state and workload identical. "LVGL bench" redraws the SAME active network page for 60 s; its displayed FPS is a theoretical render-rate estimate from ms/frame, not measured display cadence. The network numbers are measured TCP payload throughput. Do not compare this new graphical workload directly with the former cards page. No direct equivalence to Espressif iperf. Run the network test independently first, then during LVGL stress. All tests require a LAN peer; the panel cannot measure its own Wi-Fi throughput alone.

## Diagnostic SRAM / watchdog

No camera is configured. Both YAMLs using graphics Ortho set camera_ram: 0 instead of reserving 80 KiB of dedicated camera staging SRAM. Keep the same two-core rendering and native DSI path to avoid changing several hardware variables at once. The V4 profile temporarily enables RX diagnostics every 2 s. The LAN service logs SRAM/DMA free, minimum and largest blocks and worker stack watermark at phase transitions, not inside the hot packet loop. These diagnostics may modestly affect measurements; disable them for final throughput comparisons. CI ELF artifacts describe CI builds only; decode hardware crashes with the exact ELF from the user's local ESPHome compilation. A memory-pressure hypothesis is not proof of the watchdog cause. Keep WDT enabled.

## Isolate the graphics engine

Use `waveshare-lvgl-standard-ortho-v4.yaml` to test the same V4 network profile with stock ESPHome LVGL rendering. It omits the lvgl_ortho component, retains the same pinned MIPI DSI driver and three panel framebuffers, and sets rotation: 180 under lvgl. The dashboard, LAN peer, SDIO clock, diagnostics and ACK batching are unchanged. This intentionally changes the graphics path including its SRAM use and rotation/flush behavior; it does not eliminate the LCD or LVGL entirely. Compare three runs with the LVGL bench idle, then optionally repeat under stress. No XIP change in this experiment. All four YAMLs have the same ESPHome device name: use Clean Build Files before switching. If RX remains low, next isolate the display entirely or use the official-driver A/B.

## Direct P4 touchscreen / Home Assistant Speedtest button

Use `waveshare-lvgl-ortho-v4-button.yaml`. The P4 initiates a PST1 TCP benchmark against the existing Guition Portall speedtest listener at 192.168.1.15:5201 (adjust the substitution if needed). Both peers must use the same key: the Waveshare lan_speedtest_key must equal the peer's portall_speedtest_key. No HTTP, URL secret or Unraid process is needed. The peer must implement PST1 P/R/T, not iperf3. The P4 measures received bytes and validates the peer's upload byte count/timing; no reporting command S is required. Each direction is limited to five seconds/64 MiB, with bounded connection and I/O timeouts. The client runs only on demand in a separate task, with no listener on this profile. A Wi-Fi-to-Wi-Fi peer test measures BOTH devices and shared airtime; do not compare it as an isolated P4/C6 result against the wired-Unraid reference. Pause Portall video on the Guition when testing. The original wired-reference profiles remain available.

## Internet speedtest (no LAN peer)

Use `waveshare-lvgl-ortho-v4-internet.yaml`. It uses HTTPS GET `/__down?bytes=N` and POST `/__up` on the configurable Cloudflare-compatible endpoint. No PST1 key, LAN IP, Docker, incoming listener or HTTP trigger. DNS/routing follows the normal ESPHome network configuration. TLS uses the ESP-IDF root certificate bundle; SNTP in the example provides time. Default fixed payloads are 20 MB download and 12 MB upload, up to 25 MB each; this is a byte-budget test, not a fixed five-second or official browser Speedtest. Download counts only validated payload bytes; upload requires the complete request and a successful HTTP status, and timing includes waiting for the response headers. Latency is the median HTTPS empty request time including connection establishment, not TCP RTT. Only synthetic payload is sent; the provider sees the public IP and request metadata. Tests are manually triggered and rate-limited by the busy guard; provider availability or rate limits can cause failure. Use a wired LAN peer for isolated SDIO comparisons. Internet measurements include TLS, routing, ISP and remote-server effects. No claim of support for all board/radio combinations without testing.
