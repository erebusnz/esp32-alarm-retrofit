#include "../firmware/keypad_bench/key_reader.h"
constexpr bool testKeys() {
  const uint8_t wires[] = {0x6F,0xAF,0xCF,0x77,0xB7,0xD7,0x7B,0xBB,0xDB,0xBD,0x7D,0xDD};
  for (unsigned i = 0; i < 12; ++i) {
    KeyReader reader;
    if (reader.update(wires[i], 0) != i + 1) return false;
    if (reader.update(wires[i] ^ 1, 32)) return false; // ignored wire bit
    if (reader.update(0xFF, 64)) return false;
    if (reader.update(wires[i], 96)) return false; // repeat after idle gap
    reader.update(0xFF, 288);
    if (reader.update(wires[i], 320) != i + 1) return false;
  }
  KeyReader reader;
  if (reader.update(0x6F, 0xFFFFFFF0u) != 1) return false;
  if (reader.update(0x6F, 0x10)) return false; // timer wrap
  if (reader.update(0xAF, 0x30) != 2) return false; // different key
  if (reader.update(0x67, 0x40)) return false; // unknown capture command
  return KeyReader::zones(8) == 0x200 && KeyReader::zones(9) == 0x201 &&
         KeyReader::zones(10) == 0x202 && KeyReader::zones(11) == 0x204 &&
         KeyReader::zones(12) == 0x208 && KeyReader::zones(0) == 0;
}
static_assert(testKeys(), "Key decoding, repeat filtering, or LED mapping failed");
