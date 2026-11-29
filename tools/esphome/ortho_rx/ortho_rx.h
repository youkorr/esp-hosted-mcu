#pragma once
#include "esphome/core/component.h"
#include "esphome/core/log.h"
#include "esphome/core/hal.h"
#include "esp_heap_caps.h"
#include <cinttypes>

#if defined(CONFIG_ORTHO_RX_DIAGNOSTICS) && CONFIG_ORTHO_RX_DIAGNOSTICS
extern "C" void portall_ortho_rx_snapshot(uint32_t out[8]);
#endif

namespace esphome {
namespace ortho_rx {

class OrthoRx : public PollingComponent {
 public:
  void dump_config() override {
#if defined(CONFIG_ORTHO_RX_COALESCED_WAKE) && CONFIG_ORTHO_RX_COALESCED_WAKE
    ESP_LOGCONFIG("ortho_rx", "Ortho RX V3: coalesced consumer wake enabled");
#endif
#if defined(CONFIG_ORTHO_RX_DIAGNOSTICS) && CONFIG_ORTHO_RX_DIAGNOSTICS
    ESP_LOGCONFIG("ortho_rx", "Ortho RX diagnostics (native ESPHome)");
#endif
  }
  void update() override {
#if defined(CONFIG_ORTHO_RX_DIAGNOSTICS) && CONFIG_ORTHO_RX_DIAGNOSTICS
    uint32_t v[8]{};
    portall_ortho_rx_snapshot(v);
    const uint32_t now = millis();
    const uint32_t dt = now - last_ms_;
    const uint32_t packets = have_last_ ? v[1] - last_[1] : 0;
    const uint32_t fallback = have_last_ ? v[2] - last_[2] : 0;
    const uint32_t bytes = have_last_ ? v[3] - last_[3] : 0;
    const float mbps = have_last_ && dt ? (v[4] - last_[4]) * 0.008f / dt : 0.0f;
    const uint32_t caps = MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA | MALLOC_CAP_8BIT;
    ESP_LOGI("ortho_rx",
             "ortho_rx engine=%" PRIu32 " sram_profile=%" PRIu32 " ready_mask=0x%02" PRIx32
             " sram_mask=0x%02" PRIx32 " direct_pkts=%" PRIu32 " direct_B=%" PRIu32
             " fallback=%" PRIu32 " SDIO_rx=%.2f Mbit/s dma_free=%u dma_largest=%u",
             v[0], v[7], v[5], v[6], packets, bytes, fallback, mbps,
             (unsigned) heap_caps_get_free_size(caps),
             (unsigned) heap_caps_get_largest_free_block(caps));
    for (unsigned i = 0; i < 8; i++) last_[i] = v[i];
    last_ms_ = now;
    have_last_ = true;
#endif
  }
 private:
  uint32_t last_[8]{};
  uint32_t last_ms_{0};
  bool have_last_{false};
};

}  // namespace ortho_rx
}  // namespace esphome
