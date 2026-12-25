# Người dùng cuối dùng sản phẩm như thế nào? (đánh giá 17/12/2026)

Người dùng cuối = nhân viên văn phòng dự án: tra tiến độ khách, hỏi về hồ sơ và luật, nạp giấy tờ scan. Họ không cần biết RAG, Qdrant hay LLM.

## 1. Một ngày làm việc điển hình

| Bước | Người dùng làm gì | Hệ thống làm gì | Thời gian (đo 17/12) |
|---|---|---|---|
| Mở máy | Bấm đúp biểu tượng **Trợ lý hồ sơ BĐS** trên Desktop (app desktop, không cần trình duyệt) | Màn hình chờ tự bật Docker/Qdrant, kiểm PostgreSQL + Tesseract, bật llama-server cấu hình E; mở app rồi nạp sẵn mô hình tìm kiếm ở nền | 1–3 phút nếu LLM chưa chạy; vài giây nếu đã chạy |
| Xem việc gấp | Trang **Tiến độ khách** → 3 ô màu trên cùng (quá hạn / sắp đến hạn / mốc sắp tới), bấm ô để lọc danh sách | Lấy từ CSDL, không qua LLM | tức thì |
| Hỏi về một khách | Chọn khách bên trái → **Hỏi về khách này** (hiện 4 câu gợi ý theo khách), hoặc gõ “KH001 đóng cọc vậy có đúng luật không?” | Viết lại câu hỏi → lập kế hoạch → CSDL + hồ sơ + luật → xếp hạng → viết trả lời → tự kiểm | trung bình 36 s/câu (cấu hình G); câu dài tới ~110 s |
| Kiểm chứng | Bấm nút **N nguồn** dưới câu trả lời → ngăn bên phải → **Xem đoạn trích** / **Xem trang gốc** / **Mở giấy tờ gốc** | Mở đúng trang PDF luật hoặc giấy tờ hồ sơ | tức thì |
| Hỏi tiếp | “Còn KH002 thì sao?”; xem lại cuộc cũ ở mục **Gần đây** trên thanh bên | Hiểu theo lịch sử hội thoại (trong cùng lần mở app) | như trên |
| Nạp giấy scan mới | Trang **Tài liệu** → kéo file → xem chữ OCR + trường đoán → sửa → **Duyệt** | OCR Tesseract, đoán mã KH / tên giấy / ngày, nhúng vào kho | 1–6 s/file OCR; sau Duyệt tìm được ngay |
| Hỏi về giấy chưa nạp | Kéo ảnh/PDF thẳng vào khung chat (hoặc bấm kẹp giấy) rồi hỏi | Đọc tạm, nguồn ghi [T…] “chưa duyệt” | vài giây + thời gian trả lời |
| Sửa dữ liệu khách | **Cài đặt › Sửa dữ liệu khách** (đóng Excel trước), ghi lý do, Lưu | Ghi Excel, nạp lại CSDL, ghi nhật ký cũ → mới | vài giây |

## 2. Cái gì đã dễ dùng

- **Một chỗ hỏi tất cả**: tiến độ, hồ sơ, luật trong cùng khung chat; không phải chọn “tìm ở đâu”.
- **Có gợi ý câu hỏi** trên trang Hỏi đáp và theo từng khách: người mới không phải nghĩ cách hỏi.
- **Câu trả lời có nguồn bấm được** tới trang PDF gốc: nhân viên kiểm lại được trước khi nói với khách. Trích dẫn đúng 89% (G).
- **Biết nói “chưa biết”**: 5/5 câu ngoài phạm vi trả lời đúng là chưa có căn cứ; 0 câu dùng số liệu luật đã hết hiệu lực.
- **Biết hỏi lại** khi mơ hồ (ví dụ 3 khách tên “Vy”).
- **OCR có bước duyệt**: người dùng thấy chữ máy đọc và sửa trước khi vào kho; gỡ được nếu nạp nhầm.

## 3. Cái gì còn khó (thật)

| Vấn đề | Ảnh hưởng tới người dùng | Mức |
|---|---|---|
| Chờ lâu: trung bình 36 s, có câu ~110 s | Nhân viên đang nghe điện thoại khách sẽ thấy chậm | Cao |
| Chỉ 1 người hỏi một lúc (`-np 1`, 1 GPU 8 GB) | Hai người cùng hỏi thì người sau phải chờ | Cao nếu nhiều người dùng |
| ~~Phải bật bằng script PowerShell~~ → **đã có app desktop + biểu tượng, tự bật dịch vụ** (17/12). Còn lại: PostgreSQL nếu tắt thì cần quyền Admin để bật | Ít gặp | Thấp |
| Câu liệt kê dài (vd. “30 ngày tới ai phải nộp hồ sơ sang tên”) có lúc thiếu khách (TD15) | Sai kiểu “bỏ sót” khó tự phát hiện | Trung bình |
| Dữ liệu nguồn lệch nhau (KH044: Excel ≠ hợp đồng docx) | Câu trả lời đúng theo một nguồn nhưng sai theo nguồn kia | Trung bình – lỗi dữ liệu, không phải lỗi app |
| Dashboard sửa Excel yêu cầu đóng file Excel | Quên đóng → lưu không được | Thấp (đã có thông báo) |

## 4. Đề xuất để người không rành kỹ thuật dùng được (chưa làm – cần duyệt)

1. **Bật tự động khi mở máy**: đặt `khoi_dong.ps1 -App` vào Task Scheduler (chạy khi đăng nhập) + bật “Start Docker Desktop when you sign in”. Người dùng chỉ mở trình duyệt.
2. **Trả lời ngay cho câu tra cứu thuần**: câu chỉ hỏi tiến độ/danh sách (nhóm Tiến độ) trả bảng từ CSDL trước, LLM viết lời bình sau → còn vài giây thay vì 20–40 s.
3. **Hiện chữ dần (streaming)** khi LLM viết, để người dùng thấy có tiến triển.
4. **Bảng liệt kê do code dựng** (không để LLM chép lại danh sách) → hết lỗi bỏ sót kiểu TD15.
5. **Hàng đợi có báo vị trí** khi nhiều người cùng hỏi (“đang có 1 câu trước bạn”).
6. **Một nút “Kiểm tra hệ thống”** trên giao diện (Qdrant / CSDL / LLM xanh-đỏ) thay vì đọc log.
