"""Hằng số và hàm dùng chung cho make_base.py, render_batch.py, validate.py.

Mọi mốc thời gian / kích thước / vị trí chỉ được định nghĩa ở đây.
"""
from __future__ import annotations

import platform
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# ---- Định dạng video ----
W, H = 720, 1280
FPS = 30
DURATION = 15.0

# ---- Mốc thời gian (giây) ----
T_NAME = (0.0, 3.2)    # tên to giữa màn hình, hiện từ khung đầu (ảnh xem trước Zalo)
T_VOICE = 0.6          # giọng đọc câu chào "Chúc mừng năm mới, chị Lan!" bắt đầu
T_WISH = (3.4, 12.2)   # "Gửi chị Lan," + lời chúc (giọng đọc từng dòng)
T_WISH_VOICE = 3.9     # giọng đọc dòng lời chúc đầu tiên bắt đầu
WISH_GAP = 0.25        # nghỉ giữa hai dòng lời chúc được đọc
MAX_WISH_TEMPO = 1.25  # lời chúc đọc dài hơn khung → tăng tốc tối đa 1.25 lần, quá thì cảnh báo
T_SIGN = (12.4, 15.0)  # chữ ký
MAX_VOICE_SEC = 2.8    # câu chào dài hơn sẽ bị cắt + cảnh báo

# Mở đầu "rút thiệp từ bao lì xì" (mẫu có "intro": "lixi"). Bao KHÔNG in tên người nhận
# (bao thật in lời cầu chúc "Lộc"); tên là cao trào, hiện trên thiệp khi thiệp đã mở.
#   0 → T_CAPTION[1]: dòng nhỏ "Một phong lộc xuân gửi riêng / cô Ngọc Hương" phía trên bao
#                     (khung đầu vẫn có tên → ảnh xem trước Zalo cá nhân hóa)
#   T_FLAP: nắp bao lật mở · T_INTRO_RISE: thiệp rút lên · T_INTRO_OUT: bao rơi, thiệp phóng to
#   T_REVEAL: tên viết tay hiện trên thiệp + vệt nhũ vàng quét qua, giọng chào đọc tên cùng lúc
T_CAPTION = (0.0, 0.9)
T_FLAP = (0.45, 0.8)
T_POPS = (0.45, 0.72, 0.99)   # "bụp bụp bụp": 3 chùm pháo hoa nhỏ nở trên màn hình + tiếng, cùng mốc
T_INTRO_RISE = (0.75, 1.6)
T_INTRO_OUT = (1.6, 2.3)
T_REVEAL = 2.1
SWEEP_SEC = 0.7        # vệt nhũ vàng quét qua tên
ENV_H = 820            # chiều cao bao lì xì trên khung 720×1280
ENV_TOP = 480
INTRO_DROP = H - ENV_TOP + 60  # quãng bao rơi xuống (px)
CAPTION_Y = 380        # dòng nhỏ phía trên bao
CARD_NAME_Y = 600      # tên trên thiệp (cộng content_y_shift của mẫu); "Thân gửi" phía trên


@dataclass(frozen=True)
class Timeline:
    """Mốc thời gian của một video; mẫu lì xì dùng LIXI, các mẫu khác dùng CLASSIC."""
    name: tuple[float, float]       # tên to
    voice: float                    # câu chào bắt đầu
    wish: tuple[float, float]       # khối lời chúc hiện
    wish_voice: float               # giọng đọc dòng lời chúc đầu tiên
    caption: tuple[float, float] | None = None


CLASSIC = Timeline(T_NAME, T_VOICE, T_WISH, T_WISH_VOICE)
LIXI = Timeline(name=(T_REVEAL, T_WISH[1]), voice=T_REVEAL + 0.1, wish=(T_REVEAL + 0.6, T_WISH[1]),
                wish_voice=3.6, caption=T_CAPTION)  # wish_voice: sớm nhất; thực tế nối sau câu mở

# ---- Vị trí chữ ----
NAME_Y = 700           # tâm dòng tên to
GREETING_Y = 670       # dòng "Gửi …,"
SIDE_MARGIN = 40
NAME_WRAP_AT = 22      # tên dài hơn → xuống 2 dòng

# ---- Dữ liệu đầu vào ----
XUNG_HO = ("chị", "anh", "cô", "chú", "bác", "em", "ông", "bà", "bạn", "dì", "dượng", "thím", "mợ")
REQUIRED_COLUMNS = ("xung_ho", "ten")
OPTIONAL_COLUMNS = ("nhom", "audio", "doc_la")
MAX_NAME_LEN = 30
MAX_WISH_LEN = 40
WISH_LINES = (3, 5)
WISH_PLACEHOLDER = "{xung_ho}"
# Tên cột gợi ý dữ liệu nhạy cảm → không đọc, báo lỗi
SENSITIVE_COLUMN_RE = re.compile(
    r"(sdt|so_?dt|phone|dien_?thoai|mobile|zalo|e_?mail|mail|dia_?chi|address|cccd|cmnd)",
    re.IGNORECASE,
)

# Font mặc định theo hệ điều hành (ưu tiên config.json → fonts)
# Font viết tay cho tên trên thiệp (mẫu lì xì). Snell Roundhand là font hệ thống macOS;
# máy khác hoặc khi bán: đặt "fonts.script" trong config.json (vd. Dancing Script, giấy phép OFL).
SCRIPT_FONTS = [("/System/Library/Fonts/Supplemental/SnellRoundhand.ttc", 2)]

DEFAULT_FONTS = {
    "Linux": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "Darwin": [
        "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
    ],
    "Windows": [
        "C:/Windows/Fonts/timesbd.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ],
}


# ---- Chuẩn hóa chuỗi ----
def clean_text(value) -> str:
    """NFC + bỏ khoảng trắng thừa. File Excel từ macOS hay ở dạng NFD → dấu lệch."""
    if value is None:
        return ""
    s = unicodedata.normalize("NFC", str(value))
    return re.sub(r"\s+", " ", s).strip()


def strip_accents(s: str) -> str:
    """'Ngọc Hương' → 'Ngoc Huong', 'Đức' → 'Duc'."""
    s = clean_text(s).replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def title_word(w: str) -> str:
    return w[:1].upper() + w[1:].lower()


def title_name(ten: str) -> str:
    """'ngọc  HƯƠNG' → 'Ngọc Hương'."""
    return " ".join(title_word(w) for w in clean_text(ten).split(" ") if w)


def normalize_xung_ho(xung_ho: str) -> str:
    return clean_text(xung_ho).lower()


def display_name(xung_ho: str, ten: str) -> str:
    """Tên to giữa màn hình: 'Chị Lan'."""
    return f"{title_word(normalize_xung_ho(xung_ho))} {title_name(ten)}"


def greeting_line(xung_ho: str, ten: str) -> str:
    """'Gửi chị Lan,'."""
    return f"Gửi {normalize_xung_ho(xung_ho)} {title_name(ten)},"


def voice_text(xung_ho: str, ten: str, doc_la: str = "") -> str:
    """Câu cho TTS; doc_la (nếu có) thay cho tên khi TTS đọc sai."""
    spoken = clean_text(doc_la) or title_name(ten)
    return f"Chúc mừng năm mới {normalize_xung_ho(xung_ho)} {spoken}"


def render_wish(line: str, xung_ho: str) -> str:
    """Thay {xung_ho}; viết hoa nếu biến đứng đầu dòng."""
    line = clean_text(line)
    xh = normalize_xung_ho(xung_ho)
    if line.startswith(WISH_PLACEHOLDER):
        line = title_word(xh) + line[len(WISH_PLACEHOLDER):]
    return line.replace(WISH_PLACEHOLDER, xh)


def unknown_placeholders(line: str) -> list[str]:
    return [p for p in re.findall(r"\{[^}]*\}", line) if p != WISH_PLACEHOLDER]


# ---- Bố cục tên ----
def font_size_for(text: str) -> int:
    n = len(text)
    if n <= 12:
        return 88
    if n <= 18:
        return 70
    return 56


def name_lines(full: str) -> list[str]:
    """Tách tên > NAME_WRAP_AT ký tự thành 2 dòng cân nhất."""
    full = clean_text(full)
    words = full.split(" ")
    if len(full) <= NAME_WRAP_AT or len(words) < 2:
        return [full]
    best = min(
        range(1, len(words)),
        key=lambda i: max(len(" ".join(words[:i])), len(" ".join(words[i:]))),
    )
    return [" ".join(words[:best]), " ".join(words[best:])]


def name_layout(xung_ho: str, ten: str) -> tuple[list[str], int]:
    """Trả về (các dòng, cỡ chữ) cho tên to."""
    lines = name_lines(display_name(xung_ho, ten))
    return lines, font_size_for(max(lines, key=len))


# ---- File ----
def output_filename(stt: int, xung_ho: str, ten: str) -> str:
    """'003_co_Ngoc_Huong.mp4'."""
    xh = strip_accents(normalize_xung_ho(xung_ho))
    name = strip_accents(title_name(ten))
    name = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
    return f"{stt:03d}_{xh}_{name}.mp4"


def find_font(configured: str | None = None) -> str | None:
    """Font từ config nếu tồn tại, không thì font mặc định đầu tiên tìm thấy."""
    if configured and Path(configured).is_file():
        return configured
    for f in DEFAULT_FONTS.get(platform.system(), []):
        if Path(f).is_file():
            return f
    return None
