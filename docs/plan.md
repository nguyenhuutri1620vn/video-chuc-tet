# Kế hoạch triển khai – video-chuc-tet

Hôm nay: 20/12/2026 · Mở bán mục tiêu: 05/01/2027 · Chốt đơn: 28/01/2027 · Giao xong: 03/02/2027

Nguyên tắc: **làm cái bán được trước**. Mỗi giai đoạn kết thúc bằng một thứ chạy được và kiểm tra được (Definition of Done), không để dồn tích hợp về cuối.

---

## Giai đoạn 0 – Chuẩn bị (20–22/12)

| # | Việc | Kết quả / DoD |
|---|---|---|
| 0.1 | Trả lời các câu hỏi mở (cuối tài liệu) | PRD lên v1.0 |
| 0.2 | Chuyển dự án sang máy cá nhân (Trí làm sau) | Repo chạy được trên máy cá nhân |
| 0.3 | Mang `make_base.py`, `render_batch.py`, `config.json`, `danh_sach.xlsx` từ laptop kia vào repo, refactor dùng `common.py` | Code nằm trong repo |
| 0.4 | ✅ `git init`, `.gitignore` (`jobs/`, `out/`, `*.xlsx` trừ mẫu, `*.mp4`, `*.wav`) | Commit đầu tiên |
| 0.5 | ◐ `requirements.txt` đã có; cài ffmpeg + pip trên máy cá nhân | `python -c "import pandas, PIL"` và `ffmpeg -version` chạy được |
| 0.6 | ✅ (CSV; bản .xlsx tạo khi có openpyxl) Tạo dữ liệu kiểm thử: `samples/danh_sach.xlsx` gồm tên ngắn, "Ngọc Hương", chữ "Đ", tên 25 ký tự, tên có `'`, xưng hô viết hoa, dòng lỗi | File mẫu có trong repo |

## Giai đoạn 1 – Lõi render (23–27/12) → M1

| # | Việc | FR | DoD |
|---|---|---|---|
| 1.1 | ✅ `common.py`: hằng số thời gian, kích thước, vị trí, hàm bỏ dấu, chuẩn hóa NFC, chọn cỡ chữ, tìm font theo OS | | Unit test cho bỏ dấu + cỡ chữ |
| 1.2 | ✅ `validate.py` – kiểm tra config + danh sách | FR9 | Bắt đủ lỗi trong file mẫu |
| 1.3 | `make_base.py` (viết lại/refactor) đọc template + config | FR1 | base.mp4 đạt AC1–AC4 |
| 1.4 | `render_batch.py`: song song, chịu lỗi, `--resume`, `report.csv` | FR2 | Đạt AC1–AC5 |
| 1.5 | **Benchmark** 300 video, 4 workers | NFR1 | Có số đo; nếu > 15 phút → làm 1.6 |
| 1.6 | (Tùy) Tối ưu: chỉ encode lại 0–11.4s, nối đoạn chữ ký bằng stream copy; tinh chỉnh CRF/maxrate cho 1–2 MB | NFR1, NFR2 | Đạt ≤ 15 phút |
| 1.7 | Checklist kiểm tra trong CLAUDE.md (ảnh giây 2/8/13, ffprobe) | | Đạt |

## Giai đoạn 2 – Đủ để bán (28/12–05/01) → M2

| # | Việc | FR | DoD |
|---|---|---|---|
| 2.1 | `--preview N` / `--preview-rows` | FR4 | 3 video mẫu ≤ 1 phút |
| 2.2 | `make_voice_batch.py`: dedupe cặp (xưng hô, tên), tạo audio bằng nguồn giọng **được phép dùng thương mại** (xem Q17), điền cột `audio`, hỗ trợ cột `doc_la` | FR3 | 300 dòng → audio đủ, có trang nghe thử; ghi nguồn giọng + giấy phép vào log của đơn |
| 2.3 | Ghép audio: offset 0.6s, loudnorm, nhạc nền + ducking, luôn có stream audio | FR3 | ffprobe có audio, 15s |
| 2.4 | Cấu trúc template `templates/<id>/template.json`; chuyển mẫu đỏ sang dạng này | FR5 | Thêm mẫu không sửa code |
| 2.5 | Mẫu `vang_kim` (tự vẽ) + mẫu `giay_cat` (tải nền Canva, kiểm tra vùng giữa) | FR5 | 3 mẫu chạy được |
| 2.6 | Nhạc nền tự tạo/CC0, kèm `LICENSE.txt` | | Có nguồn rõ ràng |
| 2.7 | `job.py`: `new / status / validate / base / voice / preview / render / pack / purge` + `job.json` trạng thái | FR7, FR8, FR10 | Chạy trọn 1 đơn bằng ~6 lệnh |
| 2.8 | Tài liệu vận hành `docs/runbook.md` (quy trình 1 đơn từ A–Z) | | Người khác đọc làm theo được |
| 2.9 | **Tài liệu bán hàng**: 3 video demo (mỗi mẫu 1), bảng giá, form/mẫu tin nhắn thu thông tin khách | | Sẵn sàng đăng bán |

## Giai đoạn 3 – Pilot & ổn định (06–10/01) → M3

| # | Việc | DoD |
|---|---|---|
| 3.1 | 1–2 đơn thật (người quen), chạy đúng quy trình runbook | Giao thành công |
| 3.2 | Thử xem trên Zalo (iOS + Android): thumbnail, tắt tiếng, dung lượng, chất lượng nén lại của Zalo | Không lỗi hiển thị |
| 3.3 | Ghi lại tên bị TTS đọc sai → bổ sung bảng `doc_la` mặc định | Có từ điển cách đọc |
| 3.4 | `qa.py`: ffprobe hàng loạt + contact sheet | FR11 |
| 3.5 | Sửa lỗi phát sinh, cập nhật runbook | |

## Giai đoạn 4 – Mở rộng (11–15/01, chỉ làm nếu đơn chưa nhiều)

- FR6 lời chúc theo nhóm (một base cho mỗi nhóm).
- Mẫu pháo hoa giao thừa.
- Gói giọng thật: make-voice đọc bằng giọng của chính người sales (bắt buộc có bằng chứng đồng ý).

Từ 15/01: **đóng băng tính năng**, chỉ sửa lỗi.

## Giai đoạn 5 – Mùa vận hành (15/01–03/02)

- Mỗi đơn: `new → validate → base → voice → preview` → chờ khách duyệt → `render → qa → pack` → tải lên Drive → `delivered`.
- Theo dõi `job.py status` mỗi ngày; ưu tiên đơn theo hạn giao.
- Dự phòng: 29/01–03/02 là cao điểm, chuẩn bị máy đủ dung lượng đĩa (300 video × 1,5 MB ≈ 450 MB/đơn).

## Giai đoạn 6 – Kết thúc (đến 13/02)

- `purge --due` xóa tất cả đơn đã giao ≥ 7 ngày; xác nhận Drive cũng đã xóa/thu hồi link.
- Tổng kết: số đơn, doanh thu, thời gian xử lý trung bình, lỗi gặp phải → ghi vào `docs/retro-2027.md` cho mùa sau.

---

## Thứ tự ưu tiên khi thiếu thời gian

1. Render đúng, đẹp, không sai tên (FR1, FR2, FR9) – không có thì không bán được.
2. Duyệt mẫu (FR4) – giảm rủi ro khách phàn nàn.
3. Giọng đọc (FR3) – điểm khác biệt chính; có thể bán gói "chỉ hiện chữ" nếu chậm.
4. Quản lý job, zip, xóa (FR10, FR7, FR8) – làm tay được trong ngắn hạn nhưng dễ sai khi nhiều đơn.
5. Mẫu thứ 2, 3 (FR5).
6. Lời chúc theo nhóm (FR6).

---

## Quyết định đã chốt (20/12/2026)

| # | Quyết định |
|---|---|
| D1 | Code cũ (`make_base.py`, `render_batch.py`, mẫu) nằm ở laptop khác, sẽ mang sang. Trong lúc chờ: làm các phần mới không phụ thuộc code cũ (`common.py`, `validate.py`, dữ liệu mẫu, git). |
| D2 | Tạm làm trên máy hiện tại, Trí sẽ chuyển sang máy cá nhân sau. |
| D3 | Tên hiện từ **0.0s** (`T_NAME=(0.0,4.4)`), giọng vẫn bắt đầu ở 0.6s. |
| D4 | Lời chúc **được** chứa `{xung_ho}` → lời chúc overlay theo từng người, nền không chứa lời chúc. |
| D5 | make-voice dùng giọng có sẵn **hoặc** giọng của chính người sales (gói "giọng thật"), có đồng ý. *(20/12: engine hiện tại của make-voice-free cấm dùng thương mại – xem Q4b, Q17.)* |
| D6 | Không có GPU NVIDIA → tối ưu tốc độ bằng CPU (encode lại một phần, stream copy đoạn chữ ký). |
| D7 | Chấp nhận các đề xuất: FR9 validate, FR10 quản lý job, FR11 QA contact sheet, cột `doc_la`; xưng hô thêm ông/bà/bạn; cho phép họ tên đầy đủ, > 22 ký tự thì xuống 2 dòng; các giả định khác trong bảng cũ. |

## Câu hỏi còn mở

| # | Câu hỏi | Ảnh hưởng | Giả định tạm |
|---|---|---|---|
| Q1 | Mục tiêu bao nhiêu đơn cả mùa? *(Trí: chưa biết)* | Cần tối ưu đến đâu | ~20 đơn, ≤ 5 đơn/ngày |
| Q17 | Chọn nguồn giọng đọc hợp lệ cho bán hàng (thay cho OmniVoice, xem mục "Kiểm tra make-voice-free"): thu âm người thật + `import`; TTS thương mại (cần đổi quy tắc "không gọi API ngoài"); mô hình mở cho phép thương mại; hoặc mở bán trước gói "chỉ hiện chữ". | FR3, mọi gói có giọng, bảng giá | Cần chốt trước 05/01 |
| Q5 | Đơn < 100 hoặc > 300 video tính giá thế nào? | Bảng giá | Có lời chúc mặc định theo mẫu |
| Q6 | Thanh toán: cọc trước hay sau duyệt mẫu? Có xuất hóa đơn? | Trạng thái job | Cọc 50% trước khi render lô |
| Q7 | Khách gửi dữ liệu qua kênh nào? | Bảo mật, tài liệu bán hàng | File Excel mẫu gửi qua Zalo |
| Q12 | Đã có nhạc nền chưa? | FR3 | Nhạc chung tự tạo/CC0 |
| Q13 | Nền "giấy cắt" Canva: miễn phí hay Pro, điều khoản bán lại? | Pháp lý FR5 | Kiểm tra trước khi bán |
| Q14 | Drive: tải tay hay tự động? Chia sẻ theo link hay email? | FR7 | Tải tay, chia sẻ theo email |
| Q15 | Xóa sau 7 ngày tính từ ngày giao? Giữ config cho năm sau? | FR8 | Có, giữ config đã bỏ dữ liệu cá nhân |
| Q16 | CPU/RAM của laptop cá nhân? | NFR1 | 4 nhân, 8 GB |

## Kiểm tra make-voice-free (20/12/2026)

### Q4b – đã trả lời: trường hợp (b), bán video có giọng hiện tại là **vi phạm giấy phép**

- Engine duy nhất của make-voice-free là `voicestudio`, chạy mô hình **k2-fsa/OmniVoice**: trọng số **CC-BY-NC-4.0** (cấm thương mại); audio tokenizer theo Boson Higgs Audio 2 Community Licence. Code khai báo `commercial_ok = False` (`make_voice_free/engines/voicestudio.py`) và `licence_guard` chặn trừ khi có `--allow-noncommercial`.
- Bán video cho khách là dùng thương mại → **không được** chạy với `--allow-noncommercial` cho đơn trả tiền.
- Ảnh hưởng theo gói:

| Gói | Kết luận |
|---|---|
| Cơ bản (giọng máy `narrator_young/mid/deep`) | Vi phạm: các giọng này do OmniVoice tạo rồi dùng lại OmniVoice để nhân bản. |
| Giọng thật (nhân bản giọng sales) | Vẫn vi phạm: có đồng ý của sales giải quyết quyền giọng nói, nhưng mô hình vẫn NC. |
| Chỉ hiện chữ / không giọng | Không bị ảnh hưởng. |

- Các phương án dự phòng trong spec make-voice-free (F5-TTS, viXTTS) theo hiểu biết hiện tại **cũng có trọng số gốc phi thương mại** (F5-TTS do dữ liệu Emilia; viXTTS dựa trên XTTS-v2 / Coqui Public Model License) → đọc lại model card trước khi chọn.
- Hướng xử lý: xem Q17.

### Ghi chú kỹ thuật khi tích hợp (áp dụng cho engine nào cũng vậy)

- Điểm nối: `make-voice-free voice <cap>.txt <cap>.wav --voice <profile>.json` – mỗi cặp (xưng hô, tên) đã dedupe ghi ra một `.txt` (dùng `doc_la` nếu có), gọi qua subprocess dạng `list[str]`. Với thu âm người thật: dùng quy trình `import` (khớp file theo tên).
- Tốc độ VoiceStudio ~30 s/câu (nạp lại mô hình mỗi lần) → 300 tên khác nhau ≈ 2,5 giờ. Mục tiêu "300 video ≤ 15 phút" chỉ tính phần render.
- OmniVoice không có seed → tạo lại sẽ ra giọng hơi khác. Giữ `.cache/` từ lúc render mẫu đến render lô để giọng khách đã duyệt là giọng được giao.
- Đầu ra WAV 48 kHz, s24le, mono, **không** chuẩn hóa âm lượng → loudnorm/ducking vẫn làm ở video-chuc-tet (FR3 AC2, AC4). Độ dài cho phép 0,3–14 s; video cần ≤ 4,0 s.
- make-voice-free chưa có đọc số tiếng Việt / từ điển phát âm (P3) → tên khó vẫn dựa vào `doc_la` + duyệt mẫu.

### Rủi ro pháp lý khác cần kiểm tra trước khi nhận đơn thật (chưa phải ý kiến luật sư)

| # | Việc | Ghi chú |
|---|---|---|
| L1 | Dữ liệu cá nhân (Luật Bảo vệ dữ liệu cá nhân 2025) | Trí là **bên xử lý dữ liệu** cho khách đặt hàng → có thỏa thuận ngắn bằng văn bản: mục đích, chỉ tên + xưng hô, xóa sau 7 ngày. |
| L2 | Giọng người sales (gói giọng thật) | Có thể bị coi là dữ liệu sinh trắc học (nhạy cảm) → đồng ý rõ ràng, lưu bằng chứng trong job, xóa mẫu giọng sau đơn. |
| L3 | Gắn nhãn nội dung AI | Pháp luật mới về công nghiệp công nghệ số/AI hướng tới bắt buộc gắn nhãn → cân nhắc thêm dòng nhỏ "Giọng đọc tạo bằng AI" (nếu dùng TTS). |
| L4 | Canva + nhạc nền | Q13; Canva Content License cho việc bán lại; nhạc tự tạo/CC0. |
| L5 | Tin nhắn hàng loạt | Tool không gửi; người sales tự chịu trách nhiệm chống tin nhắn rác → nhắc trong `README.txt` khi giao. |
| L6 | Thuế / đăng ký kinh doanh | Kê khai doanh thu cá nhân kinh doanh; kiểm tra ngưỡng chịu thuế hiện hành. |
| L7 | Hợp đồng lao động công việc chính | Kiểm tra điều khoản làm thêm/cạnh tranh (bổ sung cho quy tắc không dùng máy/thời gian nơi làm việc). |
