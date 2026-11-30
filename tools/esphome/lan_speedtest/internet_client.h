// SPDX-License-Identifier: MIT
// Streaming HTTPS benchmark; no large request/response allocation or LAN key.
#pragma once
#include "esphome/core/defines.h"
#ifdef USE_LAN_SPEEDTEST_INTERNET
#include "protocol.h"
#include "esp_http_client.h"
#include "esp_crt_bundle.h"
#include "esphome/core/log.h"
#include <algorithm>
#include <string>

namespace esphome::lan_speedtest {
struct InternetRequest {
  esp_http_client_handle_t client{nullptr};
  explicit InternetRequest(const std::string &url, esp_http_client_method_t method) {
    esp_http_client_config_t config{};
    config.url = url.c_str();
    config.method = method;
    config.timeout_ms = 5000;
    config.buffer_size = 4096;
    config.buffer_size_tx = 4096;
    config.disable_auto_redirect = true;
    config.crt_bundle_attach = esp_crt_bundle_attach;
    client = esp_http_client_init(&config);
    if (client) {
      esp_http_client_set_header(client, "Accept-Encoding", "identity");
      esp_http_client_set_header(client, "Cache-Control", "no-cache");
    }
  }
  ~InternetRequest() {
    if (client) esp_http_client_cleanup(client);
  }
  InternetRequest(const InternetRequest &) = delete;
  InternetRequest &operator=(const InternetRequest &) = delete;
};
inline bool internet_headers(esp_http_client_handle_t client) {
  const auto length = esp_http_client_fetch_headers(client);
  const int status = esp_http_client_get_status_code(client);
  if (length < 0 || status < 200 || status >= 300) {
    ESP_LOGW("lan_speedtest", "HTTPS response status=%d length=%lld", status, (long long) length);
    return false;
  }
  return true;
}
inline uint32_t internet_rate(uint64_t bytes, int64_t elapsed) {
  if (!bytes || bytes > 25000000 || elapsed <= 0 || elapsed > 60 * SECOND) return 0;
  const auto rate = (bytes * 800ULL + uint64_t(elapsed) / 2) / uint64_t(elapsed);
  return rate && rate <= 10000000 ? uint32_t(rate) : 0;
}
inline std::string internet_down_url(const std::string &base, uint32_t bytes) {
  return base + "/__down?bytes=" + std::to_string(bytes) +
         "&nonce=" + std::to_string(micros_now());
}
inline bool internet_ping(const std::string &base, uint32_t &sample) {
  InternetRequest req(internet_down_url(base, 0), HTTP_METHOD_GET);
  if (!req.client) return false;
  const auto start = micros_now();
  if (esp_http_client_open(req.client, 0) != ESP_OK || !internet_headers(req.client)) return false;
  const auto elapsed = micros_now() - start;
  if (elapsed <= 0 || elapsed > 15 * SECOND) return false;
  sample = uint32_t((elapsed + 5) / 10);
  return true;
}
inline bool internet_download(const std::string &base, uint32_t expected, char *buffer, uint32_t &rate) {
  InternetRequest req(internet_down_url(base, expected), HTTP_METHOD_GET);
  if (!req.client || esp_http_client_open(req.client, 0) != ESP_OK) return false;
  const auto start = micros_now();
  const auto end = start + 45 * SECOND;
  if (!internet_headers(req.client)) return false;
  uint64_t received = 0;
  while (received < expected && micros_now() < end) {
    const int n = esp_http_client_read(req.client, buffer, int(std::min<uint64_t>(CHUNK, expected - received)));
    if (n <= 0) return false;
    received += uint64_t(n);
  }
  // Require exact payload and a complete response (including chunk terminator).
  // Some chunked responses need one more read after the last payload byte.
  const auto last = micros_now();
  if (received != expected || last >= end) return false;
  if (!esp_http_client_is_complete_data_received(req.client)) {
    if (esp_http_client_read(req.client, buffer, 1) != 0 ||
        !esp_http_client_is_complete_data_received(req.client)) return false;
  }
  rate = internet_rate(received, last - start);
  ESP_LOGI("lan_speedtest", "HTTPS RX bytes=%llu elapsed_us=%lld", (unsigned long long) received, (long long)(last-start));
  return rate != 0;
}
inline bool internet_upload(const std::string &base, uint32_t expected, char *buffer, uint32_t &rate) {
  InternetRequest req(base + "/__up", HTTP_METHOD_POST);
  if (!req.client) return false;
  if (esp_http_client_set_header(req.client, "Content-Type", "application/octet-stream") != ESP_OK) return false;
  // Synthetic deterministic bytes: no personal data, no whole-body buffering.
  uint32_t rng = 0x6d2b79f5;
  for (size_t i = 0; i < CHUNK; ++i) {
    rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5;
    buffer[i] = char(rng & 0xff);
  }
  if (esp_http_client_open(req.client, int(expected)) != ESP_OK) return false;
  const auto start = micros_now();
  const auto end = start + 45 * SECOND;
  uint64_t sent = 0;
  while (sent < expected && micros_now() < end) {
    int n = esp_http_client_write(req.client, buffer, int(std::min<uint64_t>(CHUNK, expected - sent)));
    if (n <= 0) return false;
    sent += uint64_t(n);
  }
  if (sent != expected || micros_now() >= end || !internet_headers(req.client)) return false;
  const auto last = micros_now();
  if (last >= end) return false;
  rate = internet_rate(sent, last - start);
  ESP_LOGI("lan_speedtest", "HTTPS TX bytes=%llu elapsed_us=%lld", (unsigned long long) sent, (long long)(last-start));
  return rate != 0;
}
inline bool measure_internet(const std::string &base, uint32_t down, uint32_t up, char *buffer,
                             Result &result, const char *&stage, Observer observer, void *ctx) {
  stage = "HTTPS latency (DNS/TCP/TLS)";
  uint32_t samples[3]{};
  for (auto &sample : samples) if (!internet_ping(base, sample)) return false;
  std::sort(samples, samples + 3);
  result = {'D', 0, 0, samples[1]};
  stage = "HTTPS download";
  if (observer) observer(ctx, {'R'});
  if (!internet_download(base, down, buffer, result.rx)) return false;
  if (observer) observer(ctx, {'r', result.rx});
  stage = "HTTPS upload";
  if (observer) observer(ctx, {'T'});
  return internet_upload(base, up, buffer, result.tx);
}
}  // namespace esphome::lan_speedtest

#endif  // USE_LAN_SPEEDTEST_INTERNET
