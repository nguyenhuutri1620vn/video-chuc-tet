"""Cảnh mở đầu "rút thiệp từ bao lì xì" và lớp tiền cảnh (cành mai, đèn lồng, cánh hoa).

- Mở đầu (theme.intro == "lixi"): vẽ trong base.mp4, giống nhau cho mọi người nhận. Bao in chữ
  "Lộc" (không in tên); nắp lật mở, thiệp rút lên, bao rơi xuống, thiệp phóng to đầy khung.
  Phần riêng từng người (dòng nhỏ khung đầu, tên trên thiệp) do render_batch.py overlay.
- Tiền cảnh (theme.foreground == "draw:mai"): xuất riêng thành video có kênh alpha
  (base_fg.mov) để render_batch.py đặt LÊN TRÊN chữ của từng người → chữ nằm giữa nền và tiền cảnh.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from common import ENV_H, ENV_TOP, H, INTRO_DROP, T_FLAP, T_INTRO_OUT, T_INTRO_RISE, T_POPS, W
from draw import ENVELOPE, GOLD, load_script_font, transparent

CARD_SMALL = 0.5                       # thiệp lúc còn trong bao = 50% khung hình
CARD_START_Y = ENV_TOP + 40 + H * CARD_SMALL / 2   # tâm thiệp lúc nằm khuất sau bao
CARD_UP_Y = ENV_TOP - H * CARD_SMALL / 2 + 150     # tâm thiệp khi đã rút lên (đáy vẫn trong bao)


def foreground_path(base: Path) -> Path:
    """base.mp4 → base_fg.mov (cùng thư mục)."""
    return base.with_name(base.stem + "_fg.mov")


def smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def phase(t: float, span: tuple[float, float]) -> float:
    return min(1.0, max(0.0, (t - span[0]) / (span[1] - span[0])))


def envelope_drop(t: float) -> float:
    """Độ rơi (px) của bao lì xì tại thời điểm t; render_batch dùng cùng công thức cho tên."""
    return INTRO_DROP * phase(t, T_INTRO_OUT) ** 2


# Ba chùm pháo hoa nhỏ lúc mở bao (x, y, màu, bán kính), nở đúng T_POPS cùng tiếng "bụp"
POP_BURSTS = [(170, 175, (255, 214, 102), 135), (555, 150, (255, 130, 115), 140), (360, 95, (255, 240, 190), 150)]
POP_LIFE = 1.3


def draw_pop_bursts(frame: Image.Image, t: float) -> None:
    """Pháo hoa nhẹ: chớp sáng → tia nở chậm dần, rơi nhẹ, lấp lánh rồi tắt; có quầng sáng mờ."""
    layer = transparent()
    d = ImageDraw.Draw(layer)
    for i, (t0, (x, y, color, rad)) in enumerate(zip(T_POPS, POP_BURSTS)):
        age = t - t0
        if not 0 <= age <= POP_LIFE:
            continue
        p = age / POP_LIFE
        if age < 0.14:  # chớp sáng lúc nổ
            r = 30 + 160 * age
            d.ellipse((x - r, y - r, x + r, y + r), fill=(*color, int(110 * (1 - age / 0.14))))
        radius = rad * (1 - (1 - p) ** 3)
        rng = random.Random(i * 31 + 7)
        n = 44
        for k in range(n):
            a = 2 * math.pi * k / n + rng.uniform(-0.05, 0.05)
            sp = rng.uniform(0.82, 1.0)
            px = x + radius * sp * math.cos(a)
            py = y + radius * sp * math.sin(a) + 45 * p * p
            twinkle = 0.6 + 0.4 * math.sin(age * 40 + k)
            alpha = int(255 * (1 - p) ** 1.3 * (twinkle if p > 0.5 else 1))
            r = 4.2 * (1 - p) + 1.6
            d.ellipse((px - r, py - r, px + r, py + r), fill=(*color, alpha))
            tx = x + radius * sp * 0.72 * math.cos(a)
            ty = y + radius * sp * 0.72 * math.sin(a) + 34 * p * p
            d.line([(tx, ty), (px, py)], fill=(*color, alpha // 2), width=3)
    glow = layer.filter(ImageFilter.GaussianBlur(9))
    frame.alpha_composite(glow)
    frame.alpha_composite(glow)  # quầng sáng đậm hơn cho nổi trên nền tối
    frame.alpha_composite(layer)


class Intro:
    def __init__(self, background: Image.Image, script_font: str | None = None):
        env = Image.open(ENVELOPE).convert("RGBA")
        env = env.resize((round(env.width * ENV_H / env.height), ENV_H), Image.LANCZOS)
        ew = env.width
        # Chữ "Lộc" thư pháp giữa hoa văn trên và huy chương (bao thật in lời cầu chúc, không in tên)
        loc = transparent().crop((0, 0, ew, ENV_H))
        f = load_script_font(script_font, 150)
        dl = ImageDraw.Draw(loc)
        dl.text((ew / 2 + 4, 0.27 * ENV_H + 5), "Lộc", font=f, fill=(60, 0, 0, 200), anchor="mm")
        loc = loc.filter(ImageFilter.GaussianBlur(4))
        ImageDraw.Draw(loc).text((ew / 2, 0.27 * ENV_H), "Lộc", font=f, fill=GOLD, anchor="mm",
                                 stroke_width=2, stroke_fill=(150, 90, 10))
        env.alpha_composite(loc)
        self.env = env

        # Nắp bao: nửa elip phía trên của chính ảnh bao. Khi nắp mở, chỗ nắp cũ tô màu thân bao.
        fh = round(0.11 * ENV_H)
        mask = Image.new("L", (ew, fh), 0)
        ImageDraw.Draw(mask).ellipse((-4, -fh, ew + 4, fh), fill=255)
        flap = env.crop((0, 0, ew, fh))
        flap.putalpha(mask)
        ImageDraw.Draw(flap).arc((0, -fh, ew - 1, fh - 1), 0, 180, fill=(*GOLD, 255), width=3)
        self.flap = flap
        inner = Image.new("RGBA", (ew, fh), (110, 6, 12, 255))  # mặt trong nắp: đỏ sẫm
        inner.putalpha(mask)
        ImageDraw.Draw(inner).arc((0, -fh, ew - 1, fh - 1), 0, 180, fill=(*GOLD, 255), width=3)
        self.flap_inner = inner.transpose(Image.FLIP_TOP_BOTTOM)
        opened = env.copy()
        body = env.getpixel((ew // 2, fh + 40))
        opened.paste(Image.new("RGBA", (ew, fh), body), (0, 0), mask)
        ImageDraw.Draw(opened).line((2, 1, ew - 3, 1), fill=(*GOLD, 255), width=3)  # miệng bao
        self.env_open = opened

        # Nền phía sau bao: chính nền thiệp, làm mờ + tối để bao nổi bật
        dim = background.convert("RGB").filter(ImageFilter.GaussianBlur(14))
        self.backdrop = Image.blend(dim, Image.new("RGB", (W, H), (25, 0, 0)), 0.55).convert("RGBA")
        sw = round(W * CARD_SMALL)
        shadow = Image.new("RGBA", (sw + 80, round(H * CARD_SMALL) + 80), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle((40, 40, sw + 40, round(H * CARD_SMALL) + 40), 18,
                                                 fill=(0, 0, 0, 150))
        self.shadow = shadow.filter(ImageFilter.GaussianBlur(16))

    def done(self, t: float) -> bool:
        return t >= T_INTRO_OUT[1]

    def frame(self, card: Image.Image, t: float) -> Image.Image:
        rise, out = smooth(phase(t, T_INTRO_RISE)), smooth(phase(t, T_INTRO_OUT))
        scale = CARD_SMALL + (1 - CARD_SMALL) * out
        cy = CARD_START_Y + (CARD_UP_Y - CARD_START_Y) * rise
        cy += (H / 2 - cy) * out
        frame = self.backdrop.copy()
        draw_pop_bursts(frame, t)  # pháo hoa trên nền trời, phía sau bao và thiệp
        ex, ey = round(W / 2 - self.env.width / 2), ENV_TOP + round(envelope_drop(t))
        flap_p = smooth(phase(t, T_FLAP))
        open_h = round(-math.cos(math.pi * flap_p) * self.flap.height)  # >0: nắp đã lật lên
        if open_h > 0:  # nắp mở nằm phía sau thiệp
            frame.alpha_composite(self.flap_inner.resize((self.env.width, open_h)), (ex, ey - open_h))

        cw, ch = round(W * scale), round(H * scale)
        small = card.resize((cw, ch), Image.BILINEAR)
        if scale < 0.999:  # bo góc + viền vàng cho ra dáng tấm thiệp
            mask = Image.new("L", (cw, ch), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, ch - 1), round(18 * scale / CARD_SMALL), fill=255)
            small.putalpha(mask)
            ImageDraw.Draw(small).rounded_rectangle((1, 1, cw - 2, ch - 2), round(18 * scale / CARD_SMALL),
                                                    outline=(255, 214, 102, 255), width=3)
            sh = self.shadow.resize((cw + round(80 * scale / CARD_SMALL), ch + round(80 * scale / CARD_SMALL)))
            frame.alpha_composite(sh, (round(W / 2 - sh.width / 2), round(cy - sh.height / 2 + 10)))
        frame.alpha_composite(small, (round(W / 2 - cw / 2), round(cy - ch / 2)))

        if ey < H:
            frame.alpha_composite(self.env if flap_p == 0 else self.env_open, (ex, ey))
            if open_h < 0:  # nắp đang lật, còn úp trên thân bao
                frame.alpha_composite(self.flap.resize((self.env.width, -open_h)), (ex, ey))
        return frame


# ---------- Tiền cảnh ----------
MAI = (255, 204, 30)
MAI_DARK = (235, 150, 10)
BARK = (92, 52, 30)


def mai_flower(d: ImageDraw.ImageDraw, x: float, y: float, r: float, rng: random.Random) -> None:
    rot = rng.uniform(0, 6.28)
    for k in range(5):
        a = rot + k * 2 * math.pi / 5
        px, py = x + r * 0.62 * math.cos(a), y + r * 0.62 * math.sin(a)
        d.ellipse((px - r * 0.52, py - r * 0.52, px + r * 0.52, py + r * 0.52), fill=MAI, outline=MAI_DARK)
    d.ellipse((x - r * 0.28, y - r * 0.28, x + r * 0.28, y + r * 0.28), fill=(214, 90, 10))
    for k in range(6):
        a = rot + k * math.pi / 3
        d.line((x, y, x + r * 0.45 * math.cos(a), y + r * 0.45 * math.sin(a)), fill=(150, 50, 0), width=1)


def mai_branch(size: tuple[int, int], path: list[tuple[float, float]], seed: int) -> Image.Image:
    """Cành mai: thân chính theo `path`, vài nhánh phụ, hoa + nụ dọc cành."""
    rng = random.Random(seed)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spots: list[tuple[float, float]] = []

    def stroke(pts: list[tuple[float, float]], w0: float) -> None:
        for i in range(len(pts) - 1):
            w = max(2, round(w0 * (1 - i / len(pts))))
            d.line((pts[i], pts[i + 1]), fill=BARK, width=w)
            d.ellipse((pts[i + 1][0] - w / 2, pts[i + 1][1] - w / 2, pts[i + 1][0] + w / 2, pts[i + 1][1] + w / 2),
                      fill=BARK)
        spots.extend(pts[1:])

    stroke(path, 20)
    for i in range(1, len(path) - 1):
        x, y = path[i]
        nx, ny = path[i + 1]
        ang = math.atan2(ny - y, nx - x) + rng.choice([-1, 1]) * rng.uniform(0.6, 1.0)
        ln = rng.uniform(50, 95)
        twig = [(x, y), (x + ln * 0.5 * math.cos(ang), y + ln * 0.5 * math.sin(ang)),
                (x + ln * math.cos(ang + 0.2), y + ln * math.sin(ang + 0.2))]
        stroke(twig, 7)
    for x, y in spots:
        for _ in range(2):
            fx, fy = x + rng.uniform(-14, 14), y + rng.uniform(-14, 14)
            if rng.random() < 0.7:
                mai_flower(d, fx, fy, rng.uniform(13, 21), rng)
            else:
                d.ellipse((fx - 5, fy - 6, fx + 5, fy + 6), fill=(120, 170, 60))  # nụ xanh
    return img.filter(ImageFilter.GaussianBlur(1.1))  # hơi nhòe: cảm giác gần ống kính


def lantern_img(scale: float) -> Image.Image:
    w, h = round(110 * scale), round(230 * scale)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w / 2
    d.line((cx, 0, cx, 40 * scale), fill=(200, 160, 60), width=3)
    d.rectangle((cx - 22 * scale, 40 * scale, cx + 22 * scale, 52 * scale), fill=(214, 160, 40))
    d.ellipse((cx - 50 * scale, 50 * scale, cx + 50 * scale, 160 * scale), fill=(206, 22, 30))
    for k in (-30, 0, 30):
        d.arc((cx - (50 - abs(k) / 2) * scale + k * scale * 0.6, 50 * scale,
               cx + (50 - abs(k) / 2) * scale + k * scale * 0.6, 160 * scale), 270, 90, fill=(150, 8, 16), width=2)
    d.ellipse((cx - 26 * scale, 78 * scale, cx + 10 * scale, 112 * scale), fill=(255, 90, 70, 120))  # ánh sáng
    d.rectangle((cx - 22 * scale, 158 * scale, cx + 22 * scale, 170 * scale), fill=(214, 160, 40))
    for k in range(-4, 5):
        x = cx + k * 4 * scale
        d.line((x, 170 * scale, x, 225 * scale), fill=(240, 190, 60), width=2)
    return img.filter(ImageFilter.GaussianBlur(0.6))


class Foreground:
    """Lớp tiền cảnh có kênh alpha: cành mai đung đưa ở góc, đèn lồng lắc, cánh mai bay qua."""

    def __init__(self, lanterns: bool = True) -> None:
        # (ảnh, vị trí dán, tâm xoay trong ảnh, biên độ độ, tần số, pha)
        tl = mai_branch((400, 300), [(-10, 30), (80, 70), (170, 100), (260, 150), (350, 200)], 3)
        br = mai_branch((460, 330), [(470, 310), (380, 250), (290, 200), (200, 150), (110, 110), (40, 60)], 8)
        bl = mai_branch((270, 250), [(-10, 240), (70, 190), (140, 140), (220, 70)], 12)
        self.parts = [
            (tl, (0, 0), (0, 30), 1.4, 0.9, 0.0),
            (br, (W - 460, H - 330), (460, 310), 1.2, 0.8, 1.3),
            (bl, (0, H - 250), (0, 240), 1.6, 1.0, 2.1),
        ]
        if lanterns:
            self.parts += [(lantern_img(0.78), (W - 130, -8), (43, 0), 5.0, 1.5, 0.4),
                           (lantern_img(0.6), (W - 215, -8), (33, 0), 6.0, 1.7, 1.9)]
        rng = random.Random(21)
        self.petals = [(rng.uniform(0, W), rng.uniform(-H, H), rng.uniform(45, 85), rng.uniform(6, 10),
                        rng.uniform(0, 6.28), rng.uniform(20, 45)) for _ in range(12)]

    def frame(self, t: float) -> Image.Image:
        img = transparent()
        for part, pos, pivot, amp, freq, ph in self.parts:
            ang = amp * math.sin(freq * t + ph)
            img.alpha_composite(part.rotate(ang, Image.BICUBIC, center=pivot), pos)
        petals = transparent()
        d = ImageDraw.Draw(petals)
        for x0, y0, v, r, ph, sway in self.petals:
            y = (y0 + v * t) % (H + 80) - 40
            x = x0 + sway * math.sin(ph + t * 1.3)
            flip = abs(math.sin(ph + t * 2.2))
            d.ellipse((x - r, y - r * (0.3 + 0.7 * flip), x + r, y + r * (0.3 + 0.7 * flip)), fill=(*MAI, 215))
        img.alpha_composite(petals.filter(ImageFilter.GaussianBlur(1.6)))
        return img
