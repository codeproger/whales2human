"""Check clocks.py on a made-up service and made-up clocks. No key and no network are needed."""
import contextlib
import http.server
import io
import json
import os
import pathlib
import random
import subprocess
import sys
import tempfile
import threading
import urllib.parse

import clocks

HERE = pathlib.Path(__file__).resolve().parent
SECRET = "0f1e2d3c-made-up-key"
SEEN = {"addresses": [], "header": set(), "elsewhere": 0}


class Service(http.server.BaseHTTPRequestHandler):
    mode = "good"

    def log_message(self, *_):
        pass

    def answer(self, code, body, **headers):
        body = json.dumps(body).encode()
        self.send_response(code)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        address = urllib.parse.urlparse(self.path)
        asked = dict(urllib.parse.parse_qsl(address.query))
        SEEN["addresses"].append(self.path)
        SEEN["header"].add(self.headers.get("Authorization"))
        if address.path == "/elsewhere":
            SEEN["elsewhere"] += 1
            return self.answer(200, {})
        if Service.mode == "refuse":
            return self.answer(401, {"errors": [{"errorCode": 127, "errorMessage": f"bad {SECRET}", "parameter": "token"}]})
        if Service.mode == "send away":
            return self.answer(302, {}, Location="/elsewhere")
        if address.path.endswith("deployments"):
            if asked["locationCode"].startswith("KEMFH"):
                return self.answer(400, {"errors": [{"errorCode": 1, "errorMessage": "no such place", "parameter": "x"}]})
            return self.answer(200, [{"begin": "2021-01-01T00:00:00.000Z", "end": None,
                                      "deviceCode": "DEV" + asked["locationCode"].replace(".", "")}])
        sensors = [dict(sensorCode=c, sensorName=n, sensorCategoryCode=c, unitOfMeasure="ns" if c == "sync_offset" else "")
                   for c, n in clocks.CHANNELS.items()] + [dict(sensorCode="temperature", sensorName="t")]
        if "returnOptions" in asked:
            return self.answer(200, {"sensorData": sensors, "queryUrl": self.path + "&token=" + SECRET})
        day, start = asked["dateFrom"][:10], asked["dateFrom"][11:16]
        begin = int(start[:2]) * 60 + int(start[3:])
        last = 10 if asked["dateTo"][11:16] == "00:10" else 1440
        step = 10 if Service.mode == "good" else 1 / 60
        page = list(range(begin, min(last, begin + 720)))
        for s in sensors[:2]:
            times = [f"{day}T{m // 60:02d}:{m % 60:02d}:{x:02d}.000Z" for m in page for x in (range(60) if step < 1 else (7,))]
            s["data"] = {"sampleTimes": times, "qaqcFlags": [0] * len(times), "values": [
                (1.0 if s["sensorCode"] != "sync_offset" else random.gauss(200, 300)) for _ in times]}
        end = begin + 720
        following = None if end >= last else {"parameters": {"dateFrom": f"{day}T{end // 60:02d}:{end % 60:02d}:00.000Z",
                                                             "token": SECRET}}
        self.answer(200, {"sensorData": sensors, "next": following, "queryUrl": "x?token=" + SECRET})


def run(command, folder, port):
    done = subprocess.run([sys.executable, "-B", str(HERE / "clocks.py"), command, str(folder)], capture_output=True,
                          text=True, env=dict(os.environ, ONC_TOKEN=SECRET, ONC_PAUSE="0",
                                              ONC_BASE=f"http://127.0.0.1:{port}/api/"))
    return done.returncode, done.stdout + done.stderr


def service():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    with tempfile.TemporaryDirectory() as name:
        folder = pathlib.Path(name)
        said = []
        for command in ("find", "fetch", "judge"):
            code, text = run(command, folder, port)
            assert code == 0, text
            said.append(text)
        rows = (folder / "channels.csv").read_text().splitlines()
        assert len(rows) == 1 + 3 * 4 * 4 * 2 * 1440, len(rows)
        assert "Barkley: TOGETHER" in said[2] and "Endeavour: NO ANSWER" in said[2], said[2]
        kept = "".join(p.read_text() for p in folder.iterdir())
        assert SECRET not in "".join(said) + kept + "".join(SEEN["addresses"])
        assert SEEN["header"] == {f"Bearer {SECRET}"}
        print("two pages joined, a missing station told, the key in no address, file or message")
        Service.mode = "every second"
        code, text = run("fetch", folder, port)
        assert code and "nothing more is requested" in text, text
        print("one row a second:", text.strip().splitlines()[-1])
        for mode in ("refuse", "send away"):
            Service.mode = mode
            code, text = run("find", folder, port)
            assert code and SECRET not in text and not SEEN["elsewhere"], text
            print(f"{mode}:", text.strip())
    server.shutdown()


def outcomes():
    random.seed(1)

    def day(make, status=lambda p, m: 1.0):
        offsets = {p: {m: make(i, m) for m in range(1440)} for i, p in enumerate(clocks.PLACES)}
        states = {p: {m: status(p, m) for m in range(1440)} for p in clocks.PLACES}
        return clocks.judge_day(offsets, states)[0]

    noise = lambda size: random.gauss(0, size)
    cases = {
        "good clocks, 1 us": (day(lambda i, m: noise(1e-6)), "together"),
        "constant shifts of 200 us": (day(lambda i, m: 2e-4 * i + noise(1e-6)), "shifted"),
        "free clocks, 1 part in a million": (day(lambda i, m: 1e-6 * i * 60 * m + noise(1e-6)), "apart"),
        "scatter of 15 us": (day(lambda i, m: noise(1.5e-5)), "unclear"),
        "scatter of 30 us": (day(lambda i, m: noise(3e-5)), "apart"),
        "good offset, status flips": (day(lambda i, m: noise(1e-6), lambda p, m: float(m % 2)), "unclear"),
        "always zero": (day(lambda i, m: 0.0), "no answer"),
        "written to a millisecond": (day(lambda i, m: round(noise(2e-3), 3)), "no answer"),
        "one instrument silent": (clocks.judge_day({"H1": {0: 1.0}}, {})[0], "no answer"),
    }
    for name, (got, due) in cases.items():
        print(f"{name}: {got}")
        assert got == due, (name, got, due)
    for words, due in ((["together"] * 4, "together"), (["together", "shifted", "no answer", "together"], "shifted"),
                       (["apart", "apart", "together", "together"], "apart"), (["apart", "together"] , "unclear"),
                       (["together"] + ["no answer"] * 3, "no answer")):
        assert clocks.judge_station(words) == due, words


if __name__ == "__main__":
    outcomes()
    service()
    print("all checks passed")
