#!/usr/bin/env python3
"""Independent LAN TCP client, same PST1 measurement as the existing benchmark."""
import argparse
import getpass
from contextlib import contextmanager
import hmac
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import socket
import statistics
import time

LIMIT = 64 * 1024 * 1024
SECONDS = 5
BLOCK = bytes(range(256)) * 256


def read_line(sock, limit=128):
    line = bytearray()
    deadline = time.monotonic() + 3
    while len(line) < limit:
        sock.settimeout(max(0.001, deadline - time.monotonic()))
        if time.monotonic() >= deadline:
            raise TimeoutError("Incomplete speedtest response")
        chunk = sock.recv(1)
        if not chunk:
            break
        line += chunk
        if chunk == b"\n":
            return bytes(line)
    raise OSError("Invalid or incomplete speedtest response")


@contextmanager
def stage(name):
    try:
        yield
    except OSError as exc:
        raise OSError(f"{name}: {exc}") from exc


def connect(host, port, key, op):
    with stage(f"TCP {op}: connexion {host}:{port}"):
        sock = socket.create_connection((host, port), timeout=3)
    try:
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        start = time.perf_counter()
        with stage(f"TCP {op}: authentification / attente OK"):
            sock.sendall(f"PST1 {key} {op}\n".encode("ascii"))
            if read_line(sock) != b"OK\n":
                raise OSError("Speedtest authentication failed")
        return sock, (time.perf_counter() - start) * 1000
    except BaseException:
        sock.close()
        raise


def measure(host, port, key):
    samples = []
    for n in range(5):
        with stage(f"Latence {n+1}/5"):
            sock, ms = connect(host, port, key, "P")
            sock.close()
            samples.append(ms)
    sock, _ = connect(host, port, key, "R")
    with sock:
        sent = 0
        end = time.monotonic() + SECONDS
        while sent < LIMIT and time.monotonic() < end:
            sock.settimeout(2)
            block = BLOCK[:min(len(BLOCK), LIMIT - sent)]
            try:
                sock.sendall(block)
            except OSError as exc:
                raise OSError(f"RX: envoi bloque apres {sent} octets confirmes par sendall: {exc}") from exc
            sent += len(block)
        with stage(f"RX: attente du bilan du P4 ({sent} octets envoyes)"):
            sock.shutdown(socket.SHUT_WR)
            match = re.fullmatch(rb"RX ([0-9]+) ([0-9]+)\n", read_line(sock))
        if not match:
            raise OSError("Panel did not acknowledge the received bytes")
        got, elapsed = map(int, match.groups())
        if got != sent or got < 65536 or not 0 < elapsed <= 10000000:
            raise OSError("Incomplete download measurement")
        rx = round(got * 8 / elapsed, 2)
    sock, _ = connect(host, port, key, "T")
    with sock:
        got = 0
        first = last = None
        tail = b""
        end = time.monotonic() + 9
        while time.monotonic() < end:
            sock.settimeout(2)
            try:
                chunk = sock.recv(65536)
            except OSError as exc:
                raise OSError(f"TX: reception bloquee apres {got} octets: {exc}") from exc
            if not chunk:
                break
            now = time.perf_counter()
            tail += chunk
            if len(tail) > 21:
                count = len(tail) - 21
                if first is None:
                    first = now
                last = now
                got += count
                tail = tail[-21:]
            if got > LIMIT:
                raise OSError("Panel exceeded the byte limit")
        else:
            raise TimeoutError("Upload exceeded the time limit")
        footer = re.fullmatch(rb"END ([0-9a-f]{16})\n", tail)
        if (not footer or int(footer.group(1), 16) != got or got < 65536
                or first is None or last <= first):
            raise OSError("Incomplete upload measurement")
        tx = round(got * 8 / (last - first) / 1e6, 2)
    result = {"rx": rx, "tx": tx, "rtt": round(statistics.median(samples), 2),
              "rx_bytes": sent, "tx_bytes": got}
    # Report only after BOTH directions passed the byte-count checks.
    # A separate small authenticated request cannot affect measured throughput.
    return result


def report_to_panel(host, port, key, result):
    sock, _ = connect(host, port, key, "S")
    with sock:
        values = [round(result[name] * 100) for name in ("rx", "tx", "rtt")]
        sock.sendall((" ".join(map(str, values)) + "\n").encode("ascii"))
        if read_line(sock) != b"DONE\n":
            raise OSError("Panel did not accept benchmark results")

def serve_peer(bind, control_port, panel_port, key):
    """Accept a LAN trigger, then measure against the requesting panel only."""
    lock = threading.Lock()

    def run(host):
        try:
            print(f"Test TCP vers {host}:{panel_port} - latence, RX, TX", flush=True)
            result = measure(host, panel_port, key)
            print(json.dumps({"panel": host, **result}), flush=True)
            with stage("Affichage LVGL: transmission des resultats"):
                report_to_panel(host, panel_port, key, result)
            print("Resultats transmis a la Waveshare", flush=True)
        except (OSError, ValueError) as exc:
            print(f"Test failed for {host}: {exc}", flush=True)
        finally:
            lock.release()

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def reply(self, status):
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()

        def do_POST(self):
            if self.path != "/start":
                self.reply(404)
                return
            supplied = self.headers.get("X-Speedtest-Key", "")
            if not hmac.compare_digest(supplied.encode(), key.encode()):
                self.reply(403)
                return
            if not lock.acquire(blocking=False):
                self.reply(409)
                return
            try:
                self.reply(202)
                threading.Thread(target=run, args=(self.client_address[0],), daemon=True).start()
            except BaseException:
                lock.release()
                raise

    with ThreadingHTTPServer((bind, control_port), Handler) as server:
        print(f"LAN peer listening at http://{bind}:{control_port}/start", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", nargs="?")
    parser.add_argument("--serve", action="store_true", help="Accept start requests from the panel")
    parser.add_argument("--probe", action="store_true", help="Check the panel TCP listener and authentication only")
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--control-port", type=int, default=5202)
    parser.add_argument("--port", type=int, default=5201)
    parser.add_argument("--runs", type=int, default=3, choices=range(1, 11))
    args = parser.parse_args()
    key = getpass.getpass("LAN speedtest key: ")
    if not re.fullmatch(r"[a-fA-F0-9]{64}", key):
        parser.error("Expected a 64-digit hex key")
    if args.serve:
        serve_peer(args.bind, args.control_port, args.port, key)
        raise SystemExit(0)
    if not args.host:
        parser.error("Specify a panel IP or --serve")
    if args.probe:
        try:
            sock, ms = connect(args.host, args.port, key, "P")
            sock.close()
            print(f"TCP {args.host}:{args.port}: OK, cle acceptee, RTT {ms:.2f} ms")
        except OSError as exc:
            parser.exit(1, f"Probe failed: {exc}\n")
        raise SystemExit(0)
    results = []
    for n in range(args.runs):
        result = measure(args.host, args.port, key)
        results.append(result)
        print(json.dumps({"run": n+1, **result}), flush=True)
        report_to_panel(args.host, args.port, key, result)
        if n+1 < args.runs:
            time.sleep(2)
    print(json.dumps({"median": {k: round(statistics.median(r[k] for r in results), 2)
                                 for k in ("rx", "tx", "rtt")}}))
