import csv
import json
import os
import random
import re
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR, long_path

B = os.path.join(ROOT, "data", "ocr_bench")
TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSDATA = os.path.join(ROOT, ".cache", "tessdata")
LOAI = ["hợp đồng mua bán", "hồ sơ đặt cọc", "phiếu thu tiền đặt cọ", "phiếu thông tin khác hàng", "cccd",
        "thông báo bàn giao nhà", "biên bản giao nhận giấy chứng nhận", "phiếu xác nhận đã nhận đủ tiền đặt cọc",
        "mauuynhiemchi", "đợt 2", "phụ lục tiến độ thanh toán", "phụ lục giá bán", "phiếu tính giá bán",
        "giấy xác nhận tình trạng hôn nhân", "quyết định phê duyệt bán sản phẩm", "biên bản xác nhận giao dịch thành công",
        "đơn đăng ký biến động đất đai, tài sản gắn liền với đất", "phiếu kiểm tra tình trạng pháp lý của căn",
        "giấy giới thiệu nhân viên môi giới", "tờ trình phê duyệt giao dịch"]


def chon():
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "data_manifest.csv"), encoding="utf-8-sig"))
            if r["nap"] == "co" and r["dinh_dang"] == "docx" and r["khu_vuc"] == "Mock Data"]
    rnd = random.Random(20261215)
    out = []
    for i, loai in enumerate(LOAI):
        cand = [r for r in rows if r["loai_giay"] == loai and r["ma_kh"] not in [o["ma_kh"] for o in out]]
        cand = cand or [r for r in rows if r["loai_giay"] == loai]
        if cand:
            out.append(rnd.choice(cand))
    return out


def dung():
    import pymupdf
    import win32com.client
    from PIL import Image, ImageFilter
    import numpy as np
    shutil.rmtree(B, ignore_errors=True)
    for d in ("pdf", "sach", "gia_scan", "dap_an"):
        os.makedirs(os.path.join(B, d))
    files = chon()
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    ds = []
    rnd = random.Random(7)
    try:
        for i, r in enumerate(files, 1):
            ma = f"{i:02d}"
            pdf = os.path.join(B, "pdf", ma + ".pdf")
            tmp = os.path.join(B, "pdf", ma + ".docx")
            shutil.copyfile(long_path(os.path.join(str(DATASET_DIR), r["duong_dan"])), tmp)
            doc = word.Documents.Open(tmp, ReadOnly=True, AddToRecentFiles=False, ConfirmConversions=False)
            doc.ExportAsFixedFormat(pdf, 17)
            doc.Close(False)
            src = pymupdf.open(pdf)
            n = min(src.page_count, 4)
            dap = [src[k].get_text("text") for k in range(n)]
            json.dump(dap, open(os.path.join(B, "dap_an", ma + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
            for kieu, dpi in (("sach", 200), ("gia_scan", 150)):
                out = pymupdf.open()
                for k in range(n):
                    pix = src[k].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
                    img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
                    if kieu == "gia_scan":
                        img = img.rotate(rnd.uniform(-0.8, 0.8), expand=False, fillcolor=255, resample=Image.BICUBIC)
                        a = np.asarray(img, dtype=np.float32)
                        a = np.clip(a * 0.92 + 10 + np.random.default_rng(k).normal(0, 12, a.shape), 0, 255)
                        img = Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5))
                    p = os.path.join(B, kieu, f"{ma}_{k + 1}.{'png' if kieu == 'sach' else 'jpg'}")
                    img.save(p, quality=60) if kieu == "gia_scan" else img.save(p)
                    pg = out.new_page(width=src[k].rect.width, height=src[k].rect.height)
                    pg.insert_image(pg.rect, filename=p)
                out.save(os.path.join(B, kieu, ma + ".pdf"))
            ds.append({"ma": ma, "so_trang": n, "loai_giay": r["loai_giay"], "ma_kh": r["ma_kh"], "duong_dan": r["duong_dan"]})
            print(ma, n, "trang", r["loai_giay"], flush=True)
    finally:
        word.Quit()
    json.dump(ds, open(os.path.join(B, "bo_thu.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("bộ thử:", len(ds), "giấy,", sum(d["so_trang"] for d in ds), "trang")


def ocr_tesseract(img_path):
    import subprocess
    env = dict(os.environ, TESSDATA_PREFIX=TESSDATA)
    r = subprocess.run([TESS, img_path, "stdout", "-l", "vie", "--psm", "3"], capture_output=True, env=env)
    return r.stdout.decode("utf-8", "replace")


_PADDLE = None


def ocr_paddle(img_path):
    global _PADDLE
    if _PADDLE is None:
        from paddleocr import PaddleOCR
        _PADDLE = PaddleOCR(lang="vi", enable_mkldnn=False, use_doc_orientation_classify=False, use_doc_unwarping=False,
                            use_textline_orientation=False)
    res = _PADDLE.predict(img_path)
    lines = []
    for r in res:
        texts, boxes = r["rec_texts"], r["rec_boxes"]
        items = sorted(zip(texts, [b.tolist() for b in boxes]), key=lambda x: (x[1][1], x[1][0]))
        cur, cur_y, cur_h = [], None, None
        for t, (x1, y1, x2, y2) in items:
            if cur and abs(y1 - cur_y) > 0.5 * cur_h:
                lines.append(" ".join(w for _, w in sorted(cur)))
                cur = []
            if not cur:
                cur_y, cur_h = y1, max(1, y2 - y1)
            cur.append((x1, t))
        if cur:
            lines.append(" ".join(w for _, w in sorted(cur)))
    return "\n".join(lines)


def chay(cong_cu):
    fn = {"tesseract": ocr_tesseract, "paddle": ocr_paddle}[cong_cu]
    ds = json.load(open(os.path.join(B, "bo_thu.json"), encoding="utf-8"))
    f_kq = os.path.join(B, f"kq_{cong_cu}.json")
    out = json.load(open(f_kq, encoding="utf-8")) if os.path.exists(f_kq) else {}
    for kieu, ext in (("sach", "png"), ("gia_scan", "jpg")):
        for d in ds:
            for k in range(1, d["so_trang"] + 1):
                if f"{kieu}/{d['ma']}_{k}" in out:
                    continue
                p = os.path.join(B, kieu, f"{d['ma']}_{k}.{ext}")
                t0 = time.time()
                txt = fn(p)
                out[f"{kieu}/{d['ma']}_{k}"] = {"text": txt, "giay": round(time.time() - t0, 2)}
            json.dump(out, open(f_kq, "w", encoding="utf-8"), ensure_ascii=False)
            print(cong_cu, kieu, d["ma"], flush=True)


def _norm(s):
    s = re.sub(r"(?:\.{3,}|…+|_{3,}|-{4,})", " ", s.replace("…", "..."))
    return re.sub(r"\s+", " ", s).strip()


def _tu(s):
    return re.findall(r"\w+", s.lower())


def _lev(a, b):
    try:
        from rapidfuzz.distance import Levenshtein
        return Levenshtein.distance(a, b)
    except ImportError:
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i]
            for j, cb in enumerate(b, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            prev = cur
        return prev[-1]


SO = re.compile(r"\b\d{1,3}(?:\.\d{3}){2,}\b|\b\d{9}\b|\b\d{12}\b")


def do():
    ds = json.load(open(os.path.join(B, "bo_thu.json"), encoding="utf-8"))
    dap = {d["ma"]: json.load(open(os.path.join(B, "dap_an", d["ma"] + ".json"), encoding="utf-8")) for d in ds}
    bang = []
    tat_ca = {cc: json.load(open(os.path.join(B, f"kq_{cc}.json"), encoding="utf-8"))
              for cc in ("tesseract", "paddle") if os.path.exists(os.path.join(B, f"kq_{cc}.json"))}
    chung = set.intersection(*(set(v) for v in tat_ca.values()))
    for cc, kq in tat_ca.items():
        for kieu in ("sach", "gia_scan"):
            sai = tong = so_dung = so_tong = tu_dung = tu_tong = 0
            giay = []
            for d in ds:
                for k in range(1, d["so_trang"] + 1):
                    if f"{kieu}/{d['ma']}_{k}" not in chung:
                        continue
                    g = _norm(dap[d["ma"]][k - 1])
                    o = kq[f"{kieu}/{d['ma']}_{k}"]
                    t = _norm(o["text"])
                    sai += _lev(g, t)
                    tong += len(g)
                    from collections import Counter
                    cg, ct = Counter(_tu(g)), Counter(_tu(t))
                    tu_tong += sum(cg.values())
                    tu_dung += sum(min(n, ct[w]) for w, n in cg.items())
                    nums = SO.findall(g)
                    so_tong += len(nums)
                    so_dung += sum(1 for n in nums if n in t)
                    giay.append(o["giay"])
            bang.append({"cong_cu": cc, "ban": kieu, "CER_%": round(100 * sai / max(tong, 1), 2),
                         "tu_dung_%": round(100 * tu_dung / max(tu_tong, 1), 2),
                         "so_dung_%": round(100 * so_dung / max(so_tong, 1), 1), "so_kiem": so_tong,
                         "so_trang": len(giay), "giay_trang": round(sum(giay) / len(giay), 2) if giay else None})
    for b in bang:
        print(b)
    json.dump(bang, open(os.path.join(B, "ket_qua.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    {"dung": dung, "chay": lambda: chay(sys.argv[2]), "do": do}[sys.argv[1]]()
