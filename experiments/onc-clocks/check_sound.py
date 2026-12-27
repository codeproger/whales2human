"""Check sound.py on made-up noise from above with clocks that are good, shifted, drifting or unrelated."""
import multiprocessing

import numpy as np

import clocks
import sound

SECONDS = 300
LETTERS = "BCD"


def late(place, letter):
    return -np.dot(place, np.subtract(sound.FRAME[letter], sound.FRAME["C"])) / clocks.SOUND


def sky(size, rng):
    """Square root of the cross-spectrum of a sea surface that sounds everywhere, strongest straight above."""
    up = np.arcsin(np.sqrt(rng.uniform(0, 1, 4000)))
    turn = rng.uniform(0, 2 * np.pi, 4000)
    places = np.c_[np.cos(up) * np.cos(turn), np.cos(up) * np.sin(turn), np.sin(up)]
    delays = np.array([[late(p, x) for x in LETTERS] for p in places])
    rough = np.linspace(0, sound.RATE / 2, 1500)
    wave = np.exp(-2j * np.pi * rough[:, None, None] * delays[None])
    cross = np.einsum("fpi,fpj->fij", wave, wave.conj()) / len(places) + 1e-6 * np.eye(3)
    root = np.linalg.cholesky(cross)
    tone = np.fft.rfftfreq(size, 1 / sound.RATE)
    return tone, np.array([[np.interp(tone, rough, root[:, i, j].real) + 1j * np.interp(tone, rough, root[:, i, j].imag)
                            for j in range(3)] for i in range(3)])


def made_up(shift, drift, own, ships, seed, tones=0):
    rng = np.random.default_rng(seed)
    size = sound.READING * sound.RATE
    tone, root = sky(size, rng)
    out = {x: [] for x in LETTERS}
    places = [np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
              for e, a in zip(rng.uniform(0.05, 0.6, ships), rng.uniform(0, 2 * np.pi, ships))]
    for part in range(SECONDS // sound.READING):
        free = np.fft.rfft(rng.normal(size=(3, size)), axis=1)
        heard = np.einsum("ijf,jf->if", root, free)
        for place in places:
            wave = np.fft.rfft(rng.normal(size=size)) * rng.uniform(0.5, 1.0)
            heard += np.array([wave * np.exp(-2j * np.pi * tone * late(place, x)) for x in LETTERS])
        for i, x in enumerate(LETTERS):
            wait = shift.get(x, 0) + drift.get(x, 0) * (part + 0.5) * sound.READING
            wave = np.fft.irfft(heard[i] * np.exp(-2j * np.pi * tone * wait), size)
            out[x].append(wave / wave.std() + own * rng.normal(size=size))
    sounds = {x: np.concatenate(parts) for x, parts in out.items()}
    count = np.arange(len(sounds["B"]))
    for tone in rng.uniform(150, 15000, tones):
        for x in LETTERS:
            sounds[x] = sounds[x] + 0.3 * np.sin(2 * np.pi * tone * count / sound.RATE + rng.uniform(0, 2 * np.pi))
    return sounds


def quiet(_):
    pass


SLOW = {"D": 1e-6}
CASES = (
    ("good clocks, the sea alone", "STEADY", "STEADY", {}, {}, 0.5, 0, 0),
    ("good clocks, the sea under the noise of the instruments", "STEADY", "STEADY", {}, {}, 1.0, 0, 0),
    ("good clocks, three ships of changing strength", "STEADY", "STEADY", {}, {}, 1.0, 3, 0),
    ("good clocks, 40 tones of the instruments", "STEADY", "STEADY", {}, {}, 1.0, 3, 40),
    ("D late by 300 us", "STEADY", "STEADY", {"D": 3e-4}, {}, 1.0, 0, 0),
    ("D late by 20 ms", "STEADY", "STEADY", {"D": 2e-2}, {}, 1.0, 3, 0),
    ("D drifts by 1 in a million, three ships", "NO", "NO", {}, SLOW, 1.0, 3, 0),
    ("D drifts by 1 in a million, the sea alone", "NO", "NO", {}, SLOW, 0.5, 0, 0),
    ("D drifts by 1 in a million, the sea and 40 tones by the own count", "NO", None, {}, SLOW, 0.5, 0, 40),
    ("D drifts by 1 in a million, three ships and 40 tones by the own count", "NO", None, {}, SLOW, 1.0, 3, 40),
    ("D drifts by 0.2 in a million", "UNCLEAR", "UNCLEAR", {}, {"D": 2e-7}, 1.0, 3, 0),
    ("nothing in common", "NOT READABLE", "NOT READABLE", {}, {}, 300.0, 0, 0))


def try_case(case):
    name, due, plain, shift, drift, own, ships, tones = case
    sounds = made_up(shift, drift, own, ships, 5, tones)
    got, with_lines = sound.pairs_of(sounds, quiet)
    assert got == due and with_lines == (plain or with_lines), (name, got, with_lines)
    text = f"{name}: {got}; with the lines {with_lines}"
    if due == "STEADY":
        said = []
        assert sound.word_of(sounds, said.append) == "STEADY", said
        text += f"\n    {said[-1]}"
    return text


def only_tones(_):
    only = {x: 0.01 * s for x, s in made_up({}, SLOW, 300.0, 0, 5).items()}
    count = np.arange(len(only["B"]))
    for tone in np.random.default_rng(8).uniform(150, 15000, 40):
        for x in LETTERS:
            only[x] = only[x] + 3 * np.sin(2 * np.pi * tone * count / sound.RATE)
    words = sound.pairs_of(only, quiet)
    assert words == ["NOT READABLE", "STEADY"], words
    return f"a drift, nothing in common, 40 strong tones by the own count: {words[0]}; with the lines {words[1]}"


if __name__ == "__main__":
    with multiprocessing.Pool(3) as pool:
        for text in pool.imap(try_case, CASES, chunksize=1):
            print(text, flush=True)
        print(pool.apply(only_tones, (0,)))
    print("all checks passed")
