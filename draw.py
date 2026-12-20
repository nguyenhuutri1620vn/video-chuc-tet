"""Vẽ chữ/hình bằng Pillow cho make_base.py và render_batch.py.

ffmpeg Homebrew bản 8 không còn kèm `drawtext` (không có freetype), nên chữ được vẽ
thành PNG trong suốt rồi `overlay` lên video nền. Vẫn đúng nguyên tắc: nền dựng một lần,
mỗi người nhận chỉ thêm vài lớp chữ.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from common import H, SCRIPT_FONTS, SIDE_MARGIN, W, find_font

ROOT = Path(__file__).resolve().parent
GOLD = (255, 214, 102)
CREAM = (255, 244, 214)
DARK = (60, 0, 0)

RGB = tuple[int, ...]


@dataclass(frozen=True)
class Theme:
    """Màu và nền của một mẫu (templates/<id>/template.json)."""
    id: str = "do_truyen_thong"
    name: str = "Đỏ truyền thống (tự vẽ)"
    background: str = "draw:red"        # "draw:red" | "draw:fireworks" | đường dẫn ảnh
    title: RGB = GOLD
    text: RGB = CREAM
    accent: RGB = GOLD                   # tên to, "Gửi …,", tên người gửi
    stroke: RGB = DARK                   # viền chữ
    glow: RGB = (0, 0, 0, 170)           # quầng sau chữ
    badge_fill: RGB = (150, 10, 20)      # vòng tròn chữ viết tắt
    badge_text: RGB = GOLD
    sparkle: RGB = (255, 222, 120)
    frame: bool = True                   # khung viền vàng tự vẽ
    title_y: int = 250
    content_y_shift: int = 0             # dời khối "Gửi …," + lời chúc lên/xuống khi nền có hình ở dưới
    intro: str = ""                      # "" | "lixi": thiệp rút ra từ bao lì xì
    foreground: str = ""                 # "" | "draw:mai" | "draw:mai+lantern": cành mai (+ đèn lồng), cánh hoa bay trước chữ


def load_theme(template_id: str | None) -> Theme:
    tid = template_id or "do_truyen_thong"
    path = ROOT / "templates" / tid / "template.json"
    if not path.is_file():
        if tid == "do_truyen_thong":
            return Theme()
        raise SystemExit(f"Không thấy mẫu {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("source", None)
    data.pop("license", None)
    for k, v in data.items():
        if isinstance(v, list):
            data[k] = tuple(v)
    if not data.get("background", "").startswith("draw:"):
        data["background"] = str(path.parent / data["background"])
    return Theme(id=tid, **data)


ENVELOPE = ROOT / "templates" / "_assets" / "lixi_envelope.png"


def load_font(path: str | None, size: int) -> ImageFont.FreeTypeFont:
    font = find_font(path)
    if not font:
        raise SystemExit("Không tìm thấy font có dấu tiếng Việt; đặt 'fonts.main' trong config.json")
    return ImageFont.truetype(font, size)


def load_script_font(path: str | None, size: int) -> ImageFont.FreeTypeFont:
    """Font viết tay cho tên trên thiệp; không có thì dùng font chính."""
    if path and Path(path).is_file():
        return ImageFont.truetype(path, size)
    for f, index in SCRIPT_FONTS:
        if Path(f).is_file():
            return ImageFont.truetype(f, size, index=index)
    return load_font(None, size)


def fit_script(text: str, path: str | None, size: int, max_w: int = W - 2 * SIDE_MARGIN):
    while size > 24 and load_script_font(path, size).getlength(text) > max_w:
        size -= 3
    return load_script_font(path, size)


def fit_font(text: str, path: str | None, size: int, max_w: int = W - 2 * SIDE_MARGIN):
    """Giảm cỡ chữ đến khi dòng vừa chiều ngang màn hình."""
    while size > 20:
        f = load_font(path, size)
        if f.getlength(text) <= max_w:
            return f
        size -= 2
    return load_font(path, size)


def transparent() -> Image.Image:
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def draw_lines(
    img: Image.Image,
    lines: list[tuple[str, ImageFont.FreeTypeFont, RGB]],
    center_y: int,
    gap: int = 14,
    theme: Theme = Theme(),
) -> None:
    """Vẽ các dòng căn giữa quanh center_y, có viền + quầng mờ để đọc rõ trên mọi nền."""
    heights = [font.getbbox(text)[3] - font.getbbox(text)[1] for text, font, _ in lines]
    total = sum(heights) + gap * (len(lines) - 1)
    y = center_y - total // 2

    glow = transparent()
    gd = ImageDraw.Draw(glow)
    sharp = ImageDraw.Draw(img)
    positions = []
    for (text, font, color), h in zip(lines, heights):
        positions.append((W // 2, y, text, font, color))
        gd.text((W // 2, y), text, font=font, fill=theme.glow, anchor="mt",
                stroke_width=10, stroke_fill=theme.glow)
        y += h + gap
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(9)))
    for x, y, text, font, color in positions:
        sw = max(2, font.size // 22)
        sharp.text((x, y), text, font=font, fill=color, anchor="mt",
                   stroke_width=sw, stroke_fill=theme.stroke)


def save(img: Image.Image, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path
