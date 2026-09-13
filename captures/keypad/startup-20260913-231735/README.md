# Battery startup session

Mapping: BP IO1 Clock, IO2 Data, via dividers. HiZ/SUMP, USB connected throughout. Each buffer has 131072 chronological byte samples at 20 ksample/s (6.5536 s); bit n is IOn. Acquisition starts are software UTC timestamps, not hardware timestamps. Buffers have approximately 0.96 s gaps between sample windows, based on nominal capture duration and host start times. Do not concatenate them as continuous samples.

The user reported battery startup shows MAINS Y followed by F after a few seconds, and reported F during this session. The visible transition was not precisely timestamped. Other startup indicator changes were not recorded.

- Buffers 00 and 03 contain no Clock edges.
- Buffers 01 and 04 contain similar startup traffic after an initially inactive interval; two startup-like sequences were recorded, not one continuous boot.
- Both sequences begin with an interior 23-pulse group followed by full frames including `FF DF FF`, `FF DF 7F`, `FF 5F 7F`, `FF 5F 1E`, and further transient values. Do not apply a fixed 24-bit interpretation to the 23-pulse group.
- After initial transients, buffer 01 settles to byte 2 `D7`. Buffer 02 contains the established `C7`/`E7` alternating state. That transition lies in an uncaptured interval or omitted boundary frames.
- Buffer 04 repeats startup. Buffer 05 contains a clear transition: its last `D7` frame starts at 2.11015 s and first `E7` frame at 2.14210 s, followed by the familiar `C7`/`E7` alternation.
- The main early stable frames are `FF D7 E0` and `FF D7 80`. The later set is `FF C7 80`, `FF C7 E0`, `FF E7 80`, `FF E7 E0`.
- Rare `FF E7 C0` or `FF C7 C0` frames occur in later traffic, as with earlier occasional byte-3 phase variants. Preserve them; their cause is unresolved.

Candidate interpretation: the early byte-2 `D7` state is associated with the reported initial MAINS Y interval; the later `C7`/`E7` state with MAINS F. At mask `0x30`, early is `0x10`, later alternates `0x00`/`0x20`. This is not proof of an individual LED-control field: other startup states change and the LED phase was not synchronized to capture.
