# Inhand-Rag-for-data-knowldge_Advanced-Rag

Advanced RAG hỗ trợ nhân viên bất động sản tra cứu hồ sơ giao dịch và nhận gợi ý pháp lý theo từng văn bản.
Dữ liệu là hồ sơ mô phỏng, không có giá trị pháp lý.

Mọi thứ tải về (model, thư viện, dữ liệu, chỉ mục) đều nằm trong thư mục repo và không lên git:
`models/` (Ollama), `.venv/`, `.cache/` (Hugging Face), `tools/qdrant/`, `qdrant_storage/`, `data/`.

## Dựng môi trường (Windows, cmd)

Cần `uv` và Python 3.12. Torch bản CUDA 13.0 được lấy từ kho của PyTorch (cấu hình sẵn trong `pyproject.toml`).

```bat
uv venv --python 3.12 .venv
```

```bat
uv pip install --python .venv\Scripts\python.exe -r pyproject.toml
```

Qdrant 1.20.0: tải `qdrant-x86_64-pc-windows-msvc.zip` từ trang phát hành của qdrant/qdrant, giải nén vào `tools\qdrant\`, rồi chạy trong một cửa sổ riêng:

```bat
set QDRANT__STORAGE__STORAGE_PATH=%CD%\qdrant_storage
```

```bat
set QDRANT__TELEMETRY_DISABLED=true
```

```bat
tools\qdrant\qdrant.exe
```

Kiểm tra torch nhận GPU, embed được tiếng Việt và ghi được vào Qdrant:

```bat
.venv\Scripts\python scripts\check_env.py
```

## LLM chạy local

**IBM Granite 4.2 8B** (`granite4.2:8b`, ra ngày 25/08/2026, Apache 2.0) qua Ollama, model lưu trong `models\`. Chạy trong một cửa sổ riêng:

```bat
set OLLAMA_MODELS=%CD%\models
```

```bat
ollama serve
```

```bat
ollama pull granite4.2:8b
```

```bat
python scripts\smoke_llm.py
```

```bat
python scripts\eval_llm_vi.py
```

- `smoke_llm.py`: kiểm Ollama, model, một câu hỏi tiếng Việt, tốc độ và VRAM.
- `eval_llm_vi.py`: 10 câu hỏi tiếng Việt trên đoạn trích hồ sơ KH002; đạt khi từ 8/10. Thêm `--think` để bật chế độ suy luận (chậm hơn khoảng 10 lần, không chính xác hơn). Kết quả lưu ở `eval\results\`.
- Kết quả trên RTX 5070 Laptop 8 GB: 9/10 khi tắt suy luận, khoảng 38 token/s, chiếm 6,1 GB VRAM.

### Thử model mới qua llama-server

llama-cpp-python thường hỗ trợ kiến trúc model mới chậm hơn llama.cpp gốc. Để thử model mới, chạy `llama-server` (bản phát hành của llama.cpp: `win-cuda-13.5` cho RTX 50xx, `win-cuda-12.4` hoặc `win-vulkan` cho GTX 10xx) rồi trỏ pipeline vào nó:

```bat
set LLM_BACKEND=openai
```
```bat
set OPENAI_BASE_URL=http://127.0.0.1:8080/v1
```
```bat
.venv\Scripts\python scripts\bench_model.py --label granite-switch-4.1-8b --quant Q4_K_S
```

- `LLM_EXTRA_PARAMS` (JSON): tham số sinh theo model card, ví dụ `{"top_p":0.8,"top_k":20}`. Với Ollama (`OPENAI_BASE_URL=http://127.0.0.1:11434/v1`) phải thêm `{"reasoning_effort":"none"}` để tắt suy luận, vì Ollama bỏ qua `chat_template_kwargs`.
- `LLM_TEMPLATE_KWARGS` (JSON): biến thêm cho mẫu chat, ví dụ `{"reasoning_effort":"off"}` với Qwen4.
- Ngữ cảnh do máy chủ quyết định (`-c` của llama-server, `OLLAMA_CONTEXT_LENGTH` của Ollama), không phải `LLM_NUM_CTX`.
- `bench_model.py` chạy các bước đo tự động của quy trình thử model: mẫu chat, 20 lần JSON theo schema `understand`, bài thử tiếng Việt 10 câu, prompt ~4.500 token kèm VRAM đỉnh. Kết quả ở `eval\results\models\`.
- Đo 06/12/2026, Granite 4.2 8B qua Ollama 0.40.16 ở ngữ cảnh 8192: JSON 20/20, tiếng Việt 10/10, prompt 4.547 token + 300 token ra trong 8,7 s, VRAM đỉnh 7,4 GB (gồm ~1,4 GB của Windows).
- Tài liệu KH002 dày số liệu chỉ khoảng 1,46 ký tự/token (9.000 ký tự thành 6.162 token). Với `MAX_CONTEXT_CHARS=9000` và ngữ cảnh 6144, bước answer có thể tràn ngữ cảnh khi gặp loại tài liệu này.

## Dữ liệu hồ sơ

Bộ chuẩn KH002 nằm ở `data\hoso\KH002\` (không lên git), dựng từ file zip đã qua chuyên gia sửa:

```bat
python scripts\build_kh002.py "..\KH002 (1).zip" data\hoso\KH002
```

```bat
python scripts\validate_dataset.py data\hoso\KH002
```

## Dữ liệu bảng (Excel → SQLite)

```bat
set PYTHONPATH=src
```

```bat
.venv\Scripts\python -m inhand_rag.ingest.bang "..\Data\Du_lieu_mau_100_final.xlsx" data\bang\bang.sqlite3
```

```bat
.venv\Scripts\python scripts\check_hoso_vs_bang.py data\hoso\KH002 data\bang\bang.sqlite3
```

- `bang.py`: 6 sheet thành 6 bảng (`bang_gia`, `khach_hang`, `mua_ban`, `ban_giao`, `tien_do_thanh_toan`, `giao_dich`), tên cột không dấu, tiền là số nguyên, ngày theo ISO; in báo cáo khóa nối, tổng các đợt, căn bán trùng, CCCD.
- `check_hoso_vs_bang.py`: kiểm mọi số liệu của một khách trong SQLite đều xuất hiện trong hồ sơ docx của khách đó.

## Văn bản luật

`schemas/luat_catalog.csv` liệt kê 12 văn bản trong `Dataset Luật`: số hiệu, ngày thông qua, ngày hiệu lực (đã tính Luật 43/2024/QH15 đưa ba luật lên 01/08/2024), file nguồn và trạng thái. Luật Nhà ở và Luật Đất đai là nhiều số Công báo nối tiếp, không phải bản trùng; các phần được ghép theo thứ tự trong cột `files`.

Tách 4 luật có text thành Điều và Khoản (bỏ header Công báo, chữ ký số; ghi chú các khoản bị Luật 43 sửa):

```bat
.venv\Scripts\python -m inhand_rag.ingest.luat "..\Dataset Luật" data\luat
```

Kết quả: `data\luat\dieu.jsonl` và `data\luat\chunks.jsonl` (4 luật có text: 546 Điều, 2.429 chunk; cộng 7 văn bản scan bên dưới: 1.500 Điều, 5.268 chunk). Chunk theo khoản, mỗi chunk có tiêu đề vị trí "Luật › Chương › Điều › Khoản"). `src/inhand_rag/retrieve/citation.py` tra thẳng câu hỏi có trích dẫn như "khoản 5 Điều 23 Luật KDBĐS".

```bat
.venv\Scripts\python scripts\check_luat_search.py
```

```bat
.venv\Scripts\python scripts\check_ocr.py "..\Dataset Luật\nghị định 96_2024_NĐ-CP.pdf" 1-5
```

- `check_luat_search.py`: 10 câu hỏi tự nhiên, đo đáp án có trong top 6 khi chỉ dùng vector (hiện 10/10 trên 5.268 chunk).
- `check_ocr.py`: OCR thử vài trang bản scan bằng EasyOCR (model lưu trong `.cache\easyocr`) và ước lượng chất lượng tiếng Việt.

### Văn bản scan: OCR, sửa dấu, tách Điều

7 văn bản scan (Bộ luật Dân sự và 6 nghị định, 898 trang) đi qua ba bước. Bước OCR chạy khoảng 1 giờ trên GPU, nên tắt Ollama trước; dừng giữa chừng thì chạy lại sẽ làm tiếp từ trang chưa có.

```bat
.venv\Scripts\python -W ignore scripts\ocr_batch.py "..\Dataset Luật"
```

```bat
.venv\Scripts\python scripts\sua_dau_ocr.py
```

```bat
.venv\Scripts\python -W ignore -m inhand_rag.ingest.luat "..\Dataset Luật" data\luat
```

- `ocr_batch.py`: EasyOCR tiếng Việt 300 dpi, lưu nguyên văn từng trang vào `data\ocr\<mã>\`.
- `sua_dau_ocr.py`: bỏ khối chữ ký số, sửa dấu (`src/inhand_rag/ingest/sua_dau.py`) rồi ghi `data\ocr_sua\<mã>.txt`. Bộ sửa chỉ đổi dấu, không đổi chữ cái; học từ luật có text và mọi docx gõ máy. Kết quả: âm tiết có trong từ vựng từ 96–98% lên 98–99,7%; lỗi mất móc ư/ơ ở nhóm từ hay gặp từ 6–25% xuống 0–8%. Lấy mẫu 60 chỗ sửa thì 54 đúng; 6 chỗ sai là đổi một từ đúng thành một từ khác cũng hợp lệ ("thả rông"→"thả ròng", "đo lường"→"đo lượng").
- `luat.py` với bản OCR: chọn dãy "Điều N." tăng dần dài nhất, bỏ dẫn chiếu ("tại Điều 17.") và Điều nằm trong ngoặc kép (nội dung sửa đổi văn bản khác). Phần sau "Nơi nhận:" ở cuối văn bản (mẫu hợp đồng, mẫu đơn) thành chunk phụ lục `<mã>-PL-n`. Hai file của Bộ luật Dân sự là hai phần nối tiếp nên được ghép. Hiện đủ Điều ở cả 6 nghị định; Bộ luật Dân sự có 687/689 Điều (thiếu 416, 623).
- Chunk OCR có `nguon_text = "ocr"`: chữ có thể còn sai, khi trả lời nên dẫn chiếu Điều/Khoản thay vì trích nguyên văn.

## Hồ sơ KH002 thành chunk

```bat
.venv\Scripts\python -m inhand_rag.ingest.hoso data\hoso\KH002 data\hoso
```

Đọc 117 docx theo `manifest.json`, giữ đúng thứ tự đoạn văn và bảng (bảng thành Markdown, mỗi hàng một dòng; không dùng Docling vì với docx nó cũng chỉ đọc cùng XML này mà kéo theo rất nhiều thư viện). Tách mục tại các tiêu đề ("ĐIỀU 3: …", "II. …", đoạn in đậm hoặc in hoa).

- Chunk con (`data\hoso\kh002_chunks.jsonl`, 883 chunk, trung vị 750 ký tự): mục ngắn liền nhau được gộp; bảng dài cắt theo hàng, lặp lại hàng tiêu đề. Tiêu đề vị trí dạng "KH002 › Giai đoạn 3 – Thanh toán theo đợt › Đợt 2 › THÔNG BÁO THANH TOÁN ĐỢT 2 › …".
- Chunk cha (`kh002_parents.jsonl`, 232 chunk): các chunk con liền nhau tới 4.000 ký tự, để đưa cho LLM đọc. Payload mang `doc_id`, `doc_type`, `stage`, `tranche`, `branch`, `required`, `status` từ manifest để lọc.

## Chỉ mục Qdrant và truy hồi lai

Cần Qdrant đang chạy (mục đầu README) và tắt Ollama (embed bằng GPU, khoảng 1,5 phút):

```bat
.venv\Scripts\python -W ignore scripts\build_index.py
```

```bat
.venv\Scripts\python -W ignore scripts\check_hybrid.py
```

- Hai collection `luat` (5.268 điểm) và `hoso` (883 điểm). Mỗi điểm có vector `dense` (harrier, 1024 chiều) và vector thưa `bm25`.
- BM25 (`src/inhand_rag/index/sparse.py`): âm tiết + cặp âm tiết liền nhau + nguyên cụm mã/số ("ct2-04", "29/2023/qh15", "30.386.864.888"); trọng số tf tính ở client, IDF do Qdrant tính.
- `src/inhand_rag/retrieve/hybrid.py`: lấy 30 ứng viên mỗi nhánh rồi gộp RRF trong Qdrant; lọc theo payload (ví dụ `{"tranche": 2}`).
- `check_hybrid.py` (embed câu hỏi trên CPU) trên 10 câu luật + 10 câu hồ sơ, đáp án trong top 6: BM25 7/10 và 10/10, vector 10/10 và 9/10, **hybrid 10/10 và 10/10**.

### Rerank và mở rộng chunk cha

- `src/inhand_rag/retrieve/rerank.py`: xếp hạng lại 30 ứng viên của hybrid, giữ 6, bằng `jinaai/jina-reranker-v3.5` (0,6B, ra 27/07/2026; listwise, chấm cả danh sách trong một lượt). Model cần `trust_remote_code`; code `modeling.py` đã được đọc: chỉ dựng prompt và tính cosine, không gọi mạng. **Giấy phép CC BY-NC 4.0, chỉ dùng phi thương mại**; dùng thương mại thì đổi sang `Qwen/Qwen3-Reranker-0.6B` (Apache 2.0, nhưng ra năm 2025).
- `src/inhand_rag/retrieve/parent.py`: đổi chunk con thành chunk cha (cả Điều luật, hoặc nhóm mục của tài liệu hồ sơ), bỏ cha trùng. Điều dài hơn 6.000 ký tự thì giữ các khoản tìm được thay vì cả Điều.
- `check_hybrid.py` có thêm cột `rerank`, in MRR (trung bình 1/hạng của đáp án đúng), độ trễ rerank và VRAM đỉnh. Đặt `set RERANK_DEVICE=cpu` để đo trên CPU, `set RERANK_K=20` để đổi số ứng viên.
- Kết quả 12/11/2026 trên RTX 5070 Laptop 8 GB, Granite 4.2 8B đang nạp trong Ollama, giữ top 6 (mọi cấu hình đều có đáp án trong top 6 ở 10/10 câu, trừ BM25 luật 7/10 và vector hồ sơ 9/10):

  | MRR | BM25 | Vector | Hybrid | Rerank 30 ứng viên | **Rerank 20 ứng viên** |
  |---|---|---|---|---|---|
  | Luật (10 câu) | 0,43 | 0,77 | 0,69 | 0,77 | 0,74 |
  | Hồ sơ (10 câu) | 0,70 | 0,78 | 0,78 | 0,88 | 0,93 |
  | Độ trễ rerank (trung vị / chậm nhất) | | | | 1,9 s / 3,6 s | **1,0 s / 1,4 s** |
  | VRAM đỉnh của reranker | | | | 2,9 GB | 2,15 GB |

- **Chọn 20 ứng viên** (mặc định trong `rerank.py`, đổi bằng `RERANK_K`): nhanh gấp đôi, ít VRAM hơn, MRR tương đương 30.
- Rerank đẩy đáp án lên hạng 1 ở nhiều câu (ví dụ "thời hạn đặt cọc" từ hạng 5 lên 1) nhưng kéo câu "điều kiện đưa nhà hình thành trong tương lai vào kinh doanh" từ hạng 3 xuống 5. Vì 6 chunk đều đưa vào LLM, câu này vẫn có đủ ngữ cảnh.
- Trên CPU rerank 30 ứng viên mất trung vị 33 s, nên **reranker phải chạy trên GPU**, chung với Granite.
- Lúc đo, `ollama ps` báo Granite 5,9 GB, `100% GPU`, ngữ cảnh 4096 (do lệnh `ollama run`). Granite cộng reranker (2,15 GB) vừa khít 8 GB. Pipeline gọi Granite với `num_ctx` 8192 (`LLM_NUM_CTX`), tốn thêm VRAM; cần đo lại khi chạy pipeline thật. Ngữ cảnh đưa vào LLM cũng phải có giới hạn: 6 chunk cha có thể dài tới hơn 20.000 ký tự, vượt 8192 token.

## Pipeline trả lời (LangGraph)

`src/inhand_rag/graph/` dựng đồ thị bằng LangGraph 1.2.20 (ra 05/11/2026, MIT):

```
understand ─┬─ ngoài phạm vi ─► từ chối
            └─► retrieve ─► rerank ─► expand ─► answer ─┬─ đủ căn cứ ─► verify
                   ▲                                    ├─ "không đủ căn cứ" (lần 1) ─► rewrite ─┐
                   └────────────────────────────────────┴────────────────────────────────────────┘
                                                        └─ "không đủ căn cứ" (lần 2) ─► từ chối
```

| Bước | Làm gì | LLM? |
|---|---|---|
| understand | Chọn nguồn `hoso` / `luat` / `ca_hai` / `ngoai_pham_vi`, viết câu hỏi độc lập theo hội thoại, viết riêng một truy vấn bằng thuật ngữ pháp lý cho collection `luat` (câu hỏi về KH002 không khớp lời văn luật). Câu nêu thẳng "Điều N Luật X" luôn được tra luật. | Có, đầu ra JSON theo schema |
| retrieve | Hybrid trên Qdrant, 20 ứng viên mỗi nguồn, lọc theo mã hồ sơ (mặc định `KH002`, đổi bằng `MA_HO_SO`). Bỏ phụ lục mẫu hợp đồng của nghị định trừ khi câu hỏi nhắc "mẫu"/"phụ lục" (chúng lấn át điều luật). Điều luật nêu thẳng trong câu hỏi được ghim lên đầu. | Không |
| rerank | jina-reranker-v3.5, giữ 6 (4 mỗi nguồn khi hỏi cả hai). **Mặc định tắt** trên máy 8 GB (xem lần đo thứ ba), khi đó lấy thẳng top của hybrid. | Không |
| expand | Đổi sang chunk cha, gắn mã trích dẫn (`KH002-G1-011`, `LKDBDS-2023-D25`), giới hạn tổng 10.000 ký tự (`MAX_CONTEXT_CHARS`), chia đều khi hỏi hai nguồn. Đo được tiếng Việt khoảng 2 ký tự/token với Granite: 14.000 ký tự đã vượt `num_ctx` 8192. | Không |
| answer | Trả lời tối đa 4 ý, mỗi ý kèm `[mã nguồn]`, chỉ dùng tài liệu, không tự làm tính; tối đa 350 token. Tài liệu không đủ thì trả "Không đủ căn cứ…". | Có |
| grade | Cạnh điều kiện sau answer: "không đủ căn cứ" thì rewrite, lần hai thì từ chối. Bản đầu chấm bằng một lượt LLM riêng trước answer, tốn 3,7 s mỗi câu, nên đã gộp vào answer. | Không |
| rewrite | Viết lại truy vấn (từ đồng nghĩa, tên giấy tờ, thuật ngữ luật), tìm lại (tối đa 1 lần). | Có, JSON |
| verify | Code kiểm từng dòng: mã nguồn không có trong tài liệu, hoặc dòng nêu "Điều N" mà trích mã của Điều khác, thì bỏ dòng. Câu trả lời có trích luật được thêm ghi chú "không thay thế ý kiến luật sư". | Không |

Truy vấn luật đổi từ thường ngày sang từ trong luật ("sổ hồng" thành "giấy chứng nhận quyền sử dụng đất, quyền sở hữu nhà ở"). Các truy vấn được embed trong một lượt trên CPU, không gọi mạng (`HF_HUB_OFFLINE=1`).

Lần đo đầu (12/11/2026, bản còn grade riêng, 15 câu): trích đúng ít nhất 1 tài liệu vàng 8/15, từ chối câu ngoài phạm vi 3/3, trung vị 22 s mỗi câu (understand 2,3 s, retrieve 3,5 s, rerank 1,8 s, grade 3,7 s, answer 9,4 s). Đã sửa: bỏ grade riêng, embed gộp, câu trả lời ngắn hơn, bỏ dòng cuối bị cắt.

Lần đo thứ hai: trung vị 124 s mỗi câu, bước answer 100 s. Nguyên nhân là VRAM: Windows và các ứng dụng giữ ~1 GB của 8 GB; Granite ở `num_ctx` 8192 cần ~6,9 GB, reranker trên GPU thêm 2,15 GB, và Ollama nạp Granite sau reranker nên đẩy một phần lớp sang CPU. Đã sửa:

- `num_ctx` 6144 (`LLM_NUM_CTX`): Granite 5,81 GB, nằm trọn trên GPU; đọc 4.484 token tài liệu và viết 100 token trong 4,2 s. Tài liệu đưa vào giảm còn 9.000 ký tự.
- Pipeline nạp Granite trước mọi model khác và giữ trong VRAM 2 giờ (`LLM_KEEP_ALIVE`). `check_graph.py` in Granite có nằm trọn trên GPU không.
- Reranker mặc định chạy CPU với 12 ứng viên x 800 ký tự (`RERANK_DEVICE`, `RERANK_K`, `RERANK_DOC_CHARS`); `RERANK=on` để bật rerank.

Lần đo thứ ba (Granite 5,81 GB trọn GPU, ngữ cảnh 6144):

| | Rerank CPU (12 ứng viên) | Không rerank |
|---|---|---|
| Trích đúng ít nhất 1 tài liệu vàng | 7/15 | 7/15 |
| Từ chối câu ngoài phạm vi | 3/3 | 3/3 |
| Thời gian mỗi câu, trung vị / chậm nhất | 22,9 s / 44,8 s | **14,7 s** / 30,9 s |
| Từng bước (trung bình) | understand 1,8; retrieve 3,6; rerank 8,9; answer 8,5 s | understand 1,8; retrieve 3,7; answer 9,0 s |

`check_hybrid.py` với rerank CPU 12 ứng viên: MRR luật 0,64 lên 0,70, hồ sơ 0,78 lên 0,87, mất trung vị 5,2 s mỗi lượt. Trên máy 8 GB, cái lợi về thứ hạng không đáng 9 s mỗi câu, nên **pipeline mặc định tắt rerank** (`set RERANK=on` để bật). Rerank vẫn là một bước của đồ thị và dùng được ngay trên máy có GPU lớn hơn (`RERANK_DEVICE=cuda`).

Còn yếu: câu cần so số với ngưỡng luật (g01–g04) để LLM tự tính, lúc đúng lúc sai, cần `legal_checks.py`; câu cần ghi chú chuyên gia (`KH002-QL-002`, `QL-003`) chưa tìm ra; câu trả lời hay dài quá 350 token nên dòng cuối bị cắt và bị bỏ.

Chạy (Qdrant và `ollama serve` với `OLLAMA_MODELS` đã bật như trên):

```bat
.venv\Scripts\python -W ignore scripts\ask.py "Đợt 2 KH002 bao nhiêu là vốn tự có, bao nhiêu là vốn vay?"
```

Bỏ câu hỏi để hỏi liên tục (nhớ hội thoại); thêm `--context` để in tài liệu đưa vào LLM. Đo trên 12 câu vàng, 3 câu kịch bản A và 3 câu ngoài phạm vi:

```bat
.venv\Scripts\python -W ignore scripts\check_graph.py
```

## Quy tắc kiểm hồ sơ và câu hỏi vàng

- `schemas/legal_rules.yaml`: 15 quy tắc cho kịch bản kiểm hồ sơ và gợi ý pháp lý. Mỗi quy tắc có ngưỡng để code tính, căn cứ điều luật (đã đối chiếu PDF hay chưa), nguồn (luật, nhận xét chuyên gia, đối soát dữ liệu) và kết quả mong đợi trên KH002. Kèm danh sách giấy tờ bổ sung vào checklist theo case.
- `eval/golden.jsonl`: 12 câu hỏi vàng kèm ý chính, tài liệu nguồn và quy tắc liên quan.

Kiểm cả hai file với dữ liệu thật (tính lại tỷ lệ, thời hạn từ SQLite; dò điều khoản trong văn bản):

```bat
.venv\Scripts\python scripts\validate_rules.py data\hoso\KH002 data\bang\bang.sqlite3
```

### Kiểm hồ sơ bằng code (kịch bản C)

`src/inhand_rag/rules/legal_checks.py` chạy các quy tắc trên một hồ sơ, không cần LLM:

| Loại | Cách tính | Quy tắc |
|---|---|---|
| Ngưỡng tỷ lệ | Số tiền từ SQLite (Excel), chia giá trị HĐMB, so với ngưỡng | R01 cọc ≤ 5%, R02 lần đầu ≤ 30%, R03 trước bàn giao ≤ 70%, R04 trước khi có sổ ≤ 95% |
| Thời hạn | Số ngày giữa hai mốc trong SQLite | R05 nộp hồ sơ cấp sổ ≤ 50 ngày |
| Điều khoản bắt buộc | Dò mẫu trong văn bản docx áp dụng | R06, R07, R08 |
| Theo case | Dò dấu hiệu chưa đạt trong văn bản | R09 |
| Nhất quán dữ liệu | R11 so số tổng thu nhập giữa các văn bản; R13 so số CCCD đứng sau tên từng người trong mọi văn bản và với dữ liệu khách hàng | R11, R13 |

Nhà hình thành trong tương lai được suy ra từ dữ liệu (ký HĐMB trước ngày bàn giao). Trên KH002, 11/11 quy tắc tự kiểm khớp kết quả mong đợi; R10, R12, R14, R15 chưa kiểm tự động và chỉ nêu nhận xét chuyên gia.

```bat
.venv\Scripts\python scripts\legal_check.py
```

Trong pipeline, bước `legal_checks` (sau `expand`) chọn quy tắc theo `tu_khoa` trong câu hỏi, đặt kết quả lên đầu tài liệu (mã `KQ-R03`) kèm đúng khoản luật làm căn cứ. Bước `verify` tự in kết luận của quy tắc ở đầu câu trả lời (Granite chép lại hay sai hoặc viết ngược), phần Granite viết đứng sau dưới mục "Giải thích". Lần đo đầu với bước này (15 câu, không rerank): g01–g04 nêu đúng kết luận và số liệu, g06 nêu "chưa xác định đồng vay", g08 nêu thu nhập lệch 400/500 triệu, g11 nêu 3 dạng số CCCD; trung vị 13,9 s mỗi câu.

## App desktop (chạy hoàn toàn trên máy, không mở cổng)

Cửa sổ PySide6 6.12 với 3 tab: **Chat** (hỏi theo khách đang chọn, hiện từng bước và bản nháp trong lúc Granite viết, bấm mã nguồn để mở tài liệu), **Hồ sơ khách hàng** (50 khách trong SQLite; KH002 có 117 tài liệu theo giai đoạn, kết quả 15 quy tắc, xem nội dung), **OCR ảnh** (kéo thả ảnh/PDF, EasyOCR + sửa dấu, sửa tay rồi lưu vào hồ sơ và chỉ mục để hỏi được ngay).

Không có máy chủ nào: giao diện HTML trong QWebEngineView nói chuyện với Python qua QWebChannel; Granite chạy trong tiến trình bằng llama-cpp-python (đọc thẳng file GGUF trong `models\blobs`, không cần Ollama); Qdrant ở chế độ nhúng (`data\qdrant_local`, không cần `qdrant.exe`). Đặt `LLM_BACKEND=ollama` hoặc `QDRANT_URL=...` để quay lại cách cũ.

Cài lần đầu (tắt Ollama trước; file wheel llama-cpp-python bản CUDA 13.0 đã tải vào `tools\wheels`):

```bat
set UV_CACHE_DIR=%CD%\.cache\uv
```
```bat
uv pip install --python .venv\Scripts\python.exe tools\wheels\llama_cpp_python-0.3.36-py3-none-win_amd64.whl pyside6==6.12.0
```
```bat
.venv\Scripts\python scripts\check_llamacpp.py
```
```bat
.venv\Scripts\python scripts\build_index.py
```

Mở app: nhấp đúp `run_app.bat`. Lần đầu nên chạy có cửa sổ lệnh để thấy lỗi:

```bat
set PYTHONPATH=%CD%\src
```
```bat
.venv\Scripts\python -m inhand_rag.app
```

GPU 8 GB: Granite (~5,8 GB) chiếm gần hết, nên embedding và OCR chạy trên CPU; tắt game và app dùng GPU trước khi demo. Qdrant nhúng khóa thư mục `data\qdrant_local`, nên không chạy `check_graph.py` khi app đang mở. Tài liệu thêm qua OCR lưu ở `data\hoso\<mã>\UP\` và `uploads.json`; lịch sử chat ở `data\app\chat.sqlite3`.

### Chấm điểm bằng DeepEval

`scripts/eval_deepeval.py` chạy pipeline trên 12 câu vàng và a1–a3, rồi chấm faithfulness, answer relevancy, contextual precision và contextual recall. Giám khảo là chính Granite chạy trong tiến trình, không gọi API ngoài. Script tắt telemetry của DeepEval và để mọi file của nó trong `.cache\deepeval`. Giám khảo 8B tự chấm nên điểm dùng để so các phiên bản pipeline với nhau; lý do từng điểm nằm trong `eval\results\deepeval_*.json`. Mất khoảng 40 phút cho 15 câu (đóng app trước).

```bat
uv pip install --python .venv\Scripts\python.exe deepeval==4.3.4
```
```bat
.venv\Scripts\python -W ignore scripts\eval_deepeval.py
```

Kết quả 13/11/2026: faithfulness 0,75, answer relevancy 0,73, contextual precision 0,97, contextual recall 0,86. `scripts/compare_embed.py` so harrier với EmbeddingGemma 2: Gemma kém ở phần luật (MRR 0,42 so với 0,66), nên giữ harrier.

## Cấu trúc

```
src/inhand_rag/llm.py        gọi LLM local, prompt trả lời có trích dẫn
src/inhand_rag/ingest/bang.py  nạp Excel vào SQLite, kiểm chất lượng
src/inhand_rag/ingest/hoso.py  docx hồ sơ -> chunk cha–con có tiêu đề vị trí
src/inhand_rag/ingest/luat.py  văn bản luật -> Điều/Khoản (PDF text và bản OCR)
src/inhand_rag/index/          BM25 thưa, ghi Qdrant
src/inhand_rag/retrieve/       hybrid RRF, rerank, mở rộng chunk cha, tra trích dẫn Điều/Khoản
src/inhand_rag/graph/          đồ thị LangGraph: prompts, nodes, graph (ask)
src/inhand_rag/rules/          legal_checks: quy tắc pháp lý và nhất quán dữ liệu do code tính
src/inhand_rag/app/            app desktop PySide6: backend.py (dữ liệu, hỏi đáp, OCR), main.py (cửa sổ), ui/
run_app.bat                  mở app desktop
scripts/check_llamacpp.py    kiểm Granite chạy trong tiến trình bằng llama-cpp-python
scripts/legal_check.py       chạy mọi quy tắc trên một hồ sơ
scripts/build_index.py       dựng collection luat, hoso
scripts/check_hybrid.py      so BM25 / vector / hybrid / rerank
scripts/ask.py               hỏi pipeline từ dòng lệnh
scripts/check_graph.py       đo pipeline trên câu vàng và câu ngoài phạm vi
scripts/eval_deepeval.py     chấm pipeline bằng DeepEval, giám khảo Granite
scripts/compare_embed.py     so model embedding (harrier, EmbeddingGemma 2)
scripts/check_llamacpp.py    kiểm Granite chạy trong tiến trình (llama.cpp)
scripts/check_env.py         kiểm GPU, embedding, Qdrant
scripts/check_hoso_vs_bang.py  đối chiếu hồ sơ docx với SQLite
scripts/smoke_llm.py         kiểm nhanh LLM
scripts/eval_llm_vi.py       bài thử tiếng Việt cho LLM
scripts/build_kh002.py       dựng bộ hồ sơ KH002 chuẩn (schema 1.0)
scripts/validate_dataset.py  kiểm một bộ hồ sơ theo schema 1.0
eval/llm_vi_test.jsonl       10 câu hỏi thử
baseline/                    RAGdemo (native RAG) để so sánh, đã gỡ API key
```
