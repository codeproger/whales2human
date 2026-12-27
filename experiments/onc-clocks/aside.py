"""Counts made after the words of rule.md were known. They change no word.

  python3 aside.py codes OUT              values of the two channels, by station and day (needs channels.csv)
  python3 aside.py sides                  from which side the arrivals came (needs only results/)
  python3 aside.py low OUT START [START]  step 2 read again below 4 kHz (needs the sound)
"""
import collections
import csv
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).parent / "results"


def codes(out):
    states, offsets = collections.defaultdict(collections.Counter), collections.defaultdict(list)
    with open(out / "channels.csv") as file:
        for r in csv.DictReader(file):
            key = r["station"], r["day"]
            if r["channel"] == "pps_sync_status":
                states[key][f"{float(r['value']):g}"] += 1
            else:
                offsets[key].append(abs(float(r["value"])))
    for key in sorted(set(states) | set(offsets)):
        size = np.array(offsets[key]) * 1e6
        told = f"half within {np.median(size):.3f} us, largest {size.max():.2f} us" if len(size) else "no offsets"
        print(*key, "status", dict(sorted(states[key].items())), "| offset from the own pulse:", told)
    print("all, status:", dict(sorted(sum(states.values(), collections.Counter()).items())))


def sides():
    for path in sorted(HERE.glob("arrivals-*.csv")):
        with open(path) as file:
            rows = list(csv.DictReader(file))
        turn = [int(np.degrees(np.arctan2(float(r["y"]), float(r["x"]))) % 360 // 10 * 10) for r in rows]
        told = ", ".join(f"{t}-{t + 10}: {n}" for t, n in sorted(collections.Counter(turn).items()))
        print(f"{path.stem[9:]}: {len(rows)} arrivals, degrees from the x of the frame: {told or 'none'}")


def low(out, starts):
    import arrivals
    import sound
    sound.BAND = (100, 4000)
    for start in starts:
        said = []
        sound.pairs_of(arrivals.load(out, start, "BCD"), said.append)
        print(f"{start}, 100 to 4000 Hz, {said[-2]}")


if __name__ == "__main__":
    if sys.argv[1:] == ["sides"]:
        sides()
    elif len(sys.argv) == 3 and sys.argv[1] == "codes":
        codes(pathlib.Path(sys.argv[2]))
    elif len(sys.argv) > 3 and sys.argv[1] == "low":
        low(pathlib.Path(sys.argv[2]), sys.argv[3:])
    else:
        raise SystemExit(__doc__)
