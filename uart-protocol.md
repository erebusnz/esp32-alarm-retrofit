# UART protocol

Status: proposed version 1 contract, to implement and test on both MCUs. This file owns the wire format. See [ATtiny firmware](firmware-attiny.md) and [ESP32 firmware](firmware-esp32.md).

## Physical link and framing

3.3 V TTL, common ground, 38400 baud, 8 data bits, no parity, 1 stop bit; no flow control. ATtiny PB2 TX connects to ESP32 GPIO16 RX; ESP32 GPIO17 TX connects to ATtiny PB3 RX. Reserve this UART for protocol traffic. PC0 is active-low IRQ to GPIO27, implemented by driving low or releasing to input, with an external 3.3 V pull-up.

Encode each packet with COBS and append a zero delimiter. Decoded packet is `version:u8, type:u8, request_id:u16, payload_length:u8, payload[0..64], crc:u16`. All multibyte fields are little-endian. CRC-16/CCITT-FALSE: polynomial 0x1021, initial 0xFFFF, no reflection, xorout 0; covers every decoded byte before CRC, including header. Check vector ASCII `123456789` = 0x29B1. Maximum decoded length 71 bytes, encoded plus delimiter 73 bytes. Discard overlength/invalid frames through the next delimiter; discard partial frames after 100 ms. Reject wrong length, version, or CRC without changing state.

One ESP32 request may be outstanding at a time; IDs increment through 1–65535 and wrap to 1; zero is reserved for unsolicited frames. Responses echo request ID; unsolicited snapshots use ID zero. Response deadline 150 ms, at most three retries; then mark link fault and start recovery. Only idempotent commands are defined. Unknown command receives ERROR; bad CRC is silently discarded. Use exact payload lengths below.

## Session and commands

Each ESP32 connection chooses a new nonzero random 64-bit session token. ATtiny boot token is zero. Except HELLO, all requests begin with the token; reject mismatches. HELLO establishes a token but never clears pending events or changes active zone configuration. A changed token cancels any incomplete configuration staging. This prevents old acknowledgements crossing a reconnect. Session tokens are freshness guards, not authentication.

| Type | Direction | Payload after header |
|---|---|---|
| 0x01 HELLO | ESP → tiny | session:u64 |
| 0x81 HELLO_REPLY | tiny → ESP | session:u64, firmware_major:u8, firmware_minor:u8, reset_cause:u8, zone_count:u8 (=8) |
| 0x02 GET_SNAPSHOT | ESP → tiny | session:u64 |
| 0x82 SNAPSHOT | tiny → ESP | format below |
| 0x03 ACK_EVENTS | ESP → tiny | session:u64, event_generation:u32 |
| 0x83 ACK_REPLY | tiny → ESP | session:u64, accepted:u8 (0 or 1) |
| 0x04 BEGIN_CONFIG | ESP → tiny | session:u64, config_revision:u32 (nonzero) |
| 0x05 SET_ZONE | ESP → tiny | session:u64, zone:u8 (0–7), enabled:u8, four windows of low:u16/high:u16, hysteresis:u16, debounce_ms:u16 |
| 0x06 COMMIT_CONFIG | ESP → tiny | session:u64, config_revision:u32 |
| 0x84 CONFIG_REPLY | tiny → ESP | session:u64, original_type:u8, accepted:u8 |
| 0xFF ERROR | tiny → ESP | session:u64 (current token), original_type:u8, code:u8 |

Error codes: 1 unsupported command, 2 invalid payload/value, 3 session mismatch, 4 incomplete/conflicting configuration. BEGIN clears staging only; a retry of the same revision preserves already staged zones. SET_ZONE replaces one staged zone, so retries are harmless. COMMIT validates all eight staged zones and applies them atomically at a scan boundary. Retry of an already active revision returns success. Revisions identify immutable configurations; the ESP32 must never reuse a revision for different settings. Configuration remains in RAM; after tiny reset the host must resend it. A heartbeat with token zero signals the reset even without IRQ.

Windows correspond to SHORT, NORMAL, ALARM, OPEN in that order, but their numeric positions need not follow that order. Inclusive counts are 0–1023; low > high disables a window. Enabled windows must not overlap, including their hysteresis extensions. A count outside every window is UNKNOWN. Disabled zone reports DISABLED. The selected wiring profile decides which windows exist; a single-EOL open loop cannot independently identify alarm and wire break. Validation rejects debounce outside 10–2000 ms and hysteresis > 100 counts. BEGIN/SET do not interrupt existing monitoring; configuration changes are permitted by ESP32 policy only in maintenance mode.

## Snapshot and event retention

SNAPSHOT payload is 54 bytes in this exact order: session:u64, event_generation:u32, uptime_seconds:u32, config_revision:u32, flags:u8, pending_zone_mask:u8, states[8]:u8, filtered_adc[8]:u16, seen_states[8]:u8. Flags bits: 0 configured, 1 acquisition_fault, 2 startup/restart pending; other bits zero. States: 0 UNKNOWN, 1 NORMAL, 2 ALARM, 3 SHORT, 4 OPEN, 5 DISABLED. Each seen_states byte is a bitset using those state numbers.

Every accepted state transition increments the 32-bit event generation, sets its zone pending bit, and ORs the new state into seen_states. Startup, configuration activation and any change in acquisition_fault also increment generation and latch a pending notification. acquisition_fault remains set until acquisition has recovered and produced a validated complete scan; ACK only clears its pending notification, never the underlying fault. IRQ remains low while any notification is pending. Raw ADC movement alone does not latch IRQ. Build each snapshot from a coherent copy.

ESP32 processes both current states and seen_states before acknowledging. ACK clears pending flags and seen_states only when token and generation equal the current values, in one atomic section. Otherwise it returns accepted=0 and leaves all pending data intact. A change between snapshot and ACK therefore cannot be lost. A duplicate ACK with the same generation is harmless. A brief alarm followed by restoration survives as a seen ALARM bit even if the current state is normal. This is a bounded summary: exact ordering, event timestamps, and repeated counts are not retained. Reset loses volatile event history and must raise restart trouble. Generation wrap requires a new session before reuse; firmware raises acquisition fault and forces session recovery at wrap.

Send unsolicited snapshot every 1 second, including before configuration. Host polls every second regardless of IRQ, and requests a snapshot promptly when IRQ is low; IRQ interrupts only set a software flag. Host marks data stale after 3 seconds without a valid snapshot with matching token and advancing uptime (allowing equal integer seconds during rapid requests). Configured status plus matching configuration revision and a fresh complete scan are prerequisites for zone availability. A stuck ADC loop must set acquisition_fault or stop heartbeat production; a healthy UART alone must not imply healthy acquisition.

## Verification before release

Golden vectors for CRC/COBS and every message; truncated and concatenated packets; length corruption; random byte streams; duplicate requests; timeout recovery; tiny reset mid-ACK; ESP reset with events pending; transition during ACK; alarm/restore between reads; configuration retry/partial staging; lost IRQ and stuck IRQ; frozen acquisition with live UART. Verify bounded RAM and execution time under maximum serial input.
