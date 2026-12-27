"""Step 2 of rule.md: does the common noise stand still between the hydrophones of Barkley?

  python3 sound.py list  OUT 2025-11-15T00:00 B C D    names and sizes of the five-minute files, no sound
  python3 sound.py take  OUT 2025-11-15T00:00 B C D    fetch them
  python3 sound.py noise OUT 2025-11-15T00:00 B C D    how the correlation of every pair moves, and the word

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
LIMIT_A_MB = 133

BLOCK = 8192
READING = 30
BAND = (100, 20000)
FINER = 16
WIDE = 0.050
GATE = 0.0011
ROUNDS = 6
AROUND = 50
SHARP = 3
SPREAD = 3
BEND = 1e-4


def named(out, start):
    return out / f"files-{start.replace(':', '')}.json"


def listing(out, start, letters):
    spent = {"requests": 0, "bytes": 0}
    begin = dt.datetime.fromisoformat(start)
    span = [t.strftime("%Y-%m-%dT%H:%M:%S.000Z") for t in (begin, begin + dt.timedelta(seconds=299))]
    found = json.loads(named(out, start).read_text()) if named(out, start).exists() else {}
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
    print(f"together {sum(found[x]['bytes'] for x in letters) / 1e6:.1f} MB")


def take(out, start, letters):
    found = json.loads(named(out, start).read_text())
    total = sum(found[x]["bytes"] for x in letters) / 1e6
    limit = LIMIT_A_MB if letters == ["A"] else LIMIT_MB
    if total > limit:
        raise SystemExit(f"{total:.0f} MB is more than {limit}: nothing fetched")
    for letter in letters:
        name = found[letter]["name"]
        if not re.fullmatch(r"[A-Z0-9]+_[0-9T.]+Z\.flac", name):
            raise SystemExit(f"unexpected file name {name!r}")
        address = f"{clocks.BASE}archivefile/download?{urllib.parse.urlencode({'filename': name})}"
        request = urllib.request.Request(address, headers={"Authorization": f"Bearer {clocks.KEY}"})
        try:
            with urllib.request.build_opener(clocks.NoRedirect).open(request, timeout=300) as answer:
                body = answer.read(int(limit * 1e6) + 1)
        except urllib.error.HTTPError as error:
            raise SystemExit(clocks.scrub(f"{name}: HTTP {error.code}")) from None
        if body[:4] != b"fLaC" or len(body) != found[letter]["bytes"]:
            raise SystemExit(f"{name}: {len(body)} bytes, not the file that was listed")
        (out / name).write_bytes(body)
        print(letter, name, f"{len(body) / 1e6:.1f} MB")


def spectra_of(one, two):
    """Whitened cross-spectrum of `two` with `one` in every 30 seconds: readings x (odd, even blocks) x tones."""
    import numpy as np
    window = np.hanning(BLOCK)
    length = READING * RATE
    out = []
    for i in range(min(len(one), len(two)) // length):
        count = length // BLOCK
        a, b = (np.fft.rfft(x[i * length:i * length + count * BLOCK].reshape(count, BLOCK) * window, axis=1)
                for x in (one, two))
        cross = b * np.conj(a)
        cross /= np.abs(cross) + 1e-30
        out.append([cross[0::2].mean(0), cross[1::2].mean(0)])
    tone = np.fft.rfftfreq(BLOCK, 1 / RATE)
    out = np.array(out)
    out[:, :, (tone < BAND[0]) | (tone > BAND[1])] = 0
    return out


def lines_of(spectra):
    """Tones where the pair agrees over the whole file SHARP times better than the AROUND tones on either side do."""
    import numpy as np
    agree = np.abs(spectra.mean((0, 1)))
    used = np.flatnonzero(agree)
    chance = 1 / np.sqrt(len(spectra) * (READING * RATE // BLOCK))
    sharp = np.zeros(len(agree), bool)
    for k in used:
        near = agree[max(used[0], k - AROUND):min(used[-1], k + AROUND) + 1]
        sharp[k] = agree[k] > max(SHARP * np.median(near), 4 * chance)
    return np.convolve(sharp, np.ones(2 * SPREAD + 1), "same") > 0


def curves_of(spectra):
    """The same against the delay of `two`."""
    import numpy as np
    reach = int(WIDE * RATE * FINER)
    whole = np.fft.irfft(spectra, BLOCK * FINER, axis=2)
    return np.concatenate([whole[:, :, -reach:], whole[:, :, :reach + 1]], axis=2)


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


def pairs_of(sounds, told=print):
    """sounds: letter -> samples begun at one moment. Tells how each pair moves.

    Returns the word without the sharp lines, which is the one that counts, and the word with them.
    """
    import numpy as np
    move, error = [0.0, 0.0], [0.0, 0.0]
    for one, two in itertools.combinations(sorted(sounds), 2):
        spectra = spectra_of(sounds[one], sounds[two])
        lines = lines_of(spectra)
        reach = np.linalg.norm(np.subtract(FRAME[one], FRAME[two])) / clocks.SOUND
        for k, kept in enumerate((np.where(lines, 0, spectra), spectra)):
            place, moved = follow(curves_of(kept))
            each = moved.mean(1)
            own = np.sqrt(np.mean((moved[:, 0] - moved[:, 1]) ** 2)) / 2
            thirds = [part.mean() for part in np.array_split(each, 3)]
            move[k], error[k] = max(move[k], max(thirds) - min(thirds)), max(error[k], own)
            told(f"{one}{two} {'with lines' if k else f'without {lines.sum()} sharp tones'}: moves "
                 f"{' '.join(f'{m * 1e6:.0f}' for m in each)}; thirds {' '.join(f'{m * 1e6:.1f}' for m in thirds)}; "
                 f"error of one reading {own * 1e6:.1f} (window of 2.2 ms laid at {place * 1e6:.0f} us, which is "
                 f"not a delay; the frame allows delays up to {reach * 1e6:.0f})")
    words = [verdict(m, e) for m, e in zip(move, error)]
    for name, m, e, word in zip(("without the lines", "with them"), move, error, words):
        told(f"{name}: largest move between thirds {m * 1e6:.1f} us, error of a reading {e * 1e6:.1f} us: {word}")
    return words


def bent(sound):
    """The same recording with a clock that falls behind by BEND from its first to its last sample."""
    import numpy as np
    from scipy.ndimage import map_coordinates
    place = np.arange(len(sound), dtype=float)
    return map_coordinates(sound, [place * (1 - BEND * RATE / len(sound))], order=5, mode="nearest")


def word_of(sounds, told=print):
    """The word of one file: what the recording says, if a drift put into D by hand is seen."""
    word = pairs_of(sounds, told)[0]
    told(f"the same with D made to fall behind by {BEND * 1e6:.0f} us:")
    trial = pairs_of(dict(sounds, D=bent(sounds["D"])), told)[0]
    final = "NOT READABLE" if trial == "STEADY" else word
    told(f"recording {word}, with the drift put in {trial}: {final}")
    return final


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
    word_of(sounds)


if __name__ == "__main__":
    sys.excepthook = clocks.quiet
    if len(sys.argv) < 5 or sys.argv[1] not in ("list", "take", "noise") or not (
            set(sys.argv[4:]) <= set("BCD") or sys.argv[1] != "noise" and sys.argv[4:] == ["A"]):
        raise SystemExit(__doc__)
    folder = pathlib.Path(sys.argv[2])
    if sys.argv[1] != "noise":
        clocks.take_key()
        folder.mkdir(parents=True, exist_ok=True)
    {"list": listing, "take": take, "noise": noise}[sys.argv[1]](folder, sys.argv[3], sys.argv[4:])
