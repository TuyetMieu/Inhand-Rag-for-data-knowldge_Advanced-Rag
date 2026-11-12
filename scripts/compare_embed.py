"""So hai model embedding cho tìm kiếm: harrier-oss-v1-0.6b (đang dùng) và EmbeddingGemma 2 (google/embeddinggemma-2).

Với mỗi model: embed toàn bộ chunk luật + hồ sơ, dựng chỉ mục tạm trong RAM (Qdrant ":memory:", không đụng
data/qdrant_local, chạy được cả khi app đang mở), rồi đo trên cùng bộ câu hỏi:
  - dense: chỉ vector;  hybrid: vector + BM25 gộp RRF, y như retrieve/hybrid.py của pipeline.
  - đúng@6 / MRR@6: đáp án nằm trong 6 kết quả đầu;  đúng@20: trong 20 kết quả đầu (lượng pipeline lấy về).
  - thời gian embed một câu hỏi trên CPU (app embed câu hỏi trên CPU vì GPU dành cho Granite).

Câu hỏi: 10 câu luật (check_luat_search), 10 câu hồ sơ (check_hybrid), 12 câu vàng (eval/golden.jsonl) và a1-a3
(check_graph). Câu vàng có nguồn ở cả hai kho thì đo riêng phần luật và phần hồ sơ.

Embed ~6.150 chunk mỗi model: cần GPU trống ~3 GB (đóng app và Ollama), khoảng 2-3 phút mỗi model.
Không đủ GPU thì tự chạy CPU (chậm, khoảng 15-30 phút).

Cách chạy (từ gốc repo):
    .venv\\Scripts\\python -W ignore scripts\\compare_embed.py
    .venv\\Scripts\\python -W ignore scripts\\compare_embed.py --models gemma      (chỉ một model)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")  # model phải tải sẵn vào .cache/huggingface

from qdrant_client import QdrantClient, models  # noqa: E402

from check_hybrid import HOSO_CASES  # noqa: E402
from check_luat_search import CASES as LUAT_CASES  # noqa: E402
from inhand_rag.index import qdrant_store as qs  # noqa: E402
from inhand_rag.index import sparse  # noqa: E402
from inhand_rag.retrieve.hybrid import INSTRUCT, search  # noqa: E402

GEMMA_QUERY = "task: search result | query: "
GEMMA_QA = "task: question answering | query: "
EXTRA = [  # như check_graph.py
    # G3-028 (Đề nghị giải ngân đợt 2) có bảng cơ cấu nguồn vốn ghi đúng vốn tự có / vay của đợt 2
    ("Đợt 2 KH002 bao nhiêu là vốn tự có, bao nhiêu là vốn vay?", ["KH002-G3-006", "KH002-G3-009", "KH002-G2-032", "KH002-G3-028"]),
    ("Ai là người làm chứng khi ký hợp đồng đặt cọc của KH002?", ["KH002-G1-011"]),
    ("Biên bản bàn giao căn CT2-04 ghi nhận những thiết bị gì?", ["KH002-G4-007", "KH002-G4-008"]),
]
RE_LAW = re.compile(r"^(\S+) Điều (\d+)(?: khoản (\d+))?")


def law_id(ref: str) -> str | None:
    """'LKDBDS-2023 Điều 23 khoản 5' -> 'LKDBDS-2023-D23-K5'."""
    m = RE_LAW.match(ref)
    if not m:
        return None
    return "%s-D%s" % (m[1], m[2]) + ("-K%s" % m[3] if m[3] else "")


def cases() -> dict[str, list[tuple[str, list[str]]]]:
    luat, hoso = list(LUAT_CASES), list(HOSO_CASES) + EXTRA
    for line in (ROOT / "eval" / "golden.jsonl").open(encoding="utf-8"):
        g = json.loads(line)
        laws = [x for x in (law_id(r) for r in g["nguon"]) if x]
        docs = [r for r in g["nguon"] if r.startswith("KH")]
        if laws:
            luat.append((g["cau_hoi"], laws))
        if docs:
            hoso.append((g["cau_hoi"], docs))
    return {"luat": luat, "hoso": hoso}


def hit(h: dict, gold: list[str], coll: str) -> bool:
    if coll == "hoso":
        return h["doc_id"] in gold
    return any(h["id"] == g or h["id"].startswith(g + "-") for g in gold)


class Model:
    """Gói cách gọi riêng của từng model: tiền tố câu hỏi và cách ghép tài liệu."""

    def __init__(self, key: str, device: str):
        import torch
        from sentence_transformers import SentenceTransformer

        self.key, self.device = key, device
        if key == "harrier":
            self.name = os.environ.get("EMBED_MODEL", "microsoft/harrier-oss-v1-0.6b")
            dtype = torch.float16 if device == "cuda" else torch.float32
            self.m = SentenceTransformer(self.name, device=device, model_kwargs={"torch_dtype": dtype})
            self.m.max_seq_length = 1024
        else:
            self.name = "google/embeddinggemma-2"
            dtype = torch.bfloat16 if device == "cuda" else torch.float32  # Gemma không hỗ trợ float16
            kw = {"device": device, "model_kwargs": {"torch_dtype": dtype}}
            try:  # chỉ nạp phần văn bản (270M), bỏ bộ mã hóa ảnh và âm thanh
                self.m = SentenceTransformer(self.name, config_kwargs={"vision_config": None, "audio_config": None},
                                             **kw)
                self.text_only = True
            except Exception as e:  # noqa: BLE001
                print("  (không nạp riêng phần văn bản được: %s; nạp cả model)" % e)
                self.m = SentenceTransformer(self.name, **kw)
                self.text_only = False
            self.m.max_seq_length = 1024
        self.dim = self.m.get_sentence_embedding_dimension()

    def doc_texts(self, chunks: list[dict]) -> list[str]:
        if self.key == "harrier":
            return [qs.embed_text(c) for c in chunks]
        # Model card: tài liệu có tiêu đề thì ghi "title: {tiêu đề} | text: {nội dung}"
        return ["title: %s | text: %s" % (c["vi_tri"], c["text"]) for c in chunks]

    def query_prefixes(self, coll: str) -> dict[str, str]:
        if self.key == "harrier":
            return {"harrier": INSTRUCT[coll]}
        return {"gemma": GEMMA_QUERY, "gemma-qa": GEMMA_QA}

    def encode(self, texts: list[str], batch: int = 16, bar: bool = False):
        return self.m.encode(texts, batch_size=batch, normalize_embeddings=True, show_progress_bar=bar)


def build(cl: QdrantClient, coll: str, chunks: list[dict], dense) -> None:
    name = "%s_tmp" % coll
    if cl.collection_exists(name):
        cl.delete_collection(name)
    cl.create_collection(
        name,
        vectors_config={"dense": models.VectorParams(size=len(dense[0]), distance=models.Distance.COSINE)},
        sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )
    texts = [qs.embed_text(c) for c in chunks]  # BM25 giữ nguyên như chỉ mục thật
    avgdl = sparse.avg_len(texts)
    for s in range(0, len(chunks), 256):
        pts = []
        for i in range(s, min(s + 256, len(chunks))):
            idx, val = sparse.doc_vector(texts[i], avgdl)
            pts.append(models.PointStruct(id=i, payload=chunks[i], vector={
                "dense": dense[i].tolist(), "bm25": models.SparseVector(indices=idx, values=val)}))
        cl.upsert(name, pts)


def rank(hits: list[dict], gold: list[str], coll: str) -> int | None:
    return next((r + 1 for r, h in enumerate(hits) if hit(h, gold, coll)), None)


def run_model(key: str, device: str, data: dict, qset: dict) -> dict:
    import torch

    t = time.perf_counter()
    m = Model(key, device)
    print("\n### %s (%s, %d chiều%s) nạp %.1fs" % (m.name, device, m.dim,
          ", chỉ văn bản" if getattr(m, "text_only", False) else "", time.perf_counter() - t))
    cl = QdrantClient(":memory:")
    for coll, chunks in data.items():
        t = time.perf_counter()
        dense = m.encode(m.doc_texts(chunks), bar=True)
        print("  %s: embed %d chunk trong %.0fs" % (coll, len(chunks), time.perf_counter() - t))
        build(cl, coll, chunks, dense)

    # Câu hỏi embed trên CPU như trong app
    if device == "cuda":
        m.m.to("cpu")
        m.m.float()
        torch.cuda.empty_cache()
    out = {}
    lat = []
    for coll, qs_ in qset.items():
        for variant, prefix in m.query_prefixes(coll).items():
            rows = []
            for q, gold in qs_:
                t = time.perf_counter()
                vec = m.encode([prefix + q])[0].tolist()
                lat.append(1000 * (time.perf_counter() - t))
                r = {}
                for mode in ("dense", "hybrid"):
                    hits = search(cl, None, "%s_tmp" % coll, q, k=20, mode=mode, dense=vec)
                    r[mode] = rank(hits, gold, coll)
                rows.append((q, r))
            out[(variant, coll)] = rows
    lat = sorted(lat[3:])
    print("  Embed 1 câu hỏi trên CPU: trung vị %.0f ms" % lat[len(lat) // 2])
    del m
    return out


def summary(rows) -> str:
    parts = []
    for mode in ("dense", "hybrid"):
        rs = [r[mode] for _, r in rows]
        n = len(rs)
        at6 = sum(1 for x in rs if x and x <= 6)
        at20 = sum(1 for x in rs if x)
        mrr = statistics.mean(1 / x if x and x <= 6 else 0 for x in rs)
        parts.append("%s đúng@6 %2d/%d, MRR %.2f, đúng@20 %2d/%d" % (mode, at6, n, mrr, at20, n))
    return " | ".join(parts)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="harrier,gemma")
    ap.add_argument("--device", default=None, help="cuda hoặc cpu; mặc định cuda nếu còn trống >= 3 GB")
    args = ap.parse_args()
    import torch

    device = args.device
    if device is None:
        device = "cpu"
        if torch.cuda.is_available():
            free, total = torch.cuda.mem_get_info()
            device = "cuda" if free >= 3 * 2**30 else "cpu"
            print("GPU trống %.1f/%.1f GB -> embed tài liệu trên %s" % (free / 2**30, total / 2**30, device))

    data = {coll: qs.load(coll) for coll in ("luat", "hoso")}
    qset = cases()
    print("Câu hỏi: luật %d, hồ sơ %d" % (len(qset["luat"]), len(qset["hoso"])))
    results = {}
    for key in args.models.split(","):
        results.update(run_model(key.strip(), device, data, qset))

    for coll in ("luat", "hoso"):
        print("\n== %s: hạng của đáp án đúng đầu tiên (dense/hybrid, '-' = ngoài top 20)" % coll)
        variants = [v for (v, c) in results if c == coll]
        print("  " + "  ".join("%-13s" % v for v in variants) + "  câu hỏi")
        for i, (q, _) in enumerate(qset[coll]):
            cells = []
            for v in variants:
                r = results[(v, coll)][i][1]
                cells.append("%-13s" % ("%s/%s" % (r["dense"] or "-", r["hybrid"] or "-")))
            print("  " + "  ".join(cells) + "  " + q[:70])
    print("\n== TỔNG HỢP")
    for (v, coll), rows in results.items():
        print("  %-9s %-5s %s" % (v, coll, summary(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
