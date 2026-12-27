# Do the four hydrophones of a station keep one clock?

Written on 27 December 2026, before any value was seen. The hydrophones stand 1.0 to 1.4 m apart
([frame](https://wiki.oceannetworks.ca/spaces/PLATFORM/pages/81887880/Hydrophone+Arrays)). Sound needs 676 µs for one
metre, one sample at 64 kHz is 15.6 µs (1.3° of direction), and a tenth of the metre is 68 µs (5.7°).

## Step 1: two channels, no sound

"Time Sync Offset" and "PPS Sync Status" of the four hydrophones at Barkley, Clayoquot, Cascadia and Endeavour, on
15 June and 15 November 2025, 15 June and 26 December 2026. Every row counts, whatever its quality flag.
`clocks.py judge` gives each day one word, the first that fits:

1. **no answer**: fewer than four instruments give an offset, or all four together in less than 90% of the minutes, or
   an offset never changes, or it is rounded to 0.1 ms or worse.
2. **apart**: in more than 10% of the minutes some pair is more than 68 µs away from its own middle of the day.
3. **unclear**: the status of some instrument leaves its usual value in more than 1% of the minutes.
4. **together**: in 99% of the minutes the four offsets lie within 15.6 µs.
5. **shifted**: in 99% of the minutes every pair stays within 15.6 µs of its own middle of the day.
6. **unclear**: anything else.

A station needs two days with an answer. Two days "apart" make it apart; all days alike give their word; "together" mixed
with "shifted" is shifted; other mixtures are unclear.

| Station | What follows |
|---|---|
| together, shifted | step 2 there: each instrument may only compare itself with its own pulse, so sound must confirm it |
| apart | no sound from that station |
| unclear, no answer | step 2 decides |

Step 2 is done at one station, the first that is not apart in the order Barkley, Clayoquot, Cascadia, Endeavour. If all
four are apart, the topic ends without sound.

## Step 2: a few files of sound (described, not run)

Five-minute files of 15 November 2025 at 00:00, 08:00 and 16:00 UTC. Sizes are asked first; each part waits for a yes.

- **2a.** B, C, D at 00:00. The steady noise from above reaches these three, which stand at one height, almost together.
  The peak of its correlation in each pair is read every 30 seconds.
- **2b.** The same three at 08:00 and 16:00.
- **2c.** A at the three times, brought from 256 to 64 kHz with a filter that adds no delay. Then single arrivals, from
  whales, dolphins or ships, give the constant shifts: the three delays against C must fit one sound speed for every
  direction. At least 30 arrivals over at least half of the horizon are needed.

**No**: a pair's peak moves by more than 68 µs within a file or between files. The topic ends. **Yes**: it moves by no
more than 15.6 µs, and the shifts are known within 15.6 µs from resampled arrivals; a shift that is not zero is taken off.
**Steady, but the shift is not known**: three more times of the same day once, then stop. **Between 15.6 and 68 µs**:
unclear, no direction is published. The tilt of the frame can move the peak, but not from file to file.

After a yes, one summer month is counted for hours with sperm whales. Only then is a question chosen.
