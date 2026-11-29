# Waveshare 7B — LVGL + independent TCP test

Based on [the existing Waveshare benchmark](https://github.com/youkorr/ppa-alternative-/blob/b7cffca05b3d56db7b34f9db0c6e4fa04de2f061/yaml/waveshare-pr23332-benchmark.yaml). The display, rotation, graphics engine and benchmark widgets are held constant. PSRAM is required and hosted PSRAM enabled in all variants, with high-performance networking, 40 MHz SDIO and both LDO rails from the camera test. No touchscreen is required (the original benchmark has none). Trigger the existing LVGL bench button in HA for a second workload.

1. Use `waveshare-lvgl-ortho-rx-ab.yaml` with single_copy false, then true. The same driver revision is used in both builds; this isolates the proposed RX path, not a stock binary comparison.
2. Optionally use `waveshare-lvgl-ortho-v4.yaml` to evaluate the entire V4 profile separately.
3. Keep the C6 firmware, AP, board position, graphics state and host unchanged. Clean build between profiles.
4. Add `lan_speedtest_key` to secrets.yaml (64 hexadecimal digits; reuse your existing key if appropriate). No Portall add-on is required. On Unraid or another LAN machine with Python 3 run `python3 lan_speedtest.py IP_DU_WAVESHARE --runs 3`; enter the same key when prompted. TCP port 5201 must be reachable locally, not exposed to the Internet.
5. Compare the median RX/TX, individual runs, request RTT, RSSI and internal heap at idle and during the 60s LVGL bench. RTT includes service response. This test uses PST1, not iPerf; the results are not directly interchangeable with Espressif iPerf numbers.

The LAN test service is derived from the previously tested MIT-licensed PST1 component; no Portall component is loaded. The new YAML and integration require compilation and hardware validation.

## Affichage LVGL

The network page opens on boot. Run the **updated** Python client; it sends validated RX, TX and RTT back to the panel after both measurements. The screen shows RX as soon as the panel has measured it and displays TX/RTT only after the verified client report. The last individual run is shown on-screen; the Python terminal also prints the medians. A separate HA button opens the original graphics benchmark, and "Afficher le test reseau" returns to the network page. No touch controller is added. Use identical screen state in A/B runs. The speed test still starts from Unraid; there is no add-on or external internet test.
