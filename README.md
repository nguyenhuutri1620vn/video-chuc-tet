# video-chuc-tet

Tool render hàng loạt video chúc Tết cá nhân hóa: mỗi người nhận một video 15 giây có tên riêng, giọng đọc gọi tên, lời chúc và chữ ký của người gửi.

## Cài đặt
Cần Python 3.10+ và `ffmpeg`/`ffprobe` trong PATH.
```bash
pip install -r requirements.txt
```

## Sử dụng
```bash
python validate.py --list danh_sach.xlsx --config config.json   # kiểm tra dữ liệu trước
python make_base.py --config config.json --out base.mp4            # mẫu nền: "template" trong config
python make_voice_batch.py --list danh_sach.xlsx --config config.json --out audio   # giọng: "voice" trong config
python render_batch.py --base base.mp4 --list danh_sach.xlsx --config config.json --voice-dir audio --out out --workers 4
```

Mẫu nền: `python make_base.py --list-templates` (do_truyen_thong, canva_do, canva_vang, phao_hoa).
Giọng: `python make_voice_batch.py --list-voices` (narrator_young/mid/deep, female_young/mid, owner).
Giọng dùng make-voice-free (OmniVoice, **CC-BY-NC – chỉ để thử, chưa được bán**); kiểm tra tên bằng Whisper offline của VoiceStudio.

## Vận hành hàng loạt (không tốn token AI)

Toàn bộ quy trình render là **script Python + ffmpeg chạy trên máy**: không gọi Claude, không gọi Canva,
không gọi API TTS. 1.000 hay 10.000 video cũng không tốn token, chỉ tốn thời gian máy.

| Việc | Chạy khi nào | Dùng gì | Tốn token/credit? |
|---|---|---|---|
| Thiết kế mẫu (nền, bao lì xì, màu, chuyển động) | Một lần cho mỗi mẫu | Claude + Canva | Có, chỉ lúc thiết kế |
| `make_base.py` – dựng nền + tiền cảnh | Một lần cho mỗi đơn (~30 giây) | Pillow + ffmpeg | Không |
| `make_voice_batch.py` – chỉ đọc đoạn chưa có trong thư viện, Whisper kiểm tra | Mỗi đơn (~30 giây/đoạn mới) | make-voice-free + Whisper offline | Không |
| `render_batch.py` – ghép chữ + giọng cho từng người | Mỗi đơn (~3–5 giây/video, chạy song song) | ffmpeg | Không |

Mỗi đơn chỉ cần sửa `config.json` (người gửi, lời chúc, `template`, `voice`) và file danh sách, rồi chạy:

```bash
python validate.py --list danh_sach.xlsx --config config.json
python make_base.py --config config.json --out jobs/don1/base.mp4
python make_voice_batch.py --list danh_sach.xlsx --config config.json --out jobs/don1/audio
python render_batch.py --base jobs/don1/base.mp4 --list danh_sach.xlsx --config config.json \
    --voice-dir jobs/don1/audio --out jobs/don1/out --workers 4
```

### Giọng đọc tái sử dụng (thư viện `voice_lib/`)

Giọng mỗi video được ghép từ 3 loại đoạn, đọc theo thứ tự:

| Đoạn | Ví dụ | Riêng hay chung |
|---|---|---|
| Đoạn tên | "Gửi anh Đức," | Riêng cho mỗi (giọng, xưng hô, tên) |
| Câu mở | "Chúc mừng năm mới!" (`voice_opening` trong config) | Chung cho mọi người |
| Lời chúc | "Năm mới an khang, thịnh vượng." … | Chung theo xưng hô |

Mọi đoạn lưu ở `voice_lib/<giọng>/`, khóa là nội dung chữ, **dùng chung cho mọi đơn**. Đơn sau có
"anh Đức" hoặc cùng lời chúc thì lấy lại, chỉ đọc phần chưa có (~30 giây/đoạn). Kết quả Whisper cũng
được lưu (`asr.json`), đoạn đã kiểm đúng không phải kiểm lại. Xem trước bao nhiêu đoạn cần đọc mới:

```bash
python make_voice_batch.py --list danh_sach.xlsx --config config.json --dry-run
```

Tên Việt lặp lại rất nhiều (Lan, Hương, Minh, Đức…), nên càng nhiều đơn thì phần phải đọc mới càng ít.
Tên Whisper nghe sai được in ra cuối lệnh; điền cột `doc_la` cho những dòng đó rồi chạy lại.

`voice_lib/` chứa giọng đọc tên người nhận (chỉ xưng hô + tên, không gắn với đơn hay khách nào)
nên không commit (đã có trong `.gitignore`). Nếu khách yêu cầu xóa dữ liệu, xóa các file có tên đó
trong `voice_lib/` (tìm theo `asr.json`).

## Nhạc nền

Mặc định dùng `templates/_assets/nhac_tet.mp3`: nhạc Tết **tự sáng tác và tổng hợp bằng code**
(`tools/make_music.py`: đàn tranh ngũ cung, mõ, chuông ngân đúng lúc tên hiện trên thiệp), nên không
vướng bản quyền. Nhạc tự nhỏ lại khi có giọng đọc (ducking) và to lên khi giọng nghỉ.

Trong `config.json`:
- `"music": ""` – nhạc mặc định; `"music": "none"` – không nhạc; `"music": "nhac_cua_toi.mp3"` – file
  riêng (đường dẫn tính từ thư mục config; **chỉ dùng nhạc tự tạo hoặc miễn phí bản quyền**).
- `"music_start": 2` – lấy nhạc từ giây thứ 2 của file (vào nhẹ 0,3 giây, cuối video tắt dần 1,5 giây).
- `"music_volume_db": -5` – âm lượng nhạc so với mức chuẩn (số âm hơn = nhỏ hơn).

Tạo bản nhạc khác: `python tools/make_music.py --seed 2 --out templates/_assets/nhac_tet_2.mp3`.

Tiếng pháo hoa nhẹ lúc mở bao lì xì (mẫu có `"intro": "lixi"`): `templates/_assets/sfx_phao_hoa.mp3`,
tự tổng hợp bằng `tools/make_sfx.py`: "bụp bụp bụp" khớp đúng 3 chùm pháo hoa nhỏ nở trên hình (`T_POPS`).
Kiểu khác để thử: `python tools/make_sfx.py --list`, `--all out/sfx_review`.
`"sfx": "none"` để tắt, `"sfx_volume_db": -8` để chỉnh độ to.

## Test
```bash
python3 -m unittest discover -s tests -t .
```

Tài liệu: [PRD](docs/PRD.md) · [Đặc tả](docs/requirements.md) · [Kế hoạch](docs/plan.md)
