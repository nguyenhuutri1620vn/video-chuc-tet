# CLAUDE.md – video-chuc-tet

Tool render hàng loạt video chúc Tết cá nhân hóa (mỗi người nhận một video có tên riêng). Yêu cầu gốc: [docs/raw_requirement.md](docs/raw_requirement.md). PRD: [docs/PRD.md](docs/PRD.md), đặc tả: [docs/requirements.md](docs/requirements.md), kế hoạch: [docs/plan.md](docs/plan.md).

## Ngôn ngữ
- Trao đổi với người dùng bằng tiếng Việt.
- Code, tên biến, tên hàm: tiếng Anh. Comment và docstring: tiếng Việt được.
- Text hiển thị trong video: tiếng Việt có dấu, kiểm tra kỹ chính tả.

## Cấu trúc
```
video-chuc-tet/
├── common.py           # Hằng số (thời gian, kích thước, vị trí) + hàm chuẩn hóa tên, bố cục, tên file
├── validate.py         # Kiểm tra config + danh sách trước khi render (FR9)
├── draw.py             # Vẽ chữ bằng Pillow (ffmpeg Homebrew không có drawtext) + Theme của mẫu nền
├── make_base.py        # Dựng video nền từ config.json theo `template`, tùy chọn --bg
├── scene.py            # Mở đầu rút thiệp từ bao lì xì + lớp tiền cảnh (cành mai, đèn lồng) → base_fg.mov
├── make_voice_batch.py # Gọi make-voice-free đọc đoạn tên + câu mở + lời chúc, tự kiểm bằng Whisper
├── voice_lib/          # Thư viện giọng dùng chung mọi đơn (không commit): <giọng>/<giọng>_<sha1>.wav + asr.json
├── render_batch.py     # Đọc danh sách, chèn tên + lời chúc + giọng (--voice-dir)
├── tools/asr.py        # Whisper offline (chạy bằng Python của VoiceStudio)
├── tools/make_music.py # Tự sáng tác + tổng hợp nhạc Tết 15s → templates/_assets/nhac_tet.mp3
├── tools/make_sfx.py   # Tự tổng hợp tiếng pháo hoa nhẹ lúc mở bao → templates/_assets/sfx_phao_hoa.mp3
├── voices/             # Profile giọng riêng (female_young, female_mid); *.wav không commit
├── config.json         # Thông tin người gửi + lời chúc (mỗi đơn một bản)
├── danh_sach.xlsx      # Danh sách người nhận: xung_ho | ten | [nhom] | [audio] | [doc_la]
├── samples/            # config + danh sách mẫu/lỗi dùng cho test (tên giả)
├── tests/              # unittest: python3 -m unittest discover -s tests -t .
├── docs/               # raw_requirement, PRD, requirements, plan
├── templates/<id>/     # template.json (màu, nền, intro, foreground) + bg.png: canva_do, canva_vang, phao_hoa; _assets/ = bao lì xì Canva
├── jobs/<ma_don>/      # (dự kiến) config, danh sách, audio, out/ cho từng đơn
└── out/                # Video xuất ra
```

## Lệnh thường dùng
```bash
pip install pillow cairocffi pandas openpyxl   # cần ffmpeg trong PATH
python validate.py --list danh_sach.xlsx --config config.json      # chạy trước mọi lần render
python3 -m unittest discover -s tests -t .                         # test
python make_base.py --config config.json --out base.mp4            # nền tự vẽ
python make_base.py --config config.json --bg canva_bg.mp4         # nền từ Canva
python make_voice_batch.py --list danh_sach.xlsx --config config.json --out audio   # giọng theo `voice` trong config
python render_batch.py --base base.mp4 --list danh_sach.xlsx --config config.json --voice-dir audio --out out --workers 4
python make_base.py --list-templates; python make_voice_batch.py --list-voices
```
Kiểm tra nhanh một khung hình: `ffmpeg -ss 2 -i out/001_chi_Lan.mp4 -frames:v 1 still.jpg`

## Quy ước kỹ thuật (giữ nguyên trừ khi được yêu cầu đổi)
- Khổ 720×1280, 30fps, 15s, H.264 `-preset veryfast`, `yuv420p`.
- Mốc thời gian đặt **một chỗ** trong `common.py`: mẫu thường (`CLASSIC`): `T_NAME=(0.0,3.2)` (tên hiện từ khung đầu để Zalo lấy làm ảnh xem trước), `T_VOICE=0.6` (câu chào), `T_WISH=(3.4,12.2)` với giọng đọc từng dòng lời chúc từ `T_WISH_VOICE=3.9`, `T_SIGN=(12.4,15.0)`. Dòng lời chúc hiện đúng lúc giọng đọc tới dòng đó.
- Lời chúc được chứa biến `{xung_ho}` (vd. "Chúc {xung_ho} an khang") nên lời chúc cũng overlay theo từng người; nền chỉ chứa tiêu đề, trang trí, chữ ký.
- Mẫu có `"intro": "lixi"` dùng mốc `LIXI` trong `common.py`. **Bao lì xì không in tên người nhận** (bao chỉ in chữ "Lộc"); tên là cao trào, hiện trên thiệp. Khung đầu có dòng nhỏ "Một phong lộc xuân gửi riêng / Cô Lan" phía trên bao để ảnh xem trước Zalo vẫn có tên. Diễn biến: `T_POPS` 3 chùm pháo hoa nhỏ nở trên màn hình kèm tiếng "bụp bụp bụp" (cùng mốc cho hình `scene.POP_BURSTS` và tiếng `tools/make_sfx.py`), `T_FLAP` nắp mở → `T_INTRO_RISE` thiệp rút lên → `T_INTRO_OUT` bao rơi, thiệp đầy khung → `T_REVEAL` "Thân gửi" + tên viết tay (font `fonts.script`, mặc định Snell Roundhand trên macOS) kèm vệt nhũ vàng; giọng chào đọc tên cùng lúc. Lời chúc đọc từ `LIXI.wish_voice`.
- Mẫu có `foreground` xuất thêm `base_fg.mov` (alpha); `render_batch.py` đặt nó lên trên chữ từng người.
- Vị trí chữ: tên to `y=700`, dòng "Gửi …," `y=670`; vùng giữa 1/3 màn hình dành cho tên, không đặt hình trang trí vào đó.
- Nền dựng **một lần** cho mỗi đơn; mỗi video người nhận chỉ overlay chữ bằng `drawtext` + ghép audio. Không render lại toàn bộ khung hình cho từng người.
- Chữ vẽ thành PNG trong suốt bằng Pillow (`draw.py`) rồi `overlay`; không truyền text tiếng Việt qua dòng lệnh ffmpeg.
- Tên file output: `{stt:03d}_{xung_ho}_{ten_khong_dau}.mp4`, bỏ dấu bằng `unicodedata` + thay `đ/Đ`.
- Font lấy từ hằng `FONT_*`; khi chạy trên Windows đổi sang font có dấu tiếng Việt (vd. `C:/Windows/Fonts/timesbd.ttf`). Ưu tiên đưa đường dẫn font vào `config.json` thay vì hard-code.
- Giọng đọc lấy từ project make-voice-free qua CLI (giọng có sẵn, hoặc giọng của chính người sales khi có đồng ý); không gọi API TTS bên ngoài trừ khi được yêu cầu. Đoạn tên có dấu câu ("Gửi chị Lan,"), Whisper kiểm tra tên, sai thì thử câu khác rồi mới cần `doc_la`.
- Giọng ghép từ đoạn tái sử dụng: đoạn tên "Gửi anh Đức," (riêng từng tên) + câu mở "Chúc mừng năm mới!" (chung) + từng dòng lời chúc (chung theo xưng hô). Mọi đoạn nằm trong `voice_lib/`, khóa theo nội dung chữ; không đọc lại đoạn đã có. Không gộp tên vào câu dài: câu dài thì không dùng lại được.
- **Engine OmniVoice hiện tại là CC-BY-NC-4.0: chỉ dùng thử nghiệm/demo nội bộ, không bán** (docs/plan.md Q4b, Q17).
- Chỉ dùng thư viện chuẩn Python cho phần không cần đồ họa (`common.py`, `validate.py`); `openpyxl` chỉ import khi đọc `.xlsx`.

## Kiểm tra trước khi báo xong
1. Chạy `make_base.py`, `make_voice_batch.py` và `render_batch.py` với danh sách mẫu (có tên 2 chữ như "Ngọc Hương" và chữ "Đ").
2. Trích ảnh ở giây 1.5, 8, 13.5 và xem: chữ không bị che, dấu tiếng Việt đúng, tên dài không tràn màn hình.
3. Có audio: kiểm tra bằng `ffprobe -show_entries stream=codec_type,duration` rằng **stream audio** (không chỉ container) dài 15s. Không đặt `loudnorm` trong filtergraph chung với `adelay` (làm track ngắn lại); đoạn giọng được chuẩn hóa sẵn vào `voice_lib/<giọng>/norm/`.

## Quy tắc bắt buộc
- KHÔNG thêm chức năng tự gửi tin nhắn Zalo/SMS/email hàng loạt.
- KHÔNG dựng mặt hoặc nhân bản giọng của bất kỳ ai ngoài người đặt hàng đã đồng ý.
- Danh sách người nhận chỉ chứa tên, xưng hô, nhóm, audio, doc_la. Không thêm cột số điện thoại/email/địa chỉ.
- Không commit dữ liệu khách thật (`jobs/`, `out/`, `*.xlsx` ngoài file mẫu) – thêm vào `.gitignore`.
- Nhạc nền chỉ dùng file miễn phí bản quyền hoặc tự tạo. Mặc định `templates/_assets/nhac_tet.mp3` do `tools/make_music.py` tạo; `render_batch.py` hạ `music_volume_db` và ducking bằng `sidechaincompress` theo giọng. Nhạc người dùng tự đưa (vd. bản remix bài hát có tác giả) chỉ để demo nội bộ, để trong `out/`/`jobs/`, không commit, không giao khách trừ khi có giấy phép. `music_start` cắt nhạc từ giây thứ N; `prepare_music` chuẩn hóa đoạn 15s về -18 LUFS một lần mỗi đơn.
- Không dùng máy/thời gian của nơi làm việc chính cho dự án này.

## Việc tiếp theo (theo thứ tự ưu tiên)
1. Lệnh `--preview 3` trong `render_batch.py` để render 3 video đầu cho khách duyệt.
2. Script gọi make-voice tạo audio "Chúc mừng năm mới {xưng hô} {tên}" cho cả danh sách và tự điền cột `audio`.
3. Cấu trúc `jobs/<ma_don>/` + lệnh đóng gói zip và lệnh xóa đơn sau khi giao.
4. Thêm 2 template nền (vàng kim, pháo hoa giao thừa); cho phép chọn template trong `config.json`.
5. Lời chúc theo cột `nhom`.
