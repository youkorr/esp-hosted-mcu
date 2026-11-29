"""Bounded wake-handshake model: one producer/consumer, three priority FIFOs.
Queue selection is abstracted as atomic; this is not a FreeRTOS or C test.
"""
from itertools import product

def check():
    states = edges = terminals = 0
    for priorities in product(range(3), repeat=5):
        # i, producer phase, consumer phase, active, token, queues, delivered
        todo = [(0, 0, 0, False, False, ((), (), ()), 0)]
        seen = set()
        while todo:
            s = todo.pop()
            if s in seen:
                continue
            seen.add(s)
            i, p, c, active, token, queues, delivered = s
            if i == 5 and p == 0 and delivered == 5:
                terminals += 1
                continue
            nxt = []
            if i < 5:
                if p == 0:
                    j = priorities[i]
                    if len(queues[j]) < 2:
                        q = list(queues)
                        q[j] += (i,)
                        nxt.append((i, 1, c, active, token, tuple(q), delivered))
                elif p == 1:
                    nxt.append((i + int(active), 0 if active else 2, c,
                                True, token, queues, delivered))
                else:
                    nxt.append((i + 1, 0, c, active, True, queues, delivered))
            if c in (0, 2):
                j = next((j for j, q in enumerate(queues) if q), None)
                if j is None:
                    nxt.append((i, p, 1 if c == 0 else 4, active, token, queues, delivered))
                else:
                    q = list(queues)
                    assert priorities[q[j][0]] == j
                    q[j] = q[j][1:]
                    nxt.append((i, p, 3 if c == 2 else 0, active, token,
                                tuple(q), delivered + 1))
            elif c == 1:
                nxt.append((i, p, 2, False, token, queues, delivered))
            elif c == 3:
                nxt.append((i, p, 0, True, token, queues, delivered))
            elif c == 4 and token:
                nxt.append((i, p, 0, active, False, queues, delivered))
            assert nxt, f"Lost wake / deadlock: {priorities}, {s}"
            edges += len(nxt)
            todo.extend(nxt)
        states += len(seen)
    print(f"PASS: {states} states, {edges} transitions, {terminals} terminal states")

if __name__ == "__main__":
    check()
