"""Step 2c of rule.md: single arrivals at Barkley, and the constant shifts of the clocks from them.

  python3 arrivals.py still OUT START             highest points of the pairs' curves: the source that never moves
  python3 arrivals.py find  OUT START             arrivals at B, C and D, and whether there are enough
  python3 arrivals.py fit   OUT START [START ..]  shifts of A, B and D against C, file by file (needs the files of A)

START is 2025-11-15T00:00 and the like. How it reads and what follows: arrivals.md.
"""
import csv
import itertools
import json
import pathlib
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.signal import butter, resample_poly, sosfiltfilt

import clocks
import sound

RATE = sound.RATE
FRAME = {x: np.subtract(sound.FRAME[x], sound.FRAME["C"]) for x in "ABD"}
FLAT = np.array([FRAME["B"][:2], FRAME["D"][:2]])
SOLID = np.array([FRAME[x] for x in "ABD"])

BAND = (2000, 25000)
BIT = 128
LOUD_DB = 4.0
APART = 0.050
WIDE = 256
NARROW = 96
REACH = 0.0012
LIKE = 0.6
RIVAL = 0.85
CLOSE = 10e-6

STILL = {"BC": 122e-6, "BD": -555e-6, "CD": -677e-6}
STILL_TURN = 10
LOW = 0.3
CELL = 10
PER_CELL = 3
ENOUGH = 30

TIMING = 5e-6
BUILD = 0.01
SPEED = 3.0
DRAWS = 400


def level(x):
    """Loudness of bits of 2 ms, dB, over the middle of the second around them."""
    bits = x[:len(x) // BIT * BIT].reshape(-1, BIT)
    db = 10 * np.log10((bits ** 2).mean(1) + 1e-30)
    wide = RATE // BIT
    edges = np.arange(0, len(db), wide)
    middle = np.array([np.median(db[max(0, e - wide // 2):e + wide + wide // 2]) for e in edges])
    return db - np.repeat(middle, wide)[:len(db)]


def delay(one, two):
    """Delay of `two` after `one`: seconds, likeness at the best delay, and the best rival's share of it."""
    size = 4 * len(one)
    cross = np.fft.rfft(two, size) * np.conj(np.fft.rfft(one, size))
    fine = np.fft.irfft(cross, size * 8) * 8
    reach = int(REACH * RATE * 8)
    curve = np.concatenate([fine[-reach:], fine[:reach + 1]]) / np.sqrt((one ** 2).sum() * (two ** 2).sum() + 1e-30)
    best = int(np.argmax(curve))
    if not 0 < best < len(curve) - 1:
        return 0.0, 0.0, 1.0
    a, b, c = curve[best - 1:best + 2]
    place = best + 0.5 * (a - c) / (a - 2 * b + c)
    away = np.abs(np.arange(len(curve)) - best) > 8 * 3
    peaks = np.r_[False, (curve[1:-1] > curve[:-2]) & (curve[1:-1] >= curve[2:]), False] & away
    return (place - reach) / (8 * RATE), b, (curve[peaks].max() / b if peaks.any() else 0.0)


def cut(x, at, half):
    return x[at - half:at + half] * np.hanning(2 * half)


def after(one, two, at):
    """The delay of `two` after `one` around a sample of `one`: roughly, then again with a short window laid on each."""
    rough = round(delay(cut(one, at, WIDE), cut(two, at, WIDE))[0] * RATE)
    rest, like, rival = delay(cut(one, at, NARROW), cut(two, at + rough, NARROW))
    return rough / RATE + rest, like, rival


def search(sounds):
    """Arrivals heard alike by B, C and D: time, delays of B and D after C, flat part of the direction."""
    sos = butter(4, BAND, "bandpass", fs=RATE, output="sos")
    heard = {x: sosfiltfilt(sos, s).astype("float32") for x, s in sounds.items()}
    levels = {x: level(heard[x]) for x in "BCD"}
    loud = np.min([np.maximum(v, np.r_[v[1:], v[-1]]) for v in levels.values()], axis=0)
    found, last = [], -np.inf
    for k in np.flatnonzero(loud > LOUD_DB):
        at = k * BIT + BIT // 2
        if at - last < APART * RATE or at < 4 * WIDE or at > len(heard["C"]) - 4 * WIDE:
            continue
        near = np.arange(k, min(k + 4, len(loud)))
        bit = int(near[np.argmax(levels["C"][near])]) * BIT
        at = bit - BIT // 2 + int(np.argmax(np.abs(heard["C"][bit - BIT // 2:bit + 3 * BIT // 2])))
        last = at
        to_b, to_d = after(heard["C"], heard["B"], at), after(heard["C"], heard["D"], at)
        got = {"CB": to_b, "CD": to_d, "BD": after(heard["B"], heard["D"], at + round(to_b[0] * RATE))}
        if any(like < LIKE or rival > RIVAL for _, like, rival in got.values()):
            continue
        if abs(to_d[0] - to_b[0] - got["BD"][0]) > CLOSE:
            continue
        late = np.array([to_b[0], to_d[0]])
        found.append((at / RATE, *late, *flat(late)))
    return np.array(found).reshape(-1, 5)


def flat(late):
    """The part of the direction in the plane of B, C and D: x and y, 1 long at most if the clocks are right."""
    return -clocks.SOUND * np.linalg.solve(FLAT, late)


def still_direction():
    return flat(np.array([-STILL["BC"], STILL["CD"]]))


def count(found):
    """The rule for "enough": at most three arrivals in ten degrees, without the source that never moves."""
    turn = np.degrees(np.arctan2(found[:, 4], found[:, 3])) % 360
    long = np.hypot(found[:, 3], found[:, 4])
    source = np.degrees(np.arctan2(*still_direction()[::-1])) % 360
    same = (np.abs((turn - source + 180) % 360 - 180) <= STILL_TURN) & (long > 0.85)
    above = (long < LOW) & ~same
    side = ~same & ~above
    cells = np.bincount((turn[side] // CELL).astype(int), minlength=360 // CELL)
    kept = int(np.minimum(cells, PER_CELL).sum()) + min(int(above.sum()), PER_CELL)
    filled = np.flatnonzero(cells)
    gap = 360 if not len(filled) else int((np.diff(np.r_[filled, filled[0] + len(cells)]) - 1).max() * CELL)
    return dict(all=len(found), still=int(same.sum()), above=int(above.sum()), kept=kept, widest_gap=gap,
                enough=kept >= ENOUGH and gap <= 180), same


def trains(found):
    """Rows of five or more arrivals from one direction, 0.4 to 2 s apart, each step within a fifth of the one before."""
    rows, used = [], set()
    for i in range(len(found)):
        if i in used:
            continue
        row = [i]
        for j in range(i + 1, len(found)):
            step = found[j, 0] - found[row[-1], 0]
            if step > 2:
                break
            if step < 0.4 or np.abs(found[j, 1:3] - found[row[-1], 1:3]).max() > 30e-6:
                continue
            if len(row) > 1 and abs(step / (found[row[-1], 0] - found[row[-2], 0]) - 1) > 0.2:
                continue
            row.append(j)
        if len(row) >= 5:
            rows.append(row)
            used |= set(row)
    return rows


def solve(late, frame, speed, starts):
    """Shifts of A, B, D against C, seconds, with which every arrival has a direction exactly 1 long."""
    back = np.linalg.inv(frame)

    def off(v):
        way = -speed * (late - v * 1e-6) @ back.T
        return (np.linalg.norm(way, axis=1) - 1) / (speed * TIMING)

    tries = [least_squares(off, start, loss="soft_l1") for start in starts]
    return min(tries, key=lambda got: got.cost).x * 1e-6


def way_of(late, shift, frame, speed):
    way = -speed * (late - shift) @ np.linalg.inv(frame).T
    return way / np.linalg.norm(way, axis=1)[:, None]


def judge(late, rng):
    """The word of one file from the delays of A, B and D after C."""
    shift = solve(late, SOLID, clocks.SOUND, itertools.product((-150, 150), repeat=3))
    middle = way_of(late, shift, SOLID, clocks.SOUND)
    shifts, turns = [], []
    for _ in range(DRAWS):
        pick = late[rng.integers(0, len(late), len(late))]
        true = SOLID + rng.normal(0, BUILD, (3, 3))
        fast = clocks.SOUND + rng.normal(0, SPEED)
        moved = solve(pick, true, fast, [shift * 1e6])
        shifts.append(moved)
        turns.append(np.degrees(np.arccos(np.clip((way_of(late, moved, true, fast) * middle).sum(1), -1, 1))))
    wide = (np.quantile(shifts, 0.95, axis=0) - np.quantile(shifts, 0.05, axis=0)) / 2
    turn = float(np.quantile(turns, 0.9))
    limit = float(np.degrees(np.arcsin(clocks.SAMPLE / clocks.TRAVEL)))
    word = "KNOWN" if (wide <= clocks.SAMPLE).all() else "TOGETHER ONLY" if turn <= limit else "NOT KNOWN"
    return word, shift, wide, turn


def load(out, start, letters):
    import soundfile
    sounds = {}
    for letter in letters:
        name = json.loads(sound.named(out, start).read_text())[letter]["name"]
        data, rate = soundfile.read(out / name, dtype="float32")
        if rate == 4 * RATE:
            data = resample_poly(data, 1, 4).astype("float32")
        elif rate != RATE:
            raise SystemExit(f"{name}: {rate} Hz")
        sounds[letter] = data
    return sounds


def table(out, start):
    return out / f"arrivals-{start.replace(':', '')}.csv"


def still(out, start):
    sounds = load(out, start, "BCD")
    for one, two in itertools.combinations("BCD", 2):
        spectra = sound.spectra_of(sounds[one], sounds[two])
        curve = sound.curves_of(np.where(sound.lines_of(spectra), 0, spectra)).mean((0, 1))
        place = (int(np.argmax(curve)) - len(curve) // 2) / (RATE * sound.FINER)
        print(f"{start} {one}{two}: highest point at {place * 1e6:.0f} us")
    size = np.linalg.norm(still_direction())
    print(f"the source that never moves: flat direction {size:.3f} long, "
          f"{(size - 1) * np.linalg.norm(FLAT[1]) / clocks.SOUND * 1e6:.0f} us too much along C to D")


def find(out, start):
    sounds = load(out, start, "BCD")
    found = search(sounds)
    told, same = count(found)
    apart = {"B": 2 * RATE, "C": 0, "D": 5 * RATE}
    chance = search({x: np.roll(s, apart[x]) for x, s in sounds.items()})
    with open(table(out, start), "w", newline="") as file:
        csv.writer(file).writerows([("time", "late_b", "late_d", "x", "y", "still")] +
                                   [(f"{r[0]:.5f}", f"{r[1]:.7f}", f"{r[2]:.7f}", f"{r[3]:.3f}", f"{r[4]:.3f}", int(s))
                                    for r, s in zip(found, same)])
    print(f"{start}: {told}; with B and D moved by 2 and 5 s: {len(chance)}")
    for row in trains(found[~same]):
        times = found[~same][row, 0]
        print(f"  a row of {len(row)} from {times[0]:.1f} to {times[-1]:.1f} s, one every "
              f"{np.median(np.diff(times)):.2f} s")


def fit(out, starts):
    rng = np.random.default_rng(1)
    for start in starts:
        sounds = load(out, start, "ABCD")
        sos = butter(4, BAND, "bandpass", fs=RATE, output="sos")
        heard = {x: sosfiltfilt(sos, sounds[x]) for x in "AC"}
        late = []
        with open(table(out, start)) as file:
            for r in csv.DictReader(file):
                if r["still"] == "1":
                    continue
                at = round(float(r["time"]) * RATE)
                gone, like, rival = after(heard["C"], heard["A"], at)
                if like >= LIKE and rival <= RIVAL:
                    late.append((gone, float(r["late_b"]), float(r["late_d"])))
        if len(late) < ENOUGH:
            print(f"{start}: {len(late)} arrivals at all four: TOO FEW")
            continue
        word, shift, wide, turn = judge(np.array(late), rng)
        print(f"{start}: {len(late)} arrivals; shifts against C " +
              ", ".join(f"{x} {s * 1e6:.1f} ± {w * 1e6:.1f}" for x, s, w in zip("ABD", shift, wide)) +
              f" us; directions differ by {turn:.1f} degrees: {word}")


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] not in ("still", "find", "fit"):
        raise SystemExit(__doc__)
    folder = pathlib.Path(sys.argv[2])
    if sys.argv[1] == "fit":
        fit(folder, sys.argv[3:])
    else:
        for moment in sys.argv[3:]:
            {"still": still, "find": find}[sys.argv[1]](folder, moment)
