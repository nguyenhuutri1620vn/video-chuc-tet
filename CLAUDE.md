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
├── make_base.py        # (mang từ laptop cũ) Dựng video nền từ config.json, tùy chọn --bg
├── render_batch.py     # (mang từ laptop cũ) Đọc danh sách, chèn tên + lời chúc + audio
├── config.json         # Thông tin người gửi + lời chúc (mỗi đơn một bản)
├── danh_sach.xlsx      # Danh sách người nhận: xung_ho | ten | [nhom] | [audio] | [doc_la]
├── samples/            # config + danh sách mẫu/lỗi dùng cho test (tên giả)
├── tests/              # unittest: python3 -m unittest discover -s tests -t .
├── docs/               # raw_requirement, PRD, requirements, plan
├── templates/          # (dự kiến) video nền Canva, nhạc nền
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
python render_batch.py --base base.mp4 --list danh_sach.xlsx --out out --workers 4
```
Kiểm tra nhanh một khung hình: `ffmpeg -ss 2 -i out/001_chi_Lan.mp4 -frames:v 1 still.jpg`

## Quy ước kỹ thuật (giữ nguyên trừ khi được yêu cầu đổi)
- Khổ 720×1280, 30fps, 15s, H.264 `-preset veryfast`, `yuv420p`.
- Mốc thời gian đặt **một chỗ** trong `common.py`: `T_NAME=(0.0,4.4)` (tên hiện từ khung đầu để Zalo lấy làm ảnh xem trước), `T_VOICE=0.6`, `T_WISH=(4.6,11.4)`, `T_SIGN=(11.6,15.0)`.
- Lời chúc được chứa biến `{xung_ho}` (vd. "Chúc {xung_ho} an khang") nên lời chúc cũng overlay theo từng người; nền chỉ chứa tiêu đề, trang trí, chữ ký.
- Vị trí chữ: tên to `y=700`, dòng "Gửi …," `y=670`; vùng giữa 1/3 màn hình dành cho tên, không đặt hình trang trí vào đó.
- Nền dựng **một lần** cho mỗi đơn; mỗi video người nhận chỉ overlay chữ bằng `drawtext` + ghép audio. Không render lại toàn bộ khung hình cho từng người.
- Text truyền cho ffmpeg qua `textfile=` (tránh lỗi escape ký tự tiếng Việt và dấu `:`, `'`).
- Tên file output: `{stt:03d}_{xung_ho}_{ten_khong_dau}.mp4`, bỏ dấu bằng `unicodedata` + thay `đ/Đ`.
- Font lấy từ hằng `FONT_*`; khi chạy trên Windows đổi sang font có dấu tiếng Việt (vd. `C:/Windows/Fonts/timesbd.ttf`). Ưu tiên đưa đường dẫn font vào `config.json` thay vì hard-code.
- Giọng đọc lấy từ project make-voice (giọng có sẵn, hoặc giọng của chính người sales khi có đồng ý); tool này chỉ nhận đường dẫn file audio, không tự gọi API TTS bên ngoài trừ khi được yêu cầu.
- Chỉ dùng thư viện chuẩn Python cho phần không cần đồ họa (`common.py`, `validate.py`); `openpyxl` chỉ import khi đọc `.xlsx`.

## Kiểm tra trước khi báo xong
1. Chạy `make_base.py` và `render_batch.py` với `danh_sach.xlsx` mẫu (có tên 2 chữ như "Ngọc Hương" và chữ "Đ").
2. Trích ảnh ở giây 2, 8, 13 và xem: chữ không bị che, dấu tiếng Việt đúng, tên dài không tràn màn hình.
3. Có audio: kiểm tra bằng `ffprobe` rằng file có stream audio và dài 15s.

## Quy tắc bắt buộc
- KHÔNG thêm chức năng tự gửi tin nhắn Zalo/SMS/email hàng loạt.
- KHÔNG dựng mặt hoặc nhân bản giọng của bất kỳ ai ngoài người đặt hàng đã đồng ý.
- Danh sách người nhận chỉ chứa tên, xưng hô, nhóm, audio, doc_la. Không thêm cột số điện thoại/email/địa chỉ.
- Không commit dữ liệu khách thật (`jobs/`, `out/`, `*.xlsx` ngoài file mẫu) – thêm vào `.gitignore`.
- Nhạc nền chỉ dùng file miễn phí bản quyền hoặc tự tạo.
- Không dùng máy/thời gian của nơi làm việc chính cho dự án này.

## Việc tiếp theo (theo thứ tự ưu tiên)
1. Lệnh `--preview 3` trong `render_batch.py` để render 3 video đầu cho khách duyệt.
2. Script gọi make-voice tạo audio "Chúc mừng năm mới {xưng hô} {tên}" cho cả danh sách và tự điền cột `audio`.
3. Cấu trúc `jobs/<ma_don>/` + lệnh đóng gói zip và lệnh xóa đơn sau khi giao.
4. Thêm 2 template nền (vàng kim, pháo hoa giao thừa); cho phép chọn template trong `config.json`.
5. Lời chúc theo cột `nhom`.
