Kiểm tra xem phần NGUỒN ở trên đã đủ để trả lời từng câu hỏi con chưa. Chỉ đánh giá, chưa trả lời.

CÂU HỎI GỐC: {{CAU_HOI}}

CÂU HỎI CON:
{{CAU_CON}}

Với mỗi câu hỏi con: "du" = true nếu NGUỒN có thông tin trả lời được (kể cả khi thông tin là "[chưa có dữ liệu]" trong CSDL – đó là câu trả lời hợp lệ). "du" = false nếu NGUỒN không chứa đúng điều cần (ví dụ cần quy định riêng cho nhà ở hình thành trong tương lai nhưng chỉ có quy định chung về đặt cọc). Khi thiếu, ghi "thieu": điều còn thiếu và một câu tìm mới nên dùng (viết theo giọng văn luật hoặc giọng giấy tờ), tối đa 30 từ. Khi đủ, "thieu" để trống. Nếu điều còn thiếu thuộc nội dung của một văn bản nêu trong mục "VĂN BẢN CHƯA CÓ TRONG KHO", hoặc câu hỏi nằm ngoài phạm vi kho (không phải luật, hồ sơ, tiến độ của khách) thì "du" = true: tìm lại cũng không ra, câu trả lời sẽ là chưa biết.

Trả về JSON: {"danh_gia": [{"id": "...", "du": true, "thieu": ""}, ...]}
