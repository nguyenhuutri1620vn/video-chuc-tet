# Đặc tả yêu cầu (SRS) – video-chuc-tet

| Mục | Giá trị |
|---|---|
| Phiên bản | v1.0 – 20/12/2026 (đã chốt D1–D7 trong plan.md) |
| Nguồn | [raw_requirement.md](raw_requirement.md), [PRD.md](PRD.md), CLAUDE.md |
| Ký hiệu | **[GĐ]** = giả định tạm, chờ Trí xác nhận (câu hỏi Qx trong [plan.md](plan.md)) |

---

## 1. Kiến trúc tổng quan

```
jobs/<ma_don>/config.json ─┐
templates/<template_id>/ ──┼─► make_base.py ─► jobs/<ma_don>/base.mp4  (1 lần/đơn)
photo.png ─────────────────┘                         │
                                                     ▼
jobs/<ma_don>/danh_sach.xlsx ─► make_voice_batch.py ─► audio/*.wav (+ điền cột audio)
                                                     │
                                                     ▼
                              render_batch.py ─► jobs/<ma_don>/out/*.mp4
                                                     │
                                                     ▼
                              job.py pack ─► <ma_don>_<ten_khach>.zip ─► Google Drive (tay)
                              job.py purge ─► xóa danh sách, audio, out
```

Nguyên tắc: **nền dựng một lần**, mỗi video người nhận chỉ overlay chữ (`drawtext`, `textfile=`) + ghép audio.

Đề xuất bổ sung: một CLI gom (`tet.py` hoặc `job.py`) với các lệnh con `new / validate / base / voice / preview / render / qa / pack / purge`, để Trí không phải nhớ nhiều script. Các script cũ vẫn chạy độc lập được.

## 2. Dữ liệu đầu vào

### 2.1 `config.json` (mỗi đơn một file)

| Trường | Kiểu | Bắt buộc | Mặc định | Ghi chú |
|---|---|---|---|---|
| `order_id` | string | Có | | Mã đơn, vd. `2027-001-lan-bh` |
| `customer_name` | string | Có | | Tên khách đặt hàng, dùng đặt tên zip |
| `template` | string | Có | `do_truyen_thong` | `do_truyen_thong` / `giay_cat` / `vang_kim` |
| `bg_video` | path | Không | | Ghi đè nền của template (tương đương `--bg`) |
| `sender_name` | string | Có | | |
| `sender_role` | string | Không | | |
| `sender_phone` | string | Không | | Định dạng hiển thị, vd. `0909 123 456` |
| `photo` | path | Không | | PNG/JPG; trống → dùng `initials` |
| `initials` | string | Không | Tự sinh từ `sender_name` | 1–3 ký tự |
| `subtitle` | string | Không | `Xuân Đinh Mùi 2027` | |
| `wishes` | string[] 3–5 dòng | Có | Bộ mặc định của template | Mỗi dòng ≤ 40 ký tự sau khi thay `{xung_ho}`; được dùng biến `{xung_ho}` (D4) |
| `wishes_by_group` | object | Không | | P1: `{ "VIP": [...], "doi_tac": [...] }` |
| `fonts` | object | Không | Font mặc định theo OS | `{ "title": "...", "body": "..." }` |
| `name_y` | int | Không | 700 | Chỉnh khi nền lấn vùng giữa |
| `music` | path | Không | | Nhạc nền miễn phí bản quyền |

### 2.2 Danh sách người nhận (`.xlsx` / `.csv` UTF-8)

| Cột | Bắt buộc | Ràng buộc |
|---|---|---|
| `xung_ho` | Có | Thuộc tập: chị, anh, cô, chú, bác, em, ông, bà, bạn, dì, dượng, thím, mợ; không phân biệt hoa/thường |
| `ten` | Có | 1–30 ký tự sau khi trim; chỉ chữ cái, khoảng trắng, dấu tiếng Việt; cho phép họ tên đầy đủ |
| `nhom` | Không | Phải là khóa có trong `wishes_by_group` nếu có dùng |
| `audio` | Không | Đường dẫn tương đối so với thư mục job **[GĐ]** |
| `doc_la` | Không | Cách viết cho TTS đọc đúng khi tên bị đọc sai (chỉ dùng cho giọng, không hiện lên video) |

Cấm: mọi cột chứa SĐT, email, địa chỉ. Gặp cột lạ → cảnh báo và **không đọc** cột đó.

Chuẩn hóa: trim khoảng trắng, gộp khoảng trắng kép, chuẩn hóa Unicode NFC (file Excel từ Mac hay ra NFD → dấu hiển thị sai).

## 3. Yêu cầu chức năng

Mỗi yêu cầu có tiêu chí nghiệm thu (AC) kiểm tra được.

### FR1 – Dựng video nền (P0)
Từ `config.json` + template (+ `bg_video` tùy chọn) tạo `base.mp4` 15s, có toàn bộ phần chung: tiêu đề, subtitle, trang trí, chữ ký, ảnh/initials. **Không** chứa lời chúc (vì có `{xung_ho}`, D4).
- AC1: `base.mp4` 720×1280, 30fps, đúng 15.0s (±1 frame).
- AC2: Vùng tên (y ≈ 560–760) và vùng lời chúc **trống**.
- AC3: Nền Canva khác kích thước/thời lượng → tự scale/crop về 720×1280, lặp hoặc cắt về 15s.
- AC4: Ảnh chân dung cắt tròn **[GĐ]**; logo PNG giữ nền trong suốt.

### FR2 – Render hàng loạt (P0)
Với mỗi dòng: overlay tên to ("Chị Lan"), dòng "Gửi chị Lan," và các dòng lời chúc đã thay `{xung_ho}`; ghép audio nếu có; xuất file.
- AC1: Tên file `{stt:03d}_{xung_ho}_{ten_khong_dau}.mp4`; trùng tên → STT khác nên không ghi đè.
- AC2: Cỡ chữ theo độ dài tên đầy đủ (kể cả xưng hô): ≤12 ký tự 88px, ≤18 70px, còn lại 56px; > 22 ký tự thì xuống 2 dòng (xưng hô + họ đệm / tên); không tràn lề 40px mỗi bên.
- AC3: `--workers N` chạy song song; một video lỗi không làm dừng cả lô; cuối lô in bảng tổng kết + ghi `report.csv`.
- AC4: Chạy lại (`--resume`) bỏ qua file đã có và hợp lệ.
- AC5: Text truyền qua `textfile=`; tên có `'`, `:`, `%` vẫn đúng.

### FR3 – Giọng đọc (P0)
- AC0: make-voice dùng giọng có sẵn, hoặc giọng của chính người sales khi có bằng chứng đồng ý lưu trong job (gói "giọng thật").
- AC1: `make_voice_batch.py` tạo audio "Chúc mừng năm mới {xưng hô} {tên}" cho các cặp (xưng hô, tên) **khác nhau** (dedupe), điền cột `audio`.
- AC2: Audio ghép bắt đầu ở 0.6s, chuẩn hóa âm lượng (loudnorm), cắt nếu dài quá 4.0s và cảnh báo.
- AC3: Không có audio → video không giọng hoặc chỉ nhạc nền; luôn có stream audio (im lặng) để Zalo không lỗi.
- AC4: Có nhạc nền + giọng → nhạc tự giảm âm khi có giọng (ducking).
- AC5: Xuất file `tts_check.html`/danh sách để Trí nghe nhanh từng tên khác nhau.

### FR4 – Duyệt mẫu (P0)
- AC1: `--preview 3` render 3 video đầu (hoặc `--preview-rows 5,12,40` chọn dòng có tên khó) vào `preview/`.
- AC2: Thời gian ≤ 1 phút kể cả dựng nền.

### FR5 – Nhiều mẫu nền (P0)
- AC1: 3 template: `do_truyen_thong` (tự vẽ), `giay_cat` (Canva), `vang_kim` (tự vẽ).
- AC2: Mỗi template là một thư mục `templates/<id>/` với `template.json` (màu, font, vị trí, nền) → thêm mẫu mới không sửa code.

### FR6 – Lời chúc theo nhóm (P1)
- AC1: Dòng có `nhom` dùng `wishes_by_group[nhom]`, không có → `wishes`.
- AC2: Dựng một `base` cho mỗi nhóm (không dựng lại cho từng người).

### FR7 – Đóng gói (P0)
- AC1: Zip `out/` thành `<order_id>_<customer_name_khong_dau>.zip`, kèm `README.txt` hướng dẫn gửi qua Zalo.
- AC2: Nếu > 1 GB **[GĐ]** thì chia nhiều zip.

### FR8 – Xóa dữ liệu (P0)
- AC1: `purge <ma_don>` xóa danh sách, audio, out, zip, ảnh; giữ lại `config.json` đã xóa trường cá nhân + `log` thống kê (số video, ngày giao) **[GĐ]**.
- AC2: `purge --due` liệt kê/xóa các đơn đã giao ≥ 7 ngày (đọc `delivered_at` trong `job.json`), hỏi xác nhận.

### FR9 – Kiểm tra dữ liệu đầu vào (P0, bổ sung)
- AC1: Báo lỗi theo dòng: thiếu cột, xưng hô lạ, tên rỗng, tên có số/ký tự lạ, trùng lặp, tên quá dài, file audio không tồn tại, cột nhạy cảm.
- AC2: Kiểm tra config: ảnh tồn tại, font có đủ glyph tiếng Việt, số dòng lời chúc, độ dài mỗi dòng.
- AC3: Chạy tự động trước `base`/`render`; có lỗi → dừng, cảnh báo → tiếp tục.

### FR10 – Quản lý job (P0, bổ sung)
- AC1: `new <ma_don>` tạo `jobs/<ma_don>/` với config mẫu, `job.json` (trạng thái: new → validated → previewed → approved → rendered → delivered → purged).
- AC2: `status` liệt kê tất cả đơn + trạng thái + số video.

### FR11 – QA tự động (P1, bổ sung)
- AC1: `ffprobe` mọi file: đúng kích thước, 15s, có audio, dung lượng trong khoảng.
- AC2: Tạo contact sheet (lưới ảnh khung giây 2) để Trí lướt mắt toàn bộ tên trong 1 ảnh.

## 4. Yêu cầu phi chức năng

| ID | Yêu cầu | Đo bằng |
|---|---|---|
| NFR1 | 300 video ≤ 15 phút (≈ 3s/video) trên laptop 4 nhân, không GPU NVIDIA (CPU `libx264`) | Benchmark tuần 1 |
| NFR2 | MP4 H.264 + AAC, 720×1280, 30fps, `yuv420p`, `+faststart`, 1–2 MB | ffprobe |
| NFR3 | Tiếng Việt có dấu đúng (NFC), viền + quầng tối, đọc được trên mọi nền | Ảnh giây 2/8/13 |
| NFR4 | Chạy Windows/macOS/Linux; font, ffmpeg cấu hình được | Chạy thử ≥ 2 OS |
| NFR5 | Không gửi tin hàng loạt; không thu SĐT/email/địa chỉ | Review code |
| NFR6 | Dữ liệu khách không vào git | `.gitignore` |
| NFR7 | Lệnh có log rõ ràng tiếng Việt, mã thoát khác 0 khi lỗi | |
| NFR8 | Tái lập: cùng input → cùng output | |

## 5. Mốc thời gian trong video (chuẩn dùng chung)

| Khoảng | Nội dung | Hằng số |
|---|---|---|
| 0.0–4.4s | Tiêu đề + subtitle; tên to giữa màn hình (từ khung đầu, làm ảnh xem trước trên Zalo) | `T_NAME=(0.0,4.4)` |
| 0.6s | Giọng đọc bắt đầu | `T_VOICE=0.6` |
| 4.6–11.4s | "Gửi chị Lan," + lời chúc hiện lần lượt | `T_WISH=(4.6,11.4)` |
| 11.6–15.0s | Chữ ký | `T_SIGN=(11.6,15.0)` |

Hằng số đặt ở **một module chung** (`common.py`) thay vì lặp ở 2 file – tránh lệch.

Quy tắc viết hoa: tên to viết hoa chữ cái đầu xưng hô ("Chị Lan"); trong câu giữ thường ("Gửi chị Lan,"). Tên được viết hoa chữ cái đầu mỗi từ.

## 6. Ràng buộc & tuân thủ
- Chỉ dùng ảnh/giọng của chính khách đặt hàng, có đồng ý (lưu bằng chứng đồng ý: tin nhắn/biểu mẫu).
- Nhạc nền miễn phí bản quyền hoặc tự tạo; ghi nguồn trong `templates/<id>/LICENSE.txt`.
- Kiểm tra Canva Content License cho việc bán video chứa phần tử Canva.
- Dữ liệu cá nhân: chỉ tên + xưng hô (+ nhóm), xóa sau 7 ngày kể từ giao.
- Không dùng máy/thời gian công ty.
