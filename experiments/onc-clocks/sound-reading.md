# How step 2 is read

Added on 27 December 2026 after step 1, in two commits, both before any sound was fetched. Known by then: the two clock
channels of step 1 (their words, status codes and offsets) and the names and sizes of the three files of step 2a.
[rule.md](rule.md) stays as it was published. This page says how "the peak moves" is measured, because the rule left it
open and made-up noise showed that the obvious way fails. In two places it also changes the rule; both are marked.

## One file

Sea noise comes from the whole upper half of the sky. In a pair one metre apart its correlation is a broad curve, not a
sharp peak, and with several ships the highest point jumps from one to another while the clocks stand still. So
[sound.py](sound.py) follows the whole curve:

- Every 30 seconds each pair gives a curve from the odd and one from the even blocks. Both are laid on the mean curve
  of the other readings. Half of their usual difference is the error of one reading.
- The move is taken between the thirds of the file.
- An error above 15.6 µs means **not readable**: no word about the clocks, and it is decided apart what follows.
- Otherwise the limits of the rule hold: up to 15.6 µs steady, above 68 µs no, unclear between them.

**Tones of the instruments.** A tone tied to an instrument's own count stands still in the samples however bad the clock
is, and can turn a drift into "steady". Before the curves are made, a tone (a step of 7.8 Hz) is dropped from a pair if
over the whole file the pair agrees there more than three times better than the median of the 50 tones on either side,
and more than four times better than chance; three tones on each side of it go too. The word comes from what is left. The
word with everything kept is printed beside it and does not count.

**A drift put in by hand.** The recording of D is read once more, made to fall behind by 100 µs from the first to the
last sample. If that copy comes out "steady", the file is **not readable**, whatever the recording itself said.

This does not catch a broadband knock that every instrument makes at the same place of its own count, once a second for
example. Single arrivals in step 2c would show it, because such a knock always has one and the same delay.

## Several files

**This softens rule.md.** There a "no" inside one file ended the topic at once. A near ship can move the curve as a bad
clock would, so a "no" has to come back in a second file:

| 00:00, 08:00, 16:00 | Word |
|---|---|
| all three steady | steady |
| "no" in two or three | no, the topic ends |
| anything else, also one "no" and two steady | unclear, no direction is published |

**This changes rule.md.** There a jump between files counted. The names give the start of a file to a millisecond, 64
samples. The three files of 00:00 are all named `000000.000Z`, but that is rounded too, so a jump of up to a
millisecond may come from the name and not from the clocks. Only the move inside each file counts, and no jump
between files is measured. The number printed as "window laid at" is the middle of the 2.2 ms in which the curves were
followed. It is not a delay, and it may lie beyond what the frame allows. For the same reason a constant shift found in one file is not carried to another:
step 2c has to find it anew in every file, with its own 30 arrivals.

[check_sound.py](check_sound.py) tries the reading on made-up noise: good clocks, constant shifts of 0.3 and 20 ms,
drifts of 1 and 0.2 in a million, sounds with nothing in common, and tones tied to each instrument's own count. With the
sea, a drift and 40 such tones, the word with everything kept is "steady" and the word that counts is "no".
