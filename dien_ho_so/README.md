# dien_ho_so – đề cử và điền giấy tờ cho khách

Phần Form Data của dự án. Chỉ **đọc** `../bds_rag` và `../dataset`, không ghi vào hai nơi đó.
Dùng chung môi trường Python và PostgreSQL của `bds_rag`.

| File | Việc | Trạng thái |
|---|---|---|
| `cau_hinh.py` | đường dẫn dùng chung | xong |
| `danh_muc.py` | quét Form Data → `du_lieu/danh_muc_mau.json`, `.csv` | xong |
| `de_cu.py` | khách + ngày → mốc tiếp theo và giấy cần làm | xong |
| `kiem_de_cu.py` | kiểm phần đề cử trên 50 khách | xong |
| `loi_nhac_doc_tin.md`, `doc_tin_nhan.py` | tin nhắn → thông tin điền giấy (Nemotron trích, code chuẩn hóa và đối chiếu) | xong |
| `kiem_doc_tin.py` | chấm lại phần đọc tin từ câu trả lời đã lưu, không tốn lượt gọi | xong |
| `truong_giay.py`, `ban_do.py` | bản đồ ô 16 giấy cốt lõi → `du_lieu/ban_do_o.json`, `du_lieu/soat_ban_do.html` | chờ người soát |
| `chu_dau_tu.json` | thông tin chủ đầu tư khai một lần, `null` là chưa khai | cần người khai |
| `gom_du_lieu.py`, `dien.py` | gom giá trị → bảng xác nhận → xuất Word vào `ket_qua/` | xong |
| `kiem_dien.py`, `kiem_chot_chan.py` | kiểm file Word trên mọi khách; kiểm các chốt chặn | xong |
| `tra_ho_so.py`, `kiem_tra_ho_so.py` | tra hồ sơ của khách để lấp ô thiếu; chấm với Excel gốc | xong |
| `tro_ly.py`, `kiem_tro_ly.py` | luồng LangGraph: chat → đề cử / điền → duyệt → Word | xong |
| `nhap_tai_lieu/` | nhập PDF, ảnh, Word, Excel: đọc chữ, tách thông tin, đối chiếu, chờ duyệt, lưu kho | xong |
| `tim_tai_lieu.py`, `hoi_ho_so.py` | đưa giấy của khách; trả lời tiến độ, tiền, hợp đồng, vay | xong |
| `tro_ly_ho_so.py` | `tra_loi()`: hàm vào theo chuẩn `tro_ly_chung` | xong |
| `kiem_nhap.py`, `kiem_tro_ly_ho_so.py` | bộ kiểm không cần mạng của các phần trên | xong |
| `cham_ocr.py`, `cham_ngoai_mau.py`, `chay_so_sanh.py` | đo OCR, đo tách trường, so sánh model | xong |

Chạy từ thư mục `group_project_v2`:

```powershell
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.danh_muc
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.de_cu KH008
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.kiem_de_cu
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.doc_tin_nhan "tin nhắn giả lập"
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.kiem_doc_tin
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.ban_do
```

Luồng đề cử: `get_tien_do`, `get_hop_dong`, `get_khoan_vay` (CSDL, chỉ đọc) → mốc tiếp theo và điều kiện của khách
(kết hôn, vay, môi giới, ủy quyền, loại căn) → lọc danh mục → đánh dấu giấy đã có. Không gọi LLM.

Luồng đọc tin: tin nhắn → Nemotron trên OpenRouter trả JSON → code chuẩn hóa ngày, số tiền, mã khách → đối chiếu từng giá trị
với tin gốc → `truong` (dùng được), `suy_ra` (code suy ra), `can_xac_nhan` (không khớp hoặc chưa rõ của ai, phải hỏi lại).
Chỉ gửi dữ liệu giả lập: model miễn phí không cam kết không lưu nội dung.

## Điền giấy

```powershell
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.dien soan hdmb KH001 --dat dia_diem="Hà Nội" mua.ngay_sinh=01/02/1980
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.dien xuat <mã phiếu> <mã xác nhận>
```

`soan` ghi bảng xác nhận `ket_qua/<mã phiếu>.html`; `xuat` chỉ chạy khi mã xác nhận khớp với nội dung phiếu. Không xuất khi còn mục PHẢI XÁC NHẬN,
mẫu bị khóa (hiện không có; giấy ủy quyền viết cho bên bán, app đổi phần phạm vi sang bên mua; hợp đồng đặt cọc dùng mẫu 03 vì mẫu 02 viết ngược hai bên), mẫu gốc đã đổi, hoặc khách đang tạm dừng. Ô thiếu giữ nguyên dấu chấm.
Kiểm: `kiem_dien 1/4` … `4/4` (chạy song song) và `kiem_chot_chan`.

## Sửa nội dung bản nháp (`sua_giay.py`)

Mẫu trong kho không bao giờ bị ghi. Mỗi câu nhắn thành một lô thao tác nằm trong phiếu (`p["sua"]`); mỗi lần dựng file, app mở mẫu, điền ô rồi làm lại các lô theo thứ tự. Vì vậy điền thêm giá hay CCCD không làm mất chỗ đã sửa.

1. `hieu(câu, văn bản, chon, nho)` tìm chỗ và ra thao tác, không gọi model.
   - "2.", "số 2", "ý 2", "dòng 2", "cái thứ 2", "7.2" trong một điều có đánh số là mục in số 2. Điều không đánh số thì "dòng 2" đếm dòng, "ý 2" đếm gạch đầu dòng.
   - Nhận nhiều chỗ một lần: "ý 2 và 3 điều 7", "dòng 2 đến 4 điều 6".
   - Chép vài chữ đang in trên giấy, không cần ngoặc kép: "sửa dòng giấy biên nhận thành …", "xóa dòng …", "in đậm chữ …", "thêm sau dòng …: …" (`_theo_cum`). Tìm lần lượt: đúng chữ, không dấu, gần giống (gõ sai một hai chữ). "Dòng X" ưu tiên dòng duy nhất bắt đầu bằng X và báo còn mấy dòng khác có chữ đó; khớp nhiều dòng thì liệt kê, không đoán; không có thì nói rõ chữ nào không có và đưa dòng gần nhất. Câu có hai cách hiểu (đổi chữ hay thay cả dòng, đổi nhãn hay điền sau dấu hai chấm) thì hỏi. Quy tắc lấy từ công cụ sửa văn bản của Claude: https://platform.claude.com/docs/en/agents-and-tools/tool-use/text-editor-tool
   - Trong câu còn chữ chưa hiểu thì trả `chua_ro`, không sửa. Không nêu điều nào thì hỏi.
2. Lần sửa gần nhất nằm trong `s["sua_cuoi"]`: câu nhắn, chỗ đã sửa, thao tác. `doc_dinh_chinh` đọc câu đính chính ("sửa 1 dòng thôi", "ý tôi là dòng 3", "không phải điều 7 mà là điều 6", "sửa nhầm rồi"): hoàn tác lần sai, thay chỗ sửa bằng `doi_cho` rồi làm lại với nội dung cũ. "Câu vừa rồi", "dòng 3 cũng vậy" cũng dựa vào đây. Mất khi đóng app; chỗ đã sửa trong giấy thì vẫn còn.
3. Thao tác xóa hoặc ghi đè từ 2 dòng trở lên (`xem_mat`) thì liệt kê dòng sẽ mất và chờ trả lời: "đúng", chữ hoặc số đứng đầu dòng, hay "thôi". Đang hỏi thì "đồng ý" là trả lời câu hỏi, không phải lưu file.
4. `chua_ro` thì `doan()` gọi model một lượt: gửi câu nhắn, câu trước, tên các điều và các dòng của điều đang nói tới, đã che tên, số giấy tờ, địa chỉ. Chỉ nhận khi dòng có thật, chữ mới nằm trong câu người dùng nhắn và dòng đó có chữ người dùng nêu; không đạt thì đưa danh sách để chọn.
5. "Viết lại", "thêm điều khoản …" không đọc nguyên văn thì `viet()` gọi model một lượt, che như trên. Con số, thời hạn, điều luật người dùng không nêu thì không nhận.
6. `ap(văn bản, các lô)` làm trên file Word; `so`, `bao` ra câu "Trước / Sau"; `canh_bao` nhắc khi xóa phần giá, thanh toán, các bên, tranh chấp.

Mã đoạn là số thứ tự đoạn trong mẫu; giấy soạn theo dàn ý dùng mã lấy từ chữ gốc. Thay mẫu trong kho thì các bản nháp cũ của mẫu đó phải soạn lại. Sổ giấy lưu cả chỗ đã sửa, mở lại thì còn nguyên.

### Tìm dòng và bộ lệnh sửa

Câu nhắn → `tim_dong.py` tìm dòng → `bo_sua_van_ban.py` đổi thành lệnh sửa và kiểm → `sua_giay.ap` sửa → hiện Trước / Sau. Không tìm ra dòng thì `sua_giay.doan` nhờ model chọn lệnh, rồi qua cùng bước kiểm.

- **Theo số:** “dòng 1.1”, “câu 1.1”, “sửa 1.1” chỉ đụng câu 1.1, các dòng bên dưới giữ nguyên. “Cả mục 1.1” mới là cả cụm và luôn hỏi trước. Câu mới chỉ nhắc một bên trong câu nói về hai bên thì hỏi đổi một vế hay thay cả câu. “Dòng 3 của 1.1” đếm được hai kiểu nên hỏi.
- **Theo tên ô:** “dòng tên dự án”, “điện thoại bên B” điền vào sau dấu hai chấm, ô khác trên cùng dòng giữ nguyên (lệnh `dien`). Hai bên đều có ô đó thì hỏi, có ghi bên nào.
- **Theo vị trí, theo tên điều, nhiều dòng:** dòng trên/dưới, N dòng cuối, đoạn mở đầu, dòng cuối hợp đồng, phần chữ ký; “điều về đặt cọc”; “dòng A và dòng B”, “từ dòng A đến dòng B”; chuyển, đổi chỗ, gộp dòng.
- **Lệnh từ model** phải đúng khuôn (`LENH`, `kiem`) và chép y nguyên chữ đang in trên dòng (`trich`). Thừa khóa, thiếu khóa, sai số dòng hoặc trích không khớp thì bỏ cả lệnh. Model được phép trả `khong_ro`.
- Khi model phải tìm theo ý, app gửi các dòng của giấy đã che tên, số giấy tờ và cắt ngắn (tổng khoảng 4.500 chữ cái).
- Dòng đã đổi từ lúc app hỏi thì không ghi đè (`da_doi`).

Cách làm lấy từ tài liệu Claude: [Text editor tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/text-editor-tool), [Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools), [Strict tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use), [Reduce hallucinations](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations). App không gọi model Claude.

Kiểm tìm dòng: `python -X utf8 -m dien_ho_so.kiem_goi_dong [cau|muc|o|lenh|chat] [phần/tổng]`.

Kiểm: `python -X utf8 -m dien_ho_so.kiem_sua_giay [mau|cau|cum|chat|cho|nho|word] [phần/tổng]`; `cho` quét mọi mục của 20 mẫu với nhiều cách nói, `cum` là tìm chỗ sửa theo chữ, `nho` là đính chính và nhờ model; `word` mở mọi file đã sửa bằng Word thật.

## Giấy không có mẫu dùng được (`tu_soan.py`)

12 giấy soạn theo dàn ý cố định trong `KHUNG`: ủy quyền bên mua, ủy quyền bên bán, chấm dứt đặt cọc, thuê nhà, phụ lục sửa đổi, đồng ý của vợ/chồng, gia hạn, nhắc thanh toán, thông báo bàn giao, bàn giao thiết bị, thư tư vấn, văn bản theo yêu cầu.

- Model chỉ nhận lời nhắn của người dùng, dàn ý và điều luật tìm được; chỗ cần thông tin khách là ô trống `{mua.ho_ten}`. Tên, CCCD, điện thoại điền trên máy.
- `kiem_doan` bỏ đoạn có số tiền, ngày, điều luật không có trong nguồn; `_them_quyen` chặn việc tự thêm quyền nhận tiền vào giấy ủy quyền. Đoạn bị bỏ, hoặc model lỗi, thì dùng câu mẫu của dàn ý.
- File ghi "Bản nháp, cần luật sư hoặc công chứng xem lại trước khi ký" ở đầu trang. Giấy do cơ quan hoặc ngân hàng cấp thì không soạn, chỉ nhắc chuẩn bị.
- Mỗi đoạn là một mục `than.<giấy>.<mục>.<đoạn>`, sửa được ở thẻ Thông tin hoặc bằng lời ("thêm điều khoản …", "bỏ mục 3").

Mẫu trong kho không dùng vì sai việc: gia hạn 01–04 và nhắc thanh toán (viết cho ngân hàng, công ty), bàn giao thiết bị (thiết bị văn phòng), kiểm tra hiện trạng (tài sản công), ủy quyền sang tên (cấp huyện), tờ khai tình trạng hôn nhân (chỗ trống không điền được bằng máy), thông báo bàn giao (thực ra là biên bản điền sẵn), ủy quyền 03 (phạm vi in sẵn là của bên bán).
Kiểm: `kiem_tu_soan`, `so_sanh_model.kiem_app 7`.

## Trợ lý (LangGraph)

```powershell
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.tro_ly
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.tro_ly --model qwen4
```

`doc_tin` (LLM) → `de_cu` hoặc `soan` → `cho_duyet` (interrupt, chờ nhân viên) → `xuat`. Khi chờ duyệt: gõ `đồng ý`, `hủy`, hoặc `khóa = giá trị`.
Trong app gọi `tro_ly.dung()` một lần rồi `tro_ly.gui(app, tin, phien)` cho mỗi tin.

Ở bước này chỉ tin nhắn được gửi cho LLM. Hồ sơ khách đọc trên máy: lọc theo khách, giấy đã phát sinh và ngày giấy → tìm theo nhãn →
xác định của ai → đối chiếu bản che trong CSDL → chỉ nhận khi từ 2 giấy và từ 70% số giấy cùng ghi. Không cần Qdrant.

## Thứ tự gợi ý

Hồ sơ giải quyết việc của giai đoạn đứng trước, hồ sơ về tiền (thu, trả, xác nhận, tính tiền; vay ngân hàng; thuế phí) đứng sau. Trong mỗi phần thì giấy bắt buộc trước.
Phụ lục giá bán và phụ lục tiến độ thanh toán là phần của hợp đồng mua bán nên đi cùng hợp đồng. Quy tắc nằm ở `ve_tien()` và `theo_thu_tu()` trong `de_cu.py`.

## Ngày lập giấy

Tin nhắn nêu ngày thì theo ngày đó ("mai", "hôm qua", "3 ngày nữa", "ngày 25/12", "ngày 25 tháng 12"; thiếu năm thì hiểu là năm nay). Không nêu thì lấy ngày hôm nay của máy.
"Thứ hai tuần sau", "cuối tháng"… không ra ngày cụ thể thì hỏi lại. CSDL đang ghi ngày ký khác thì có lưu ý, muốn theo thì nhắn "sửa ngày lập giấy thành …".

## Hôm nay và dữ liệu mẫu

CSDL chốt ở 30/06/2028 nhưng app coi hôm nay là ngày của máy (`cau_hinh.hom_nay()`), nên mọi việc ghi sau hôm nay coi như chưa xảy ra:

- Giai đoạn của khách là mốc đầu tiên chưa xảy ra tính tới hôm nay (không theo ngày lập giấy).
- Giữ chỗ, đặt cọc, hợp đồng mua bán ký sau hôm nay: để trống số và ngày ký; số tiền vẫn điền, nguồn ghi "dự kiến, chưa ký".
- Tiền đã nộp chỉ biết tại 30/06/2028 nên để trống khi hôm nay còn trước ngày đó.
- Ngày bàn giao dự kiến vẫn điền. Nhân thân, địa chỉ của khách vẫn lấy từ hồ sơ.

CSDL và dataset không bị sửa.

## So sánh model

Model khai trong `../so_sanh_model/mo_hinh.json`. Với mỗi model, chạy `chay.py <tên>` và `cham.py` trong `so_sanh_model`, rồi:

```powershell
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.kiem_doc_tin --model qwen4 --goi
```

## Tìm trong nội dung giấy: `tim_noi_dung.py`, `che_thong_tin.py`

"hợp đồng của KH001 phạt chậm bàn giao thế nào?" → đoạn của đúng khách đó trong `hoso.jsonl` (giấy tới hôm nay) và tài liệu đã duyệt → BM25 → Jina xếp lại, đều trên máy → tối đa 6 đoạn, 7.000 ký tự → che thông tin cá nhân → 1 lượt model → code bỏ ý có trích dẫn hoặc con số không khớp giấy → mở lại tên, số trên máy. Hết lượt thì chép nguyên văn 3 đoạn gần nhất.

Đo 40 câu (20 câu hỏi, mỗi câu 2 khách; lời hỏi khác lời trong giấy; do một người viết câu và đáp án):

| Cách | Đoạn đúng đứng đầu | Có trong 6 đoạn đầu | Mỗi câu |
|---|---|---|---|
| BM25 | 19 | 30 | 0,08 giây |
| BM25 + vector | 27 | 34 | 0,13 giây |
| BM25 + Jina (đang dùng) | 31 | 37 | 1,9 giây |
| BM25 + vector + Jina | 32 | 39 | 2 giây |

Không dùng vector: chỉ hơn 2 câu, mà phải tính trước khoảng 4–19 giây GPU cho mỗi khách. Jina chỉ chạy một tiến trình một lúc, hai tiến trình là đầy GPU 8 GB.

```
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.kiem_noi_dung
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.kiem_ro_ri 1/5       (… 5/5, chạy song song; quét mọi đoạn sau khi che)
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.do_tim_noi_dung jina 1/2
```

## Trợ lý Hồ sơ trong app chung: `tro_ly_ho_so.tra_loi(yeu_cau, goi=None)`

```
câu của người dùng → quy tắc chọn việc ─ nhap : tài liệu đưa vào (xem, trả lời từng mục, duyệt)
                                       ├ tim  : giấy khách đã có, giấy còn thiếu
                                       ├ hoi  : tiến độ, tiền, hợp đồng, khoản vay, căn, thông tin khách
                                       └ soan : gợi ý, điền, duyệt, xuất Word (luồng LangGraph tro_ly.py)
```

Model chỉ được gọi khi quy tắc không chắc câu thuộc việc nào, hoặc khi câu soạn giấy có thông tin phải trích. Model chỉ nhận câu người dùng gõ.
Số liệu trong câu trả lời do code ghép từ CSDL. Hỏi xen ngang thì bảng duyệt đang mở vẫn còn.

Khóa thêm trong `yeu_cau` (không bắt buộc): `viec` = `dong_y | huy | bo_sung` và `dat` khi bấm nút ở bảng duyệt; `tep` = list đường dẫn file đính kèm.
`them` luôn có: `viec`, `cho_duyet`, `phieu_soan` (cùng dạng `phieu` của `tro_ly.gui`), `goi_y`, `tai_lieu` (thẻ giấy), `cho_duyet_tai_lieu`, `tai_lieu_dang_xem`, `nhap`, `mo_nhap`.

## Nhập tài liệu

```
file → kiểm loại theo nội dung, dung lượng (60 MB, 200 trang), trùng (sha256 với kho và với hồ sơ gốc)
     → trang có chữ: lấy chữ (pymupdf, python-docx, openpyxl);  trang là ảnh: xoay thẳng, làm rõ, Tesseract tiếng Việt, mã QR trên thẻ
     → loại giấy, mã khách, các trường bằng quy tắc (truong.py), mỗi mục giữ trang, dòng gốc và độ chắc
     → đối chiếu CSDL và hồ sơ cũ (doi_chieu.py) → chờ duyệt trong kho → người dùng trả lời các mục phải hỏi → duyệt → dùng để điền giấy
```

Chia đoạn: không cắt theo độ dài. Đơn vị là dòng chữ kèm số trang; thông tin của mỗi người gắn với tên đứng gần nhất phía trước, rồi chọn bên mua.
Mục phải hỏi khi: khác CSDL, khác hồ sơ cũ, chữ không rõ (dưới 85/100, số và ngày dưới 90/100), ngày sau hôm nay, giấy ghi tên người khác, trong giấy ghi hai giá trị.
Mọi bước chạy trên máy, không gửi nội dung giấy hay CCCD lên mạng. Macro trong Word, Excel không được chạy.
Kho nằm ở `kho_tai_lieu/` (đổi bằng biến `DIEN_HO_SO_KHO`), chứa giấy tờ cá nhân và chưa được mã hóa: không đưa lên git, không chép ra ngoài.
Dữ liệu đã duyệt đứng sau CSDL và tin nhắn, trước hồ sơ cũ; khác CSDL hoặc hai tài liệu khác nhau thì phiếu soạn hỏi lại.

## API cho giao diện (`dien_ho_so.nhap_tai_lieu.api`, `dien_ho_so.tim_tai_lieu`)

| Hàm | Trả về |
|---|---|
| `nhan_file(ds, tien_do=None, huy=None)` gọi ở luồng nền | list theo thứ tự file: `{ten, duong_dan, trang_thai: cho_duyet/trung/loi/huy, ma, loi, canh_bao, trung_voi}`. `tien_do({tep, thu_tu, tong, buoc, ti_le})` được gọi từ luồng khác, giao diện phải chuyển về luồng chính. `huy`: `threading.Event` hoặc hàm trả True |
| `ds_cho_duyet()`, `ds_da_duyet(ma_kh=None)` | list `{ma, ten, trang_thai, kieu, loai, ten_loai, ma_kh, khach, ngay_giay, so_trang, con_hoi, tao_luc, duyet_luc, duong_dan}` |
| `xem(ma)` | như trên, thêm `muc`: list `{khoa, nhan, gia_tri, hien, trang_thai: tin/can_hoi/da_xac_nhan/da_sua/bo, ly_do, csdl, ho_so, khac_csdl, tin_cay, trang, dong, trich}`, `canh_bao`, `trang`, `chu` (chữ từng trang), `khoa_them` (mục có thể thêm tay) |
| `sua_muc(ma, khoa, gia_tri)` | như `xem`. Giá trị giữ nguyên = xác nhận, khác = sửa, `None` = bỏ mục. Sai dạng: `ValueError` có câu hướng dẫn. Khách chưa có mã: `ma_kh` = "Khách mới" |
| `duyet(ma)` | `{ok, ma, con_hoi: [{khoa, nhan, hien, ly_do}], loi}`; còn mục phải hỏi thì chưa lưu |
| `tu_choi(ma)`, `go_bo(ma)` | `{ok, ma}`. Xóa bản chép trong kho, file gốc của người dùng còn nguyên. `go_bo` dùng cho tài liệu đã duyệt nhầm |
| `tim_tai_lieu.tim(ma_kh, cau)` | `{ma_kh, ho_ten, tong, tong_quan, khong_thay, nhom: [{ten, giai_doan, ds: [thẻ], con}]}` |
| thẻ giấy | `{ten, loai, giai_doan, nguon: goc/nhap/da_xuat/dua_vao, nhan_nguon, ngay, du_kien, ghi_ngay, duong_dan, duoi}` |
| `tim_tai_lieu.thieu(ma_kh)` | list `{giai_doan, ten_moc, dang_lam, ds: [{ten, giay, dien_duoc}]}` |
| `tim_tai_lieu.de_mo(duong_dan)` | đường dẫn để mở; file gốc trong dataset hoặc đường dẫn quá dài thì là bản chép tạm |
| `tim_tai_lieu.luu_ban_sao(duong_dan, dich)` | đường dẫn bản sao, không ghi đè |

## Kiểm và đo phần mới

```powershell
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.kiem_nhap
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.kiem_tro_ly_ho_so
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.kiem_mua_lai
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.cham_ocr
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.cham_ngoai_mau
bds_rag\.venv\Scripts\python -X utf8 -m dien_ho_so.chay_so_sanh nemotron      # chạy tiếp được; --lai chạy lại; --cham chỉ chấm
```

Chạy từ `group_project_v2`. Đáp án OCR: `bo_thu_ocr.json`; bộ thử tin nhắn: `bo_thu.json`.

## Sổ giấy theo khách (`so_giay.py`)

Hai bảng trong PostgreSQL `bds`, tự tạo ở lần dùng đầu. Bảng có sẵn của 50 khách không bị sửa.

| Bảng | Nội dung |
|---|---|
| `giay_khach` | mỗi bản của mỗi giấy: khách, căn, bước, số bản, trạng thái (nháp, đã lưu, đã bỏ), số ô đã điền, file Word. Nội dung đọc được đã che CCCD và điện thoại; bản đầy đủ mã hóa bằng tài khoản Windows đang dùng |
| `buoc_khach` | khách đang ở bước nào, căn nào |

- Soạn, sửa, lưu hay bỏ một giấy trong app đều ghi vào sổ; mỗi lần sửa nội dung là một bản mới, bản cũ còn nguyên.
- Nhắn “KH008 đang làm tới đâu” hoặc “mở lại hợp đồng đặt cọc của KH008”, hoặc mở trang Hồ sơ khách.
- Kiểm: `python -m dien_ho_so.kiem_so_giay` (chạy trên schema tạm).
