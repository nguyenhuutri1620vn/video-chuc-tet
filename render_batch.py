"""Render video cho từng người nhận: overlay tên + lời chúc lên base.mp4, ghép giọng đọc.

    python render_batch.py --base base.mp4 --list danh_sach.csv --config config.json --out out --workers 4
    python render_batch.py ... --voice-dir jobs/x/audio   # giọng ghép: tên + câu mở + lời chúc (make_voice_batch.py)
    python render_batch.py ... --preview 3                # chỉ 3 dòng đầu, để khách duyệt

Không có --voice-dir: dùng cột `audio` (chỉ câu chào), không có thì video im lặng.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

from PIL import Image

from common import (
    CAPTION_Y, CARD_NAME_Y, CLASSIC, DURATION, GREETING_Y, LIXI, MAX_VOICE_SEC, MAX_WISH_TEMPO,
    NAME_Y, SWEEP_SEC, T_POPS, W, WISH_GAP, Timeline, clean_text, display_name, greeting_line, name_layout,
    normalize_xung_ho, output_filename, render_wish, title_name,
)
from draw import (
    CREAM, DARK, GOLD, Theme, draw_lines, fit_font, fit_script, load_font, load_theme, save, transparent,
)
from scene import foreground_path

FADE = 0.4
DEFAULT_MUSIC = Path(__file__).resolve().parent / "templates/_assets/nhac_tet.mp3"  # tools/make_music.py
DEFAULT_SFX = DEFAULT_MUSIC.with_name("sfx_phao_hoa.mp3")  # tools/make_sfx.py
SFX_BURST_AT = 0.35    # = tools/make_sfx.py BURST_AT: giây từ đầu file tới tiếng nổ
SFX_DB = 0.0          # tiếng nổ nghe rõ trên nền nhạc (đỉnh ≈ giọng đọc), vẫn ngắn và mềm
# Ép nhạc khi có giọng (ducking) vừa phải: nhạc còn thấp hơn giọng ~10 dB, vẫn nghe rõ không khí
DUCK_THRESHOLD = 0.1
DUCK_RATIO = 2.5
MUSIC_DB = -4.0        # nhạc nền (-18 LUFS) hạ thêm 5 dB; khi có giọng (-16 LUFS) còn bị ép nhỏ thêm (ducking)
WISH_STEP = 0.5        # không có giọng: mỗi dòng lời chúc hiện sau dòng trước 0.5s
WISH_FIRST_Y = 760
WISH_LINE_GAP = 66


@dataclass
class Layer:
    """Một lớp chữ overlay: PNG (hoặc chuỗi PNG khi `frames` > 0) hiện trong [start, end]."""
    path: Path
    start: float
    end: float
    fade_in: bool = True
    fade_out: bool = True
    frames: int = 0        # >0: chuỗi ảnh path % i (vệt nhũ vàng), chạy một lần từ start


def timeline_for(theme: Theme) -> Timeline:
    return LIXI if theme.intro == "lixi" else CLASSIC


@dataclass
class Voice:
    """Giọng cho một người: đoạn tên + câu mở + từng dòng lời chúc (đã xếp lịch)."""
    greeting: Path | None = None                 # đoạn tên "Gửi anh Đức," (hoặc cột audio cũ)
    opening: tuple[Path, float] | None = None    # câu mở dùng chung "Chúc mừng năm mới!"
    wishes: list[tuple[Path, float]] = field(default_factory=list)  # (file, thời điểm bắt đầu)
    tempo: float = 1.0
    warn: str = ""


def read_list(path: Path) -> list[dict[str, str]]:
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook  # chỉ import khi cần
        ws = load_workbook(path, read_only=True, data_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        head = [clean_text(h).lower() for h in rows[0]]
        return [{h: clean_text(v) for h, v in zip(head, r)} for r in rows[1:] if any(r)]
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [{k.strip().lower(): clean_text(v) for k, v in r.items()} for r in csv.DictReader(f)]


def probe_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def schedule_wishes(durations: list[float], tl: Timeline = CLASSIC,
                    after: float = 0.0) -> tuple[list[float], float]:
    """Thời điểm bắt đầu từng dòng lời chúc (không sớm hơn `after`) và hệ số tăng tốc để vừa khung."""
    first = max(tl.wish_voice, after)
    window = tl.wish[1] - 0.2 - first
    gaps = WISH_GAP * (len(durations) - 1)  # khoảng nghỉ không bị tăng tốc
    tempo = max(1.0, sum(durations) / (window - gaps))
    starts, t = [], first
    for d in durations:
        starts.append(round(t, 3))
        t += d / tempo + WISH_GAP
    return starts, tempo


def voice_for(row: dict[str, str], manifest: dict | None, voice_dir: Path | None, list_dir: Path,
              tl: Timeline = CLASSIC) -> Voice:
    """Xếp lịch: đoạn tên ở tl.voice → câu mở ngay sau → lời chúc nối tiếp."""
    v = Voice()
    if manifest and voice_dir:
        key = f"{normalize_xung_ho(row['xung_ho'])}|{title_name(row['ten'])}"
        names = manifest.get("names") or manifest.get("greetings") or {}
        t = tl.voice
        g = names.get(key)
        if g:
            v.greeting = voice_dir / g["file"]
            t += min(g["duration"], MAX_VOICE_SEC) + 0.15
            if g.get("ok") is False:
                v.warn += " (Whisper nghe sai tên – cần doc_la)"
        o = manifest.get("opening")
        if o:
            v.opening = (voice_dir / o["file"], round(t, 3))
            t += o["duration"] + WISH_GAP
        ws = manifest["wishes"].get(normalize_xung_ho(row["xung_ho"]), [])
        starts, v.tempo = schedule_wishes([w["duration"] for w in ws], tl, after=t)
        v.wishes = [(voice_dir / w["file"], s) for w, s in zip(ws, starts)]
        if v.tempo > MAX_WISH_TEMPO:
            v.warn += f" (lời chúc quá dài, phải đọc nhanh x{v.tempo:.2f} – nên rút gọn)"
    elif row.get("audio"):
        v.greeting = (list_dir / row["audio"]).resolve()
    return v


def sweep_frames(glyphs: Image.Image, tmp: Path) -> tuple[Path, int]:
    """Vệt sáng nhũ vàng chéo quét qua chữ: chuỗi PNG chỉ sáng ở chỗ có nét chữ."""
    n = round(SWEEP_SEC * 30)
    mask = glyphs.getchannel("A")
    box = mask.getbbox() or (0, 0, W, 1)
    band_w = 90
    for k in range(n):
        cx = box[0] - band_w + (box[2] - box[0] + 2 * band_w) * k / (n - 1)
        band = Image.linear_gradient("L").rotate(90).resize((band_w * 2, glyphs.height))
        band = Image.eval(band, lambda v: int(255 * max(0.0, 1 - abs(v - 128) / 128) ** 2))
        light = Image.new("L", glyphs.size, 0)
        light.paste(band.rotate(-12, expand=False), (round(cx - band_w), 0))
        alpha = Image.composite(light, Image.new("L", glyphs.size, 0), mask)
        frame = Image.new("RGBA", glyphs.size, (255, 250, 225, 0))
        frame.putalpha(Image.eval(alpha, lambda v: int(v * 0.85)))
        frame.save(tmp / f"sweep_{k:02d}.png")
    return tmp / "sweep_%02d.png", n


def make_layers(row: dict[str, str], cfg: dict, theme: Theme, wish_starts: list[float],
                tmp: Path) -> list[Layer]:
    """Các lớp chữ riêng của một người: tên, (dòng khung đầu, vệt nhũ), lời chúc."""
    fonts = cfg.get("fonts") or {}
    font_path = fonts.get("main")
    xh, ten = row["xung_ho"], row["ten"]
    tl = timeline_for(theme)
    shift = theme.content_y_shift
    layers: list[Layer] = []
    lines, size = name_layout(xh, ten)

    if theme.intro == "lixi":
        # Khung đầu: dòng nhỏ phía trên bao (ảnh xem trước Zalo có tên, bao không in tên)
        on_dark = replace(theme, stroke=DARK, glow=(0, 0, 0, 170))
        img = transparent()
        who = display_name(xh, ten)
        draw_lines(img, [("Một phong lộc xuân gửi riêng", load_font(font_path, 32), CREAM),
                         (who, fit_script(who, fonts.get("script"), 64), GOLD)],
                   center_y=CAPTION_Y, gap=14, theme=on_dark)
        layers.append(Layer(save(img, tmp / "caption.png"), *tl.caption, fade_in=False))

        # Cao trào: "Thân gửi" + tên viết tay trên thiệp, hiện khi thiệp đã mở
        head = ("Thân gửi", load_font(font_path, 34), theme.text)
        name_fonts = [fit_script(ln, fonts.get("script"), round(size * 1.25)) for ln in lines]
        all_lines = [head] + [(ln, f, theme.accent) for ln, f in zip(lines, name_fonts)]
        img = transparent()
        draw_lines(img, all_lines, center_y=CARD_NAME_Y + shift, gap=12, theme=theme)
        layers.append(Layer(save(img, tmp / "name.png"), *tl.name))
        # Chỉ nét chữ của tên (không quầng, không "Thân gửi") để vệt nhũ quét qua
        glyphs = transparent()
        draw_lines(glyphs, all_lines, center_y=CARD_NAME_Y + shift, gap=12,
                   theme=replace(theme, glow=(0, 0, 0, 0)))
        hb = head[1].getbbox(head[0])
        heights = [f.getbbox(t)[3] - f.getbbox(t)[1] for t, f, _ in all_lines]
        name_top = CARD_NAME_Y + shift - (sum(heights) + 12 * (len(all_lines) - 1)) // 2 + (hb[3] - hb[1]) + 6
        glyphs.paste((0, 0, 0, 0), (0, 0, W, max(0, name_top)))
        seq, n = sweep_frames(glyphs, tmp)
        layers.append(Layer(seq, tl.name[0] + 0.35, tl.name[0] + 0.35 + n / 30, False, False, frames=n))
        first_wish_y = 760 + shift
    else:
        img = transparent()
        draw_lines(img, [(ln, fit_font(ln, font_path, size), theme.accent) for ln in lines],
                   center_y=NAME_Y, gap=10, theme=theme)
        layers.append(Layer(save(img, tmp / "name.png"), *tl.name, fade_in=tl.name[0] > 0))
        greet = greeting_line(xh, ten)
        img = transparent()
        draw_lines(img, [(greet, fit_font(greet, font_path, 52), theme.accent)],
                   center_y=GREETING_Y + shift, theme=theme)
        layers.append(Layer(save(img, tmp / "w0.png"), *tl.wish))
        first_wish_y = WISH_FIRST_Y + shift

    for i, line in enumerate(cfg["wishes"], 1):
        text = render_wish(line, xh)
        img = transparent()
        draw_lines(img, [(text, fit_font(text, font_path, 40), theme.text)],
                   center_y=first_wish_y + (i - 1) * WISH_LINE_GAP, theme=theme)
        start = wish_starts[i - 1] if i - 1 < len(wish_starts) else tl.wish[0] + i * WISH_STEP
        layers.append(Layer(save(img, tmp / f"w{i}.png"), start, tl.wish[1]))
    return layers


def normalized(path: Path) -> Path:
    """Bản chuẩn hóa âm lượng (-16 LUFS, 48 kHz stereo) của một đoạn giọng, tạo một lần rồi dùng lại.

    Không đặt loudnorm trong filtergraph chung: nó làm lệch mốc thời gian adelay → track tiếng bị ngắn."""
    out = path.parent / "norm" / (path.stem + ".wav")
    if out.is_file() and out.stat().st_mtime >= path.stat().st_mtime:
        return out
    out.parent.mkdir(exist_ok=True)
    tmp = out.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-af",
                    "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2", str(tmp)], check=True)
    os.replace(tmp, out)  # đổi tên nguyên tử: nhiều luồng render cùng lúc vẫn an toàn
    return out


def music_path(cfg: dict, config_dir: Path) -> Path | None:
    """`music` trong config: bỏ trống = nhạc Tết tự tạo; "none" = không nhạc; còn lại = file nhạc
    (đường dẫn tính từ thư mục config). Chỉ dùng nhạc tự tạo hoặc miễn phí bản quyền."""
    m = clean_text(cfg.get("music"))
    if m.lower() == "none":
        return None
    p = DEFAULT_MUSIC if not m else (config_dir / m)
    if not p.is_file():
        raise SystemExit(f"Không thấy file nhạc {p} (chạy python tools/make_music.py để tạo nhạc mặc định)")
    return p


def prepare_music(music: Path, start: float, work: Path) -> Path:
    """Cắt đúng 15 giây từ giây `start`, chuẩn hóa về -18 LUFS (nhạc thương mại thường rất to),
    vào nhẹ/tắt dần. Làm MỘT lần cho cả đơn; mỗi video chỉ trộn file đã chuẩn bị."""
    out = work / "music_15s.wav"
    fade_in = "afade=t=in:d=0.3," if start > 0 else ""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:g}", "-t", str(DURATION + 0.5),
                    "-i", str(music), "-map", "0:a:0", "-af",
                    f"{fade_in}loudnorm=I=-18:TP=-1.5:LRA=11,atrim=0:{DURATION},"
                    f"afade=t=out:st={DURATION - 1.5}:d=1.5",
                    "-ar", "48000", "-ac", "2", str(out)], check=True)
    return out


def sfx_for(cfg: dict, config_dir: Path, theme: Theme) -> tuple[Path, float, float] | None:
    """Tiếng pháo hoa nhẹ lúc mở bao lì xì: (file, thời điểm bắt đầu, dB). `"sfx": "none"` để tắt."""
    if theme.intro != "lixi":
        return None
    m = clean_text(cfg.get("sfx"))
    if m.lower() == "none":
        return None
    p = DEFAULT_SFX if not m else (config_dir / m)
    if not p.is_file():
        raise SystemExit(f"Không thấy file tiếng {p} (chạy python tools/make_sfx.py)")
    start = max(0.0, T_POPS[0] - SFX_BURST_AT)  # tiếng bụp đầu rơi đúng lúc chùm pháo đầu nở
    return p, start, float(cfg.get("sfx_volume_db", SFX_DB))


def audio_filters(voice: Voice, first_input: int, tl: Timeline = CLASSIC, music: Path | None = None,
                  music_db: float = MUSIC_DB, sfx: tuple[Path, float, float] | None = None,
                  music_start: float = 0.0) -> tuple[list[str], list[str]]:
    """Các input -i và filter: ghép giọng vào một track 15s, trộn nhạc nền tự nhỏ lại khi có giọng."""
    inputs, chains, labels = [], [], []
    # (file, bắt đầu, loại): "name" bị cắt ở MAX_VOICE_SEC, "wish" được tăng tốc khi cần
    clips = ([(voice.greeting, tl.voice, "name")] if voice.greeting else []) + \
            ([(*voice.opening, "opening")] if voice.opening else []) + \
            [(p, s, "wish") for p, s in voice.wishes]
    for n, (path, start, kind) in enumerate(clips):
        idx = first_input + n
        inputs += ["-i", str(normalized(path))]
        delay = int(start * 1000)
        trim = f"atrim=0:{MAX_VOICE_SEC}," if kind == "name" else ""
        tempo = f"atempo={voice.tempo:.3f}," if kind == "wish" and voice.tempo > 1.001 else ""
        chains.append(f"[{idx}:a]{trim}asetpts=PTS-STARTPTS,{tempo}aformat=channel_layouts=stereo,"
                      f"aresample=48000,adelay={delay}|{delay}[c{n}]")
        labels.append(f"[c{n}]")
    n = first_input + len(clips)
    if not labels:  # luôn có stream audio (im lặng) để Zalo không lỗi
        inputs += ["-f", "lavfi", "-t", str(DURATION), "-i", "anullsrc=r=48000:cl=stereo"]
        chains.append(f"[{n}:a]anull[vo]")
        n += 1
    else:
        chains.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,"
                      f"apad,atrim=0:{DURATION}[vo]")
    out = "[a]" if sfx is None else "[pre]"
    if music is None:
        chains.append(f"[vo]anull{out}")
    else:
        # Nhạc nền: hạ music_db; khi có giọng, sidechaincompress ép nhạc nhỏ thêm (ducking) rồi nhả ra
        # music_start: bắt đầu nhạc từ giây thứ N của file; nhạc vào nhẹ 0.3s để không bị "cụt" đầu
        inputs += (["-ss", f"{music_start:g}"] if music_start > 0 else []) + ["-i", str(music)]
        fade_in = "afade=t=in:d=0.3," if music_start > 0 else ""
        chains += [
            "[vo]asplit=2[vmix][vkey]",
            f"[{n}:a]aformat=channel_layouts=stereo,aresample=48000,{fade_in}volume={music_db}dB,"
            f"apad,atrim=0:{DURATION},afade=t=out:st={DURATION - 1.5}:d=1.5[mu]",
            f"[mu][vkey]sidechaincompress=threshold={DUCK_THRESHOLD}:ratio={DUCK_RATIO}:attack=40:release=500:makeup=1[duck]",
            f"[vmix][duck]amix=inputs=2:normalize=0:duration=first,atrim=0:{DURATION}{out}",
        ]
        n += 1
    if sfx is not None:
        path, start, db = sfx
        d = int(start * 1000)
        inputs += ["-i", str(path)]
        chains += [
            f"[{n}:a]aformat=channel_layouts=stereo,aresample=48000,volume={db}dB,adelay={d}|{d},"
            f"apad,atrim=0:{DURATION}[fx]",
            f"[pre][fx]amix=inputs=2:normalize=0:duration=first,atrim=0:{DURATION}[a]",
        ]
    return inputs, chains


def ffmpeg_cmd(base: Path, layers: list[Layer], voice: Voice, out: Path, theme: Theme = Theme(),
               music: Path | None = None, music_db: float = MUSIC_DB,
               sfx: tuple[Path, float, float] | None = None, music_start: float = 0.0) -> list[str]:
    tl = timeline_for(theme)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(base)]
    for ly in layers:
        if ly.frames:
            cmd += ["-framerate", "30", "-i", str(ly.path)]
        else:
            cmd += ["-loop", "1", "-framerate", "30", "-t", str(DURATION), "-i", str(ly.path)]
    fg = foreground_path(base)
    has_fg = fg.is_file()
    if has_fg:
        cmd += ["-i", str(fg)]

    f, last = [], "0:v"
    for i, ly in enumerate(layers):
        chain = f"[{i + 1}:v]format=rgba"
        if ly.frames:  # chuỗi ảnh chạy một lần, dời tới thời điểm start
            chain += f",setpts=PTS+{ly.start}/TB"
        if ly.fade_in:
            chain += f",fade=t=in:st={ly.start}:d={FADE}:alpha=1"
        if ly.fade_out:
            chain += f",fade=t=out:st={ly.end - FADE}:d={FADE}:alpha=1"
        f.append(chain + f"[l{i}]")
        opts = ":eof_action=pass" if ly.frames else ""
        f.append(f"[{last}][l{i}]overlay=enable='between(t,{ly.start},{ly.end})'{opts}[v{i}]")
        last = f"v{i}"

    if has_fg:  # tiền cảnh phủ lên trên cùng
        f.append(f"[{last}][{len(layers) + 1}:v]overlay=format=auto[vf]")
        last = "vf"
    a_inputs, a_chains = audio_filters(voice, len(layers) + 1 + has_fg, tl, music, music_db, sfx, music_start)
    cmd += a_inputs
    f += a_chains
    cmd += ["-filter_complex", ";".join(f), "-map", f"[{last}]", "-map", "[a]",
            "-t", str(DURATION), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)]
    return cmd


def render_one(stt: int, row: dict[str, str], cfg: dict, theme: Theme, base: Path, list_dir: Path,
               out_dir: Path, manifest: dict | None, voice_dir: Path | None) -> str:
    out = out_dir / output_filename(stt, row["xung_ho"], row["ten"])
    voice = voice_for(row, manifest, voice_dir, list_dir, timeline_for(theme))
    for p in ([voice.greeting] if voice.greeting else []) + ([voice.opening[0]] if voice.opening else []) \
            + [p for p, _ in voice.wishes]:
        if not p.is_file():
            return f"LỖI {out.name}: không thấy audio {p}"
    if voice.greeting and probe_duration(voice.greeting) > MAX_VOICE_SEC:
        voice.warn += f" (câu chào dài hơn {MAX_VOICE_SEC}s, đã cắt)"
    with tempfile.TemporaryDirectory() as t:
        layers = make_layers(row, cfg, theme, [s for _, s in voice.wishes], Path(t))
        cmd = ffmpeg_cmd(base, layers, voice, out, theme, cfg.get("_music"),
                         float(cfg.get("music_volume_db", MUSIC_DB)), cfg.get("_sfx"))
        r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return f"LỖI {out.name}: {r.stderr.strip()[-400:]}"
    return f"OK  {out.name}{voice.warn}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True, type=Path)
    ap.add_argument("--list", required=True, type=Path)
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--out", default=Path("out"), type=Path)
    ap.add_argument("--voice-dir", type=Path, help="thư mục có voice_manifest.json")
    ap.add_argument("--workers", default=4, type=int)
    ap.add_argument("--preview", type=int, help="chỉ render N dòng đầu")
    a = ap.parse_args()

    cfg = json.loads(a.config.read_text(encoding="utf-8"))
    theme = load_theme(cfg.get("template"))
    music = music_path(cfg, a.config.parent)
    work = tempfile.TemporaryDirectory()
    cfg["_music"] = prepare_music(music, float(cfg.get("music_start") or 0), Path(work.name)) if music else None
    cfg["_sfx"] = sfx_for(cfg, a.config.parent, theme)
    manifest = None
    if a.voice_dir:
        manifest = json.loads((a.voice_dir / "voice_manifest.json").read_text(encoding="utf-8"))
    rows = read_list(a.list)
    if a.preview:
        rows = rows[: a.preview]
    a.out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        results = list(ex.map(
            lambda p: render_one(p[0], p[1], cfg, theme, a.base, a.list.parent, a.out, manifest, a.voice_dir),
            enumerate(rows, 1)))
    for r in results:
        print(r)
    if any(r.startswith("LỖI") for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
