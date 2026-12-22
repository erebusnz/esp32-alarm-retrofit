# Zone controller UART protocol

Version 1 is a proposed contract between the ESP32 host and the ATtiny1606 zone controller. See the [pin map](hardware.md#controller-connections) and [firmware design](../firmware/README.md).

## Framing

Use the dedicated 3.3 V UART at 38,400 baud, 8 data bits, no parity, one stop bit and no flow control. The ATtiny drives IRQ_N low for a pending notification and releases it to the external pull-up otherwise.

All multibyte values are little-endian. The decoded packet contains the following fields in order.

| Field | Size | Meaning |
| --- | --- | --- |
| `version` | 1 byte | 1 |
| `type` | 1 byte | Message type from the table below |
| `request_id` | 2 bytes | 1–65535, wrapping to 1. Zero is reserved for unsolicited snapshots. |
| `payload_length` | 1 byte | 0–64 |
| `payload` | Variable | Exact format for this message type |
| `crc` | 2 bytes | CRC-16/CCITT-FALSE over the header and payload |

The CRC uses polynomial `0x1021`, initial value `0xFFFF`, no reflection and final XOR zero. ASCII `123456789` yields `0x29B1`. Apply COBS to the entire packet and append a zero delimiter. The maximum size is 71 decoded bytes or 73 bytes on the wire including the delimiter.

Discard overlong frames through the next delimiter. Drop partial packets after 100 ms. Invalid framing, length, version or CRC leaves state unchanged. The host sends one request at a time. Replies echo the request ID. After a 150 ms timeout, retry at most three times before reporting a link fault and starting a new session.

## Messages

Each connection starts with a new random, nonzero 64-bit session token. The ATtiny starts with token zero. HELLO establishes a session without clearing pending events or changing the active configuration. A new token cancels incomplete configuration staging. Other requests must match the current token. The token prevents stale acknowledgements across sessions and provides no authentication.

| Type | Sender | Payload in wire order |
| --- | --- | --- |
| `0x01 HELLO` | ESP32 | session:u64 |
| `0x81 HELLO_REPLY` | ATtiny | session:u64, firmware_major:u8, firmware_minor:u8, reset_cause:u8, zone_count:u8 (=8) |
| `0x02 GET_SNAPSHOT` | ESP32 | session:u64 |
| `0x82 SNAPSHOT` | ATtiny | [54-byte snapshot](#snapshot) |
| `0x03 ACK_EVENTS` | ESP32 | session:u64, event_generation:u32 |
| `0x83 ACK_REPLY` | ATtiny | session:u64, accepted:u8 (0 or 1) |
| `0x04 BEGIN_CONFIG` | ESP32 | session:u64, config_revision:u32 (nonzero) |
| `0x05 SET_ZONE` | ESP32 | session:u64, zone:u8 (0–7), enabled:u8, four low:u16/high:u16 pairs, hysteresis:u16, debounce_ms:u16 |
| `0x06 COMMIT_CONFIG` | ESP32 | session:u64, config_revision:u32 |
| `0x84 CONFIG_REPLY` | ATtiny | session:u64, original_type:u8, accepted:u8 |
| `0xFF ERROR` | ATtiny | current session:u64, original_type:u8, code:u8 |

Error codes are 1 for an unsupported command, 2 for an invalid payload or value, 3 for a session mismatch and 4 for incomplete or conflicting configuration.

## Configuration

The host changes settings only in maintenance mode. Each revision identifies one immutable set of profiles.

1. BEGIN_CONFIG starts staging. Repeating the same revision preserves staged zones.
2. SET_ZONE replaces one staged zone. Send all eight, including disabled zones.
3. COMMIT_CONFIG validates the full set and switches profiles atomically at a scan boundary. Retrying a committed revision succeeds.

The active configuration continues to operate during staging. Configuration lives in RAM, so the host must resend it after an ATtiny reset.

The four inclusive ADC windows are SHORT, NORMAL, ALARM and OPEN in wire order. Their numeric positions can differ. Counts range from 0 to 1023. A low bound above the high bound disables that window. Enabled windows must remain disjoint after allowing for hysteresis. Hysteresis is at most 100 counts. Debounce is 10–2000 ms. Out-of-band readings are UNKNOWN.

## Snapshot

Take a coherent copy before transmission. Offsets start at zero within the payload.

| Offset | Field | Type | Meaning |
| ---: | --- | --- | --- |
| 0 | session | u64 | Current token |
| 8 | event_generation | u32 | Event sequence for acknowledgement |
| 12 | uptime_seconds | u32 | ATtiny uptime |
| 16 | config_revision | u32 | Active revision |
| 20 | flags | u8 | Bit 0 configured, bit 1 acquisition fault, bit 2 restart pending. Other bits zero. |
| 21 | pending_zone_mask | u8 | One bit per changed zone |
| 22 | states | u8[8] | Latest electrical state per zone |
| 30 | filtered_adc | u16[8] | Filtered ADC counts |
| 46 | seen_states | u8[8] | Bitset of states entered per zone since acknowledgement |

State numbers are 0 UNKNOWN, 1 NORMAL, 2 ALARM, 3 SHORT, 4 OPEN and 5 DISABLED. The same numbers select bits in each `seen_states` byte.

## Delivery and acknowledgement

Every accepted transition increments the event generation, marks the zone pending and sets the new state bit. Startup, configuration activation and changes in acquisition health also increment the generation and latch a notification. Raw ADC changes alone leave IRQ_N unchanged.

The ESP32 processes current and retained states before acknowledging the generation. For example, an alarm that clears between reads leaves the ALARM bit set even though the latest state is NORMAL. The bitset preserves neither event order nor repeat counts.

The ATtiny atomically compares session and generation before clearing pending notifications and retained states. A mismatch returns `accepted=0` and preserves pending data. A duplicate acknowledgement for the same generation is harmless. Acknowledging an acquisition fault leaves the fault active until a complete, valid scan succeeds. Generation wrap forces a fault and a new session before reuse. A reset loses volatile history and raises restart trouble.

The ATtiny sends an unsolicited snapshot every second, including before configuration. The host requests a snapshot every second and checks [IRQ_N on GPIO14](hardware.md#controller-connections) each loop without a GPIO interrupt. If IRQ_N is low, request a snapshot as soon as the link is free. Check the level at startup and after each acknowledgement so a pending change does not depend on a new edge.

A snapshot must have a matching token and progressing uptime, allowing equal seconds on closely spaced reads. Mark data stale after three seconds without a valid snapshot. Zone availability also requires a matching configuration and a fresh scan. A stalled ADC loop must flag an acquisition fault or stop heartbeat production.
