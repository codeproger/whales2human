"""Do the four hydrophones of an Ocean Networks Canada station keep one clock?

  python3 clocks.py plan         no key, no network: requests and sizes
  python3 clocks.py find  OUT    which instruments and which channels, no values
  python3 clocks.py fetch OUT    the two clock channels on the four days
  python3 clocks.py judge OUT    the rule of rule.md

No sound is requested. `find` and `fetch` read a personal key from ONC_TOKEN and send it only in a request header.
"""
import csv
import datetime as dt
import json
import math
import os
import pathlib
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("ONC_BASE", "https://data.oceannetworks.ca/api/")
STATIONS = {"Barkley": "BACNH", "Clayoquot": "CQSH", "Cascadia": "CBCH", "Endeavour": "KEMFH"}
PLACES = ("H1", "H2", "H3", "H4")
CHANNELS = {"sync_offset": "Time Sync Offset", "pps_sync_status": "PPS Sync Status"}
DAYS = ("2025-06-15", "2025-11-15", "2026-06-15", "2026-12-26")
LIMIT_MB = 20
ROW_BYTES = 45

SOUND = 1480.0
SAMPLE = 1 / 64000
TRAVEL = 1.0 / SOUND
WANDER = 0.1 * TRAVEL
COARSE = 1e-4
UNITS = {"ns": 1e-9, "nanosecond": 1e-9, "us": 1e-6, "ms": 1e-3, "s": 1.0, "sec": 1.0, "second": 1.0}

KEY = ""


def scrub(text):
    text = str(text)
    return text.replace(KEY, "[key]").replace(urllib.parse.quote(KEY), "[key]") if KEY else text


def quiet(kind, error, _trace):
    print(scrub(f"{kind.__name__}: {error}"), file=sys.stderr)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def take_key():
    global KEY
    KEY = os.environ.pop("ONC_TOKEN", "").strip()
    if not KEY:
        raise SystemExit("ONC_TOKEN is empty")


def ask(service, spent, **parameters):
    """One request. Returns the answer, or None where the service says there is nothing there."""
    address = f"{BASE}{service}?{urllib.parse.urlencode(parameters)}"
    request = urllib.request.Request(address, headers={"Authorization": f"Bearer {KEY}"})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=120) as answer:
            body = answer.read()
    except urllib.error.HTTPError as error:
        try:
            said = [(e.get("errorCode"), e.get("errorMessage"), e.get("parameter"))
                    for e in json.loads(error.read())["errors"]]
        except (ValueError, KeyError, TypeError, AttributeError):
            said = []
        spent["requests"] += 1
        if error.code in (401, 403) or error.code >= 500 or not said:
            raise SystemExit(scrub(f"{service}: HTTP {error.code} {said}")) from None
        print(scrub(f"  {service} {parameters.get('locationCode') or parameters.get('deviceCode')}: "
                    f"HTTP {error.code} {said}"))
        return None
    except urllib.error.URLError as error:
        raise SystemExit(scrub(f"{service}: {error.reason}")) from None
    spent["requests"] += 1
    spent["bytes"] += len(body)
    time.sleep(float(os.environ.get("ONC_PAUSE", "0.5")))
    return json.loads(body)


def save(path, text):
    if KEY and KEY in text:
        raise SystemExit("the key is in the text to be saved: nothing written")
    path.write_text(text)


def next_day(day):
    return str(dt.date.fromisoformat(day) + dt.timedelta(days=1))


def wanted(sensor):
    for code, name in CHANNELS.items():
        if sensor.get("sensorCode") == code or sensor.get("sensorName") == name:
            return code
    return None


def find(out):
    """Instruments standing at each place on each day, and which of the two channels they list."""
    spent = {"requests": 0, "bytes": 0}
    rows, listed = [], {}
    for station, code in STATIONS.items():
        for place in PLACES:
            where = f"{code}.{place}"
            stays = ask("deployments", spent, locationCode=where, deviceCategoryCode="HYDROPHONE") or []
            for day in DAYS:
                here = [s for s in stays if s["begin"][:10] < day and (not s.get("end") or s["end"][:10] > day)]
                if len(here) != 1:
                    rows.append([station, where, day, "", "", "", "", f"{len(here)} instruments"])
                    continue
                device = here[0]["deviceCode"]
                if (device, day) not in listed:
                    answer = ask("scalardata/device", spent, deviceCode=device, dateFrom=f"{day}T00:00:00.000Z",
                                 dateTo=f"{day}T00:10:00.000Z", returnOptions="excludeScalarData")
                    listed[device, day] = {wanted(s): s for s in (answer or {}).get("sensorData") or [] if wanted(s)}
                got = listed[device, day]
                rows.append([station, where, day, device] + [
                    got.get(c, {}).get(k) or "" for c, k in (
                        ("sync_offset", "sensorCategoryCode"), ("pps_sync_status", "sensorCategoryCode"),
                        ("sync_offset", "unitOfMeasure"))] + ["" if len(got) == 2 else f"{len(got)} of 2 channels"])
    head = "station,place,day,device,offset_code,status_code,offset_unit,note"
    save(out / "found.csv", head + "\n" + "\n".join(",".join(map(str, r)) for r in rows) + "\n")
    for r in rows:
        print("  ".join(str(x) for x in r))
    print(f"{spent['requests']} requests, {spent['bytes'] / 1e6:.2f} MB")


def fetch(out):
    """The two channels. Prints counts, never values."""
    spent = {"requests": 0, "bytes": 0}
    with open(out / "found.csv") as file:
        targets = [r for r in csv.DictReader(file) if r["device"] and (r["offset_code"] or r["status_code"])]
    if not targets:
        raise SystemExit("no instrument lists either channel: go to step 2 of rule.md")

    def span(row, start, end):
        codes = ",".join(c for c in (row["offset_code"], row["status_code"]) if c)
        return dict(deviceCode=row["device"], sensorCategoryCodes=codes, dateFrom=start, dateTo=end,
                    qualityControl="raw", metadata="Minimum")

    first = ask("scalardata/device", spent, rowLimit=1000,
                **span(targets[0], f"{targets[0]['day']}T00:00:00.000Z", f"{targets[0]['day']}T00:10:00.000Z"))
    dense = max([len((s.get("data") or {}).get("values") or []) for s in (first or {}).get("sensorData") or []] or [0])
    expect = len(targets) * 2 * max(dense, 1) * 144 * ROW_BYTES / 1e6
    print(f"{dense} rows per channel in ten minutes; {len(targets)} instrument-days, about {expect:.0f} MB")
    if expect > LIMIT_MB:
        raise SystemExit(f"more than {LIMIT_MB} MB: nothing more is requested")

    rows = []
    for row in targets:
        parameters = span(row, f"{row['day']}T00:00:00.000Z", f"{next_day(row['day'])}T00:00:00.000Z")
        count = {c: 0 for c in CHANNELS}
        while parameters:
            answer = ask("scalardata/device", spent, **parameters) or {}
            for sensor in answer.get("sensorData") or []:
                channel, data = wanted(sensor), sensor.get("data") or {}
                if not channel:
                    continue
                flags = data.get("qaqcFlags") or [""] * len(data.get("values") or [])
                for when, value, flag in zip(data.get("sampleTimes") or [], data.get("values") or [], flags):
                    rows.append((row["station"], row["place"], row["day"], row["device"], channel,
                                 sensor.get("unitOfMeasure") or "", when, value, flag))
                    count[channel] += 1
            following = ((answer.get("next") or {}).get("parameters") or {}).get("dateFrom")
            if spent["bytes"] > LIMIT_MB * 1e6:
                raise SystemExit(f"past {LIMIT_MB} MB: stopped, nothing saved")
            parameters = dict(parameters, dateFrom=following) if following else None
        print(row["station"], row["place"], row["day"], row["device"], count)
    head = "station,place,day,device,channel,unit,time,value,flag"
    save(out / "channels.csv", head + "\n" + "\n".join(",".join(map(str, r)) for r in rows) + "\n")
    print(f"{spent['requests']} requests, {spent['bytes'] / 1e6:.2f} MB, {len(rows)} rows")


def share(flags):
    return sum(flags) / len(flags) if flags else 0.0


def judge_day(offsets, states):
    """offsets, states: place -> {minute: value}, offsets in seconds. One word and the numbers behind it."""
    if len([p for p in PLACES if offsets.get(p)]) < 4:
        return "no answer", "fewer than four instruments give an offset"
    if any(len(set(offsets[p].values())) == 1 for p in PLACES):
        return "no answer", "an offset never changes: it may be a filler"
    if any(all(abs(v / COARSE - round(v / COARSE)) < 1e-6 for v in offsets[p].values()) for p in PLACES):
        return "no answer", "an offset is rounded to a tenth of a millisecond or worse"
    minutes = sorted(set.intersection(*(set(offsets[p]) for p in PLACES)))
    if len(minutes) < 0.9 * 1440:
        return "no answer", f"all four together in {len(minutes)} of 1440 minutes"

    spread = [max(offsets[p][m] for p in PLACES) - min(offsets[p][m] for p in PLACES) for m in minutes]
    drift = []
    pairs = [(a, b) for i, a in enumerate(PLACES) for b in PLACES[i + 1:]]
    middle = {(a, b): statistics.median(offsets[a][m] - offsets[b][m] for m in minutes) for a, b in pairs}
    for m in minutes:
        drift.append(max(abs(offsets[a][m] - offsets[b][m] - middle[a, b]) for a, b in pairs))
    steady = min((max(share([v == w for v in states[p].values()]) for w in set(states[p].values()))
                  if states.get(p) else 0.0) for p in PLACES)
    told = (f"within one sample {share([s <= SAMPLE for s in spread]):.3f}, "
            f"steady within one sample {share([d <= SAMPLE for d in drift]):.3f}, "
            f"wandering past {WANDER * 1e6:.0f} us {share([d > WANDER for d in drift]):.3f}, "
            f"status unchanged {steady:.3f}, largest constant {max(map(abs, middle.values())) * 1e6:.1f} us")
    if share([d > WANDER for d in drift]) > 0.10:
        return "apart", told
    if steady < 0.99:
        return "unclear", told
    if share([s <= SAMPLE for s in spread]) >= 0.99:
        return "together", told
    if share([d <= SAMPLE for d in drift]) >= 0.99:
        return "shifted", told
    return "unclear", told


def judge_station(words):
    """The words of the days, days without an answer included."""
    given = [w for w in words if w != "no answer"]
    if len(given) < 2:
        return "no answer"
    if given.count("apart") >= 2:
        return "apart"
    if len(set(given)) == 1:
        return given[0]
    if set(given) == {"together", "shifted"}:
        return "shifted"
    return "unclear"


def judge(out):
    series, units = {}, set()
    with open(out / "channels.csv") as file:
        for r in csv.DictReader(file):
            if r["value"] in ("", "None", "NaN", "nan"):
                continue
            value = float(r["value"])
            if r["channel"] == "sync_offset":
                units.add(r["unit"])
                if r["unit"].strip().lower() not in UNITS:
                    raise SystemExit(f"unknown unit of the offset: {r['unit']!r}")
                value *= UNITS[r["unit"].strip().lower()]
            key = (r["station"], r["day"], r["channel"], r["place"].split(".")[-1])
            series.setdefault(key, {})[r["time"][:16]] = value
    print("unit of the offset:", ", ".join(sorted(units)) or "none")
    for station in STATIONS:
        words = []
        for day in DAYS:
            offsets, states = ({p: series.get((station, day, c, p), {}) for p in PLACES} for c in CHANNELS)
            word, told = judge_day(offsets, states)
            words.append(word)
            print(f"{station} {day}: {word} ({told})")
        print(f"{station}: {judge_station(words).upper()}")


def plan():
    days = len(STATIONS) * len(PLACES) * len(DAYS)
    print(f"one sample {SAMPLE * 1e6:.1f} us = {math.degrees(math.asin(SAMPLE / TRAVEL)):.1f} degrees over 1 m; "
          f"1 m takes {TRAVEL * 1e6:.0f} us; a tenth of it {WANDER * 1e6:.0f} us = "
          f"{math.degrees(math.asin(0.1)):.1f} degrees")
    print(f"find:  at most {len(STATIONS) * len(PLACES)} + {days} requests, a few kB each, under 1 MB")
    print(f"fetch: 1 + {days} requests; at one row a minute {days * 2 * 1440 * ROW_BYTES / 1e6:.0f} MB, "
          f"at one row a second {days * 2 * 86400 * ROW_BYTES / 1e6:.0f} MB (refused: the limit is {LIMIT_MB} MB)")
    slow, fast = (rate * 3 * 300 / 1e6 for rate in (64000, 256000))
    print(f"sound: five minutes before packing: B, C, D {slow:.0f} MB each, A {fast:.0f} MB; "
          f"four instruments {3 * slow + fast:.0f} MB, three times of day {3 * (3 * slow + fast):.0f} MB")


if __name__ == "__main__":
    sys.excepthook = quiet
    if len(sys.argv) < 2 or sys.argv[1] not in ("plan", "find", "fetch", "judge"):
        raise SystemExit(__doc__)
    if sys.argv[1] == "plan":
        plan()
        raise SystemExit
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    folder = pathlib.Path(sys.argv[2])
    if sys.argv[1] == "judge":
        judge(folder)
    else:
        take_key()
        folder.mkdir(parents=True, exist_ok=True)
        {"find": find, "fetch": fetch}[sys.argv[1]](folder)
