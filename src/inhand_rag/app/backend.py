"""Phần xử lý của app desktop (không phụ thuộc Qt): khách hàng, hồ sơ, hỏi đáp, OCR ảnh.

Mọi thứ chạy trong tiến trình này: Granite qua llama-cpp-python, Qdrant nhúng (data/qdrant_local),
SQLite, EasyOCR. Không mở cổng mạng nào.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
import uuid
from datetime import date
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

HOSO_DIR = ROOT / "data" / "hoso"
DB_FILE = ROOT / "data" / "bang" / "bang.sqlite3"
CHAT_DB = ROOT / "data" / "app" / "chat.sqlite3"
OCR_MODEL_DIR = ROOT / ".cache" / "easyocr"
UP_STAGE = 6  # nhóm riêng cho tài liệu thêm qua tab OCR
STAGE = {0: "Quản lý hồ sơ", 1: "Giai đoạn 1 – Giữ chỗ và đặt cọc", 2: "Giai đoạn 2 – Ký hợp đồng mua bán",
         3: "Giai đoạn 3 – Thanh toán theo đợt", 4: "Giai đoạn 4 – Bàn giao", 5: "Giai đoạn 5 – Cấp giấy chứng nhận",
         UP_STAGE: "Tài liệu bổ sung (OCR)"}
STEP_VI = {"understand": "Hiểu câu hỏi", "retrieve": "Tìm tài liệu", "rerank": "Xếp hạng", "expand": "Gom ngữ cảnh",
           "legal_checks": "Kiểm hồ sơ bằng quy tắc", "answer": "Viết câu trả lời", "rewrite": "Tìm lại",
           "verify": "Kiểm trích dẫn", "refuse": "Không đủ căn cứ", "out_of_scope": "Ngoài phạm vi"}
UPLOAD_CHUNK = 1200  # ký tự mỗi đoạn khi đưa văn bản OCR vào chỉ mục


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row
    return con


# Khách hàng và hồ sơ --------------------------------------------------------------------------------
def customers() -> list[dict]:
    with _db() as con:
        rows = con.execute("SELECT k.ma_kh, k.ho_ten, k.vo_chong_ho_ten, k.sdt, m.ma_can, m.du_an "
                           "FROM khach_hang k LEFT JOIN mua_ban m ON m.ma_kh = k.ma_kh ORDER BY k.ma_kh").fetchall()
    return [{**dict(r), "co_ho_so": (HOSO_DIR / r["ma_kh"] / "manifest.json").exists() or bool(uploads(r["ma_kh"]))}
            for r in rows]


def _row(con, table: str, ma: str) -> dict:
    r = con.execute("SELECT * FROM %s WHERE ma_kh = ?" % table, (ma,)).fetchone()
    return {k: r[k] for k in r.keys() if k not in ("ma_kh", "ho_ten")} if r else {}


def customer(ma: str) -> dict:
    """Thông tin khách (SQLite), danh sách tài liệu theo giai đoạn và kết quả kiểm quy tắc."""
    with _db() as con:
        info = {t: _row(con, t, ma) for t in ("khach_hang", "giao_dich", "mua_ban", "tien_do_thanh_toan", "ban_giao")}
        name = con.execute("SELECT ho_ten FROM khach_hang WHERE ma_kh = ?", (ma,)).fetchone()
    docs = []
    mf = HOSO_DIR / ma / "manifest.json"
    case = {}
    if mf.exists():
        m = json.loads(mf.read_text(encoding="utf-8"))
        case = m.get("case", {})
        docs = [{k: d.get(k) for k in ("id", "title", "doc_type", "stage", "tranche", "date", "status", "required")}
                for d in m["tai_lieu"]]
    docs += [{**u, "stage": UP_STAGE} for u in uploads(ma)]
    groups = []
    for st in sorted({d["stage"] for d in docs}):
        groups.append({"stage": st, "ten": STAGE.get(st, "Giai đoạn %s" % st),
                       "docs": [d for d in docs if d["stage"] == st]})
    return {"ma": ma, "ho_ten": name["ho_ten"] if name else ma, "info": info, "case": case, "groups": groups,
            "so_tai_lieu": len(docs), "checks": checks(ma)}


def checks(ma: str) -> dict:
    from inhand_rag.rules import legal_checks as LC
    try:
        res = [r.to_dict() for r in LC.run(ma)]
        bo_sung = LC.checklist_bo_sung(ma)
    except FileNotFoundError:
        return {"co": False, "ket_qua": [], "bo_sung": []}
    return {"co": True, "ket_qua": [r for r in res if r["ket_qua"] != "khong_ap_dung"], "bo_sung": bo_sung}


def doc_text(doc_id: str) -> dict:
    ma = doc_id.split("-", 1)[0]
    for u in uploads(ma):
        if u["id"] == doc_id:
            return {"id": doc_id, "title": u["title"], "text": (HOSO_DIR / ma / u["file"]).read_text(encoding="utf-8")}
    from inhand_rag.rules.legal_checks import docx_text
    m = json.loads((HOSO_DIR / ma / "manifest.json").read_text(encoding="utf-8"))
    d = next((x for x in m["tai_lieu"] if x["id"] == doc_id), None)
    if d is None:
        return {"id": doc_id, "title": doc_id, "text": "Không tìm thấy tài liệu."}
    return {"id": doc_id, "title": d["title"], "text": docx_text(HOSO_DIR / ma / d["file"])}


def uploads(ma: str) -> list[dict]:
    f = HOSO_DIR / ma / "uploads.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


# Nạp model -------------------------------------------------------------------------------------------
class Loader:
    """Nạp Granite, embedding và Qdrant ở luồng nền khi mở app; trạng thái để hiện màn hình chờ."""

    def __init__(self) -> None:
        self.state, self.detail, self.error = "chua_nap", "", ""
        self._t = None

    def start(self) -> None:
        if self._t is None:
            self._t = threading.Thread(target=self._run, daemon=True)
            self._t.start()

    def _run(self) -> None:
        try:
            self.state, self.detail = "dang_nap", "Nạp Granite 4.2 8B lên GPU…"
            print("[nạp] bắt đầu", flush=True)
            t = time.perf_counter()
            from inhand_rag.graph import nodes as N
            r = N.resources()
            info = r.llm_info
            self.detail = "Granite %.1f GB, ngữ cảnh %s token; nạp xong sau %.0f s" % (
                info.get("size", 0) / 2**30, info.get("context_length", "?"), time.perf_counter() - t)
            self.state = "san_sang"
            print("[nạp] " + self.detail, flush=True)
        except Exception as e:  # hiện lỗi lên màn hình chờ thay vì đóng app
            self.state, self.error = "loi", "%s: %s" % (type(e).__name__, e)
            print("[nạp] LỖI " + self.error, flush=True)
            import traceback
            traceback.print_exc()


LOADER = Loader()


# Hỏi đáp --------------------------------------------------------------------------------------------
_ask_lock = threading.Lock()


def ask(question: str, ma: str, history: list[dict], on_step, on_token) -> dict:
    """Chạy pipeline; on_step(tên bước tiếng Việt), on_token(mẩu chữ bản nháp). Trả về câu trả lời đã kiểm."""
    from inhand_rag.graph import nodes as N
    from inhand_rag.graph.graph import ask_steps

    with _ask_lock:
        N.ON_TOKEN = on_token
        try:
            t = time.perf_counter()
            state = {}
            on_step(STEP_VI["understand"])
            for node, state in ask_steps(question, history, ma):
                nxt = {"understand": "retrieve", "retrieve": "expand", "rerank": "expand", "expand": "legal_checks",
                       "legal_checks": "answer", "answer": "verify", "rewrite": "retrieve"}.get(node)
                if nxt:
                    on_step(STEP_VI[nxt])
        finally:
            N.ON_TOKEN = None
    cits = state.get("citations", [])
    return {"answer": state.get("answer", ""), "citations": cits, "nguon": state.get("nguon", ""),
            "ma_ho_so": state.get("ma_ho_so", ma), "removed": state.get("removed", []),
            "giay": round(time.perf_counter() - t, 1),
            "timing": {STEP_VI.get(k, k): round(v / 1000, 1) for k, v in state.get("timing", {}).items()}}


# Lịch sử chat ---------------------------------------------------------------------------------------
def _chat_db() -> sqlite3.Connection:
    CHAT_DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(CHAT_DB)
    con.execute("CREATE TABLE IF NOT EXISTS tin (id INTEGER PRIMARY KEY, phien TEXT, ma TEXT, vai TEXT, "
                "noi_dung TEXT, them TEXT, luc TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS phien (id TEXT PRIMARY KEY, ma TEXT, tieu_de TEXT, luc TEXT)")
    return con


def new_session(ma: str) -> str:
    sid = uuid.uuid4().hex[:12]
    with _chat_db() as con:
        con.execute("INSERT INTO phien VALUES (?, ?, ?, ?)", (sid, ma, "Cuộc trò chuyện mới", time.strftime("%Y-%m-%d %H:%M")))
    return sid


def sessions() -> list[dict]:
    with _chat_db() as con:
        rows = con.execute("SELECT id, ma, tieu_de, luc FROM phien ORDER BY luc DESC, rowid DESC LIMIT 50").fetchall()
    return [dict(zip(("id", "ma", "tieu_de", "luc"), r)) for r in rows]


def messages(sid: str) -> list[dict]:
    with _chat_db() as con:
        rows = con.execute("SELECT vai, noi_dung, them FROM tin WHERE phien = ? ORDER BY id", (sid,)).fetchall()
    return [{"role": r[0], "content": r[1], **(json.loads(r[2]) if r[2] else {})} for r in rows]


def save_message(sid: str, ma: str, role: str, content: str, extra: dict | None = None) -> None:
    with _chat_db() as con:
        con.execute("INSERT INTO tin (phien, ma, vai, noi_dung, them, luc) VALUES (?, ?, ?, ?, ?, ?)",
                    (sid, ma, role, content, json.dumps(extra or {}, ensure_ascii=False), time.strftime("%Y-%m-%d %H:%M:%S")))
        if role == "user":
            con.execute("UPDATE phien SET tieu_de = ? WHERE id = ? AND tieu_de = 'Cuộc trò chuyện mới'",
                        (content[:60], sid))


def delete_session(sid: str) -> None:
    with _chat_db() as con:
        con.execute("DELETE FROM tin WHERE phien = ?", (sid,))
        con.execute("DELETE FROM phien WHERE id = ?", (sid,))


# OCR ảnh --------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _ocr_reader():
    # Chạy trên CPU: GPU 8 GB đã có Granite (~5,8 GB); EasyOCR lên GPU sẽ đẩy Granite sang CPU.
    import easyocr
    return easyocr.Reader(["vi"], gpu=os.environ.get("OCR_GPU") == "1", model_storage_directory=str(OCR_MODEL_DIR),
                          user_network_directory=str(OCR_MODEL_DIR), verbose=False, download_enabled=False)


@lru_cache(maxsize=1)
def _corrector():
    from inhand_rag.ingest.corpus import build
    from inhand_rag.ingest.sua_dau import DiacriticCorrector
    return DiacriticCorrector(build([ROOT.parent / "Form Data", ROOT.parent / "Mock Data", HOSO_DIR / "KH002"]))


def ocr(path: str, on_step=lambda s: None) -> dict:
    """OCR một ảnh (hoặc trang đầu PDF): trả về chữ thô, chữ đã sửa dấu và số chữ được sửa."""
    import numpy as np
    from PIL import Image, ImageOps

    t = time.perf_counter()
    p = Path(path)
    on_step("Đọc ảnh")
    if p.suffix.lower() == ".pdf":
        import pymupdf
        pages = []
        for page in pymupdf.open(p):
            pix = page.get_pixmap(dpi=200)
            pages.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    else:
        pages = [ImageOps.exif_transpose(Image.open(p)).convert("RGB")]
    on_step("Nạp mô hình OCR")
    reader = _ocr_reader()
    raw_pages = []
    for i, img in enumerate(pages, start=1):
        on_step("Nhận dạng chữ trang %d/%d" % (i, len(pages)))
        if max(img.size) > 2400:  # ảnh điện thoại rất lớn: thu nhỏ cho nhanh, vẫn đủ nét để đọc
            img.thumbnail((2400, 2400))
        lines = reader.readtext(np.array(img), detail=0, paragraph=True)
        raw_pages.append("\n".join(lines))
    raw = "\n\n".join(raw_pages)
    on_step("Sửa dấu tiếng Việt")
    fixed, changes = _corrector().correct(raw)
    return {"raw": raw, "text": fixed, "so_sua": len(changes),
            "vi_du_sua": ["%s → %s" % c for c in changes[:12]], "giay": round(time.perf_counter() - t, 1),
            "so_trang": len(pages)}


def add_document(ma: str, title: str, text: str) -> dict:
    """Lưu văn bản OCR vào hồ sơ khách và đưa vào chỉ mục hoso để hỏi được ngay."""
    from qdrant_client import models

    from inhand_rag.graph import nodes as N
    from inhand_rag.index import qdrant_store as qs
    from inhand_rag.index import sparse

    ups = uploads(ma)
    doc_id = "%s-UP-%03d" % (ma, len(ups) + 1)
    folder = HOSO_DIR / ma / "UP"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / (doc_id + ".txt")).write_text(text, encoding="utf-8")
    title = title.strip() or "Tài liệu OCR %s" % doc_id
    ups.append({"id": doc_id, "title": title, "doc_type": "tai_lieu_ocr", "date": date.today().isoformat(),
                "status": "ocr", "file": "UP/%s.txt" % doc_id})
    (HOSO_DIR / ma / "uploads.json").write_text(json.dumps(ups, ensure_ascii=False, indent=1), encoding="utf-8")

    paras, pieces, buf = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()], [], ""
    for p in paras:
        if buf and len(buf) + 1 + len(p) > UPLOAD_CHUNK:
            pieces.append(buf)
            buf = p
        else:
            buf = (buf + "\n" + p) if buf else p
    if buf:
        pieces.append(buf)
    vi_tri = "%s › %s › %s" % (ma, STAGE[UP_STAGE], title)
    chunks = [{"ma_ho_so": ma, "doc_id": doc_id, "doc_type": "tai_lieu_ocr", "title": title, "stage": UP_STAGE,
               "tranche": None, "branch": "chung", "date": date.today().isoformat(), "required": None,
               "status": "ocr", "file": "UP/%s.txt" % doc_id, "id": "%s-C%d" % (doc_id, i), "parent_id": None,
               "vi_tri": vi_tri, "text": t, "co_bang": False} for i, t in enumerate(pieces, start=1)]
    r = N.resources()
    stats = json.loads(qs.STATS.read_text(encoding="utf-8")) if qs.STATS.exists() else {}
    avgdl = stats.get("hoso", {}).get("avgdl", 380.0)
    dense = r.emb.encode([qs.embed_text(c) for c in chunks], normalize_embeddings=True)
    pts = []
    for c, v in zip(chunks, dense):
        idx, val = sparse.doc_vector(qs.embed_text(c), avgdl)
        pts.append(models.PointStruct(id=qs.point_id(c["id"]), payload=c,
                                      vector={"dense": list(map(float, v)),
                                              "bm25": models.SparseVector(indices=idx, values=val)}))
    with _ask_lock:  # Qdrant nhúng không dùng chung an toàn giữa hai luồng: chờ câu hỏi đang chạy xong
        r.cl.upsert("hoso", pts, wait=True)
    return {"id": doc_id, "title": title, "so_doan": len(chunks)}
