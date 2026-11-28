# Portall C6 diagnostic (experimental, no release)
Based on Espressif v3.1.0 and ESPHome's v3.1.0 co-processor build profile
(IDF 5.5.6, size optimization, ESP-NOW overlay and enterprise support).
No change to clocks, queue capacity, packet format, Wi-Fi settings or DMA.
A CustomRpc request 0x50444701 with byte 1 obtains a text report at
0x50444702; the interval counters reset at snapshot. Only use the matching
diagnostic host. The SW_AGGR path is the intended mode. Queue depth sampled
before send, not an exact high-water mark; queue wait includes scheduling;
TX time is driver transmit duration, not physical bus utilization; tx_B
includes SDIO framing and all priority lanes, while offered_B is bulk only.
Counters cannot detect all Wi-Fi-side losses. Heap min is lifetime minimum.
First sample includes boot. Compare diagnostics disabled/enabled because
timer reads and critical sections can affect throughput. CI produces only an
OTA app binary artifact, not a public release. Do not flash before CI passes
and a recovery method is available; the original firmware remains 3.1.0.
