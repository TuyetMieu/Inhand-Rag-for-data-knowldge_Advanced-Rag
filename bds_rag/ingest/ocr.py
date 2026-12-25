import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR, long_path

TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSDATA = os.path.join(ROOT, ".cache", "tessdata")
OUT = os.path.join(ROOT, "data", "ocr")
TEXT = os.path.join(ROOT, "data", "text")
DPI = 300
LUONG = max(2, (os.cpu_count() or 4) - 2)


def tesseract(png_bytes):
    env = dict(os.environ, TESSDATA_PREFIX=TESSDATA, OMP_THREAD_LIMIT="1")
    with tempfile.TemporaryDirectory() as td:
        img = os.path.join(td, "p.png")
        open(img, "wb").write(png_bytes)
        base = os.path.join(td, "o")
        subprocess.run([TESS, img, base, "-l", "vie", "--psm", "3", "txt", "tsv"], capture_output=True, env=env,
                       check=True)
        txt = open(base + ".txt", encoding="utf-8").read()
        confs = []
        for line in open(base + ".tsv", encoding="utf-8").read().splitlines()[1:]:
            c = line.split("\t")
            if len(c) == 12 and c[11].strip() and c[10] not in ("-1", ""):
                confs.append(float(c[10]))
    return txt.strip(), round(sum(confs) / len(confs), 1) if confs else None


def tesseract_xoay(png_bytes):
    txt, c = tesseract(png_bytes)
    if c is not None and c >= 70 and len(txt) > 30:
        return txt, c, 0
    from PIL import Image
    best = (txt, c or 0, 0)
    for goc in (90, 270):
        im = Image.open(io.BytesIO(png_bytes)).rotate(goc, expand=True)
        buf = io.BytesIO()
        im.save(buf, "PNG")
        t2, c2 = tesseract(buf.getvalue())
        if (c2 or 0) > best[1] + 5 and len(t2) > len(best[0]) * 0.5:
            best = (t2, c2, goc)
    return best


def trang_pdf(path):
    import pymupdf
    d = pymupdf.open(path)
    for i, pg in enumerate(d):
        yield i + 1, pg.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY).tobytes("png")


def anh_docx(path):
    from PIL import Image
    z = zipfile.ZipFile(path)
    names = sorted(n for n in z.namelist() if n.startswith("word/media/"))
    for i, n in enumerate(names):
        try:
            im = Image.open(io.BytesIO(z.read(n))).convert("L")
        except Exception:
            continue
        if im.width < 300 or im.height < 300:
            continue
        buf = io.BytesIO()
        im.save(buf, "PNG")
        yield i + 1, buf.getvalue()


def danh_sach():
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "data_manifest.csv"), encoding="utf-8-sig"))
            if r["nap"] == "co" and r["dich"].startswith("qdrant")]
    seen, out = set(), []
    for r in rows:
        if r["sha256"] in seen:
            continue
        if r["dinh_dang"] == "pdf" and r["can_ocr"] == "co":
            out.append((r, "pdf"))
            seen.add(r["sha256"])
        elif r["dinh_dang"] == "docx":
            t = os.path.join(TEXT, r["sha256"] + ".json")
            if os.path.exists(t) and json.load(open(t, encoding="utf-8"))["so_ky_tu"] < 50:
                out.append((r, "docx_anh"))
                seen.add(r["sha256"])
    return out


def mot_file(r, kieu):
    path = long_path(os.path.join(str(DATASET_DIR), r["duong_dan"]))
    pages = list(trang_pdf(path) if kieu == "pdf" else anh_docx(path))
    t0 = time.time()
    with ThreadPoolExecutor(LUONG) as ex:
        res = list(ex.map(lambda p: (p[0],) + tesseract_xoay(p[1]), pages))
    khoi = [{"loai": "trang" if kieu == "pdf" else "anh", "trang": n, "text": txt, "tin_cay": c, "xoay": g}
            for n, txt, c, g in res]
    rec = {"sha256": r["sha256"], "duong_dan": r["duong_dan"], "dinh_dang": r["dinh_dang"],
           "trang_thai": "ok" if any(k["text"] for k in khoi) else "loi", "nguon_chu": "ocr",
           "cong_cu": f"tesseract 5.4 vie (tessdata_best) psm3 {DPI}dpi", "khoi": khoi,
           "so_ky_tu": sum(len(k["text"]) for k in khoi), "giay": round(time.time() - t0, 1), "duyet": None}
    json.dump(rec, open(os.path.join(OUT, r["sha256"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    tc = [k["tin_cay"] for k in khoi if k["tin_cay"] is not None]
    return len(khoi), rec["giay"], round(sum(tc) / len(tc), 1) if tc else None


def main():
    os.makedirs(OUT, exist_ok=True)
    todo = [(r, k) for r, k in danh_sach()
            if "--lam-moi" in sys.argv or not os.path.exists(os.path.join(OUT, r["sha256"] + ".json"))]
    print(len(todo), "file cần OCR", flush=True)
    for r, k in todo:
        n, s, tc = mot_file(r, k)
        print(f"  {n:>4} trang {s:>6}s tin cậy {tc}  {r['duong_dan'][-70:]}", flush=True)


if __name__ == "__main__":
    main()
