import datetime as dt
import hashlib
import io
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

BO_SUNG = os.path.join(ROOT, "data", "bo_sung")
DANH_MUC = os.path.join(BO_SUNG, "danh_muc.jsonl")
TIEN_TO = "bo_sung/"
DUOI_ANH = ("png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp")
IT_CHU = 50


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _png_xam(path):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(path)).convert("L")
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def trich_chu(path):
    from ingest import extract as E
    from ingest import ocr as O
    duoi = path.rsplit(".", 1)[-1].lower()
    khoi, nguon = [], "lop_chu"
    if duoi == "docx":
        khoi = E.doc_docx(path)
        if sum(len(k["text"]) for k in khoi) < IT_CHU:
            nguon = "ocr"
            khoi = [{"loai": "anh", "trang": n, **dict(zip(("text", "tin_cay", "xoay"), O.tesseract_xoay(png)))}
                    for n, png in O.anh_docx(path)]
    elif duoi == "pdf":
        khoi = E.doc_pdf(path)
        if sum(len(k["text"]) for k in khoi) < IT_CHU * max(1, len(khoi)):
            nguon = "ocr"
            khoi = [{"loai": "trang", "trang": n, **dict(zip(("text", "tin_cay", "xoay"), O.tesseract_xoay(png)))}
                    for n, png in O.trang_pdf(path)]
    elif duoi in DUOI_ANH:
        nguon = "ocr"
        txt, c, g = O.tesseract_xoay(_png_xam(path))
        khoi = [{"loai": "anh", "trang": 1, "text": txt, "tin_cay": c, "xoay": g}]
    elif duoi == "xlsx":
        khoi = E.doc_xlsx(path)
    else:
        raise ValueError(f"Chưa hỗ trợ định dạng .{duoi} (nhận docx, pdf, xlsx, ảnh)")
    khoi = [k for k in khoi if (k.get("text") or "").strip()]
    tc = [k["tin_cay"] for k in khoi if k.get("tin_cay") is not None]
    return {"dinh_dang": "anh" if duoi in DUOI_ANH else duoi, "nguon_chu": nguon, "khoi": khoi,
            "tin_cay": round(sum(tc) / len(tc), 1) if tc else None}


def danh_muc():
    if not os.path.exists(DANH_MUC):
        return []
    return [json.loads(x) for x in open(DANH_MUC, encoding="utf-8") if x.strip()]


def dong_manifest(rec):
    return {"ma_kh": rec["ma_kh"], "duong_dan": rec["duong_dan"], "stage": str(rec.get("giai_doan") or ""),
            "tranche": rec.get("dot") or "", "loai_giay": rec.get("loai_giay") or "bo_sung",
            "dinh_dang": rec["dinh_dang"]}


def cat_doan(rec):
    from ingest.chunk import _co_so_hieu, chunks_hoso
    txt = json.load(open(os.path.join(ROOT, "data", "text", rec["sha256"] + ".json"), encoding="utf-8"))
    cs = chunks_hoso(rec["sha256"], [dong_manifest(rec)], txt, {})
    for c in cs:
        c.update(ngay=rec.get("ngay_giay"), ngay_giay=rec.get("ngay_giay"), da_phat_sinh=True, bo_sung=True)
        _co_so_hieu(c)
    return cs


def nhung_va_nap(cs):
    from qdrant_client import models as m

    from ingest.embed import _hash, tao_kho
    from rag import tim_kiem as T
    cl = T._qd()
    tao_kho(cl, "hoso")
    for r in cs:
        r["text_hash"] = _hash(r["text"])
        r["payload_hash"] = _hash(json.dumps({k: v for k, v in r.items() if k not in ("id", "text_hash")},
                                             ensure_ascii=False, sort_keys=True))
    with T._KHOA_GPU:
        out = T._bge().encode([r["text"] for r in cs], batch_size=16, max_length=2048, return_dense=True,
                              return_sparse=True, return_colbert_vecs=False)
    pts = [m.PointStruct(id=r["id"], payload={k: v for k, v in r.items() if k != "id"}, vector={
        "dense": dv.tolist(), "sparse": m.SparseVector(indices=[int(k) for k in sp], values=[float(v) for v in sp.values()])})
        for r, dv, sp in zip(cs, out["dense_vecs"], out["lexical_weights"])]
    cl.upsert("hoso", points=pts, wait=True)
    return len(pts)


def dong_tai_lieu(rec):
    ng = rec.get("ngay_giay")
    return dict(id="BS-" + rec["sha256"][:16], ma_kh=rec["ma_kh"], duong_dan=rec["duong_dan"],
                giai_doan=rec.get("giai_doan"), dot=rec.get("dot"), loai_giay=rec.get("ten_giay"),
                ngay_metadata=None, ngay_giay=dt.date.fromisoformat(ng) if ng else None, da_phat_sinh=True,
                bat_buoc=None, trang_thai="Bổ sung – đã duyệt", sha256=rec["sha256"],
                nguon=f"Tải lên giao diện {rec.get('duyet_luc', '')[:16]}, người duyệt: {rec.get('nguoi_duyet') or 'nhân viên'}")


def ghi_db(rec):
    import psycopg

    from config import POSTGRES_URL
    r = dong_tai_lieu(rec)
    cot = list(r)
    with psycopg.connect(POSTGRES_URL) as cn:
        cn.execute("DELETE FROM tai_lieu WHERE id = %s", (r["id"],))
        cn.execute(f"INSERT INTO tai_lieu ({', '.join(cot)}) VALUES ({', '.join(['%s'] * len(cot))})",
                   [r[c] for c in cot])


def duyet(file_tam, ma_kh, ten_giay, giai_doan, dot, ngay_giay, khoi, nguon_chu, nguoi_duyet=None):
    sha = sha256_file(file_tam)
    duoi = file_tam.rsplit(".", 1)[-1].lower()
    ten_file = "".join(ch for ch in ten_giay if ch not in '<>:"/\\|?*').strip() or "Tài liệu"
    thu_muc = os.path.join(BO_SUNG, ma_kh)
    os.makedirs(thu_muc, exist_ok=True)
    dich = os.path.join(thu_muc, f"{ten_file}.{duoi}")
    if os.path.exists(dich) and sha256_file(dich) != sha:
        dich = os.path.join(thu_muc, f"{ten_file} ({sha[:6]}).{duoi}")
    shutil.copy2(file_tam, dich)
    rel = TIEN_TO + os.path.relpath(dich, BO_SUNG).replace("\\", "/")
    rec = {"sha256": sha, "ma_kh": ma_kh, "duong_dan": rel, "ten_giay": ten_giay, "giai_doan": giai_doan,
           "dot": dot or None, "ngay_giay": ngay_giay, "dinh_dang": "anh" if duoi in DUOI_ANH else duoi,
           "loai_giay": "bo_sung", "nguon_chu": nguon_chu, "duyet_luc": dt.datetime.now().isoformat(timespec="seconds"),
           "nguoi_duyet": nguoi_duyet}
    txt = {"sha256": sha, "duong_dan": rel, "dinh_dang": rec["dinh_dang"], "trang_thai": "ok", "nguon_chu": nguon_chu,
           "khoi": khoi, "so_ky_tu": sum(len(k["text"]) for k in khoi), "bo_sung": True,
           "duyet": {"ket_qua": "dong_y", "luc": rec["duyet_luc"]}}
    json.dump(txt, open(os.path.join(ROOT, "data", "text", sha + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    cs = cat_doan(rec)
    rec["so_doan"] = nhung_va_nap(cs) if cs else 0
    ghi_db(rec)
    cu = [x for x in danh_muc() if x["sha256"] != sha]
    os.makedirs(BO_SUNG, exist_ok=True)
    with open(DANH_MUC, "w", encoding="utf-8") as f:
        for x in cu + [rec]:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return rec


def da_co(sha):
    import psycopg

    from config import POSTGRES_URL
    with psycopg.connect(POSTGRES_URL) as cn:
        r = cn.execute("SELECT ma_kh, duong_dan FROM tai_lieu WHERE sha256 = %s LIMIT 1", (sha,)).fetchone()
    return tuple(r) if r else None


def go_bo(sha):
    import psycopg
    from qdrant_client import models as m

    from config import POSTGRES_URL
    from rag import tim_kiem as T
    rec = next((x for x in danh_muc() if x["sha256"] == sha), None)
    if rec is None:
        raise ValueError("Không phải tài liệu bổ sung")
    T._qd().delete("hoso", points_selector=m.FilterSelector(filter=m.Filter(must=[
        m.FieldCondition(key="sha256", match=m.MatchValue(value=sha)),
        m.FieldCondition(key="bo_sung", match=m.MatchValue(value=True))])), wait=True)
    with psycopg.connect(POSTGRES_URL) as cn:
        cn.execute("DELETE FROM tai_lieu WHERE id = %s", ("BS-" + sha[:16],))
    for p in (os.path.join(ROOT, "data", "text", sha + ".json"), os.path.join(ROOT, "data", rec["duong_dan"])):
        if os.path.exists(p):
            os.remove(p)
    with open(DANH_MUC, "w", encoding="utf-8") as f:
        for x in danh_muc_tru(sha):
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return rec


def danh_muc_tru(sha):
    return [x for x in danh_muc() if x["sha256"] != sha]
