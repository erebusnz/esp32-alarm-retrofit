#pragma once
#include <stdint.h>

struct KeyReader {
  uint8_t held = 0;
  uint32_t lastSeen = 0;
  static constexpr uint8_t value(uint8_t command) {
    switch (command) {
      case 0x48: return 1; case 0x28: return 2; case 0x18: return 3;
      case 0x44: return 4; case 0x24: return 5; case 0x14: return 6;
      case 0x42: return 7; case 0x22: return 8; case 0x12: return 9;
      case 0x21: return 10; case 0x41: return 11; case 0x11: return 12;
      default: return 0;
    }
  }
  constexpr uint8_t update(uint8_t wire, uint32_t now) {
    if (held && uint32_t(now - lastSeen) >= 192) held = 0;
    const uint8_t next = value((wire ^ 0xFFu) >> 1);
    if (!next) return 0;  // Unknown commands do not count as releases.
    lastSeen = now;
    if (next == held) return 0;
    held = next;
    return next;
  }
  static constexpr uint16_t zones(uint8_t value) {
    const uint16_t masks[] = {1, 2, 4, 8, 16, 32, 256, 512};
    if (!value || value > 12) return 0;
    if (value <= 8) return masks[value - 1];
    return masks[7] | masks[value - 9];
  }
};
