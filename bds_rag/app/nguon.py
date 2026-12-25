import csv
import functools
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR

MANIFEST = os.path.join(ROOT, "data", "data_manifest.csv")


def duong_dan_dai(p):
    p = os.path.abspath(p)
    return p if p.startswith("\\\\?\\") or len(p) < 240 else "\\\\?\\" + p


def doan(kho, chunk_id):
    from rag import tim_kiem as T
    r = T._qd().retrieve(kho, ids=[chunk_id], with_payload=True)
    return dict(r[0].payload) if r else None


@functools.lru_cache(maxsize=1)
def _file_luat():
    out = {}
    with open(MANIFEST, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["dich"] == "qdrant:luat":
                out[os.path.basename(r["duong_dan"])] = os.path.join(DATASET_DIR, r["duong_dan"])
                out[r["duong_dan"].split("/", 1)[-1]] = os.path.join(DATASET_DIR, r["duong_dan"])
    return out


def file_luat(ten):
    m = _file_luat()
    return m.get(ten) or m.get(os.path.basename(ten or ""))


def file_hoso(duong_dan):
    dd = duong_dan[0] if isinstance(duong_dan, list) and duong_dan else duong_dan
    if dd and dd.startswith("bo_sung/"):
        return os.path.join(ROOT, "data", dd)
    return os.path.join(DATASET_DIR, dd) if dd else None


def anh_trang_pdf(path, trang, zoom=1.6):
    import pymupdf
    with pymupdf.open(duong_dan_dai(path)) as d:
        if not 1 <= trang <= d.page_count:
            return None
        return d[trang - 1].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png")
