# Trợ lý nhà đất

Trả lời câu hỏi trên 96 tin rao (66 tin Hà Nội, 30 căn Vinhomes Smart City) từ Google Sheet của nhóm.

## Luồng dữ liệu
1. `goc/*.csv` (bản gốc, giữ nguyên) -> `nap_du_lieu.py` -> `bds.sqlite`. Mỗi tin là một bản ghi, **không cắt đoạn**, không dùng vector: câu hỏi nhà đất là lọc theo số và tên.
2. Câu người dùng -> `doc_cau.py`: quy tắc đọc trước. Đọc hết câu thì không gọi model. Còn từ lạ mới gọi model qua `tro_ly_chung.goi_api`; model chỉ nhận câu hỏi và tóm tắt điều kiện câu trước, trả bộ lọc JSON.
3. Bộ lọc của model bị kiểm: con số, quận, địa danh, số thứ tự không có trong câu người dùng thì bỏ.
4. `kho.py`: bộ lọc -> SQL có tham số, mở file chỉ đọc; tính đơn giá, chênh lệch, trung bình.
5. `tro_ly.py`: code viết câu trả lời từ bản ghi, nguồn `[B1]`, ghi `phieu["bds"]` kèm `canh_bao` cho trợ lý Luật.

## Giá và mức chắc chắn
- Tin nêu đúng một con số mới có `gia_vnd`. "8,x tỷ" là khoảng 8,00 đến 8,99. "Nhỉnh 5 tỷ" chỉ biết đầu dưới (`gia_tu`), `gia_den` để trống.
- Để lọc, "nhỉnh/hơn/trên X" được **quy ước** không vượt quá X + 1 tỷ hoặc X + 10% (lấy số lớn hơn; X lẻ thì +10%). Số này chỉ ở cột `gia_den_tim`, không hiện ra cho người dùng.
- "Khoảng 7 tỷ" trong câu hỏi hiểu là cộng trừ 10%.
- Kết quả chia ba nhóm: khớp chắc, có thể phù hợp, chưa nêu đủ thông tin. Không bỏ tin nào lẳng lặng vì thiếu giá.
- "Ở Vinhomes" chỉ lấy tin nằm trong dự án; tin "gần, cạnh, đối diện" được nêu riêng một dòng, hỏi "gần Vinhomes" mới thành kết quả. Tên phố, dự án lấy từ chính các tin; `dia_danh_tay.py` là đáp án viết tay để kiểm.
- "Nhà" không gồm chung cư và đất; câu trả lời luôn ghi điều kiện đã hiểu. Tên quận là tên cũ như trong tin.

## Lệnh (chạy từ thư mục gốc dự án, dùng `bds_rag\.venv\Scripts\python -X utf8`)
| Lệnh | Việc |
|---|---|
| `-m du_lieu_dat.nap_du_lieu` | nạp lại và in báo cáo chất lượng dữ liệu |
| `-m du_lieu_dat.doi_chieu` | so kết quả nạp với bảng đọc bằng mắt `dap_an_tay.psv` |
| `-m du_lieu_dat.kiem_dat` | bộ kiểm không cần mạng |
| `-m du_lieu_dat.tao_bo_thu` | tạo lại `bo_thu.json` |
| `-m du_lieu_dat.chay_so_sanh <model>` | đo model; chạy lại là tiếp chỗ dở, dừng khi hết lượt; `--bang` in kết quả, `--cham-lai` chấm lại không tốn lượt |
| `-m du_lieu_dat.tai_lai_sheet` | người dùng tự chạy: tải sheet, in khác biệt; thêm `--thay` mới thay |

Sheet đổi nội dung thì `dap_an_tay.psv`, `tao_bo_thu.py` và vài phép kiểm gắn với 96 tin hiện tại phải cập nhật theo.

## Hàm cho giao diện (`from du_lieu_dat import tro_ly`)
- `tra_loi(yeu_cau, goi=None)`: theo `tro_ly_chung/hop_dong.py`. Truyền `phien` để hỏi tiếp ("căn thứ hai", "rẻ hơn nữa", "xem thêm").
- `bo_loc_co_san()`: quận, loại, pháp lý, khoảng giá có thật kèm số tin.
- `danh_sach(loc, trang=1, moi_trang=20)`: tiền tính bằng đồng, ví dụ `{"quan": ["Đống Đa"], "gia_den": 8000000000}`. Bộ lọc sai thì `ValueError`.
- `chi_tiet("HN-017")`: đủ thông tin và `chu_goc`. `chu_goc` còn nguyên số điện thoại người đăng nếu tin có ghi.

Phiên trò chuyện nằm trong bộ nhớ của tiến trình; app mở lại thì chỉ còn danh sách tin trong phiếu chung.
