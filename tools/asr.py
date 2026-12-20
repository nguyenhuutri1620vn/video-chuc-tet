"""Nghe lại file giọng bằng Whisper (offline) để kiểm tra tên có được đọc đúng không.

Chạy bằng Python của VoiceStudio (đã có faster-whisper và mô hình trong cache HF):
    HF_HUB_OFFLINE=1 <VoiceStudio python> -I tools/asr.py a.wav b.wav
In ra JSON {đường_dẫn: văn_bản}.
"""
import json
import sys

from faster_whisper import WhisperModel

MODEL = "deepdml/faster-whisper-large-v3-turbo-ct2"

model = WhisperModel(MODEL, device="cpu", compute_type="int8")
out = {}
for path in sys.argv[1:]:
    segments, _ = model.transcribe(path, language="vi", beam_size=5)
    out[path] = " ".join(s.text.strip() for s in segments)
print(json.dumps(out, ensure_ascii=False))
