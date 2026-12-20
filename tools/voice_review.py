"""Trang nghe thử giọng: mọi giọng đọc cùng một câu, kèm kết quả Whisper.

    .venv/bin/python tools/voice_review.py --out out/voice_review
    .venv/bin/python tools/voice_review.py --out out/voice_review --text "Chúc mừng năm mới, anh Đức!" --voices female_young,male_warm

Mở out/voice_review/index.html để nghe; chọn giọng bằng "voice" trong config.json.
LƯU Ý: OmniVoice là CC-BY-NC-4.0 → chỉ để thử, chưa được bán.
"""
from __future__ import annotations

import argparse
import html
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from make_voice_batch import clip_path, find_voice, list_voices, synth, transcribe  # noqa: E402
from render_batch import probe_duration  # noqa: E402

DEFAULT_TEXT = ("Chúc mừng năm mới, cô Ngọc Hương! Năm mới an khang, thịnh vượng. "
                "Chúc cô và gia đình luôn mạnh khỏe.")
LABELS = {
    "narrator_young": "Nam trẻ, giọng vừa",
    "narrator_mid": "Nam, giọng vừa (bản thứ hai)",
    "narrator_deep": "Nam, giọng trầm",
    "male_warm": "Nam trung niên, trầm ấm",
    "female_young": "Nữ trẻ, giọng vừa",
    "female_bright": "Nữ trẻ, giọng cao, tươi",
    "female_warm": "Nữ trung niên, ấm",
    "female_mid": "Nữ trung niên, trầm",
    "owner": "Giọng của chính bạn (nhân bản)",
}


def page(rows: list[dict], text: str) -> str:
    cards = []
    for r in rows:
        ok = r["heard"] is not None and "ngọc hương" in r["heard"].lower() if "Ngọc Hương" in text else None
        badge = "" if ok is None else ('<span class="ok">Whisper: tên đúng</span>' if ok
                                       else '<span class="bad">Whisper: tên có thể sai</span>')
        cards.append(f"""
      <article>
        <header><h2>{html.escape(r['label'])}</h2><code>"voice": "{r['name']}"</code></header>
        <audio controls preload="none" src="{r['file']}"></audio>
        <p class="meta">{r['duration']:.1f} giây {badge}</p>
        <p class="heard">Máy nghe được: <q>{html.escape(r['heard'] or '—')}</q></p>
      </article>""")
    return f"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nghe thử giọng đọc</title>
<style>
  :root {{ --red:#8f1018; --gold:#e8b54a; --ink:#2b1a12; --paper:#fff8ec; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; color:var(--ink); background:var(--paper); }}
  .top {{ background:var(--red); color:#fff3d6; padding:28px 24px 22px; border-bottom:4px solid var(--gold); }}
  .top h1 {{ margin:0 0 6px; font:700 26px/1.2 Georgia,"Times New Roman",serif; color:var(--gold); }}
  .top p {{ margin:4px 0; max-width:760px; }}
  .line {{ font-style:italic; }}
  main {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:16px; padding:20px 24px 40px; }}
  article {{ background:#fff; border:1px solid #ecd9b6; border-radius:10px; padding:14px 16px; }}
  header {{ display:flex; justify-content:space-between; align-items:baseline; gap:8px; flex-wrap:wrap; }}
  h2 {{ margin:0; font-size:17px; color:var(--red); }}
  code {{ font-size:12px; background:#f6ecd8; padding:2px 6px; border-radius:4px; }}
  audio {{ width:100%; margin:10px 0 4px; }}
  .meta {{ margin:0; font-size:13px; color:#6b5644; }}
  .heard {{ margin:6px 0 0; font-size:13px; color:#6b5644; }}
  .ok {{ color:#1d6b2f; font-weight:600; margin-left:6px; }}
  .bad {{ color:#a3260f; font-weight:600; margin-left:6px; }}
  .note {{ font-size:13px; opacity:.85; }}
</style></head>
<body>
  <section class="top">
    <h1>Nghe thử giọng đọc</h1>
    <p class="line">“{html.escape(text)}”</p>
    <p class="note">Chọn giọng bằng dòng <b>"voice"</b> trong config.json. Giọng tạo bằng OmniVoice (giấy phép phi thương mại) – chỉ để thử, chưa dùng cho đơn bán.</p>
  </section>
  <main>{''.join(cards)}
  </main>
</body></html>
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("out/voice_review"))
    ap.add_argument("--text", default=DEFAULT_TEXT)
    ap.add_argument("--voices", help="danh sách, phân cách bằng dấu phẩy; mặc định tất cả")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()

    names = a.voices.split(",") if a.voices else list_voices()
    order = list(LABELS)
    names.sort(key=lambda n: order.index(n) if n in order else len(order))
    a.out.mkdir(parents=True, exist_ok=True)
    wavs = {n: clip_path(a.out, n, a.text) for n in names}
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        errors = [e for e in ex.map(lambda n: synth(a.text, wavs[n], find_voice(n)), names) if e]
    for e in errors:
        print("LỖI", e)
    ready = [n for n in names if wavs[n].is_file()]
    heard = transcribe([wavs[n] for n in ready]) or {}

    rows = []
    for n in ready:
        mp3 = a.out / f"{n}.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wavs[n]), "-ac", "1",
                        "-b:a", "96k", str(mp3)], check=True)
        rows.append({"name": n, "label": LABELS.get(n, n), "file": mp3.name,
                     "duration": probe_duration(wavs[n]), "heard": heard.get(str(wavs[n]))})
        print(f"{n:<15} {rows[-1]['duration']:.1f}s  {rows[-1]['heard']}")
    (a.out / "index.html").write_text(page(rows, a.text), encoding="utf-8")
    print(f"Trang nghe thử: {a.out / 'index.html'}")


if __name__ == "__main__":
    main()
