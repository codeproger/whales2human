"""Step 2 of rule.md: does the common noise stand still between the hydrophones of Barkley?

  python3 sound.py list  OUT 2025-11-15T00:00 B C D    names and sizes of the five-minute files, no sound
  python3 sound.py take  OUT 2025-11-15T00:00 B C D    fetch them
  python3 sound.py noise OUT 2025-11-15T00:00 B C D    how the correlation of every pair moves, every 30 seconds

`list` and `take` read a personal key from ONC_TOKEN and send it only in a request header.
"""
import datetime as dt
import itertools
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

import clocks

DEVICES = {"A": "ICLISTENHF6095", "B": "ICLISTENHF6094", "C": "ICLISTENHF6093", "D": "ICLISTENHF6092"}
FRAME = {"A": (0, 0, 2.175), "B": (-0.70, 0.71, 1.175), "C": (0, 0, 1.175), "D": (0.70, 0.71, 1.175)}
RATE = 64000
LIMIT_MB = 173

BLOCK = 8192
READING = 30
BAND = (100, 20000)
FINER = 16
WIDE = 0.050
GATE = 0.0011
ROUNDS = 6


def named(out, start):
    return out / f"files-{start.replace(':', '')}.json"


def listing(out, start, letters):
    spent = {"requests": 0, "bytes": 0}
    begin = dt.datetime.fromisoformat(start)
    span = [t.strftime("%Y-%m-%dT%H:%M:%S.000Z") for t in (begin, begin + dt.timedelta(seconds=299))]
    found = {}
    for letter in letters:
        answer = clocks.ask("archivefile/device", spent, deviceCode=DEVICES[letter], dateFrom=span[0], dateTo=span[1],
                            fileExtension="flac", returnOptions="all") or {}
        files = [f for f in answer.get("files") or [] if f["filename"].endswith(".flac")]
        for f in files:
            print(letter, f["filename"], f"{f['fileSize'] / 1e6:.1f} MB")
        at = [f for f in files if f["filename"].split("_")[1][:13] == begin.strftime("%Y%m%dT%H%M")]
        if len(at) != 1:
            raise SystemExit(f"{letter}: {len(at)} files begin at {start}")
        found[letter] = {"name": at[0]["filename"], "bytes": at[0]["fileSize"]}
    clocks.save(named(out, start), json.dumps(found, indent=1))
    print(f"together {sum(f['bytes'] for f in found.values()) / 1e6:.1f} MB")


def take(out, start, letters):
    found = json.loads(named(out, start).read_text())
    total = sum(found[x]["bytes"] for x in letters) / 1e6
    if total > LIMIT_MB:
        raise SystemExit(f"{total:.0f} MB is more than {LIMIT_MB}: nothing fetched")
    for letter in letters:
        name = found[letter]["name"]
        if not re.fullmatch(r"[A-Z0-9]+_[0-9T.]+Z\.flac", name):
            raise SystemExit(f"unexpected file name {name!r}")
        address = f"{clocks.BASE}archivefile/download?{urllib.parse.urlencode({'filename': name})}"
        request = urllib.request.Request(address, headers={"Authorization": f"Bearer {clocks.KEY}"})
        try:
            with urllib.request.build_opener(clocks.NoRedirect).open(request, timeout=300) as answer:
                body = answer.read(int(LIMIT_MB * 1e6))
        except urllib.error.HTTPError as error:
            raise SystemExit(clocks.scrub(f"{name}: HTTP {error.code}")) from None
        if body[:4] != b"fLaC" or len(body) != found[letter]["bytes"]:
            raise SystemExit(f"{name}: {len(body)} bytes, not the file that was listed")
        (out / name).write_bytes(body)
        print(letter, name, f"{len(body) / 1e6:.1f} MB")


def curves_of(one, two):
    """Whitened correlation of `two` with `one` against the delay of `two`, from the odd and from the even blocks."""
    import numpy as np
    count = min(len(one), len(two)) // BLOCK
    window = np.hanning(BLOCK)
    a, b = (np.fft.rfft(x[:count * BLOCK].reshape(count, BLOCK) * window, axis=1) for x in (one, two))
    cross = b * np.conj(a)
    cross /= np.abs(cross) + 1e-30
    tone = np.fft.rfftfreq(BLOCK, 1 / RATE)
    cross[:, (tone < BAND[0]) | (tone > BAND[1])] = 0
    reach = int(WIDE * RATE * FINER)
    whole = np.fft.irfft(np.array([cross[0::2].mean(0), cross[1::2].mean(0)]), BLOCK * FINER, axis=1)
    return np.concatenate([whole[:, -reach:], whole[:, :reach + 1]], axis=1)


def slide(curve, against):
    """How far a curve has moved from another one, in steps, within GATE."""
    import numpy as np
    size = 2 * len(curve)
    match = np.fft.irfft(np.fft.rfft(curve, size) * np.conj(np.fft.rfft(against, size)), size)
    reach = int(GATE * RATE * FINER)
    near = np.concatenate([match[-reach:], match[:reach + 1]])
    return int(np.argmax(near)) - reach


def follow(halves):
    """halves: readings x 2 x delays. The place of the common curve, its move in each reading and half, all in seconds.

    Each half is laid on the mean of the other readings, cut to GATE around the place where the common noise stands.
    """
    import numpy as np
    step = 1 / (RATE * FINER)
    gate = int(GATE / step)
    power = np.convolve(halves.mean((0, 1)) ** 2, np.ones(2 * gate + 1), "same")
    place = int(np.argmax(power))
    moved = np.zeros(halves.shape[:2], int)
    whole = halves.mean(1)
    for _ in range(ROUNDS):
        both = np.rint(moved.mean(1)).astype(int)
        laid = np.array([np.roll(c, -m) for c, m in zip(whole, both)])
        new = np.zeros_like(moved)
        for i in range(len(halves)):
            mean = np.delete(laid, i, 0).mean(0)
            mean[:max(place - gate, 0)] = 0
            mean[place + gate + 1:] = 0
            new[i] = [slide(h, mean) for h in halves[i]]
        new -= int(np.rint(np.median(new)))
        if (new == moved).all():
            break
        moved = new
    return (place - halves.shape[2] // 2) * step, moved * step


def verdict(move, error):
    if error > clocks.SAMPLE:
        return "NOT READABLE"
    if move > clocks.WANDER:
        return "NO"
    return "STEADY" if move <= clocks.SAMPLE else "UNCLEAR"


def pairs_of(sounds):
    """sounds: letter -> samples begun at one moment. Prints how each pair moves and returns the word."""
    import numpy as np
    length = READING * RATE
    readings = min(map(len, sounds.values())) // length
    move, error = 0.0, 0.0
    for one, two in itertools.combinations(sorted(sounds), 2):
        halves = np.array([curves_of(sounds[one][i * length:(i + 1) * length], sounds[two][i * length:(i + 1) * length])
                           for i in range(readings)])
        place, moved = follow(halves)
        each = moved.mean(1)
        own = np.sqrt(np.mean((moved[:, 0] - moved[:, 1]) ** 2)) / 2
        thirds = [part.mean() for part in np.array_split(each, 3)]
        move, error = max(move, max(thirds) - min(thirds)), max(error, own)
        reach = np.linalg.norm(np.subtract(FRAME[one], FRAME[two])) / clocks.SOUND
        print(f"{one}{two}: common noise stands around {place * 1e6:.0f} us (the frame allows {reach * 1e6:.0f}); "
              f"moves {' '.join(f'{m * 1e6:.0f}' for m in each)}; thirds {' '.join(f'{m * 1e6:.1f}' for m in thirds)}; "
              f"error of one reading {own * 1e6:.1f}")
    word = verdict(move, error)
    print(f"largest move between thirds {move * 1e6:.1f} us, error of a reading {error * 1e6:.1f} us: {word}")
    return word


def noise(out, start, letters):
    import soundfile
    found = json.loads(named(out, start).read_text())
    begins, sounds = {}, {}
    for letter in letters:
        name = found[letter]["name"]
        begins[letter] = dt.datetime.strptime(name.split("_")[1], "%Y%m%dT%H%M%S.%fZ.flac")
        data, rate = soundfile.read(out / name, dtype="float32")
        if rate != RATE or data.ndim != 1:
            raise SystemExit(f"{name}: {rate} Hz, shape {data.shape}")
        sounds[letter] = data
        print(letter, name, f"{len(data)} samples, {len(data) / rate:.4f} s")
    latest = max(begins.values())
    for letter in letters:
        late = (latest - begins[letter]).total_seconds()
        sounds[letter] = sounds[letter][round(late * RATE):]
    pairs_of(sounds)


if __name__ == "__main__":
    sys.excepthook = clocks.quiet
    if len(sys.argv) < 5 or sys.argv[1] not in ("list", "take", "noise") or set(sys.argv[4:]) - set("BCD"):
        raise SystemExit(__doc__)
    folder = pathlib.Path(sys.argv[2])
    if sys.argv[1] != "noise":
        clocks.take_key()
        folder.mkdir(parents=True, exist_ok=True)
    {"list": listing, "take": take, "noise": noise}[sys.argv[1]](folder, sys.argv[3], sys.argv[4:])
