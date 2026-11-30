// SPDX-License-Identifier: MIT
#include "lan_speedtest.h"
#include "protocol.h"
#include "peer_client.h"
#ifdef USE_LAN_SPEEDTEST_INTERNET
#include "internet_client.h"
#endif
#include "esphome/core/log.h"
#include "esphome/components/network/util.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <arpa/inet.h>
#include <unistd.h>

namespace esphome::lan_speedtest {
static const char *const TAG = "lan_speedtest";
void SpeedTest::loop() {
  // Dependencies order code generation, not setup. In particular, lwIP's
  // TCP/IP mailbox and semaphores may not exist during component setup.
  // Only start the socket worker after ESPHome reports a connected network.
  if (started_ || !network::is_connected())
    return;
  if (has_client()) {
    started_ = true;
    this->disable_loop();
    return;
  }
  if (xTaskCreatePinnedToCore(task, "lan_test", 4096, this, 3, nullptr, 1) != pdPASS) {
    ESP_LOGE(TAG, "Could not create speedtest task");
    this->mark_failed();
    return;
  }
  started_ = true;
  ESP_LOGI(TAG, "Speedtest network task started on TCP %u", port_);
  this->disable_loop();
}
void SpeedTest::dump_config() {
#ifdef USE_LAN_SPEEDTEST_INTERNET
  if (!endpoint_.empty()) {
    ESP_LOGCONFIG(TAG, "Internet speedtest: %s (%u download / %u upload bytes)",
                  endpoint_.c_str(), (unsigned) download_bytes_, (unsigned) upload_bytes_);
    return;
  }
#endif
  if (peer_.empty())
    ESP_LOGCONFIG(TAG, "LAN speedtest listener: TCP %u", port_);
  else
    ESP_LOGCONFIG(TAG, "LAN speedtest client: %s:%u (PST1)", peer_.c_str(), port_);
}
Result SpeedTest::result() {
  std::lock_guard<std::mutex> lock(result_mutex_);
  auto snapshot = result_;
  if (!client_running_ && (snapshot.phase == 'Q' || snapshot.phase == 'r' || snapshot.phase == 'W') &&
      micros_now() - changed_at_ > 20 * SECOND) {
    result_.phase = 'E';
    snapshot = result_;
  }
  return snapshot;
}
bool SpeedTest::request_test() {
  std::lock_guard<std::mutex> lock(result_mutex_);
  const char phase = result_.phase;
  if (phase == 'R' || phase == 'T' ||
      ((phase == 'Q' || phase == 'r' || phase == 'W') &&
       micros_now() - changed_at_ <= 20 * SECOND)) return false;
  result_ = {'Q'};
  changed_at_ = micros_now();
  return true;
}
void SpeedTest::request_failed() {
  std::lock_guard<std::mutex> lock(result_mutex_);
  if (result_.phase == 'Q') result_.phase = 'E';
}
void SpeedTest::run_test() {
  if (!has_client() || !network::is_connected()) {
    std::lock_guard<std::mutex> lock(result_mutex_);
    if (!client_running_) result_ = {'E'};
    ESP_LOGW(TAG, "Speedtest peer or connected network missing");
    return;
  }
  {
    std::lock_guard<std::mutex> lock(result_mutex_);
    if (client_running_) return;
    client_running_ = true;
    result_ = {'Q'};
    changed_at_ = micros_now();
  }
  uint32_t stack = 4096;
#ifdef USE_LAN_SPEEDTEST_INTERNET
  if (!endpoint_.empty()) stack = 12288;
#endif
  if (xTaskCreatePinnedToCore(peer_task, "lan_client", stack, this, 3, nullptr, 1) != pdPASS) {
    std::lock_guard<std::mutex> lock(result_mutex_);
    client_running_ = false;
    result_ = {'E'};
    ESP_LOGE(TAG, "Could not create speedtest client task");
  }
}
void SpeedTest::peer_task(void *arg) {
  static_cast<SpeedTest *>(arg)->run_peer();
  vTaskDelete(nullptr);
}
void SpeedTest::run_peer() {
  auto *buffer = static_cast<char *>(heap_caps_malloc(CHUNK, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  if (!buffer) buffer = static_cast<char *>(heap_caps_malloc(CHUNK, MALLOC_CAP_8BIT));
  Result measured{};
  const char *stage = "allocation";
  bool ok = false;
  if (buffer) {
#ifdef USE_LAN_SPEEDTEST_INTERNET
    if (!endpoint_.empty())
      ok = measure_internet(endpoint_, download_bytes_, upload_bytes_, buffer, measured, stage, observe, this);
    else
#endif
      ok = measure_peer(peer_.c_str(), port_, key_.c_str(), buffer, measured, stage, observe, this);
    heap_caps_free(buffer);
  }
  if (!ok) ESP_LOGE(TAG, "Speedtest client failed at %s", stage);
  observe(this, ok ? measured : Result{'E'});
  std::lock_guard<std::mutex> lock(result_mutex_);
  client_running_ = false;
}
void SpeedTest::observe(void *arg, Result event) {
  auto *self = static_cast<SpeedTest *>(arg);
  {
    std::lock_guard<std::mutex> lock(self->result_mutex_);
    if (event.phase == 'R' || event.phase == 'D') self->result_ = event;
    else {
      self->result_.phase = event.phase;
      if (event.phase == 'r') self->result_.rx = event.rx;
    }
    self->changed_at_ = micros_now();
  }
  const uint32_t caps = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
  const uint32_t dma = caps | MALLOC_CAP_DMA;
  ESP_LOGI(TAG, "phase=%c rx=%u.%02u tx=%u.%02u SRAM=%u min=%u largest=%u DMA=%u DMA_largest=%u stack_min=%u",
           event.phase, (unsigned) (event.rx / 100), (unsigned) (event.rx % 100),
           (unsigned) (event.tx / 100), (unsigned) (event.tx % 100),
           (unsigned) heap_caps_get_free_size(caps), (unsigned) heap_caps_get_minimum_free_size(caps),
           (unsigned) heap_caps_get_largest_free_block(caps),
           (unsigned) heap_caps_get_free_size(dma), (unsigned) heap_caps_get_largest_free_block(dma),
           (unsigned) uxTaskGetStackHighWaterMark(nullptr));
}
void SpeedTest::task(void *arg) {
  static_cast<SpeedTest *>(arg)->serve();
  vTaskDelete(nullptr);
}
void SpeedTest::serve() {
  for (;;) {
    int listener = ::socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (listener >= 0) {
      int yes = 1;
      setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
      sockaddr_in address{};
      address.sin_family = AF_INET;
      address.sin_port = htons(port_);
      address.sin_addr.s_addr = htonl(INADDR_ANY);
      if (bind(listener, reinterpret_cast<sockaddr *>(&address), sizeof(address)) == 0 &&
          listen(listener, 1) == 0) {
        ESP_LOGI(TAG, "TCP listener ready on %u", port_);
        for (;;) {
          int client = accept(listener, nullptr, nullptr);
          if (client < 0) break;
          // No persistent 16 KiB staging buffer while the test is idle.
          auto *buffer = static_cast<char *>(heap_caps_malloc(CHUNK, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
          if (!buffer) buffer = static_cast<char *>(heap_caps_malloc(CHUNK, MALLOC_CAP_8BIT));
          if (buffer) {
            serve_client(client, key_.c_str(), buffer, observe, this);
            heap_caps_free(buffer);
          } else {
            ESP_LOGE(TAG, "Cannot allocate LAN test buffer (%u bytes)", (unsigned) CHUNK);
          }
          shutdown(client, SHUT_RDWR);
          close(client);
          vTaskDelay(1);
        }
      }
      close(listener);
    }
    vTaskDelay(pdMS_TO_TICKS(1000));
  }
}
}  // namespace esphome::lan_speedtest
