# Raw Requirement – Dịch vụ video chúc Tết cá nhân hóa

## 1. Bối cảnh
- Bán dịch vụ video chúc Tết Đinh Mùi 2027 (mùng 1 = 06/02/2027) cho người làm sales và đơn vị có chăm sóc khách hàng: tư vấn viên bảo hiểm, ngân hàng, môi giới BĐS, sales ô tô, spa, nha khoa, gym.
- Mỗi khách hàng của họ nhận **một video riêng**: giọng đọc gọi đúng tên, tên hiện trên màn hình, kèm ảnh/logo và lời chúc của đơn vị gửi.
- Thông điệp bán hàng: ngoài quà tặng vật chất, chăm sóc tinh thần (được nhớ tên, được quan tâm) là quyết định đúng.
- Hạn chót: nhận đơn đến ~28/01/2027, giao xong trước 03/02/2027.

## 2. Đối tượng sử dụng
| Vai trò | Mô tả |
|---|---|
| Người vận hành (Trí) | Nhận đơn, chạy tool, kiểm tra, giao file |
| Khách đặt hàng | Người sales / đơn vị: cung cấp thông tin người gửi + danh sách người nhận |
| Người nhận | Khách hàng của khách đặt hàng, xem video trên điện thoại qua Zalo/email |

## 3. Đầu vào
### 3.1 Thông tin người gửi (`config.json`, mỗi khách đặt hàng một file)
- `sender_name`, `sender_role`, `sender_phone`
- `photo` (ảnh chân dung hoặc logo, tùy chọn) – nếu trống thì dùng chữ viết tắt `initials`
- `wishes`: 3–5 dòng lời chúc, không chứa xưng hô cụ thể (dùng chung cho mọi người nhận)
- `subtitle`: mặc định "Xuân Đinh Mùi 2027"
- Mẫu nền được chọn (template id)

### 3.2 Danh sách người nhận (`danh_sach.xlsx` hoặc `.csv`)
| Cột | Bắt buộc | Ví dụ |
|---|---|---|
| `xung_ho` | Có | chị, anh, cô, chú, bác, em |
| `ten` | Có | Lan, Ngọc Hương |
| `nhom` | Không | VIP, khach_moi, doi_tac (chọn lời chúc theo nhóm – giai đoạn sau) |
| `audio` | Không | đường dẫn file giọng đọc tên (do make-voice tạo) |

- KHÔNG nhận số điện thoại, email, địa chỉ của người nhận.

### 3.3 Video nền
- Tự vẽ bằng code (mặc định), hoặc
- Video nền xuất từ Canva (khổ dọc 9:16, không chữ, chừa trống 1/3 giữa màn hình) truyền qua `--bg`.

## 4. Đầu ra
- MP4, H.264 + AAC, khổ dọc 720×1280, 30fps, dài 15 giây, dung lượng ~1–2 MB/video.
- Tên file: `{stt:03d}_{xung_ho}_{ten_khong_dau}.mp4` (vd. `003_co_Ngoc_Huong.mp4`).
- Giao dạng thư mục/zip qua Google Drive.

## 5. Kịch bản video (timeline)
| Thời gian | Nội dung |
|---|---|
| 0.0–4.4s | Tiêu đề "CHÚC MỪNG NĂM MỚI" + subtitle; **tên to giữa màn hình** ("Chị Lan"), giọng đọc "Chúc mừng năm mới chị Lan" bắt đầu ở 0.6s |
| 4.6–11.4s | Dòng "Gửi chị Lan," + các dòng lời chúc hiện lần lượt |
| 11.6–15.0s | Chữ ký: ảnh/initials, "Thân chúc,", tên, chức danh, SĐT người gửi |

## 6. Yêu cầu chức năng
- **FR1 – Dựng video nền:** từ `config.json` (+ `--bg` tùy chọn) tạo `base.mp4` một lần cho mỗi khách đặt hàng.
- **FR2 – Render hàng loạt:** đọc danh sách, chèn tên vào 2 vị trí, ghép audio nếu có, chạy song song nhiều luồng.
- **FR3 – Giọng đọc:** tạo file TTS "Chúc mừng năm mới {xưng hô} {tên}" bằng make-voice; ghép vào video ở 0.6s. Nếu không có audio thì xuất video không giọng (hoặc nhạc nền chung).
- **FR4 – Duyệt mẫu:** lệnh render nhanh 3 video đầu tiên để khách duyệt trước khi render cả lô.
- **FR5 – Nhiều mẫu nền:** tối thiểu 3 mẫu (đỏ truyền thống, giấy cắt Canva, vàng kim sang trọng).
- **FR6 – Lời chúc theo nhóm (giai đoạn 2):** chọn bộ `wishes` theo cột `nhom`.
- **FR7 – Đóng gói giao hàng:** nén thư mục output thành zip theo tên khách đặt hàng.
- **FR8 – Xóa dữ liệu:** lệnh xóa danh sách + output của một đơn sau khi giao 7 ngày.

## 7. Yêu cầu phi chức năng
- Tốc độ: 300 video ≤ 15 phút trên laptop thường (base dựng 1 lần, mỗi video chỉ overlay chữ + ghép tiếng).
- Chữ tiếng Việt có dấu hiển thị đúng; tên dài tự giảm cỡ chữ (≤12 ký tự: 88px, ≤18: 70px, còn lại 56px).
- Chữ phải đọc rõ trên mọi nền (viền + quầng tối).
- Chạy được trên Windows/macOS/Linux (đường dẫn font cấu hình được).
- Không tự động gửi tin nhắn hàng loạt qua Zalo – người sales tự gửi.

## 8. Ràng buộc & đạo đức
- Chỉ dùng ảnh/giọng của chính người đặt hàng, có đồng ý. Không dựng mặt/giả giọng người khác.
- Nhạc nền phải miễn phí bản quyền hoặc tự tạo; kiểm tra điều khoản thương mại của Canva.
- Danh sách khách hàng là dữ liệu cá nhân: chỉ lưu tên + xưng hô, xóa sau khi giao.

## 9. Bảng giá (tham khảo)
| Gói | 100 video | 300 video |
|---|---|---|
| Cơ bản (mẫu có sẵn, giọng máy) | 399k | 899k |
| Thương hiệu (ảnh, logo, lời chúc riêng) | 599k | 1,3tr |
| Giọng thật (sales thu câu chung) | 799k | 1,6tr |
| Team ≥10 người | giảm 20–30% | |

## 10. Rủi ro đã biết
- TTS đọc sai tên riêng (Ngọc, Huệ, Khuê, Thục…) → luôn gửi 3 video mẫu duyệt trước; có gói "chỉ hiện chữ".
- Video nền AI có thể lấn vào vùng giữa → cho phép chỉnh tọa độ `y` của tên.

## 11. Trạng thái hiện tại
- Đã có: `make_base.py` (nền tự vẽ + `--bg`), `render_batch.py` (Excel → video, cột `audio` tùy chọn), `config.json` mẫu, `danh_sach.xlsx` mẫu.
- Đã có nền Canva "giấy cắt" (cần tải về thủ công).
- Chưa có: tích hợp make-voice tự động, lệnh duyệt mẫu, nhiều template, lời chúc theo nhóm, đóng gói/xóa dữ liệu.
