"""Tự tổng hợp tiếng lúc mở bao lì xì (không dùng mẫu âm thanh của ai). Nhiều kiểu để chọn.

    python tools/make_sfx.py                                  # kiểu mặc định → templates/_assets/sfx_phao_hoa.mp3
    python tools/make_sfx.py --style phao_tep --out x.mp3     # một kiểu
    python tools/make_sfx.py --all out/sfx_review             # mọi kiểu → <dir>/<kiểu>.mp3 để nghe thử
    python tools/make_sfx.py --list

Mọi kiểu đặt điểm nhấn (tiếng nổ/bật) ở BURST_AT giây tính từ đầu file; render_batch canh để điểm
nhấn rơi đúng lúc nắp bao bật mở (T_FLAP[0]).
"""
from __future__ import annotations

import argparse
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import T_POPS  # noqa: E402
from tools.make_music import NOTES, SR, Mix, bell, write_wav  # noqa: E402

BURST_AT = 0.35   # giây tính từ đầu file tới điểm nhấn (render_batch dùng để canh giờ)
DEFAULT_STYLE = "bup_bup_bup"


# ---------- Khối âm cơ bản ----------
def lowpass(x: list[float], a: float) -> list[float]:
    """Lọc thấp một cực: a nhỏ → trầm, đục."""
    out, y = [], 0.0
    for v in x:
        y += a * (v - y)
        out.append(y)
    return out


def highpass(x: list[float], a: float) -> list[float]:
    return [v - lo for v, lo in zip(x, lowpass(x, a))]


def noise(rng: random.Random, seconds: float, decay: float) -> list[float]:
    return [rng.uniform(-1, 1) * math.exp(-i / (decay * SR)) for i in range(int(seconds * SR))]


def tone(freq: float, seconds: float, decay: float) -> list[float]:
    return [math.sin(2 * math.pi * freq * i / SR) * math.exp(-i / (decay * SR)) for i in range(int(seconds * SR))]


def ping(freq: float, decay: float = 0.06) -> list[float]:
    """Tiếng "ting" kim loại nhỏ: hai họa âm không nguyên → lấp lánh."""
    n = int(decay * 6 * SR)
    return [(math.sin(2 * math.pi * freq * i / SR) + 0.4 * math.sin(2 * math.pi * freq * 2.76 * i / SR))
            * math.exp(-i / (decay * SR)) for i in range(n)]


def whistle(rng: random.Random, seconds: float, f0: float, f1: float) -> list[float]:
    n, phase, out = int(seconds * SR), 0.0, []
    for i in range(n):
        phase += 2 * math.pi * (f0 + (f1 - f0) * (i / n) ** 1.5) / SR
        env = (i / n) ** 1.2 * (1 - max(0, (i - 0.9 * n) / (0.1 * n)))
        out.append(env * (0.5 * math.sin(phase) + 0.25 * rng.uniform(-1, 1)))
    return lowpass(out, 0.35)


def crackle(mix: Mix, rng: random.Random, start: float, end: float, gain: float, density: float = 1.0) -> None:
    """Tí tách: click ngắn sáng, thưa dần, rải hai bên."""
    t = start
    while t < end:
        k = int(0.012 * SR)
        f = rng.uniform(2500, 6000)
        click = [math.sin(2 * math.pi * f * i / SR) * math.exp(-i / (0.0025 * SR))
                 + 0.3 * rng.uniform(-1, 1) * math.exp(-i / (0.0015 * SR)) for i in range(k)]
        fade = max(0.0, 1 - (t - start) / (end - start))
        mix.add(t, click, gain * fade, rng.uniform(-0.9, 0.9))
        t += rng.uniform(0.015, 0.06) / max(0.15, fade) / density


# ---------- Các kiểu ----------
def vut_bup(rng: random.Random) -> tuple[Mix, str]:
    """Bản cũ: vút bay lên → bụp mềm → tí tách."""
    mix = Mix(2.0)
    mix.add(0.0, whistle(rng, 0.33, 700, 1600), 0.18, -0.2)
    mix.add(BURST_AT, tone(70, 0.6, 0.07), 0.9)
    mix.add(BURST_AT, lowpass(noise(rng, 0.6, 0.12), 0.18), 0.8, 0.1)
    crackle(mix, rng, BURST_AT + 0.05, 1.9, 0.25)
    return mix, "aecho=0.8:0.5:90|180:0.25|0.12"


def phao_hoa_xa(rng: random.Random) -> tuple[Mix, str]:
    """Pháo hoa ở xa: tiếng "ùm" trầm, vang dài như giữa trời đêm, lấp lánh rơi chậm."""
    mix = Mix(3.0)
    boom = lowpass(lowpass(noise(rng, 1.2, 0.35), 0.04), 0.08)
    mix.add(BURST_AT, boom, 3.5, -0.1)
    mix.add(BURST_AT, tone(48, 1.0, 0.25), 0.7)
    crackle(mix, rng, BURST_AT + 0.35, 2.8, 0.12, density=0.6)
    return mix, "aecho=0.8:0.7:220|430|700:0.35|0.22|0.12"


def phao_giay(rng: random.Random) -> tuple[Mix, str]:
    """Pháo giấy (party popper): "pốp" giòn, rồi giấy kim tuyến rơi lả tả."""
    mix = Mix(2.0)
    pop = highpass(noise(rng, 0.08, 0.008), 0.25)
    mix.add(BURST_AT, pop, 1.6, 0.0)
    mix.add(BURST_AT, tone(190, 0.15, 0.02), 0.6)
    t = BURST_AT + 0.04
    while t < 1.8:  # giấy rơi: hạt tiếng xột xoạt ngắn, mềm
        grain = highpass(noise(rng, 0.03, 0.006), 0.4)
        fade = max(0.0, 1 - (t - BURST_AT) / 1.5)
        mix.add(t, grain, 0.35 * fade, rng.uniform(-0.8, 0.8))
        t += rng.uniform(0.006, 0.03) / max(0.2, fade)
    for _ in range(10):
        mix.add(BURST_AT + rng.uniform(0.1, 1.2), ping(rng.uniform(4000, 7000), 0.03), 0.06, rng.uniform(-0.8, 0.8))
    return mix, "aecho=0.8:0.4:60|120:0.2|0.1"


def lap_lanh(rng: random.Random) -> tuple[Mix, str]:
    """Vút gió + mưa lấp lánh: tiếng "ting" ngũ cung rơi xuống như kim tuyến, kiểu phép màu."""
    mix = Mix(2.2)
    n = int(BURST_AT * SR)
    air = noise(rng, BURST_AT, 10)
    sweep, y = [], 0.0
    for i, v in enumerate(air):  # gió quét lên: lọc mở dần
        y += (0.02 + 0.3 * i / n) * (v - y)
        sweep.append(y * (i / n) ** 1.5)
    mix.add(0.0, sweep, 0.9, -0.3)
    scale = ["C6", "D6", "E6", "G5", "A5", "C6", "E6", "D6"]
    for i in range(22):
        t = BURST_AT + i * 0.06 + rng.uniform(0, 0.03)
        f = NOTES[scale[i % len(scale)]] * rng.choice([1, 1, 2])
        mix.add(t, ping(f, 0.09), 0.22 * (1 - i / 26), rng.uniform(-0.9, 0.9))
    return mix, "aecho=0.8:0.6:110|230:0.3|0.18"


def phao_tep(rng: random.Random) -> tuple[Mix, str]:
    """Pháo tép Tết (nhẹ): một tràng nổ lép bép ngắn ~0.6s rồi khói xì."""
    mix = Mix(2.0)
    t = BURST_AT
    for i in range(14):
        pop = highpass(noise(rng, 0.05, 0.006), 0.15)
        mix.add(t, pop, rng.uniform(0.9, 1.4), rng.uniform(-0.7, 0.7))
        mix.add(t, tone(rng.uniform(600, 1100), 0.03, 0.004), 0.4)
        t += rng.uniform(0.025, 0.07)
    mix.add(BURST_AT + 0.1, lowpass(noise(rng, 1.2, 0.35), 0.06), 0.35, 0.0)
    return mix, "aecho=0.8:0.4:70|150:0.2|0.1"


def chuong_phao(rng: random.Random) -> tuple[Mix, str]:
    """Sang trọng: "bụp" nhỏ + chuông ngân hai nốt + lấp lánh nhẹ."""
    mix = Mix(2.6)
    mix.add(BURST_AT, tone(90, 0.3, 0.04), 0.8)
    mix.add(BURST_AT, lowpass(noise(rng, 0.3, 0.05), 0.25), 0.6)
    mix.add(BURST_AT + 0.02, bell(NOTES["G5"], 2.2), 0.35, -0.25)
    mix.add(BURST_AT + 0.14, bell(NOTES["C6"], 2.2), 0.3, 0.25)
    for i in range(10):
        mix.add(BURST_AT + 0.1 + i * 0.09, ping(rng.uniform(3500, 6500), 0.04), 0.08, rng.uniform(-0.9, 0.9))
    return mix, "aecho=0.8:0.6:120|260:0.3|0.15"


def thump(rng: random.Random, f0: float = 125, f1: float = 55) -> list[float]:
    """Một tiếng "bụp" của pháo hoa bắn: thân trầm tụt giọng nhanh + hơi xì đục, rất ngắn."""
    n, phase, body = int(0.35 * SR), 0.0, []
    for i in range(n):
        f = f1 + (f0 - f1) * math.exp(-i / (0.03 * SR))
        phase += 2 * math.pi * f / SR
        body.append(math.sin(phase) * math.exp(-i / (0.075 * SR)))
    air = lowpass(lowpass(noise(rng, 0.35, 0.03), 0.12), 0.25)
    return [b + 0.9 * a for b, a in zip(body, air)]


def bup_bup_bup(rng: random.Random) -> tuple[Mix, str]:
    """Ba tiếng "bụp" pháo hoa nhẹ, mỗi tiếng kèm chút lấp lánh; khớp 3 chùm pháo hoa trên hình (T_POPS)."""
    mix = Mix(2.4)
    pans = [-0.45, 0.45, 0.0]   # trùng vị trí chùm pháo trên hình: trái, phải, giữa
    for i, (tp, pan) in enumerate(zip(T_POPS, pans)):
        t = BURST_AT + tp - T_POPS[0]
        mix.add(t, thump(rng, 125 - 12 * i, 55 - 4 * i), 1.0, pan)
        crackle(mix, rng, t + 0.12, t + 0.9, 0.09, density=0.5)
    return mix, "aecho=0.8:0.55:140|300:0.3|0.15"


STYLES = {
    "bup_bup_bup": ("Bụp bụp bụp: 3 tiếng pháo hoa nhẹ + lấp lánh (mặc định)", bup_bup_bup),
    "vut_bup": ("Bản cũ: vút lên → bụp → tí tách", vut_bup),
    "phao_hoa_xa": ("Pháo hoa ở xa: ùm trầm, vang dài", phao_hoa_xa),
    "phao_giay": ("Pháo giấy: pốp giòn + giấy kim tuyến rơi", phao_giay),
    "lap_lanh": ("Vút gió + mưa ting ting lấp lánh", lap_lanh),
    "phao_tep": ("Pháo tép Tết nhẹ: lép bép ngắn", phao_tep),
    "chuong_phao": ("Bụp nhỏ + chuông ngân + lấp lánh", chuong_phao),
}


def render(style: str, out: Path, seed: int = 3) -> Path:
    mix, reverb = STYLES[style][1](random.Random(seed))
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.wav"
        write_wav(mix, raw)
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                        f"{reverb},loudnorm=I=-20:TP=-2:LRA=11",
                        "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "192k", str(out)], check=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--style", default=DEFAULT_STYLE, choices=sorted(STYLES))
    ap.add_argument("--out", type=Path, default=ROOT / "templates/_assets/sfx_phao_hoa.mp3")
    ap.add_argument("--all", type=Path, metavar="DIR", help="tạo mọi kiểu vào DIR/<kiểu>.mp3")
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for k, (desc, _) in STYLES.items():
            print(f"{k:<12} {desc}")
        return
    if a.all:
        for k in STYLES:
            print(f"Đã tạo: {render(k, a.all / f'{k}.mp3', a.seed)}")
        return
    print(f"Đã tạo tiếng mở bao ({a.style}): {render(a.style, a.out, a.seed)}")


if __name__ == "__main__":
    main()
