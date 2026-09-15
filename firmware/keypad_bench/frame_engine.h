#pragma once
#include <stdint.h>

// Pure state machine, shared by the firmware and host timing tests.
// tick() is called by a 50 us timer, not by loop() or USB commands.
class FrameEngine {
 public:
  static constexpr unsigned TICK_US = 50;
  static constexpr unsigned FRAME_TICKS = 640;  // 32 ms
  static constexpr unsigned BIT_TICKS = 10;     // 500 us
  struct Step {
    bool clockSink;
    bool dataSink;
    bool sample;
    bool first;
    bool lastSample;
  };

  constexpr void publish(uint16_t status) { pending_ = 0xFF0000u | status; }
  constexpr void enable(bool value) {
    enabled_ = value;
    if (!value) { phase_ = 0; clock_ = false; data_ = false; }
  }
  constexpr bool enabled() const { return enabled_; }
  constexpr uint32_t active() const { return active_; }
  constexpr uint32_t pending() const { return pending_; }

  constexpr Step tick() {
    if (!enabled_) return {false, false, false, false, false};
    const unsigned phase = phase_;
    if (phase == 0) active_ = pending_;
    const bool inBurst = phase < 240;
    if (inBurst && phase % BIT_TICKS == 0) {
      clock_ = true;  // NPN on -> physical falling Clock edge
      const unsigned bit = phase / BIT_TICKS;
      data_ = bit >= 8 && ((active_ >> (23 - bit)) & 1u) == 0;
    }
    if (inBurst && phase % BIT_TICKS == 5) clock_ = false;
    // Keypad Data changes about 40–60 us after physical Clock rises.
    // Sample 150 us after our Clock release, away from that transition.
    // Last rise at 11.75 ms, sample at 11.90 ms; release Data at 11.95 ms.
    // No dummy clock needed even if the final transmitted bit was low.
    if (phase == 239) data_ = false;
    const bool sample = inBurst && phase % BIT_TICKS == 8;
    phase_ = (phase + 1) % FRAME_TICKS;
    return {clock_, data_, sample, phase == 0, phase == 238};
  }

 private:
  bool enabled_ = false;
  bool clock_ = false;
  bool data_ = false;
  unsigned phase_ = 0;
  uint32_t pending_ = 0xFFC7BFu;
  uint32_t active_ = 0xFFC7BFu;
};
