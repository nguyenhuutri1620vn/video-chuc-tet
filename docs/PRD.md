# PRD – Dịch vụ video chúc Tết cá nhân hóa (Tết Đinh Mùi 2027)

| Mục | Giá trị |
|---|---|
| Phiên bản | v1.0 (đã chốt D1–D7; còn một số câu hỏi kinh doanh – mục 11) |
| Ngày | 20/12/2026 |
| Chủ sản phẩm / vận hành | Trí |
| Tài liệu liên quan | [raw_requirement.md](raw_requirement.md), [requirements.md](requirements.md), [plan.md](plan.md) |

---

## 1. Vấn đề

Người làm sales và các đơn vị có chăm sóc khách hàng (bảo hiểm, ngân hàng, BĐS, ô tô, spa, nha khoa, gym) gửi lời chúc Tết theo kiểu **một tin nhắn/thiệp chung cho tất cả**. Người nhận thấy rõ đây là tin nhắn hàng loạt nên ít cảm xúc, dễ bỏ qua.

Muốn làm video riêng cho từng người thì quá tốn công: 100–300 khách × dựng video thủ công là không khả thi với một người sales.

## 2. Giải pháp

Dịch vụ "làm hộ" (done-for-you): khách đặt hàng gửi thông tin người gửi + danh sách tên người nhận → Trí chạy tool → giao lại **một video 15 giây riêng cho từng người nhận**, trong đó:

- Tên người nhận hiện to giữa màn hình ("Chị Lan") và trong lời chúc ("Gửi chị Lan,").
- Giọng đọc gọi đúng tên: "Chúc mừng năm mới chị Lan".
- Ảnh/logo, lời chúc, chữ ký và số điện thoại của người gửi.

Thông điệp bán hàng: *quà vật chất ai cũng tặng; được nhớ tên và được quan tâm mới là điều khách nhớ.*

## 3. Mục tiêu & chỉ số thành công

| Mục tiêu | Chỉ số | Mục tiêu đặt ra |
|---|---|---|
| Kinh doanh | Số đơn đã giao trước 03/02/2027 | *(cần Trí chốt – xem Q1)* |
| Vận hành | Thời gian từ lúc nhận đủ dữ liệu → giao | ≤ 24 giờ cho đơn ≤ 300 video |
| Hiệu năng | Render 300 video | ≤ 15 phút trên laptop thường |
| Chất lượng | Tỷ lệ video phải làm lại do lỗi tool (sai dấu, tràn chữ, lệch tiếng) | < 1% |
| Chất lượng | Tỷ lệ đơn khách yêu cầu sửa sau khi đã duyệt mẫu | < 10% |
| Tuân thủ | Đơn đã xóa dữ liệu sau giao 7 ngày | 100% |

## 4. Người dùng

| Vai trò | Nhu cầu chính | Điểm đau |
|---|---|---|
| **Người vận hành (Trí)** | Xử lý nhiều đơn song song nhanh, ít lỗi, ít thao tác tay | Mùa cao điểm ngắn (~5 tuần), không có thời gian sửa tay từng video |
| **Khách đặt hàng** (sales/đơn vị) | Video đẹp, đúng tên, đúng thương hiệu; nhận file sẵn để gửi qua Zalo | Sợ TTS đọc sai tên khách VIP; không rành kỹ thuật |
| **Người nhận** | Xem nhanh trên điện thoại, thấy tên mình, cảm thấy được quan tâm | Xem trên Zalo, nhiều khi tắt tiếng; mạng 4G |

## 5. Phạm vi

### 5.1 Trong phạm vi (MVP – phải có trước khi mở bán)
1. Dựng video nền một lần cho mỗi đơn (tự vẽ hoặc nền Canva).
2. Render hàng loạt từ Excel/CSV, chèn tên 2 vị trí, ghép giọng đọc nếu có.
3. Tạo giọng đọc tự động qua make-voice cho cả danh sách.
4. Render 3 video mẫu để khách duyệt.
5. Tối thiểu 3 mẫu nền: đỏ truyền thống, giấy cắt (Canva), vàng kim.
6. Quản lý theo đơn (`jobs/<ma_don>/`), đóng gói zip, xóa dữ liệu sau giao.

### 5.2 Giai đoạn 2 (nếu còn thời gian trước 15/01/2027)
- Lời chúc theo nhóm (`nhom`: VIP, khách mới, đối tác).
- Mẫu nền thứ 4 (pháo hoa giao thừa).
- Gói "giọng thật" (make-voice đọc bằng giọng của chính người sales, có đồng ý).

### 5.3 Ngoài phạm vi (không làm)
- Tự động gửi tin nhắn hàng loạt qua Zalo/SMS/email.
- Thu thập số điện thoại, email, địa chỉ người nhận.
- Dựng mặt (deepfake) hoặc nhân bản giọng người không phải khách đặt hàng.
- Web app cho khách tự đặt hàng, cổng thanh toán (năm 2027 vận hành thủ công).

## 6. Hành trình khách hàng (end-to-end)

```
Khách liên hệ (Zalo/FB)
  → Trí gửi bảng giá + video demo 3 mẫu
  → Khách chọn gói, chọn mẫu, gửi: thông tin người gửi + ảnh/logo + file danh sách
  → Trí tạo job, kiểm tra dữ liệu (validate)        ── lỗi → báo khách sửa
  → Render 3 video mẫu → gửi khách duyệt             ── sai tên/giọng → sửa, render lại mẫu
  → Khách duyệt + thanh toán (*xem Q6*)
  → Render cả lô → QA lấy mẫu → zip → Google Drive → gửi link
  → Khách tự gửi cho từng người nhận
  → Sau 7 ngày: xóa dữ liệu đơn
```

## 7. Gói dịch vụ (tham khảo)

| Gói | Nội dung | 100 video | 300 video |
|---|---|---|---|
| Cơ bản | Mẫu có sẵn, lời chúc mặc định, giọng máy | 399k | 899k |
| Thương hiệu | + ảnh/logo, lời chúc riêng | 599k | 1,3tr |
| Giọng thật | + giọng của chính người sales (có đồng ý) | 799k | 1,6tr |
| Team ≥ 10 người | Giảm 20–30% | | |

Cần bổ sung: gói "chỉ hiện chữ" (không giọng) – dùng khi TTS đọc sai tên; đơn giá cho đơn lẻ < 100 và > 300 (xem Q5).

> **Lưu ý (20/12/2026):** gói Cơ bản và Giọng thật chưa được bán với giọng từ make-voice-free hiện tại – mô hình OmniVoice cấm dùng thương mại (CC-BY-NC-4.0). Mô tả "giọng máy" / "giọng thật" phụ thuộc nguồn giọng chốt ở Q17 ([plan.md](plan.md)).

## 8. Yêu cầu chính (tóm tắt – chi tiết ở requirements.md)

| ID | Tên | Ưu tiên |
|---|---|---|
| FR1 | Dựng video nền từ config | P0 |
| FR2 | Render hàng loạt song song | P0 |
| FR3 | Tạo & ghép giọng đọc tên | P0 |
| FR4 | Duyệt 3 video mẫu | P0 |
| FR5 | 3 mẫu nền | P0 |
| FR7 | Đóng gói zip | P0 |
| FR8 | Xóa dữ liệu đơn | P0 |
| FR9 | Kiểm tra dữ liệu đầu vào (validate) | P0 *(mới bổ sung)* |
| FR10 | Quản lý job theo mã đơn | P0 *(mới bổ sung)* |
| FR6 | Lời chúc theo nhóm | P1 |

## 9. Rủi ro & giảm thiểu

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| TTS đọc sai tên riêng (Ngọc, Huệ, Khuê, Thục…) | Cao | Duyệt 3 mẫu; nghe lại tất cả tên **khác nhau** (không phải tất cả video); cột ghi đè cách đọc; gói "chỉ hiện chữ" |
| Không kịp mùa (thị trường chỉ mở ~5 tuần) | Cao | MVP xong trước 05/01/2027; mở bán bằng demo ngay khi có FR1–FR4 |
| Không đạt 15 phút / 300 video | TB | Đo sớm ở tuần 1; tối ưu bằng chỉ encode lại đoạn có tên, ghép đoạn chữ ký bằng stream copy |
| Nền Canva/AI lấn vùng tên | TB | Cho chỉnh `name_y` trong config; quầng tối sau chữ |
| Bản quyền nhạc nền / mẫu Canva khi bán lại | TB | Chỉ dùng nhạc tự tạo/CC0; đọc điều khoản Canva Content License trước khi bán |
| Lộ dữ liệu khách hàng | TB | Chỉ lưu tên + xưng hô; `.gitignore`; lệnh xóa đơn; không đưa lên git |
| Thumbnail Zalo lấy khung đầu không có tên | TB | Đã chốt: hiện tên từ frame 0 (D3) |
| Làm trên máy công ty | Cao (pháp lý) | Đang tạm làm trên máy hiện tại; chuyển sang máy cá nhân trước khi nhận đơn thật (D2) |
| Giấy phép TTS/giọng có sẵn cấm dùng thương mại | **Đã xảy ra** (pháp lý) | Q4b đã trả lời (20/12): OmniVoice trong make-voice-free là CC-BY-NC-4.0 → không dùng cho đơn trả tiền. Chốt nguồn giọng hợp lệ (Q17) trước 05/01; chưa có thì bán gói "chỉ hiện chữ". Chi tiết: [plan.md](plan.md#kiểm-tra-make-voice-free-20122026) |
| Dữ liệu cá nhân, giọng sales, nhãn AI, thuế, hợp đồng lao động | TB (pháp lý) | Checklist L1–L7 trong [plan.md](plan.md#kiểm-tra-make-voice-free-20122026) |

## 10. Mốc thời gian

| Mốc | Ngày | Kết quả |
|---|---|---|
| M0 – Chốt PRD | 22/12/2026 | Trả lời câu hỏi mở |
| M1 – Lõi render | 27/12/2026 | FR1, FR2, FR9 chạy được, đo hiệu năng |
| M2 – Sẵn sàng bán (MVP) | 05/01/2027 | FR3, FR4, FR5, FR7, FR8, FR10; 3 video demo |
| M3 – Đơn thử (pilot) | 10/01/2027 | 1–2 đơn thật, rút kinh nghiệm |
| M4 – Chốt nhận đơn | 28/01/2027 | |
| M5 – Giao xong | 03/02/2027 | |
| M6 – Xóa dữ liệu & tổng kết | 13/02/2027 | |

Kế hoạch chi tiết: [plan.md](plan.md).

## 11. Câu hỏi mở

Quyết định đã chốt và câu hỏi còn mở: [plan.md](plan.md#quyết-định-đã-chốt-20122026). Giả định tạm còn lại được đánh dấu **[GĐ]** trong requirements.md.
