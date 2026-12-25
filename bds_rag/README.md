# bds_rag – Agentic Advanced RAG cho văn phòng BĐS

Kế hoạch đầy đủ: `../ke_hoach_agentic_rag.html` · Thiết kế: `../thiet_ke_agentic_advanced_rag.md`

## Cài đặt (Phần 0)

```powershell
cd D:\group_project_v2\bds_rag
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install torch --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env        # rồi điền key LLM khi đã chốt nhà cung cấp
docker compose up -d          # Qdrant: http://localhost:6333/dashboard
.\.venv\Scripts\python -m tools.check_env
```

## Thư mục

| Thư mục | Nội dung | Phần |
|---|---|---|
| `tools/` | kiểm tra môi trường, kiểm kê dữ liệu, sinh manifest | 0, 1 |
| `ingest/` | trích chữ, OCR, làm sạch, cắt đoạn, nhúng | 2 |
| `db/` | schema SQLite, nạp từ Excel, 6 hàm truy vấn có tham số | 3 |
| `rag/` | `state.py`, `graph.py`, `nodes/`, `prompts/` (LangGraph) | 4 |
| `eval/` | bộ câu hỏi, chạy so sánh A–G | 5 |
| `app/` | giao diện Streamlit | 6 |
| `data/` | sqlite, qdrant_storage, file .doc đã chuyển (không đưa lên git) | – |

Nguyên tắc: không sửa, không xóa file trong `../dataset/`; mọi lựa chọn nạp/loại nằm ở `data_manifest.csv`.
