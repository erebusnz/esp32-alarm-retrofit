# Key 3 test

Requested one short tap of 3 after recording cue. User reports beep then long beep; indicator changes not reported. BP IO1 Clock / IO2 Data, HiZ/SUMP, 12.5 ksample/s, three 10.48576-second windows. Each raw file is chronological bytes with bit n=IOn. There are approximately 0.96-second gaps between windows; host arm timestamps are not precise hardware timestamps. Decoder samples Data 80 µs after detected Clock rising.

Each window contains 326 complete 24-pulse groups (978 total). Buffer 00 has 29 consecutive `CF`-prefixed frames from 5.89408 to 6.79008 seconds, then returns to `FF`. One early frame is `CF 67 60`; otherwise byte 2 and byte 3 follow baseline phase values.

Buffer 01 has 14 frames from 3.01928 through 3.43528 seconds with byte 1 `FF`, byte 2 `47`/`67`, byte 3 `00`/`60`. In both latter bytes mask `0x80` is cleared relative to baseline. This is consistent with delayed beep-related control independent of key reporting. These frames span approximately 0.448 seconds including the last frame's slot. Their start is approximately 8.58 seconds after the first key-associated frame, using host start timestamps and sample offsets; sound edges were not recorded.

Buffer 02 contains only baseline patterns plus occasional previously observed `C0` phase variants. Byte 1 `CF` is a candidate key-3-associated value, not yet a fully decoded key field or proven bus direction. The timing here does not establish a fixed 3-second delayed-beep timeout suggested by the earlier short key-1 capture.
