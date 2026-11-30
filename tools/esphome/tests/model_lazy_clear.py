# SPDX-License-Identifier: Apache-2.0
"""Model of the SDIO read loop against a SW_AGGR co-processor.

The C6 keeps one aggregate in flight and waits, blocked, until the host has
read it; then it may queue the next. Host SDIO commands are atomic, and the
C6 may act between any two of them. This checks the protocol of
CONFIG_ORTHO_SDIO_RX_LAZY_CLEAR, not the C itself:

  - the host never sleeps while unread data waits (the C6 would then wait for
    ever), for V5 and V6, over many random interleavings;
  - the check can fail: V6 without the look after the clear does deadlock;
  - V6 keeps a saturated C6 waiting fewer commands per aggregate than V5.

The loop mirrors sdio_read_task in eh_host_bus_sdio.c; keep them in step.
"""
import random
import sys

NEW, THROTTLE = 1, 2


def read_loop(lazy, chain_max, cmd, state, look_after_clear=True):
    """One pass of the host loop. Returns 'sleep' when it would sleep with
    the line high, else None. state: intr, pkt, got, chain."""
    chained = state["chain"]
    state["chain"] = 0
    if not chained and not state["intr"]:
        return "sleep"
    cmd()                                   # combined INT_RAW + PKT_LEN read
    ri, rl = state["intr"], state["pkt"] - state["got"]
    if lazy:
        if ri & ~NEW:                       # rare bits go at once
            cmd()
            state["intr"] &= ~(ri & ~NEW)
    elif not chained:
        cmd()
        state["intr"] &= ~ri
    if not (ri & NEW) and not chained:
        return None
    if lazy:
        if rl == 0:
            if ri & NEW:
                cmd()
                state["intr"] &= ~NEW
                if look_after_clear:
                    state["chain"] = 1
            return None
    else:
        if chained and rl == 0:
            return None
        if chained and ri:
            cmd()
            state["intr"] &= ~ri
    if rl == 0:
        return None
    cmd()                                   # data read
    state["got"] += rl
    if chained < chain_max:
        state["chain"] = chained + 1
    return None


def lost_wakeup(lazy, chain_max, seed, look_after_clear=True, steps=3000):
    rnd = random.Random(seed)
    st = {"intr": 0, "pkt": 0, "got": 0, "chain": 0}
    c6 = {"inflight": False, "ready_at": 0, "t": 0}

    def cmd():
        c6["t"] += 1
        if c6["inflight"] and st["got"] == st["pkt"]:
            c6["inflight"] = False
            c6["ready_at"] = c6["t"] + rnd.randint(0, 3)
        if not c6["inflight"] and c6["t"] >= c6["ready_at"] and rnd.random() < 0.6:
            st["pkt"] += rnd.randint(1, 5)
            c6["inflight"] = True
            st["intr"] |= NEW
        if rnd.random() < 0.02:
            st["intr"] |= THROTTLE

    for _ in range(steps):
        if read_loop(lazy, chain_max, cmd, st, look_after_clear) == "sleep":
            for _ in range(20):             # asleep: only the C6 moves
                if c6["inflight"] and st["pkt"] > st["got"] and not st["intr"]:
                    return True             # data waits, nothing will wake us
                cmd()
                if st["intr"]:
                    break
    return False


def blocked_commands(lazy, chain_max, seeds=200, steps=2000):
    """Saturated C6: it queues the next aggregate the moment the last is
    read. Mean commands from its queue to the end of the read it waits on."""
    total = count = 0
    for _ in range(seeds):
        st = {"intr": 0, "pkt": 0, "got": 0, "chain": 0}
        c6 = {"inflight": False, "t": 0, "queued_at": 0}
        reads = []

        def cmd():
            c6["t"] += 1
            if c6["inflight"] and st["got"] == st["pkt"]:
                c6["inflight"] = False
            if not c6["inflight"]:
                st["pkt"] += 3
                c6["inflight"] = True
                c6["queued_at"] = c6["t"]
                st["intr"] |= NEW

        for _ in range(steps):
            before = st["got"]
            if read_loop(lazy, chain_max, cmd, st) == "sleep":
                cmd()
            if st["got"] != before:
                # Still the aggregate just read: the C6 cannot queue the next
                # one until the host's count has caught up, after the read.
                reads.append(c6["t"] - c6["queued_at"])
        total += sum(reads)
        count += len(reads)
    return total / count


def main():
    failures = []
    for lazy in (False, True):
        for chain_max in (1, 4, 16):
            bad = [s for s in range(800) if lost_wakeup(lazy, chain_max, s)]
            name = f"{'V6' if lazy else 'V5'} rx_chain {chain_max}"
            print(f"{name}: lost wakeups in {len(bad)} of 800 runs")
            if bad:
                failures.append(name)
    broken = sum(lost_wakeup(True, 4, s, look_after_clear=False) for s in range(300))
    print(f"V6 without the look after the clear: lost wakeups in {broken} of 300 runs")
    if not broken:
        failures.append("the check cannot fail")
    v5, v6 = blocked_commands(False, 4), blocked_commands(True, 4)
    print(f"saturated C6, rx_chain 4: commands it waits per aggregate V5 {v5:.2f}, V6 {v6:.2f}")
    if not v6 < v5:
        failures.append("V6 does not shorten the C6's wait")
    if failures:
        print("FAILED: " + "; ".join(failures))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
