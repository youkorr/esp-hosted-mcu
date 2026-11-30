#pragma once
#include "esphome/core/component.h"
#include <string>
#include <mutex>
#include "protocol.h"

namespace esphome::lan_speedtest {
class SpeedTest : public Component {
 public:
  void set_port(uint16_t port) { port_ = port; }
  void set_key(const std::string &key) { key_ = key; }
  void set_peer(const std::string &peer) { peer_ = peer; }
#ifdef USE_LAN_SPEEDTEST_INTERNET
  void set_internet(const std::string &endpoint, uint32_t down, uint32_t up) {
    endpoint_ = endpoint; download_bytes_ = down; upload_bytes_ = up;
  }
#endif
  void run_test();
  void loop() override;
  float get_setup_priority() const override { return setup_priority::LATE; }
  void dump_config() override;
  Result result();
  bool request_test();
  void request_failed();
 protected:
  static void task(void *arg);
  static void peer_task(void *arg);
  void run_peer();
  void serve();
  static void observe(void *arg, Result result);
  std::mutex result_mutex_;
  Result result_{};
  int64_t changed_at_{0};
  bool started_{false};
  uint16_t port_{5201};
  std::string key_;
  std::string peer_;
  bool client_running_{false};
  bool has_client() const {
#ifdef USE_LAN_SPEEDTEST_INTERNET
    if (!endpoint_.empty()) return true;
#endif
    return !peer_.empty();
  }
#ifdef USE_LAN_SPEEDTEST_INTERNET
  std::string endpoint_;
  uint32_t download_bytes_{20000000}, upload_bytes_{12000000};
#endif
};
}  // namespace esphome::lan_speedtest
