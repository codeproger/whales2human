# How step 2a is read

Added on 27 December 2026 after step 1, before any sound was fetched. Known by then: the two clock channels of step 1
(their words, status codes and offsets). [rule.md](rule.md) stays as it was published; this page says how "the peak
moves" is measured, because the rule left it open and made-up noise showed that the obvious way fails.

Sea noise comes from the whole upper half of the sky. In a pair one metre apart its correlation is a broad curve, not a
sharp peak, and with several ships the highest point jumps from one to another while the clocks stand still. So
[sound.py](sound.py) follows the whole curve:

- Every 30 seconds each pair gives a curve from the odd and one from the even blocks. Both are laid on the mean curve
  of the other readings. Half of their usual difference is the error of one reading.
- The move is taken between the thirds of the file.
- An error above 15.6 µs means **not readable**: no word about the clocks, and the lead decides what follows.
- Otherwise the limits of the rule hold: up to 15.6 µs steady, above 68 µs no, unclear between them.

A near ship can move the curve as a bad clock would. A "no" from one file therefore does not end the topic: it has to
come back at 08:00 or 16:00, in step 2b.

[check_sound.py](check_sound.py) tries this on made-up noise: good clocks, constant shifts of 0.3 and 20 ms, drifts of 1
and 0.2 in a million, and sounds with nothing in common.
