# Can a Canadian station tell where a click came from?

**Not shown.** At Barkley the clocks of three hydrophones hold steady inside each of six five-minute files of
15 November 2025; between the files this was not checked. The constant shift between the clocks was not measured, so no
direction is given. The fourth, A, was never checked by sound. The [rule](rule.md) allowed one more try, it was used,
and Barkley is closed. Data: Ocean Networks Canada ([policy](https://www.oceannetworks.ca/data/data-policy/)).

## What the channels say

| Station | Word | Days with an answer, of four |
|---|---|---|
| Barkley | unclear | 3 |
| Clayoquot | together | 2 |
| Cascadia | together | 3 |
| Endeavour | together | 2 |

([step1.txt](results/step1.txt).) "Together" means that each instrument reports itself within 15.6 µs of its own pulse. It
does not show that the pulse reaches all four at one moment, or that the sound files carry the same time. Barkley is
unclear because of the status on 15 June 2026: at the worst instrument it had its usual value in 98.8% of the minutes,
and the rule asks for 99%. The offsets passed that day, within one sample in 99.9% of the minutes. Apart from that, one of them briefly reached
101.8 µs ([aside-codes.txt](results/aside-codes.txt)).

## What the sound of Barkley says

B, C and D, five minutes every four hours on 15 November 2025.

| UTC | Clocks | Move within the file, µs | Arrivals found | Counted, 30 needed | Widest empty side, 180° allowed |
|---|---|---|---|---|---|
| 00:00 | [steady](results/step2-0000.txt) | 4.2 | [7](results/step2c-find-0000.txt) | 6 | 340° |
| 04:00 | [steady](results/step2-0400.txt) | 1.0 | [1](results/step2c-find-0400.txt) | 0 | 360° |
| 08:00 | [steady](results/step2-0800.txt) | 0.5 | [0](results/step2c-find-0800.txt) | 0 | 360° |
| 12:00 | [steady](results/step2-1200.txt) | 0.4 | [3](results/step2c-find-1200.txt) | 3 | 340° |
| 16:00 | [steady](results/step2-1600.txt) | 0.0 | [71](results/step2c-find-1600.txt) | 8 | 270° |
| 20:00 | [steady](results/step2-2000.txt) | 1.0 | [20](results/step2c-find-2000.txt) | 6 | 140° |

- **What the check notices.** With D made to fall behind by 100 µs in five minutes, no file stayed steady: one "no", five
  "unclear" (same files). In made-up noise a drift of 0.2 in a million was "unclear", 1 in a million "no"
  ([check_sound.txt](results/check_sound.txt)). All pairs are needed: in the spoiled copy of 12:00, C–D jumped between
  peaks and hid the drift, and B–D showed it.
- **Where it is weaker.** Below 4 kHz alone, three files are steady and three unclear, with moves up to 40.4 µs
  ([aside-low.txt](results/aside-low.txt), read after the result). Passing ships could do this; that was not tested.
- **What was missing.** Sounds from many sides: at best 8 counted arrivals of 30. At 16:00, 66 of 71 came from one side
  20° wide ([aside-sides.txt](results/aside-sides.txt)), many in short bursts ([times](results/arrivals-2025-11-15T1600.csv)).
  Their source is not known. No file had a row of five or more arrivals from one side 0.4 to 2 s apart.

## For whoever goes on

- The channels are "Time Sync Offset" (`sync_offset`, seconds) and "PPS Sync Status" (`pps_sync_status`). Places and
  instruments are in [found.csv](results/found.csv). On 15 June 2025 fewer than four instruments per station had an offset.
- The status was only ever 4 (1,060 times) or 5 (66,573 times, [aside-codes.txt](results/aside-codes.txt)). We found no
  public meaning of these codes; do not read them as bad and good.
- The start in a file's name is rounded to a millisecond, so the shift has to be found anew in every file.
- A source that never moves gives B–C 121 to 122 µs and B–D −555 µs at five of the six times ([still.txt](results/still.txt)).
  Whether it is in the water is not known. Leave its side out, or it fills the count alone.
- Each pair had 29 to 165 sharp tones (step 2 files). Drop them: a tone made by the instruments' own count looks steady
  while the clock drifts ([check_sound.txt](results/check_sound.txt), last example).

How it was read, each written before its step: [sound](sound-reading.md), [arrivals](arrivals.md). Without the sound,
`python3 experiments/onc-clocks/aside.py sides` repeats the sides; the rest needs a free ONC key in `ONC_TOKEN`.
