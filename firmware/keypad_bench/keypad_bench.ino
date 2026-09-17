// Standalone ESP32-WROOM-32U keypad experiment; not the retrofit alarm controller.
// Arduino-ESP32 3.x. No Wi-Fi, flash writes, or serial work in the timer ISR.
#include <Arduino.h>
#include <esp_arduino_version.h>
#include <soc/gpio_struct.h>
#include "frame_engine.h"
#include "key_reader.h"

#if !CONFIG_IDF_TARGET_ESP32 || ESP_ARDUINO_VERSION_MAJOR < 3
#error "Select classic ESP32 Dev Module with Arduino-ESP32 3.x"
#endif

constexpr uint8_t CLOCK_DRIVE = 25, DATA_DRIVE = 26;
constexpr uint8_t CLOCK_SENSE = 32, DATA_SENSE = 33;
constexpr uint32_t CLOCK_MASK = 1u << CLOCK_DRIVE;
constexpr uint32_t DATA_MASK = 1u << DATA_DRIVE;
constexpr uint32_t DRIVE_MASK = CLOCK_MASK | DATA_MASK;
constexpr uint16_t ZONE_MASK[8] = {0x0001, 0x0002, 0x0004, 0x0008,
                                 0x0010, 0x0020, 0x0100, 0x0200};
constexpr uint16_t ZONES_MASK = 0x033F;
// ARMED is physically lit by S1 OR S2; it has no independent output bit.
constexpr uint16_t MAINS_MASK = 0x2000, S1_MASK = 0x0040, S2_MASK = 0x4000, BEEP_MASK = 0x0080;

FrameEngine engine;
portMUX_TYPE engineMux = portMUX_INITIALIZER_UNLOCKED;
hw_timer_t *busTimer = nullptr;
volatile uint32_t frames = 0, mismatches = 0, clockSampleLow = 0;
volatile uint32_t lastRx = 0, lastTx = 0;
uint32_t assembling = 0;
uint16_t requested = 0xC7BF;   // Physical B2/B3; NOT normalized status
uint16_t flashing = 0;
bool previousFlash = false;
uint8_t order[8] = {1, 2, 3, 4, 5, 6, 7, 8};
uint8_t orderCount = 8, orderIndex = 0;
bool walking = false;
uint32_t walkAt = 0;
char command[100];
unsigned commandLength = 0;
bool discardLine = false;
KeyReader keyReader;
bool readingKeys = false, keyBeep = false;
uint32_t beepAt = 0, readFrame = 0;
uint32_t beepDuration = 100;

void ARDUINO_ISR_ATTR busTick() {
  portENTER_CRITICAL_ISR(&engineMux);
  const FrameEngine::Step step = engine.tick();
  uint32_t sinks = (step.clockSink ? CLOCK_MASK : 0) | (step.dataSink ? DATA_MASK : 0);
  // Drive the transistor bases, not the high-voltage bus. Base low releases.
  GPIO.out_w1ts = sinks;
  GPIO.out_w1tc = DRIVE_MASK & ~sinks;
  if (step.first) assembling = 0;
  if (step.sample) {
    const uint32_t sensed = GPIO.in1.val;  // GPIO32/33 are in the upper bank
    assembling = (assembling << 1) | ((sensed >> (DATA_SENSE - 32)) & 1u);
    if (!(sensed & (1u << (CLOCK_SENSE - 32)))) ++clockSampleLow;
    if (step.lastSample) {
      lastRx = assembling;
      lastTx = engine.active();
      ++frames;
      // First eight bits are released for keypad replies; don't flag key presses.
      if ((assembling & 0xFFFFu) != (lastTx & 0xFFFFu)) ++mismatches;
    }
  }
  portEXIT_CRITICAL_ISR(&engineMux);
}

void publishDisplay() {
  const bool flashPhase = ((millis() / 500) & 1u) != 0;
  uint16_t value = flashPhase ? requested ^ flashing : requested;
  if (keyBeep) value &= ~BEEP_MASK;
  portENTER_CRITICAL(&engineMux);
  engine.publish(value);
  portEXIT_CRITICAL(&engineMux);
  previousFlash = flashPhase;
}

void setRunning(bool running) {
  portENTER_CRITICAL(&engineMux);
  engine.enable(running);
  if (!running) GPIO.out_w1tc = DRIVE_MASK;
  portEXIT_CRITICAL(&engineMux);
}

void selectZone(unsigned zone) {
  requested |= ZONES_MASK;
  if (zone) requested &= ~ZONE_MASK[zone - 1];
  flashing &= ~ZONES_MASK;
  publishDisplay();
}

void report() {
  uint32_t count, bad, low, tx, rx, pending;
  bool running;
  portENTER_CRITICAL(&engineMux);
  count = frames; bad = mismatches; low = clockSampleLow;
  tx = lastTx; rx = lastRx; pending = engine.pending(); running = engine.enabled();
  portEXIT_CRITICAL(&engineMux);
  Serial.printf("%s frames=%lu status_mismatches=%lu clock_low_at_sample=%lu "
                "last_tx=%06lX last_rx=%06lX key=%02lX pending=%06lX\n",
                running ? "RUN" : "STOP", (unsigned long)count, (unsigned long)bad,
                (unsigned long)low, (unsigned long)tx, (unsigned long)rx,
                (unsigned long)(((rx >> 16) ^ 255u) >> 1), (unsigned long)pending);
}

void help() {
  Serial.println("keys: button feedback mode; 0=10, *=11, #=12; 100 ms beep, LEDs hold last key.");
  Serial.println("start | stop | status | frame <B2hex> <B3hex> | zone <0..8>");
  Serial.println("led <1..8> <Y|N|F> | walk [zone list, e.g. 2 5 7] | hold | flashall");
  Serial.println("mains <Y|N|F> | s1 <Y|N|F> | s2 <Y|N|F> (independent controls)");
  Serial.println("ARMED is S1 OR S2; armed and armed/s1 are legacy aliases for s1 only.");
  Serial.println("beep [32..10000 ms] (default 100) | beep <Y|N|F> (N cancels pulse)");
  Serial.println("led also accepts mains, s1, s2, armed, armed/s1, beep; names are case-insensitive.");
  Serial.println("To extinguish ARMED, set both s1 N and s2 N; either steady-on masks the other's flash.");
  Serial.println("stop releases the bus but does not clear latched keypad LEDs or silence its beeper.");
  Serial.println("zone 0 requests all zones off; walk repeats at 1 s/zone; hold freezes selection, refresh continues.");
  Serial.println("F is experimental software toggling at 500 ms half-period, not a verified keypad flash command.");
}

bool number(const char *s, unsigned maxValue, unsigned &out, int base = 10) {
  if (!s || !*s || *s == '-') return false;
  char *end;
  unsigned long value = strtoul(s, &end, base);
  if (*end || value > maxValue) return false;
  out = value;
  return true;
}

bool outputMask(const char *name, uint16_t &mask) {
  unsigned zone;
  if (number(name, 8, zone) && zone) mask = ZONE_MASK[zone - 1];
  else if (!strcasecmp(name, "mains")) mask = MAINS_MASK;
  else if (!strcasecmp(name, "armed") || !strcasecmp(name, "s1") ||
           !strcasecmp(name, "armed/s1")) mask = S1_MASK;
  else if (!strcasecmp(name, "s2")) mask = S2_MASK;
  else if (!strcasecmp(name, "beep")) mask = BEEP_MASK;
  else return false;
  return true;
}

bool outputState(const char *state) {
  return strlen(state) == 1 && strchr("YNFynf", state[0]);
}

void setOutput(uint16_t mask, char state) {
  if (mask & ZONES_MASK) walking = false;
  if (mask == BEEP_MASK) keyBeep = false;
  flashing &= ~mask;
  if (toupper(state) == 'N') requested |= mask; else requested &= ~mask;
  if (toupper(state) == 'F') flashing |= mask;
  publishDisplay(); setRunning(true);
}

void execute(char *line) {
  char *tokens[11]; unsigned n = 0;
  char *save = nullptr;
  for (char *s = strtok_r(line, " \t", &save); s; s = strtok_r(nullptr, " \t", &save)) {
    if (n == 11) { Serial.println("ERR too many arguments"); return; }
    tokens[n++] = s;
  }
  if (!n) return;
  unsigned a, b;
  uint16_t mask;
  if (!strcmp(tokens[0], "start") && n == 1) { setRunning(true); }
  else if (!strcmp(tokens[0], "stop") && n == 1) { walking = false; readingKeys = false; keyBeep = false; publishDisplay(); setRunning(false); }
  else if (!strcmp(tokens[0], "keys") && n == 1) {
    walking = false; flashing = 0; keyBeep = false;
    readingKeys = true; keyReader = KeyReader{}; requested = 0xC7FF;
    publishDisplay(); setRunning(true);
  }
  else if (!strcmp(tokens[0], "hold") && n == 1) { walking = false; }
  else if (!strcmp(tokens[0], "flashall") && n == 1) {
    walking = false;
    requested = 0x8480;
    flashing = 0x637F;  // Alternate physical FF 84 80 and FF E7 FF.
    publishDisplay(); setRunning(true);
  }
  else if (!strcmp(tokens[0], "status") && n == 1) { report(); return; }
  else if (!strcmp(tokens[0], "help") && n == 1) { help(); return; }
  else if (!strcmp(tokens[0], "frame") && n == 3 && number(tokens[1], 255, a, 16) && number(tokens[2], 255, b, 16)) {
    walking = false; flashing = 0; requested = (a << 8) | b; publishDisplay();
  } else if (!strcmp(tokens[0], "zone") && n == 2 && number(tokens[1], 8, a)) {
    walking = false; selectZone(a); setRunning(true);
  } else if (!strcmp(tokens[0], "led") && n == 3 && outputMask(tokens[1], mask) && outputState(tokens[2])) {
    setOutput(mask, tokens[2][0]);
  } else if (n == 2 && outputMask(tokens[0], mask) && !(mask & ZONES_MASK) && outputState(tokens[1])) {
    setOutput(mask, tokens[1][0]);
  } else if (!strcasecmp(tokens[0], "beep") && (n == 1 ||
             (n == 2 && number(tokens[1], 10000, a) && a >= 32))) {
    beepDuration = n == 1 ? 100 : a;
    keyBeep = true; beepAt = millis(); publishDisplay(); setRunning(true);
  } else if (!strcmp(tokens[0], "walk") && n <= 9) {
    uint8_t next[8]; unsigned count = n == 1 ? 8 : n - 1;
    for (unsigned i = 0; i < count; ++i) {
      if (n == 1) next[i] = i + 1;
      else if (number(tokens[i + 1], 8, a) && a) next[i] = a;
      else { Serial.println("ERR zone must be 1..8"); return; }
    }
    memcpy(order, next, count); orderCount = count; orderIndex = 0;
    walking = true; walkAt = millis(); selectZone(order[0]); setRunning(true);
  } else { Serial.println("ERR command; type help"); return; }
  report();
}

void setup() {
  // Load released output latches before enabling the outputs. Keep 47k B-E
  // pulldowns fitted so transistor bases stay released during reset/upload.
  digitalWrite(CLOCK_DRIVE, LOW); digitalWrite(DATA_DRIVE, LOW);
  pinMode(CLOCK_DRIVE, OUTPUT); pinMode(DATA_DRIVE, OUTPUT);
  pinMode(CLOCK_SENSE, INPUT); pinMode(DATA_SENSE, INPUT);
  Serial.begin(115200);
  busTimer = timerBegin(1000000);  // 1 MHz hardware timer counter
  if (!busTimer) { Serial.println("ERR timer unavailable; outputs released"); return; }
  timerAttachInterrupt(busTimer, &busTick);
  timerAlarm(busTimer, FrameEngine::TICK_US, true, 0);
  Serial.println("Micron keypad bench: STOPPED. GPIO25 CLK drive,26 DATA drive,32 CLK sense,33 DATA sense.");
  help();
}

void loop() {
  if (!busTimer) { delay(100); return; }
  // Bound foreground parsing; timer refresh never waits for serial input.
  for (unsigned i = 0; i < 64 && Serial.available(); ++i) {
    const char c = Serial.read();
    if (c == '\r' || c == '\n') {
      if (discardLine) Serial.println("ERR line too long");
      else { command[commandLength] = 0; execute(command); }
      commandLength = 0; discardLine = false;
    } else if (!discardLine) {
      if (commandLength + 1 < sizeof(command)) command[commandLength++] = c;
      else discardLine = true;
    }
  }
  const uint32_t now = millis();
  if (readingKeys) {
    uint32_t count, rx;
    portENTER_CRITICAL(&engineMux);
    count = frames; rx = lastRx;
    portEXIT_CRITICAL(&engineMux);
    if (count != readFrame) {
      readFrame = count;
      const uint8_t pressed = keyReader.update(rx >> 16, now);
      if (pressed) {
        walking = false; flashing &= ~ZONES_MASK;
        requested = (requested | ZONES_MASK) & ~KeyReader::zones(pressed);
        // A key click must not shorten an explicitly requested longer pulse.
        if (!keyBeep) { keyBeep = true; beepAt = now; beepDuration = 100; }
        publishDisplay();
        const char label = pressed <= 9 ? '0' + pressed : pressed == 10 ? '0' : pressed == 11 ? '*' : '#';
        Serial.printf("KEY %c value=%u wire=%02X zones=%04X\n", label, pressed, unsigned(rx >> 16), KeyReader::zones(pressed));
      }
    }
  }
  if (keyBeep && uint32_t(now - beepAt) >= beepDuration) { keyBeep = false; publishDisplay(); }
  if (walking && uint32_t(now - walkAt) >= 1000) {
    const uint32_t steps = uint32_t(now - walkAt) / 1000;
    walkAt += steps * 1000;
    orderIndex = (orderIndex + steps) % orderCount;
    selectZone(order[orderIndex]);
  }
  if (flashing && previousFlash != (((now / 500) & 1u) != 0)) publishDisplay();
  delay(1);
}
