"""Tạo giọng đọc cho cả danh sách bằng make-voice-free, tự kiểm tra bằng Whisper.

Giọng được ghép từ các đoạn TÁI SỬ DỤNG:
  "Gửi anh Đức,"            đoạn tên – riêng cho mỗi (giọng, xưng hô, tên)
  "Chúc mừng năm mới!"      câu mở – dùng chung cho mọi người (config `voice_opening`)
  "Năm mới an khang…"       lời chúc – mỗi dòng một file, dùng chung theo xưng hô
Mọi đoạn nằm trong THƯ VIỆN GIỌNG (voice_lib/<giọng>/, khóa = nội dung chữ) dùng chung cho mọi đơn:
đơn sau gặp lại "anh Đức" hay cùng lời chúc thì không đọc lại, chỉ đọc phần chưa có.
Kết quả: <out>/voice_manifest.json để render_batch.py --voice-dir đọc.

    python make_voice_batch.py --list danh_sach.csv --config config.json --voice female_young --out jobs/x/audio
    python make_voice_batch.py ... --dry-run    # chỉ đếm: bao nhiêu đoạn có sẵn, bao nhiêu cần đọc mới

Giọng: voices/<tên>.json trong repo này, hoặc ../make-voice-free/voices/<tên>.json.
LƯU Ý: engine OmniVoice là CC-BY-NC-4.0 → chỉ dùng thử nghiệm, không bán (xem docs/plan.md Q4b).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import MAX_VOICE_SEC, clean_text, normalize_xung_ho, render_wish, title_name, title_word
from render_batch import probe_duration, read_list

ROOT = Path(__file__).resolve().parent
MVF_DIR = Path(os.environ.get("MAKE_VOICE_FREE_DIR", ROOT.parent / "make-voice-free"))
if not MVF_DIR.is_dir():  # khi chạy trong worktree .claude/worktrees/<x>
    MVF_DIR = Path.home() / "Documents/Code/make-voice-free"
MVF_BIN = MVF_DIR / ".venv/bin/make-voice-free"
ASR_PY = Path(os.environ.get(
    "ASR_PYTHON",
    Path.home() / "Library/Application Support/VoiceStudio/runtime/project/.venv/bin/python"))
MAX_TRIES = 3
LIBRARY = Path(os.environ.get("VOICE_LIB", ROOT / "voice_lib"))
SEC_PER_CLIP = 30      # make-voice-free nạp lại mô hình cho mỗi câu → ~30 s/câu dù câu ngắn
DEFAULT_OPENING = "Chúc mừng năm mới!"


def find_voice(name: str) -> Path:
    for d in (ROOT / "voices", MVF_DIR / "voices"):
        p = d / f"{name}.json"
        if p.is_file():
            return p
    raise SystemExit(f"Không thấy giọng '{name}' trong voices/ hoặc {MVF_DIR / 'voices'}")


def list_voices() -> list[str]:
    names = {p.stem for d in (ROOT / "voices", MVF_DIR / "voices") for p in d.glob("*.json")}
    return sorted(names)


def greeting_variants(xung_ho: str, ten: str, doc_la: str = "") -> list[str]:
    """Đoạn tên "Gửi anh Đức," – phần duy nhất riêng từng người; các phương án để đọc lại khi sai."""
    xh = normalize_xung_ho(xung_ho)
    spoken = clean_text(doc_la) or title_name(ten)
    return [
        f"Gửi {xh} {spoken},",
        f"Thân gửi {xh} {spoken},",
        f"Gửi {xh} {spoken} thân mến,",
    ]


def wish_text(line: str) -> str:
    line = clean_text(line)
    return line if line[-1:] in ".!?…" else line + "."


def wish_variants(line: str) -> list[str]:
    """Cùng một lời chúc, khác dấu câu cuối → mô hình đọc lại (không có seed, cache theo chữ)."""
    first = wish_text(line)
    bare = first.rstrip(".!?…")
    return list(dict.fromkeys([first, bare + "!", bare]))


def words(s: str) -> list[str]:
    return re.sub(r"[^\w ]", " ", clean_text(s).lower()).split()


def heard_exact(transcript: str, text: str) -> bool:
    """Lời chúc phải được nghe lại đúng từng chữ (bỏ qua hoa/thường, dấu câu)."""
    return words(transcript) == words(text)


def clip_path(out: Path, voice: str, text: str) -> Path:
    return out / f"{voice}_{hashlib.sha1(text.encode()).hexdigest()[:10]}.wav"


def synth(text: str, wav: Path, profile: Path) -> str | None:
    """Gọi make-voice-free; bỏ qua nếu đã có file (cache theo nội dung)."""
    if wav.is_file():
        return None
    txt = wav.with_suffix(".txt")
    txt.write_text(text + "\n", encoding="utf-8")
    r = subprocess.run([str(MVF_BIN), "voice", str(txt), str(wav), "--voice", str(profile),
                        "--allow-noncommercial"], capture_output=True, text=True)
    return None if r.returncode == 0 else f"{wav.name}: {r.stderr.strip()[-300:]}"


def heard_name(transcript: str, xung_ho: str, spoken: str) -> bool:
    heard, target = words(transcript), words(f"{normalize_xung_ho(xung_ho)} {spoken}")
    return any(heard[i:i + len(target)] == target for i in range(len(heard)))


def transcribe(paths: list[Path]) -> dict[str, str] | None:
    if not ASR_PY.is_file() or not paths:
        return None
    r = subprocess.run([str(ASR_PY), "-I", str(ROOT / "tools/asr.py"), *map(str, paths)],
                       capture_output=True, text=True, env={**os.environ, "HF_HUB_OFFLINE": "1"})
    if r.returncode != 0:
        print("Cảnh báo: Whisper lỗi, bỏ qua bước kiểm tra", file=sys.stderr)
        return None
    return json.loads(r.stdout.strip().splitlines()[-1])


class Library:
    """Thư viện giọng dùng chung giữa các đơn: <lib>/<giọng>/<giọng>_<sha1>.wav + asr.json."""

    def __init__(self, root: Path, voice: str):
        self.dir = root / voice
        self.dir.mkdir(parents=True, exist_ok=True)
        self.voice = voice
        self.asr_file = self.dir / "asr.json"
        self.asr: dict[str, str] = json.loads(self.asr_file.read_text("utf-8")) if self.asr_file.is_file() else {}

    def path(self, text: str) -> Path:
        return clip_path(self.dir, self.voice, text)

    def has(self, text: str) -> bool:
        return self.path(text).is_file()

    def save_asr(self) -> None:
        self.asr_file.write_text(json.dumps(self.asr, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", type=Path)
    ap.add_argument("--config", type=Path)
    ap.add_argument("--voice", help="tên giọng; mặc định lấy 'voice' trong config.json")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--library", type=Path, default=LIBRARY, help="thư viện giọng dùng chung (mặc định voice_lib/)")
    ap.add_argument("--jobs", type=int, default=2, help="số lệnh make-voice-free chạy song song")
    ap.add_argument("--preview", type=int, help="chỉ N dòng đầu")
    ap.add_argument("--no-check", action="store_true", help="không kiểm tra bằng Whisper")
    ap.add_argument("--dry-run", action="store_true", help="chỉ báo số đoạn có sẵn / cần đọc mới")
    ap.add_argument("--list-voices", action="store_true")
    a = ap.parse_args()
    if a.list_voices:
        print("\n".join(list_voices()))
        return
    if not (a.list and a.config and (a.out or a.dry_run)):
        ap.error("cần --list, --config, --out")

    cfg = json.loads(a.config.read_text(encoding="utf-8"))
    voice = a.voice or cfg.get("voice") or "female_mid"
    profile = find_voice(voice)
    rows = read_list(a.list)[: a.preview] if a.preview else read_list(a.list)
    lib = Library(a.library, voice)

    # Mỗi đoạn cần có là một "item": các phương án chữ + cách kiểm tra bằng Whisper.
    items: dict[str, dict] = {}
    opening = wish_text(cfg.get("voice_opening") or DEFAULT_OPENING)
    items["o|"] = {"variants": wish_variants(opening), "kind": "exact", "expect": opening}
    wish_keys: dict[str, list[str]] = {}
    for xh in sorted({normalize_xung_ho(r["xung_ho"]) for r in rows}):
        wish_keys[xh] = []
        for line in cfg["wishes"]:
            text = wish_text(render_wish(line, xh))
            key = f"w|{text}"
            items.setdefault(key, {"variants": wish_variants(text), "kind": "exact", "expect": text})
            wish_keys[xh].append(key)
    name_keys: list[str] = []
    for r in rows:
        key = f"{normalize_xung_ho(r['xung_ho'])}|{title_name(r['ten'])}"
        items[key] = {"variants": greeting_variants(r["xung_ho"], r["ten"], r.get("doc_la", "")),
                      "kind": "name", "xung_ho": r["xung_ho"],
                      "spoken": clean_text(r.get("doc_la")) or title_name(r["ten"])}
        name_keys.append(key)

    def check(it: dict, transcript: str) -> bool:
        return (heard_name(transcript, it["xung_ho"], it["spoken"]) if it["kind"] == "name"
                else heard_exact(transcript, it["expect"]))

    # Chọn phương án: ưu tiên đoạn đã có trong thư viện và đã được Whisper xác nhận đúng.
    for it in items.values():
        it["try"], it["text"] = 0, it["variants"][0]
        for i, v in enumerate(it["variants"][:MAX_TRIES]):
            name = lib.path(v).name
            if lib.has(v) and (name not in lib.asr or check(it, lib.asr[name])):
                it["try"], it["text"] = i, v
                break

    todo = sorted(k for k, it in items.items() if not lib.has(it["text"]))
    reused = len(items) - len(todo)
    print(f"Giọng: {voice} · {len(rows)} người · {len(items)} đoạn: dùng lại {reused} từ thư viện, "
          f"đọc mới {len(todo)} (~{len(todo) * SEC_PER_CLIP / 60 / a.jobs:.0f} phút với {a.jobs} luồng)")
    if a.dry_run:
        return
    a.out.mkdir(parents=True, exist_ok=True)

    def run(keys: list[str]) -> list[str]:
        with ThreadPoolExecutor(max_workers=a.jobs) as ex:
            return [e for e in ex.map(lambda k: synth(items[k]["text"], lib.path(items[k]["text"]), profile),
                                      keys) if e]

    errors = run(todo)

    # Whisper: đoạn tên phải có đúng tên; câu mở + lời chúc phải đúng từng chữ. Sai thì đọc phương án khác.
    pending = list(items)
    while pending and not a.no_check:
        need = [lib.path(items[k]["text"]) for k in pending if lib.path(items[k]["text"]).name not in lib.asr]
        heard = transcribe([p for p in need if p.is_file()]) if need else {}
        if heard is None:
            break
        lib.asr.update({Path(k).name: v for k, v in heard.items()})
        lib.save_asr()
        retry = []
        for k in pending:
            it = items[k]
            it["asr"] = lib.asr.get(lib.path(it["text"]).name, "")
            it["ok"] = check(it, it["asr"])
            if not it["ok"] and it["try"] + 1 < min(len(it["variants"]), MAX_TRIES):
                it["try"] += 1
                it["text"] = it["variants"][it["try"]]
                retry.append(k)
        if retry:
            print(f"Đọc lại {len(retry)} đoạn bị nghe sai…")
            errors += run([k for k in retry if not lib.has(items[k]["text"])])
        pending = retry

    def entry(k: str) -> dict:
        it = items[k]
        wav = lib.path(it["text"])
        d = probe_duration(wav) if wav.is_file() else 0.0
        return {"file": str(wav.resolve()), "text": it["text"], "duration": round(d, 3),
                "asr": it.get("asr"), "ok": it.get("ok")}

    manifest = {"voice": voice, "profile": str(profile), "library": str(lib.dir.resolve()),
                "opening": entry("o|"),
                "names": {k: entry(k) for k in name_keys},
                "wishes": {xh: [entry(k) for k in ks] for xh, ks in wish_keys.items()}}
    order = {"name": 0, "exact": 1}
    for k in sorted(items, key=lambda k: order[items[k]["kind"]]):
        e, it = entry(k), items[k]
        mark = "OK " if e["ok"] else ("?? " if e["ok"] is None else "SAI")
        label = e["text"] if k.startswith(("w|", "o|")) else k
        warn = f"  (dài {e['duration']:.1f}s > {MAX_VOICE_SEC}s)" if it["kind"] == "name" and e["duration"] > MAX_VOICE_SEC else ""
        print(f"{mark} {label:<40} nghe được: {e['asr'] or '-'}{warn}")
    (a.out / "voice_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    for e in errors:
        print("LỖI", e)
    bad = [k for k, g in manifest["names"].items() if g["ok"] is False]
    if bad:
        print(f"{len(bad)} tên vẫn bị nghe sai → điền cột doc_la (cách viết để đọc đúng) rồi chạy lại.")
    bad_w = {w["text"] for ws in manifest["wishes"].values() for w in ws if w["ok"] is False}
    if bad_w or manifest["opening"]["ok"] is False:
        print(f"{len(bad_w)} dòng lời chúc vẫn bị nghe sai → nghe lại; có thể đổi giọng hoặc sửa câu chữ.")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
