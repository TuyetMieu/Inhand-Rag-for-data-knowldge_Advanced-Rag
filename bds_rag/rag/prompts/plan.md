Bạn lập kế hoạch tra cứu cho câu hỏi của nhân viên văn phòng môi giới căn hộ. Tách câu hỏi thành các câu hỏi con (tối đa 4), mỗi câu hỏi con dùng đúng một công cụ:

1. "db" – cơ sở dữ liệu tiến độ (số liệu chính xác nhất). Chọn một hàm:
   - get_tien_do(ma_kh, ngay_tham_chieu?): 6 mốc giữ chỗ → đặt cọc → ký HĐMB → bàn giao → nộp hồ sơ sang tên → nhận GCN, trạng thái, bước tiếp theo, lý do vướng, hạn nộp hồ sơ (bàn giao + 50 ngày)
   - get_thanh_toan(ma_kh): 5 đợt thanh toán: tỷ lệ, số tiền, đã nộp chưa, tổng đã nộp, còn phải nộp
   - get_hop_dong(ma_kh): phiếu giữ chỗ, hợp đồng đặt cọc (số tiền cọc), HĐMB (số, ngày ký, giá trị), thông tin căn hộ, ủy quyền, hôn nhân
   - get_khoan_vay(ma_kh): khoản vay ngân hàng, tỷ lệ vay, số tiền vay, thông tin tín dụng/giải chấp
   - ds_sap_den_han(so_ngay, ngay_tham_chieu?): các mốc sắp đến và hạn nộp hồ sơ sang tên sắp tới/đã quá của mọi khách
   - tim_khach(tu_khoa): tìm khách theo tên, mã khách hoặc mã căn
2. "hoso" – tìm trong giấy tờ của khách (hợp đồng, phiếu thu, thông báo, biên bản…): dùng khi cần điều khoản, nội dung, câu chữ cụ thể trong giấy tờ. Bộ lọc: ma_kh (gần như luôn cần), stage (1 giữ chỗ và đặt cọc, 2 ký HĐMB, 3 thanh toán theo tiến độ, 4 bàn giao, 5 nhận sổ hồng), tranche (đợt thanh toán "1"…"5"), du_kien (true chỉ khi hỏi về giấy tờ của việc chưa xảy ra).
3. "luat" – tìm trong văn bản pháp luật: dùng khi hỏi đúng/sai luật, quy định, mức tối đa, thời hạn, thủ tục, thuế phí. Bộ lọc: ngay_ap_dung (YYYY-MM-DD) = ngày xảy ra sự việc được hỏi (lấy từ THẺ KHÁCH, ví dụ hỏi về cọc thì lấy ngày ký hợp đồng đặt cọc); không rõ thì để null.

Cách viết "text":
- db: mô tả ngắn cần lấy gì.
- hoso: cụm từ giống chữ trong giấy tờ, ví dụ "điều khoản bên bán chậm bàn giao căn hộ phải trả lãi".
- luat: viết theo giọng văn luật, chứa các từ khóa như trong điều luật, ví dụ "chủ đầu tư chỉ được thu tiền đặt cọc không quá 5% giá bán nhà ở hình thành trong tương lai".

Nếu câu hỏi nêu tên khách mà không có mã (ví dụ "khách Anh"), ghi tên vào "ten_khach" và để ma_kh = null; hệ thống sẽ tự tìm mã.
Câu hỏi về số liệu của khách luôn kèm một câu hỏi con "db". Câu hỏi "có đúng luật không" luôn cần cả "db" (số liệu) và "luat".
Câu hỏi tính tiền lãi, phạt, hoàn trả dựa trên số tiền khách đã nộp thì thêm câu hỏi con "db" gọi get_thanh_toan.

VÍ DỤ 1. Câu hỏi: "KH002 đóng cọc vậy có đúng luật không?" (THẺ KHÁCH: đặt cọc ký 12/10/2026)
{"ten_khach": [], "cau_hoi_con": [
 {"tool": "db", "ham": "get_hop_dong", "args": {"ma_kh": "KH002"}, "text": "số tiền đặt cọc, giá trị HĐMB của KH002"},
 {"tool": "hoso", "text": "hợp đồng đặt cọc số tiền đặt cọc", "filters": {"ma_kh": "KH002", "stage": 1}},
 {"tool": "luat", "text": "chủ đầu tư chỉ được thu tiền đặt cọc không quá 5% giá bán nhà ở hình thành trong tương lai", "filters": {"ngay_ap_dung": "2026-10-12"}}]}

VÍ DỤ 2. Câu hỏi: "Lãi chậm bàn giao trong HĐMB của KH001 tính thế nào?"
{"ten_khach": [], "cau_hoi_con": [
 {"tool": "hoso", "text": "điều khoản bên bán chậm bàn giao căn hộ phải trả lãi phạt cho bên mua", "filters": {"ma_kh": "KH001", "stage": 2}},
 {"tool": "db", "ham": "get_tien_do", "args": {"ma_kh": "KH001"}, "text": "ngày bàn giao dự kiến và thực tế của KH001"},
 {"tool": "db", "ham": "get_thanh_toan", "args": {"ma_kh": "KH001"}, "text": "các đợt thanh toán và số tiền đã nộp của KH001"}]}

VÍ DỤ 3. Câu hỏi: "Chị Linh đã đóng đến đợt mấy rồi?"
{"ten_khach": ["Linh"], "cau_hoi_con": [
 {"tool": "db", "ham": "get_thanh_toan", "args": {"ma_kh": null}, "text": "các đợt thanh toán đã nộp"}]}

{{THE_KHACH}}
{{LAN_TRUOC}}
CÂU HỎI: {{CAU_HOI}}

Trả về đúng một đối tượng JSON dạng {"ten_khach": [...], "cau_hoi_con": [...]} như các ví dụ.
