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
python make_base.py --config config.json --out base.mp4
python render_batch.py --base base.mp4 --list danh_sach.xlsx --out out --workers 4
```

## Test
```bash
python3 -m unittest discover -s tests -t .
```

Tài liệu: [PRD](docs/PRD.md) · [Đặc tả](docs/requirements.md) · [Kế hoạch](docs/plan.md)
