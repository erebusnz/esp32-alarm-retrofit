#include "../firmware/keypad_bench/frame_engine.h"
constexpr bool testFrameEngine() {
  FrameEngine engine;
  if (engine.tick().sample) return false;
  engine.publish(0x0000);
  engine.enable(true);
  unsigned samples = 0, lastSamples = 0, clockFalls = 0;
  bool lastClock = false;
  for (unsigned phase = 0; phase < 640; ++phase) {
    auto step = engine.tick();
    if (step.first != (phase == 0)) return false;
    if (step.clockSink && !lastClock) ++clockFalls;
    lastClock = step.clockSink;
    if (phase < 80 && step.dataSink) return false; // key slots released
    if (step.sample) {
      ++samples;
      if (step.clockSink || phase % 10 != 8) return false;
      if (phase >= 80 && !step.dataSink) return false;
    }
    if (step.lastSample) { ++lastSamples; if (phase != 238) return false; }
    if (phase >= 239 && step.dataSink) return false;
    if (phase >= 240 && step.clockSink) return false;
    if (phase == 100) engine.publish(0xFFFF); // next frame only
    if (engine.active() != 0xFF0000) return false;
  }
  if (samples != 24 || lastSamples != 1 || clockFalls != 24) return false;
  if (!engine.tick().first || engine.active() != 0xFFFFFF) return false;
  engine.enable(false);
  auto stopped = engine.tick();
  return !stopped.sample && !stopped.clockSink && !stopped.dataSink;
}
static_assert(testFrameEngine(), "Frame timing/release regression");
