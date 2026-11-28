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
