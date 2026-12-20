"""Dựng video nền (base.mp4) một lần cho mỗi đơn, từ config.json.

Nền chứa: hình nền theo mẫu (`template` trong config), tiêu đề, kim tuyến/pháo hoa chuyển động,
chữ ký (hiện ở T_SIGN), cảnh mở đầu rút thiệp từ bao lì xì (mẫu có "intro": "lixi").
Mẫu có "foreground" còn xuất thêm base_fg.mov (tiền cảnh có alpha) cạnh base.mp4.
Tên và lời chúc được render_batch.py overlay theo từng người, nằm giữa nền và tiền cảnh.

    python make_base.py --config config.json --out base.mp4
    python make_base.py --config config.json --bg canva_bg.mp4 --out base.mp4   # nền video Canva
    python make_base.py --list-templates
"""
from __future__ import annotations

import argparse
import colorsys
import json
import math
import random
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from common import DURATION, FPS, H, T_SIGN, W, clean_text
from draw import GOLD, ROOT, Theme, draw_lines, fit_font, load_font, load_theme, transparent
from scene import Foreground, Intro, foreground_path

FADE = 0.4
MIDDLE = (H // 3, 2 * H // 3)  # vùng dành cho tên/lời chúc: không đặt trang trí đậm


# ---------- Nền tự vẽ ----------
def vertical_gradient(top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    col = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / (H - 1)
        col.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return col.resize((W, H)).convert("RGBA")


def red_bg() -> Image.Image:
    """Nền đỏ truyền thống: đỏ tươi ở giữa, đỏ thẫm ở rìa."""
    small = Image.new("RGB", (W // 8, H // 8))
    px = small.load()
    cx, cy = small.width / 2, small.height * 0.45
    rmax = math.hypot(cx, small.height)
    for y in range(small.height):
        for x in range(small.width):
            t = min(1.0, math.hypot(x - cx, y - cy) / rmax * 1.6)
            px[x, y] = (int(200 - 110 * t), int(22 - 14 * t), int(28 - 18 * t))
    return small.resize((W, H), Image.BICUBIC).convert("RGBA")


def lantern(d: ImageDraw.ImageDraw, x: int, top: int, scale: float) -> None:
    s = scale
    d.line([(x, 0), (x, top)], fill=GOLD, width=3)
    body = (x - 46 * s, top + 14 * s, x + 46 * s, top + 104 * s)
    d.rectangle((x - 24 * s, top, x + 24 * s, top + 16 * s), fill=GOLD)
    d.ellipse(body, fill=(214, 30, 36), outline=GOLD, width=4)
    for k in (-24, 0, 24):
        d.arc((x + (k - 14) * s, body[1], x + (k + 14) * s, body[3]), 90, 270, fill=(170, 10, 20), width=2)
    d.rectangle((x - 24 * s, body[3] - 2, x + 24 * s, body[3] + 14 * s), fill=GOLD)
    for k in range(-3, 4):
        d.line([(x + k * 6 * s, body[3] + 14 * s), (x + k * 6 * s, body[3] + 54 * s)], fill=GOLD, width=2)


def blossom(d: ImageDraw.ImageDraw, x: float, y: float, r: float) -> None:
    for i in range(5):
        a = i * 2 * math.pi / 5 - math.pi / 2
        px, py = x + r * math.cos(a), y + r * math.sin(a)
        d.ellipse((px - r * 0.7, py - r * 0.7, px + r * 0.7, py + r * 0.7), fill=(255, 196, 40))
    d.ellipse((x - r * 0.45, y - r * 0.45, x + r * 0.45, y + r * 0.45), fill=(214, 90, 0))


def branch(d: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int], rng: random.Random) -> None:
    (x0, y0), (x1, y1) = start, end
    pts = [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + 30 * math.sin(t * 3)) for t in [i / 12 for i in range(13)]]
    d.line(pts, fill=(70, 30, 20), width=9, joint="curve")
    for i, (px, py) in enumerate(pts[2:], 2):
        if i % 2 == 0:
            blossom(d, px + rng.randint(-24, 24), py + rng.randint(-30, 10), rng.randint(14, 22))


def red_decor(img: Image.Image) -> None:
    deco = transparent()
    dd = ImageDraw.Draw(deco)
    lantern(dd, 92, 40, 1.0)
    lantern(dd, W - 92, 40, 1.0)
    rng = random.Random(7)
    branch(dd, (-10, H - 120), (300, MIDDLE[1] + 250), rng)
    branch(dd, (W + 10, H - 60), (W - 280, MIDDLE[1] + 280), rng)
    img.alpha_composite(deco)


def night_bg() -> Image.Image:
    """Bầu trời đêm giao thừa: xanh đậm → tím, sao, đường chân trời thành phố."""
    img = vertical_gradient((8, 10, 40), (52, 18, 70))
    stars = transparent()
    d = ImageDraw.Draw(stars)
    rng = random.Random(3)
    for _ in range(140):
        x, y, r = rng.uniform(0, W), rng.uniform(0, H * 0.8), rng.uniform(0.6, 1.8)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rng.randint(60, 200)))
    x = 0
    while x < W:
        w, h = rng.randint(30, 80), rng.randint(60, 220)
        d.rectangle((x, H - h, x + w, H), fill=(14, 8, 30, 255))
        for wy in range(H - h + 12, H - 8, 18):
            for wx in range(x + 6, x + w - 6, 14):
                if rng.random() < 0.35:
                    d.rectangle((wx, wy, wx + 5, wy + 7), fill=(255, 210, 120, 200))
        x += w + rng.randint(0, 6)
    img.alpha_composite(stars)
    return img


Firework = tuple[float, float, float, tuple[int, int, int], int]


def fireworks_plan(rng: random.Random) -> list[Firework]:
    """(thời điểm nổ, x, y, màu, số tia). Nổ ở phần trên và hai bên, tránh vùng giữa."""
    plan: list[Firework] = []
    t = 0.0
    while t < DURATION:
        if rng.random() < 0.5:
            # phía trên: chỉ hai bên tiêu đề (tiêu đề ở giữa, y≈170–330)
            x = rng.choice([rng.uniform(70, 190), rng.uniform(W - 190, W - 70)])
            y = rng.uniform(80, MIDDLE[0] - 40)
        else:
            x = rng.choice([rng.uniform(60, 170), rng.uniform(W - 170, W - 60)])
            y = rng.uniform(MIDDLE[1] + 60, H - 260)
        hue = rng.choice([0.0, 0.08, 0.13, 0.55, 0.83, 0.95])
        color = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(hue, 0.65, 1.0))
        plan.append((t, x, y, color, rng.randint(34, 52)))
        t += rng.uniform(0.3, 0.6)
    return plan


def draw_fireworks(t: float, plan: list[Firework], layer: Image.Image) -> None:
    d = ImageDraw.Draw(layer)
    life = 1.6
    for t0, x, y, color, n in plan:
        rad = 110 + (n - 34) * 3
        age = t - t0
        if not 0 <= age <= life:
            continue
        p = age / life
        radius = rad * (1 - (1 - p) ** 3)
        alpha = int(255 * (1 - p) ** 1.5)
        for k in range(n):
            a = 2 * math.pi * k / n
            px, py = x + radius * math.cos(a), y + radius * math.sin(a) + 40 * p * p
            r = 4.5 * (1 - p) + 1.5
            d.ellipse((px - r, py - r, px + r, py + r), fill=(*color, alpha))
            tx, ty = x + radius * 0.75 * math.cos(a), y + radius * 0.75 * math.sin(a) + 30 * p * p
            d.line([(tx, ty), (px, py)], fill=(*color, alpha // 3), width=2)


# ---------- Lớp tĩnh + chữ ký ----------
def background_image(theme: Theme, has_video_bg: bool) -> Image.Image:
    if has_video_bg:
        return transparent()
    if theme.background == "draw:red":
        return red_bg()
    if theme.background == "draw:fireworks":
        return night_bg()
    return ImageOps.fit(Image.open(theme.background).convert("RGBA"), (W, H), Image.LANCZOS)


def static_layer(cfg: dict, theme: Theme, font_path: str | None, has_video_bg: bool) -> Image.Image:
    img = background_image(theme, has_video_bg)
    d = ImageDraw.Draw(img)
    if theme.frame:
        d.rectangle((18, 18, W - 18, H - 18), outline=GOLD, width=4)
        d.rectangle((30, 30, W - 30, H - 30), outline=(255, 214, 102, 140), width=1)
    if theme.background == "draw:red" and not has_video_bg:
        red_decor(img)

    title_font = fit_font("CHÚC MỪNG", font_path, 64, W - 300)
    sub = clean_text(cfg.get("subtitle") or "Xuân Đinh Mùi 2027")
    draw_lines(img, [("CHÚC MỪNG", title_font, theme.title), ("NĂM MỚI", title_font, theme.title),
                     (sub, load_font(font_path, 36), theme.text)],
               center_y=theme.title_y, gap=18, theme=theme)
    return img


def signature_layer(cfg: dict, theme: Theme, font_path: str | None, base_dir: Path) -> Image.Image:
    """Ảnh/initials + "Thân chúc," + tên, chức danh, SĐT người gửi."""
    img = transparent()
    cy, r = 600, 92
    photo = clean_text(cfg.get("photo"))
    d = ImageDraw.Draw(img)
    if photo and (base_dir / photo).is_file():
        p = ImageOps.fit(Image.open(base_dir / photo).convert("RGBA"), (2 * r, 2 * r))
        mask = Image.new("L", (2 * r, 2 * r))
        ImageDraw.Draw(mask).ellipse((0, 0, 2 * r, 2 * r), fill=255)
        img.paste(p, (W // 2 - r, cy - r), mask)
    else:
        d.ellipse((W // 2 - r, cy - r, W // 2 + r, cy + r), fill=theme.badge_fill, outline=theme.accent, width=5)
        initials = clean_text(cfg.get("initials")) or "".join(
            w[0] for w in clean_text(cfg["sender_name"]).split()[-2:])
        d.text((W // 2, cy), initials.upper(), font=load_font(font_path, 76), fill=theme.badge_text, anchor="mm")
    d.ellipse((W // 2 - r - 6, cy - r - 6, W // 2 + r + 6, cy + r + 6), outline=theme.accent, width=3)

    name = clean_text(cfg["sender_name"])
    lines = [("Thân chúc,", load_font(font_path, 40), theme.text),
             (name, fit_font(name, font_path, 58), theme.accent)]
    for key in ("sender_role", "sender_phone"):
        v = clean_text(cfg.get(key))
        if v:
            lines.append((v, fit_font(v, font_path, 36), theme.text))
    draw_lines(img, lines, center_y=cy + r + 40 + 28 * len(lines), gap=16, theme=theme)
    return img


def sparkles(rng: random.Random, n: int = 40) -> list[tuple[float, float, float, float, float]]:
    """Kim tuyến rơi chậm: (x, y0, tốc độ, bán kính, pha nhấp nháy)."""
    return [(rng.uniform(40, W - 40), rng.uniform(0, H), rng.uniform(25, 60),
             rng.uniform(1.8, 4.2), rng.uniform(0, 6.28)) for _ in range(n)]


def render(cfg: dict, base_dir: Path, out: Path, bg: Path | None) -> None:
    theme = load_theme(cfg.get("template"))
    font_path = (cfg.get("fonts") or {}).get("main")
    static = static_layer(cfg, theme, font_path, bg is not None)
    sign = signature_layer(cfg, theme, font_path, base_dir)
    parts = sparkles(random.Random(11))
    fw = fireworks_plan(random.Random(5)) if theme.background == "draw:fireworks" else []
    n_frames = int(DURATION * FPS)
    intro = (Intro(background_image(theme, False), (cfg.get("fonts") or {}).get("script"))
             if theme.intro == "lixi" and not bg else None)
    fg = Foreground(lanterns=theme.foreground == "draw:mai+lantern") if theme.foreground.startswith("draw:mai") else None
    fg_out = foreground_path(out)
    fg_proc = None
    if fg:  # tiền cảnh: video riêng có alpha, render_batch đặt lên trên chữ từng người
        fg_proc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-t", str(DURATION), "-c:v", "qtrle", "-pix_fmt", "argb", str(fg_out)],
            stdin=subprocess.PIPE)
    elif fg_out.exists():
        fg_out.unlink()

    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    if bg:
        cmd += ["-stream_loop", "-1", "-i", str(bg)]
    cmd += ["-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if bg:  # nền Canva bên dưới, lớp vẽ (khung, tiêu đề, kim tuyến, chữ ký) phía trên
        cmd += ["-filter_complex",
                f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}[b];"
                "[b][1:v]overlay=format=auto[v]", "-map", "[v]"]
    cmd += ["-t", str(DURATION), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]

    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin
    for i in range(n_frames):
        t = i / FPS
        frame = static.copy()
        fx = transparent()
        gd = ImageDraw.Draw(fx)
        if fw:
            draw_fireworks(t, fw, fx)
        for x, y0, v, r, ph in parts:
            y = (y0 + v * t) % H
            if MIDDLE[0] - 20 < y < MIDDLE[1] + 20 and abs(x - W / 2) < 260:
                continue  # không đè vùng tên
            a = int(150 + 100 * math.sin(ph + t * 4))
            gd.ellipse((x - r, y - r, x + r, y + r), fill=(*theme.sparkle[:3], a))
        frame.alpha_composite(fx.filter(ImageFilter.GaussianBlur(0.8)))
        if t >= T_SIGN[0]:
            alpha = min(1.0, (t - T_SIGN[0]) / FADE)
            frame.alpha_composite(sign if alpha >= 1 else Image.blend(transparent(), sign, alpha))
        if intro and not intro.done(t):
            frame = intro.frame(frame, t)
        proc.stdin.write(frame.tobytes())
        if fg_proc and fg_proc.stdin:
            fg_proc.stdin.write(fg.frame(t).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg lỗi khi dựng nền")
    if fg_proc and fg_proc.stdin:
        fg_proc.stdin.close()
        if fg_proc.wait() != 0:
            raise SystemExit("ffmpeg lỗi khi dựng tiền cảnh")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path)
    ap.add_argument("--out", default=Path("base.mp4"), type=Path)
    ap.add_argument("--bg", type=Path, help="video nền Canva 9:16, không chữ")
    ap.add_argument("--template", help="ghi đè 'template' trong config")
    ap.add_argument("--list-templates", action="store_true")
    a = ap.parse_args()
    if a.list_templates:
        print(f"{'do_truyen_thong':<16} {Theme().name}")
        for p in sorted((ROOT / "templates").glob("*/template.json")):
            print(f"{p.parent.name:<16} {load_theme(p.parent.name).name}")
        return
    if not a.config:
        ap.error("cần --config")
    cfg = json.loads(a.config.read_text(encoding="utf-8"))
    if a.template:
        cfg["template"] = a.template
    render(cfg, a.config.parent, a.out, a.bg)
    print(f"Đã dựng nền: {a.out}" + (f" + tiền cảnh {foreground_path(a.out)}" if foreground_path(a.out).exists() else ""))


if __name__ == "__main__":
    main()
