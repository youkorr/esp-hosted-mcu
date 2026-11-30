// SPDX-License-Identifier: MIT
// Direct PST1 client, compatible with Portall's existing P/R/T listener.
#pragma once
#include "protocol.h"
#include <arpa/inet.h>
#include <netinet/tcp.h>
#include <sys/select.h>
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
#include <algorithm>

namespace esphome::lan_speedtest {
struct PeerSocket {
  int fd{-1};
  ~PeerSocket() { if (fd >= 0) close(fd); }
  PeerSocket() = default;
  PeerSocket(const PeerSocket &) = delete;
  PeerSocket &operator=(const PeerSocket &) = delete;
};
inline bool peer_line(int fd, char *line, size_t cap) {
  size_t n = 0;
  const auto end = micros_now() + 3 * SECOND;
  while (n + 1 < cap && micros_now() < end) {
    if (recv(fd, line + n, 1, 0) != 1) return false;
    if (line[n++] == '\n') { line[n] = 0; return true; }
  }
  return false;
}
inline bool peer_connect(PeerSocket &s, const char *host, uint16_t port,
                         const char *key, char op, uint32_t *rtt = nullptr) {
  s.fd = ::socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
  if (s.fd < 0 || s.fd >= FD_SETSIZE) return false;
  sockaddr_in a{};
  a.sin_family = AF_INET;
  a.sin_port = htons(port);
  if (inet_pton(AF_INET, host, &a.sin_addr) != 1) return false;
  int flags = fcntl(s.fd, F_GETFL, 0);
  if (flags < 0 || fcntl(s.fd, F_SETFL, flags | O_NONBLOCK) < 0) return false;
  if (connect(s.fd, reinterpret_cast<sockaddr *>(&a), sizeof(a)) < 0) {
    if (errno != EINPROGRESS && errno != EWOULDBLOCK) return false;
    fd_set wfds;
    FD_ZERO(&wfds);
    FD_SET(s.fd, &wfds);
    timeval deadline{3, 0};
    if (select(s.fd + 1, nullptr, &wfds, nullptr, &deadline) != 1) return false;
    int error = 0;
    socklen_t len = sizeof(error);
    if (getsockopt(s.fd, SOL_SOCKET, SO_ERROR, &error, &len) != 0 || error) return false;
  }
  if (fcntl(s.fd, F_SETFL, flags & ~O_NONBLOCK) < 0) return false;
  timeval timeout{2, 0};
  int yes = 1;
  if (setsockopt(s.fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) ||
      setsockopt(s.fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) ||
      setsockopt(s.fd, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof(yes))) return false;
  char header[73], answer[8];
  if (snprintf(header, sizeof(header), "PST1 %s %c\n", key, op) != 72) return false;
  const auto start = micros_now();
  if (!send_all(s.fd, header, 72, start + SECOND) ||
      !peer_line(s.fd, answer, sizeof(answer)) || strcmp(answer, "OK\n")) return false;
  if (rtt) *rtt = uint32_t((micros_now() - start + 5) / 10);
  return true;
}
inline uint32_t peer_rate(uint64_t bytes, int64_t elapsed) {
  if (bytes < 65536 || bytes > LIMIT || elapsed <= 0 || elapsed > 10 * SECOND) return 0;
  const auto rate = (bytes * 800ULL + uint64_t(elapsed) / 2) / uint64_t(elapsed);
  return rate && rate <= 10000000 ? uint32_t(rate) : 0;
}
inline bool peer_download(const char *host, uint16_t port, const char *key, char *buffer,
                          uint32_t &rx) {
  PeerSocket s;
  if (!peer_connect(s, host, port, key, 'T')) return false;
  const auto end = micros_now() + 9 * SECOND;
  uint64_t bytes = 0;
  int64_t first = 0, last = 0;
  char tail[21]{};
  size_t have = 0;
  bool eof = false;
  while (micros_now() < end) {
    auto n = recv(s.fd, buffer, CHUNK, 0);
    if (n < 0) return false;
    if (n == 0) { eof = true; break; }
    size_t count = size_t(n);
    const auto now = micros_now();
    if (have + count > sizeof(tail)) {
      size_t payload = have + count - sizeof(tail);
      if (!bytes) first = now;
      last = now;
      bytes += payload;
      if (bytes > LIMIT) return false;
      if (count >= sizeof(tail)) {
        memcpy(tail, buffer + count - sizeof(tail), sizeof(tail));
      } else {
        memmove(tail, tail + payload, have - payload);
        memcpy(tail + have - payload, buffer, count);
      }
      have = sizeof(tail);
    } else {
      memcpy(tail + have, buffer, count);
      have += count;
    }
  }
  char expected[24];
  if (!eof || have != sizeof(tail) ||
      snprintf(expected, sizeof(expected), "END %016llx\n", (unsigned long long) bytes) != 21 ||
      memcmp(tail, expected, sizeof(tail))) return false;
  rx = peer_rate(bytes, last - first);
  return rx != 0;
}
inline bool peer_upload(const char *host, uint16_t port, const char *key, char *buffer,
                        uint32_t &tx) {
  PeerSocket s;
  if (!peer_connect(s, host, port, key, 'R')) return false;
  memset(buffer, 0xA5, CHUNK);
  uint64_t bytes = 0;
  const auto end = micros_now() + 5 * SECOND;
  while (bytes < LIMIT && micros_now() < end) {
    auto n = send(s.fd, buffer, size_t(std::min<uint64_t>(CHUNK, LIMIT - bytes)), 0);
    if (n <= 0) return false;
    bytes += n;
  }
  if (shutdown(s.fd, SHUT_WR) != 0) return false;
  char line[80];
  unsigned long long got = 0;
  long long elapsed = 0;
  int used = 0;
  if (!peer_line(s.fd, line, sizeof(line)) ||
      sscanf(line, "RX %llu %lld%n", &got, &elapsed, &used) != 2 ||
      strcmp(line + used, "\n") || got != bytes) return false;
  tx = peer_rate(bytes, elapsed);
  return tx != 0;
}
inline bool measure_peer(const char *host, uint16_t port, const char *key, char *buffer,
                         Result &result, const char *&stage,
                         Observer observer = nullptr, void *ctx = nullptr) {
  uint32_t samples[5]{};
  stage = "ping/authentication";
  for (auto &sample : samples) {
    PeerSocket s;
    if (!peer_connect(s, host, port, key, 'P', &sample)) return false;
  }
  std::sort(samples, samples + 5);
  result = {'D', 0, 0, samples[2]};
  stage = "RX";
  if (observer) observer(ctx, {'R'});
  if (!peer_download(host, port, key, buffer, result.rx)) return false;
  if (observer) observer(ctx, {'r', result.rx});
  stage = "TX";
  if (observer) observer(ctx, {'T'});
  if (!peer_upload(host, port, key, buffer, result.tx)) return false;
  return true;
}
}  // namespace esphome::lan_speedtest
