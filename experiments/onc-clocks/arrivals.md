# How step 2c is read

Written on 28 December 2026, before any arrival was looked for. Known by then: steps 1, 2a and 2b
([results](results/)), and that a source which never moves is heard at 08:00 and 16:00 on 15 November 2025, with the
same delays in both files: B to C 122 µs, B to D −555 µs, C to D −677 µs. The other measures are in
[rule.md](rule.md) and [sound-reading.md](sound-reading.md). The program is [arrivals.py](arrivals.py).

That the first and the third of these delays add up to the second says nothing: for one sound they always do, whatever
the clocks show. That they are the same in two files says it is one direction.

## Finding arrivals, in the nine files at hand

- Between 2 and 25 kHz, a moment counts when B, C and D are all 4 dB louder in 2 ms than in the middle of the second
  around it. The next one is looked for 50 ms later, so that an echo is not counted again.
- Each pair gives one delay, read twice, the second time in 3 ms laid on the sound itself. The sounds must be alike
  (0.6 of 1), no other delay may come within 0.85 of the best, and the three delays must add up within 10 µs.
- Delays longer than the frame allows are kept: cutting them off would hide a shift of the clocks.
- The same search with B moved by 2 s and D by 5 s shows how many arrivals chance gives.

**Enough** means, in every one of the three files: 30 arrivals, counting at most three from the same ten degrees and at
most three from nearly straight above or below, with no gap wider than 180° between the directions. Arrivals within 10°
of the source that never moves are left out. If one file has too few, A is not fetched, and three other times of the
same day are proposed once.

Rows of five or more arrivals from one direction, 0.4 to 2 s apart, are written down with their times. They may be sperm
whales; they are not counted for anything here.

## The shift, once A is fetched

With four hydrophones every arrival has a full direction, and its length must be exactly 1. The shifts of A, B and D
against C are those that make it so, found anew in every file.

**Frame or clocks.** By the drawn frame and 1480 m/s the source that never moves has a flat direction 1.019 long. It can
be 1 at most, so about 13 µs along C to D belong to the frame, the speed of sound or the clocks. One source cannot tell
which. Many can: a wrong frame changes the size and shape of the figure on which the delays lie, a shift moves its
middle. So the range of each shift comes from 400 draws; each takes the arrivals again at random, moves every
hydrophone by 1 cm (one standard deviation in each of three directions, my assumption: the drawing gives centimetres and
no error) and the speed of sound by 3 m/s.

| Word | When | What follows |
|---|---|---|
| known | 90% of the draws lie within 15.6 µs of the middle, for A, B and D | the shift is taken off where its range leaves out zero |
| together only | not known, but the directions of the same arrivals differ by no more than 1.3° in 90% of cases | directions may be used with that error; nothing is said about the clocks |
| not known | anything else | three other times of the same day once, then stop |

All three files must give "known" or "together only". On [made-up arrivals](check_arrivals.py) from all round and from
half of the horizon the word was "known" and the shift was missed by 8 µs at most; from sixty degrees it was "not known".
