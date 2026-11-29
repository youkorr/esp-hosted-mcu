# Waveshare 7B — LVGL + independent TCP test

One dashboard, no Portall, no cloud, no page change during LVGL bench. Both YAML files keep the same graphics configuration. GT911 uses the existing board I2C pins GPIO7/8, default address 0x5D; physical touch operation is not yet verified. HA buttons provide a second control path.

## Setup
- Add wifi_ssid, wifi_password, api_encryption_key, lan_speedtest_key (64 hex) and lan_speedtest_url to secrets.yaml.
- Example: lan_speedtest_url: "http://192.168.1.158:5202/start" (replace with the actual LAN machine's address).
- On that LAN machine run `python3 lan_speedtest.py --serve`; enter the same key. Leave the process running while testing. Port 5202 accepts authenticated start requests; port 5201 on the panel transfers data. Do not expose these ports to the Internet.
- Press "Lancer Speedtest" on the Waveshare or the matching HA button. A short HTTP request starts the peer; measurements run independently. RX/TX/RTT appear automatically on the same dashboard. If the peer is unavailable, the screen reports an error.
- Alternatively run `python3 lan_speedtest.py IP_WAVESHARE --runs 3` directly from the LAN machine as before.

## Benchmark
Use the A/B YAML with single_copy false then true; full V4 is the separate YAML. Clean build between profiles. Keep C6 firmware, radio conditions, host, graphics state and workload identical. "LVGL bench" redraws the SAME active network page for 60 s; its displayed FPS is a theoretical render-rate estimate from ms/frame, not measured display cadence. The network numbers are measured TCP payload throughput. Do not compare this new graphical workload directly with the former cards page. No direct equivalence to Espressif iperf. Run the network test independently first, then during LVGL stress. All tests require a LAN peer; the panel cannot measure its own Wi-Fi throughput alone.
