"""Check arrivals.py on made-up clicks in made-up noise, with a frame built wrong and clocks set wrong."""
import numpy as np

import arrivals
import clocks
import sound

RATE = sound.RATE


def ways(count, turn, up, rng):
    a, e = np.radians(rng.uniform(*turn, count)), np.radians(rng.uniform(*up, count))
    return np.c_[np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]


def record(clicks, shift, strength, rng, seconds=120, humming=0.0):
    """clicks: (time, way). Every instrument has its own noise; a steady source can hum from the known side."""
    count = seconds * RATE
    tone = np.fft.rfftfreq(count, 1 / RATE)
    out = {}
    side = np.r_[arrivals.still_direction(), 0]
    hum = np.fft.rfft(rng.normal(size=count)) * ((tone > 5000) & (tone < 12000))
    for x in "BCD":
        place = arrivals.FRAME.get(x, np.zeros(3))
        track = rng.normal(size=count)
        track += humming * np.fft.irfft(hum * np.exp(2j * np.pi * tone * (place @ side) / clocks.SOUND), count)
        for when, way in clicks:
            at = when - place @ way / clocks.SOUND + shift.get(x, 0)
            near = np.arange(int(at * RATE) - 100, int(at * RATE) + 101)
            t = near / RATE - at
            track[near] += strength * np.exp(-(t / 1.2e-4) ** 2) * np.cos(2 * np.pi * 9000 * t)
        out[x] = track.astype("float32")
    return out


rng = np.random.default_rng(4)
shift = {"B": 4e-5, "D": -8e-5}
times = np.sort(rng.choice(np.arange(2, 118, 0.5), 60, replace=False))
way = ways(60, (0, 200), (0, 50), rng)
found = arrivals.search(record(list(zip(times, way)), shift, 12, rng))
assert len(found)
told, _ = arrivals.count(found)
errors = []
for when, late_b, late_d, *_ in found:
    k = int(np.argmin(np.abs(times - when)))
    due = [-(arrivals.FRAME[x] @ way[k]) / clocks.SOUND + shift[x] for x in "BD"]
    errors.append(np.abs(np.subtract((late_b, late_d), due)).max())
print(f"60 clicks from 200 degrees: found {len(found)}, {told}, 90% of errors under {np.quantile(errors, 0.9) * 1e6:.1f} us")
assert len(found) >= 45 and told["enough"] and np.quantile(errors, 0.9) < arrivals.TIMING

nothing = arrivals.search(record([], {}, 0, rng, humming=1.0))
print(f"a steady source and no clicks: {arrivals.count(nothing)[0] if len(nothing) else 'nothing found'}")
assert not len(nothing) or not arrivals.count(nothing)[0]["enough"]

one = np.repeat(ways(1, (120, 121), (10, 11), rng), 60, axis=0)
found = arrivals.search(record(list(zip(np.arange(60) * 1.0 + 5, one)), {}, 12, rng))
told, _ = arrivals.count(found)
rows = arrivals.trains(found)
print(f"60 clicks from one place, one a second: {told}; rows {[len(r) for r in rows]}")
assert not told["enough"] and told["kept"] <= 6 and len(rows) >= 1

for name, count, turn, up, build, due in (
        ("all round, -40 to 60 up", 60, (0, 360), (-40, 60), 0.005, ("KNOWN",)),
        ("half round, 0 to 50 up", 40, (0, 180), (0, 50), 0.005, ("KNOWN", "TOGETHER ONLY", "NOT KNOWN")),
        ("sixty degrees, 5 to 15 up", 40, (0, 60), (5, 15), 0.005, ("TOGETHER ONLY", "NOT KNOWN"))):
    words, missed = [], []
    for trial in range(6):
        true = np.array([rng.uniform(-1e-4, 1e-4), *rng.uniform(-1e-4, 1e-4, 2)])
        frame = arrivals.SOLID + rng.normal(0, build, (3, 3))
        way = ways(count, turn, up, rng)
        late = -(way @ frame.T) / clocks.SOUND + true + rng.normal(0, 3e-6, (count, 3))
        word, got, wide, turned = arrivals.judge(late, np.random.default_rng(trial))
        words.append(word)
        missed.append(np.abs(got - true).max() * 1e6)
        assert word in due, (name, word)
    print(f"{name}: {words}; largest miss {max(missed):.0f} us; last: ± {' '.join(f'{w * 1e6:.0f}' for w in wide)} us, "
          f"{turned:.1f} degrees")
print("all checks passed")
