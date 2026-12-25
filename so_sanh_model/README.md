# so_sanh_model – so các model online miễn phí

Việc đem ra so: đọc tin nhắn / đoạn hồ sơ rồi trả JSON để điền giấy. Các model nhận cùng lời nhắc, cùng 32 câu.
Mọi tên, CCCD, SĐT, địa chỉ trong bộ thử đều bịa.

| File | Việc |
|---|---|
| `bo_thu.json` | 24 tin nhắn + 8 đoạn hồ sơ kèm đáp án (sửa trong `tao_bo_thu.py`) |
| `loi_nhac.md` | lời nhắc chung |
| `mo_hinh.json` | danh sách model; thêm một mục là có thêm model để so |
| `chay.py` | chạy một model → `ket_qua/<tên>.jsonl`, chạy lại thì làm tiếp câu còn thiếu |
| `cham.py` | chấm bằng code → `ket_qua/bao_cao.html` đặt cạnh nhau từng câu |

```powershell
cd D:\group_project_v2\so_sanh_model
..\bds_rag\.venv\Scripts\python -X utf8 chay.py qwen4
..\bds_rag\.venv\Scripts\python -X utf8 chay.py nemotron
..\bds_rag\.venv\Scripts\python -X utf8 cham.py
```

- Mọi model gọi qua API miễn phí, không có model chạy trên máy. Phần gọi nằm ở `../tro_ly_chung/goi_api.py`.
- `qwen4` (Qwen4-35B-A3B trên NVIDIA Build) cần dòng `NVIDIA_API_KEY_1=...` (thêm được `_2`, `_3`…) trong `bds_rag/.env`.
- `groq_qwen` (Qwen3.8-27B trên Groq) cần dòng `GROQ_API_KEY=...` trong `bds_rag/.env`. Miễn phí 10 lượt/phút, 100 lượt/ngày, 8.000 token/phút; app chạy bộ thử 9 câu/phút (khoảng 4 phút). Lượt được trả dần, khoảng 14 phút thêm một lượt, không cấp lại cả 100 cùng lúc.
- `nemotron` cần dòng `OPENROUTER_API_KEY_2=...` trong `bds_rag/.env`. Một lượt chạy tốn 32/50 lượt miễn phí mỗi ngày.

## App desktop

Bấm đúp `mo_app.bat` (cần PostgreSQL đang chạy; không cần Docker, Qdrant hay Qwen).

| Trang | Việc |
|---|---|
| Trò chuyện | hỏi nhà đất, luật hoặc việc của khách: `tro_ly_chung/dieu_phoi.py` chọn trợ lý theo prompt; nút + để đính kèm giấy tờ. Soạn giấy: nói cần gì → gợi ý và soạn luôn → xem trang giấy bên phải → sửa bằng chat hoặc bảng → lưu Word |
| Nhà đất | lọc theo quận, loại, sổ, giá; xem tin; bấm để hỏi pháp lý và giấy tờ của tin đó |
| Hồ sơ khách | khách đã làm giấy trong app: đang ở bước nào, giấy nào, các bản đã sửa; mở lại để sửa tiếp |
| Tài liệu | kéo thả PDF, ảnh, Word, Excel → đọc chữ trên máy → xem lại mục chưa chắc → duyệt và lưu |
| Đề cử giấy | chọn khách → giấy của giai đoạn hiện tại, bấm Điền giấy; không gọi model |
| So sánh model | chạy 32 câu có đáp án, đặt các model cạnh nhau; đọc thử một tin trên mọi model |
| Model | chọn model, thêm model miễn phí từ OpenRouter, thử kết nối |

- `ung_dung.py`: giao diện. Xử lý nằm ở `../dien_ho_so/`, kiểu dáng dùng lại từ `../bds_rag/desktop/`.
- File tạo ra: `ket_qua/giay/`. Model đang chọn lưu ở `cai_dat_app.json`. Nhật ký lỗi: `ket_qua/app.log`.
- `trang_chung.py`: trò chuyện chung, trang Nhà đất, Hồ sơ khách, Tài liệu.
- `kho_chat.py`: lịch sử trò chuyện (cột trái, mục Gần đây) ở `ket_qua/tro_chuyen/`, mã hóa bằng tài khoản Windows đang dùng; chép sang máy khác thì không mở được. Bấm chuột phải để xóa. Bản nháp đang soạn được lưu cùng cuộc trò chuyện (`nho.nhap_giay`), kể cả khi chưa có khách: mở lại thì app dựng lại file Word, hiện ở khung bên phải và có thẻ file trong khung chat, sửa hoặc lưu tiếp được. Đã lưu thì hiện file đã lưu; file bị xóa thì báo. Bản nháp đã bỏ, và các cuộc trước ngày 25/12/2026, không có phần này.
- Bản nháp Word sửa được bằng lời nhắn: chữ, dòng, điều khoản, bảng, định dạng ("sửa dòng 2 điều 6 thành …", "thêm vào điều 7: …", "đổi hết 'Bên A' thành 'Bên bán'", "thêm 2 dòng vào bảng", "in đậm điều 4", "đánh lại số điều", "hoàn tác", "trả điều 6 về như mẫu"). Chỗ đã sửa tô xanh trong bản nháp. Cách làm: `../dien_ho_so/README.md`, mục Sửa nội dung bản nháp. Chưa sửa được ảnh, logo, con dấu, chữ ký.
- Chọn căn bằng mã, số thứ tự hoặc tên ("chọn nhà Lạc Long Quân"): app giới thiệu thông số, pháp lý, điều tin chưa nêu và việc tiếp theo.
- Trước khi soạn giấy, app đọc lại các câu đã nhắn trong cuộc trò chuyện (`../tro_ly_chung/so_nho.py`, chạy trên máy) và ghi ở đầu câu trả lời những gì đã lấy. Cuộc trò chuyện cũ mở lại cũng dùng được.
- Ô chat nhận ảnh dán (Ctrl+V) và file kéo thả. Chữ trong ảnh đọc trên máy, không gửi lên mạng; câu nhắn kèm theo được gửi đi sau khi đọc xong.
- Trong câu trả lời luật, bấm [L1] hoặc “Đọc cả điều” để xem đoạn trích và toàn văn điều đó.
- App mở kèm API trên máy này ở `http://127.0.0.1:8765` (`/chia`, `/hoi`), hợp đồng ở `../tro_ly_chung/openapi.yaml`. Đóng app thì API tắt.
- `kiem_app.py`: tự bấm qua app với model giả, không tốn lượt. Tám phần `kiem_app 1` … `8` chạy song song được.
- Gửi lên mạng (NVIDIA, Groq hoặc OpenRouter, tùy model đang chọn) gồm: tin nhắn; đoạn luật tìm được; khi hỏi nội dung giấy của khách thì thêm tối đa 7.000 ký tự trích từ giấy, đã thay tên, số giấy tờ, điện thoại, tài khoản, email, địa chỉ, ngày sinh bằng ký hiệu; khi hỏi luật về tiền của khách thì thêm số tiền, tỷ lệ, ngày. Tin nhắn gửi cho model điều phối giữ nguyên lời bạn gõ, gồm cả mã hay tên khách bạn viết. Chỉ nhắn dữ liệu giả lập.

Cách nói trong Trò chuyện (chỉ câu cần model đọc mới tốn lượt):

| Câu | App làm | Gọi model |
|---|---|---|
| "có khách mới tên …, số điện thoại …, muốn mua nhà tầm 7 tỷ ở Cầu Giấy" | tạo khách, lưu vào CSDL, rồi tìm nhà | thường không |
| "khách ưng căn này", "mai đặt cọc", "tuần sau ký hợp đồng" | chuyển bước, đề cử giấy của bước đó, nhắc luật liên quan | thường không |
| "tôi có 1 khách hàng tên là … mua 1 căn nhà ở Cầu Giấy với số tiền là 5 tỷ" | tạo khách, đưa căn (hoặc căn gần nhất), nêu giai đoạn, đề cử mẫu trong kho | không |
| "mai dẫn khách đi xem HN-060" | sang bước Xem nhà, đề cử phiếu tư vấn và biên bản dẫn khách xem nhà | không |
| "soạn đi", hoặc bấm tên giấy | soạn bản nháp Word của các mẫu vừa đề cử, mở bên phải | không |
| "chủ nhà tên …, CCCD …", "sổ số …", "giá chốt …", "dùng TL0005 cho chủ nhà" | điền vào phần bên bán của nhà mua lại | không |
| "đồng ý" | lưu file Word | không |
| "chủ nhà chỉ viết giấy tay, không có sổ" | khung đỏ cảnh báo pháp lý kèm điều khoản | không |
| "KH022 giờ cần giấy tờ gì?" | gợi ý mẫu trong kho theo giai đoạn; "soạn đi" thì làm các giấy bắt buộc | có |
| "cần thêm phụ lục giá bán" | cộng vào bộ đang soạn; số tiền, ngày ký của giấy nào giữ ở giấy đó | có |
| "sửa nơi lập giấy thành Hà Nội" | sửa đúng mục có tên đó (tên lấy ở thẻ Thông tin) | không |
| "bỏ phụ lục giá bán" | bỏ giấy đó khỏi bộ | không |
| "khách đi công tác, để em trai ký thay" | nhận tình huống ký thay, nhắc giấy ủy quyền và CCCD người được ủy quyền | khi nói vòng |
| "soạn giúp giấy ủy quyền", "viết đơn xin lùi hạn trả" | kho không có mẫu dùng được thì soạn theo dàn ý, ghi rõ là bản nháp | có |
| "thêm điều khoản …", "bỏ mục 3" | sửa nội dung giấy đang mở, giữ bản cũ | có |
| "đồng ý" / "hủy" | lưu file Word / bỏ bản nháp | không |

- `xem_truoc.py`: file Word → PDF (bằng Microsoft Word trên máy) → ảnh trang. Bản nháp ở `ket_qua/nhap/`, tô vàng phần vừa điền, dọn khi mở app; bản lưu không tô màu.

Chốt hết miễn phí: hết lượt trong ngày, hoặc model bị gỡ bản miễn phí, thì app báo ngay (dải đỏ và hộp thông báo), ngừng gửi tin và tự mở lại khi tới giờ. App chỉ gọi model OpenRouter có đuôi `:free`, không tự chuyển sang bản tính tiền. OpenRouter tính lượt chung cả tài khoản, Groq tính riêng từng model nên hết bên này vẫn dùng được bên kia. Với Groq, giữ tài khoản ở gói Free: nâng lên gói Developer thì Groq tính tiền và app không biết được.

Khách mới: CSDL giữ CCCD và số điện thoại dạng che như khách cũ. Bản đầy đủ để điền giấy nằm ở `dien_ho_so/kho_tai_lieu/khach_moi.bin`, mã hóa theo tài khoản Windows nên máy khác không đọc được. Nạp lại dữ liệu từ Excel sẽ xóa khách tạo từ app; đưa lại bằng `python -m dien_ho_so.khach_moi nap_lai`.
