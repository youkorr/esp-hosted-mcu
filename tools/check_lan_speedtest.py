#!/usr/bin/env python3
"""Exercise the firmware's real wire handler and the independent Python client."""
import pathlib
import subprocess
import tempfile
import unittest
import lan_speedtest as client

ROOT = pathlib.Path(__file__).resolve().parents[1]
KEY = "1" * 64
SOURCE = r'''
#include "protocol.h"
#include <netinet/in.h>
#include <unistd.h>
#include <signal.h>
using namespace esphome::lan_speedtest;
static void observe(void *, Result r) {
  if (r.phase == 'D') {
    printf("RESULT %u %u %u\n", r.rx, r.tx, r.rtt);
    fflush(stdout);
  }
}
int main() {
  signal(SIGPIPE, SIG_IGN);
  int s = socket(AF_INET, SOCK_STREAM, 0);
  sockaddr_in a{};
  a.sin_family = AF_INET;
  a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  if (bind(s, reinterpret_cast<sockaddr *>(&a), sizeof a) || listen(s, 1)) return 1;
  socklen_t len = sizeof a;
  if (getsockname(s, reinterpret_cast<sockaddr *>(&a), &len)) return 2;
  printf("%u\n", ntohs(a.sin_port));
  fflush(stdout);
  char buffer[CHUNK];
  for (;;) {
    int fd = accept(s, nullptr, nullptr);
    if (fd < 0) return 3;
    serve_client(fd,
      "1111111111111111111111111111111111111111111111111111111111111111",
      buffer, observe);
    shutdown(fd, SHUT_RDWR);
    close(fd);
  }
}
'''

class Test(unittest.TestCase):
    def test_real_wire_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "test.cpp"
            exe = pathlib.Path(tmp) / "test"
            src.write_text(SOURCE)
            subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                            "-O2", "-I" + str(ROOT / "tools/esphome/lan_speedtest"),
                            str(src), "-o", str(exe)], check=True)
            p = subprocess.Popen([str(exe)], stdout=subprocess.PIPE, text=True)
            try:
                host, port = "127.0.0.1", int(p.stdout.readline())
                with self.assertRaises(OSError):
                    client.connect(host, port, "2" * 64, "S")
                for bad in (b"nan 1 1\n", b"1 0 1\n", b"123456789 1 1\n",
                            b"1 2 3 4\n"):
                    sock, _ = client.connect(host, port, KEY, "S")
                    with sock:
                        sock.sendall(bad)
                        with self.assertRaises(OSError):
                            client.read_line(sock)
                # Exercise actual RX and TX byte counts, and forward the exact
                # measured values through the same report path used on Unraid.
                r = client.measure(host, port, KEY)
                self.assertGreater(r["rx"], 0)
                self.assertGreater(r["tx"], 0)
                client.report_to_panel(host, port, KEY, r)
                expected = "RESULT " + " ".join(str(round(r[k] * 100))
                                                 for k in ("rx", "tx", "rtt"))
                self.assertEqual(p.stdout.readline().strip(), expected)
            finally:
                p.terminate()
                p.wait(timeout=5)
                p.stdout.close()

if __name__ == "__main__":
    unittest.main()
