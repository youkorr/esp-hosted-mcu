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
};
}  // namespace esphome::lan_speedtest
