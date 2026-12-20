"""Tự sáng tác + tổng hợp nhạc nền Tết 15 giây (không dùng nhạc của ai → không vướng bản quyền).

Thang ngũ cung (Đô Rê Mi Son La), nhịp vui 108 bpm:
  - đàn tranh: tiếng gảy tổng hợp bằng Karplus–Strong, có chuỗi vuốt dây (glissando) mở đầu
  - chuông ngân đúng lúc tên hiện trên thiệp (T_REVEAL) để nhấn khoảnh khắc cao trào
  - bass gảy trầm + mõ gõ phách nhẹ, kết bằng nốt Đô ngân dài rồi tắt dần

Chạy một lần, kết quả là tài nguyên dùng chung (commit được vì tự tạo):
    python tools/make_music.py                     # → templates/_assets/nhac_tet.mp3
    python tools/make_music.py --out other.mp3 --seed 2
Chỉ dùng thư viện chuẩn Python + ffmpeg.
"""
from __future__ import annotations

import argparse
import math
import random
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import DURATION, T_REVEAL  # noqa: E402

SR = 44100
BEAT = 60 / 108
MELODY_START = T_REVEAL + 0.2

# Tên nốt → tần số (thang ngũ cung Đô trưởng, thêm vài nốt trầm cho bass)
NOTES = {n: 440 * 2 ** ((m - 69) / 12) for n, m in {
    "C2": 36, "G2": 43, "A2": 45, "C3": 48, "D3": 50, "E3": 52, "G3": 55, "A3": 57,
    "C4": 60, "D4": 62, "E4": 64, "G4": 67, "A4": 69, "C5": 72, "D5": 74, "E5": 76,
    "G5": 79, "A5": 81, "C6": 84, "D6": 86, "E6": 88}.items()}

# Giai điệu (nốt, số phách); None = lặng. Ba câu: A – B – A' kết về Đô.
MELODY = [
    ("G4", .5), ("A4", .5), ("C5", 1), ("A4", .5), ("G4", .5), ("E4", 1),
    ("G4", .5), ("A4", .5), ("C5", .5), ("D5", .5), ("E5", 1.5), (None, .5),
    ("D5", .5), ("E5", .5), ("D5", .5), ("C5", .5), ("A4", 1), ("G4", 1),
    ("A4", .5), ("C5", .5), ("A4", .5), ("G4", .5), ("E4", .5), ("D4", .5), ("C4", 1),
    ("G4", .5), ("A4", .5), ("C5", .5), ("D5", .5), ("C5", 3),
]
BASS = ["C2", "C2", "G2", "C2", "G2", "A2", "A2", "C2", "C2", "C2"]  # mỗi phần tử = nửa ô nhịp (2 phách)


class Mix:
    def __init__(self, seconds: float):
        n = int(seconds * SR)
        self.l, self.r = array("f", bytes(4 * n)), array("f", bytes(4 * n))

    def add(self, t: float, samples: list[float], gain: float, pan: float = 0.0) -> None:
        """pan: -1 trái … +1 phải."""
        i0 = int(t * SR)
        gl, gr = gain * math.cos((pan + 1) * math.pi / 4), gain * math.sin((pan + 1) * math.pi / 4)
        for k, s in enumerate(samples[: max(0, len(self.l) - i0)]):
            self.l[i0 + k] += s * gl
            self.r[i0 + k] += s * gr


def pluck(freq: float, seconds: float, rng: random.Random, bright: float = 0.5, decay: float = 0.996) -> list[float]:
    """Karplus–Strong: dây gảy. bright cao → tiếng sáng, kim loại như dây đàn tranh."""
    period = max(2, int(SR / freq))
    buf = [rng.uniform(-1, 1) for _ in range(period)]
    # làm mềm xung gảy một chút
    for i in range(1, period):
        buf[i] = bright * buf[i] + (1 - bright) * buf[i - 1]
    out, idx = [], 0
    for _ in range(int(seconds * SR)):
        nxt = (idx + 1) % period
        v = buf[idx]
        buf[idx] = decay * 0.5 * (v + buf[nxt])
        out.append(v)
        idx = nxt
    attack = int(0.003 * SR)
    for i in range(min(attack, len(out))):
        out[i] *= i / attack
    return out


def bell(freq: float, seconds: float) -> list[float]:
    partials = [(1.0, 1.0, 2.2), (2.76, 0.5, 3.5), (5.4, 0.25, 6.0), (8.9, 0.1, 9.0)]
    return [sum(a * math.exp(-d * t / SR) * math.sin(2 * math.pi * freq * m * t / SR) for m, a, d in partials)
            for t in range(int(seconds * SR))]


def woodblock(rng: random.Random) -> list[float]:
    n = int(0.06 * SR)
    return [(0.7 * math.sin(2 * math.pi * 1250 * t / SR) + 0.3 * rng.uniform(-1, 1)) * math.exp(-t / (0.008 * SR))
            for t in range(n)]


def compose(seed: int) -> Mix:
    rng = random.Random(seed)
    mix = Mix(DURATION + 0.5)

    # Mở đầu: vuốt dây đàn tranh đi lên lúc bao lì xì xuất hiện
    gliss = ["C4", "D4", "E4", "G4", "A4", "C5", "D5", "E5", "G5", "A5", "C6"]
    for i, n in enumerate(gliss):
        mix.add(0.05 + i * 0.045, pluck(NOTES[n], 1.6, rng, 0.8), 0.32, -0.3 + i * 0.06)
    # Rải hợp âm nhẹ trong lúc mở bao, rút thiệp
    for i, n in enumerate(["C4", "G4", "E5", "G4", "A4", "E5", "D5", "C5"]):
        mix.add(0.75 + i * 0.17, pluck(NOTES[n], 1.4, rng, 0.6), 0.22, 0.25 * (-1) ** i)

    # Cao trào: chuông + vuốt dây đi xuống đúng lúc tên hiện trên thiệp
    mix.add(T_REVEAL, bell(NOTES["E6"], 3.0), 0.16, 0.2)
    mix.add(T_REVEAL + 0.02, bell(NOTES["C6"], 3.0), 0.12, -0.2)
    for i, n in enumerate(reversed(gliss[3:])):
        mix.add(T_REVEAL + 0.05 + i * 0.04, pluck(NOTES[n], 1.2, rng, 0.8), 0.16, 0.3 - i * 0.08)

    # Giai điệu chính
    t = MELODY_START
    for note, beats in MELODY:
        dur = beats * BEAT
        if note:
            ring = min(2.2, dur + 1.0)
            mix.add(t, pluck(NOTES[note], ring, rng, 0.75, 0.997), 0.42, -0.15)
            if beats >= 1:  # "nhấn" kiểu đàn tranh: gảy lại khẽ một quãng tám trên
                mix.add(t + dur * 0.5, pluck(NOTES[note] * 2, 0.8, rng, 0.8), 0.08, 0.3)
        t += dur
    melody_end = t

    # Bass + mõ (gõ phách lẻ)
    for i, n in enumerate(BASS):
        bt = MELODY_START + i * 2 * BEAT
        if bt >= melody_end:
            break
        mix.add(bt, pluck(NOTES[n], 1.8, rng, 0.3, 0.998), 0.5, 0.0)
    k = 0
    while MELODY_START + (k + 0.5) * BEAT < melody_end - BEAT:
        mix.add(MELODY_START + (k + 0.5) * BEAT, woodblock(rng), 0.10 if k % 2 else 0.14, 0.4)
        k += 1
    # Kết: hợp âm Đô ngân dài
    for i, n in enumerate(["C3", "G3", "C4", "E4", "G4", "C5"]):
        mix.add(melody_end + i * 0.05, pluck(NOTES[n], 2.5, rng, 0.6, 0.998), 0.2, -0.3 + i * 0.12)
    return mix


def write_wav(mix: Mix, path: Path) -> None:
    peak = max(1e-6, max(max(abs(x) for x in mix.l), max(abs(x) for x in mix.r)))
    frames = array("h")
    for a, b in zip(mix.l, mix.r):
        frames.append(int(a / peak * 30000))
        frames.append(int(b / peak * 30000))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(frames.tobytes())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "templates/_assets/nhac_tet.mp3")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.wav"
        write_wav(compose(a.seed), raw)
        a.out.parent.mkdir(parents=True, exist_ok=True)
        # Vang nhẹ cho có không gian, chuẩn hóa âm lượng, tắt dần cuối bài
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                        f"aecho=0.8:0.6:70|140:0.22|0.12,loudnorm=I=-18:TP=-1.5:LRA=11,"
                        f"atrim=0:{DURATION},afade=t=out:st={DURATION - 1.5}:d=1.5",
                        "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "192k", str(a.out)], check=True)
    print(f"Đã tạo nhạc nền: {a.out}")


if __name__ == "__main__":
    main()
