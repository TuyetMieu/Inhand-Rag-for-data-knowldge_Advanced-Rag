# Trợ lý Luật

Hàm vào: `luat_rag.tro_ly.tra_loi(yeu_cau, goi=None)` theo `tro_ly_chung/CHUAN_KET_NOI.md`. Gọi `luat_rag.tro_ly.nap_san(bao=None)` một lần ở luồng nền lúc mở app.

## Luồng dữ liệu
1. `hoi.py` đọc câu hỏi: ngày (câu nêu, không có thì `hom_nay`), văn bản, Điều, Khoản.
2. Nêu rõ Điều: lấy thẳng đoạn đó. "Trích nguyên văn", "còn hiệu lực không": trả lời ngay, không gọi model.
3. Hỏi tự nhiên:
   - lượt gọi 1: model đổi câu hỏi thành 3 cụm từ kiểu lời luật, chỉ dùng để tìm;
   - `kho.py` tìm bằng từ (BM25) và bằng nghĩa (EmbeddingGemma 2, 768 chiều), gộp hạng (RRF), Jina xếp lại 20 đoạn đầu;
   - bỏ đoạn chưa hoặc hết hiệu lực tại ngày hỏi; gom thành tối đa 6 nguồn, khoảng 9.000 ký tự; kèm tối đa 2 đoạn của văn bản sửa đổi.
4. Lượt gọi 2: model soạn JSON gồm từng ý, mã nguồn và câu trích.
5. `soan.py` kiểm bằng code, ý nào sai thì bỏ: mã nguồn có thật, câu trích nằm trong nguồn, Điều/Khoản/số hiệu/con số/thời hạn có trong nguồn, không khẳng định về vi bằng khi nguồn không nói. Câu trích hiển thị là chữ của nguồn, không phải chữ của model.
6. `tro_ly.py` ghép câu trả lời, danh sách căn cứ, cảnh báo sửa đổi và hiệu lực, `phieu["luat"]`.

Code không chứng minh được model diễn giải đúng nghĩa điều luật. Kết quả là thông tin tham khảo, không thay tư vấn của luật sư.

Lên mạng: câu hỏi, các đoạn luật, và khi câu hỏi nhắc tới căn đang xem thì thêm mã, loại, pháp lý, diện tích, cảnh báo của căn đó. Không gửi địa chỉ, tên khách.

## Dữ liệu
- `nguon/`: chép từ https://github.com/vutrongnghia622005-alt/RAG.git, commit e22d2b2 (6.405 đoạn, vector, 50 câu thử).
- Thêm văn bản repo không có từ `bds_rag/data/chunks/luat.jsonl`; hiệu lực lấy từ `bds_rag/registry_luat.yaml`. Tổng 10.086 đoạn trong `du_lieu/doan.jsonl`.
- Chia đoạn: mỗi Khoản một đoạn; Điều không có khoản là một đoạn; phần mở của Điều là một đoạn; phụ lục và mẫu biểu để riêng, chỉ tìm khi câu hỏi cần mẫu hoặc thủ tục.
- Văn bản quét: bản chữ của repo mất dòng ở một số Điều (vd khoản 1 Điều 623 Bộ luật Dân sự), nên dùng chữ của bds_rag cho cùng Điều, Khoản; 113 đoạn khác nhiều được nhúng lại.
- Nghị định 96/2024 có hai bản: bản gốc dùng trước 09/02/2026, bản hợp nhất dùng từ ngày đó.

## Mô hình trên máy
`mo_hinh/embeddinggemma-2` và `mo_hinh/jina-reranker-v3.5`, lấy từ Git LFS của repo trên, SHA-256 khớp `nguon/artifacts_manifest.json`.
**Jina reranker v3.5 theo giấy phép CC BY-NC 4.0: chỉ dùng phi thương mại** (`nguon/CC-BY-NC-4.0.txt`). Muốn bỏ thì đặt `CAU_HINH["jina"] = False` trong `tro_ly.py`.
Dùng chung `bds_rag/.venv`, không cài thêm gói.

## Lệnh (chạy từ D:\group_project_v2)
`P = bds_rag\.venv\Scripts\python -X utf8`

| Việc | Lệnh |
|---|---|
| Kiểm không cần mạng, GPU | `P -m luat_rag.kiem_luat` |
| Kiểm phần tính thuế | `P -m luat_rag.kiem_tinh_thue [doc] [tinh] [chat]` |
| Kiểm phần so số liệu của khách với ngưỡng luật (`soi_khach.py`: cọc 5%, lần đầu 30%, trước bàn giao 70%, trước khi có sổ 95%; theo ngày giao dịch) | `P -m luat_rag.kiem_soi_khach` |
| Đo phần tìm nguồn (khoảng 7 phút, không gọi model) | `P -m luat_rag.do_tim_nguon` |
| So model ở phần soạn, chạy tiếp được | `P -m luat_rag.chay_so_sanh nemotron` |
| Kiểm cách nhúng so với vector của repo | `P -m luat_rag.kiem_vector` |
| Dựng lại kho (khoảng 5 phút, cần GPU) | `P -m luat_rag.tao_kho` |
| Ráp lại mô hình từ bản clone | `P -m luat_rag.tai_mo_hinh <thư mục clone>` |

`bo_thu.json`: T là câu tình huống, K và M là câu chỉ đo phần tìm nguồn. Tất cả do agent viết, chưa có luật sư duyệt. Kết quả đo nằm trong `ket_qua/`.

## Tính thuế, lệ phí trước bạ

Câu hỏi thuế khi mua bán → `dieu_phoi._tinh_thue` gom giá và dữ kiện → `tinh_thue.tinh` tính bằng code → câu cần giải thích thì model soạn thêm phần bên dưới bảng.

- **Giá**, theo thứ tự: câu đang hỏi; giá mới nhất trong tin nhắn hoặc bản nháp; giá tin đăng. Không lấy tiền cọc, tiền vay, ngân sách làm giá. Câu trả lời nói rõ dùng số nào và chỗ nào còn ghi số khác.
- **Thuế thu nhập cá nhân 2%:** giá hợp đồng, hoặc bảng giá nếu hợp đồng ghi thấp hơn (Điều 57 Nghị định 253/2026).
- **Trước bạ 0,5%:** đất trống theo bảng giá đất; nhà gắn với đất, không tách giá, theo giá hợp đồng khi cao hơn giá của tỉnh (Điều 7, 8 Nghị định 10/2022, sửa bởi Nghị định 175/2025). Tối đa 500 triệu.
- **Miễn, chia, nộp thay:** nhà đất duy nhất từ 183 ngày, người thân, đồng sở hữu, bên mua nộp thay.
- **Không tính:** phí công chứng, phí làm sổ, mua của chủ đầu tư, tặng cho người ngoài, ngày chưa có luật áp dụng trong kho.
- Dữ kiện nhắn thêm được nhớ trong `p["thue"]`; câu “nếu…” chỉ dùng cho lượt đó.
- `bo_ve_von` bỏ các điều về chuyển nhượng vốn, chứng khoán khi câu hỏi nói về thuế nhà đất.

## Ca rắc rối

Câu dài, có nhiều tình tiết thì đi đường riêng, vẫn hai lượt gọi model:

1. Lượt một tách thành 2–4 vấn đề và cụm từ tìm kiếm.
2. Mỗi vấn đề tìm điều luật riêng. Dấu hiệu pháp lý nhận ra trong câu thì điều luật đã soát sẵn của nó luôn có mặt trong nguồn.
3. Lượt hai trả lời theo khung: kết luận, căn cứ và phân tích từng vấn đề, rủi ro, nên làm, cần cho biết thêm.
4. Ý nào có trích dẫn không khớp nguyên văn, hoặc mang con số, số điều không có trong nguồn thì bị bỏ, và câu trả lời nói rõ đã bỏ mấy ý.

`tao_ca_kho.py` tạo `bo_ca_kho.json` (K01–K20). Bộ này tự viết, **chưa được luật sư duyệt**. Đo: `python -m luat_rag.chay_so_sanh` với `--cau K`.
