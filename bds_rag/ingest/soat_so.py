import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR, long_path
from ingest.ocr_bench import ocr_paddle

OCR = os.path.join(ROOT, "data", "ocr")
SO = re.compile(r"\d[\d.,]{4,}\d")
TMP = os.path.join(ROOT, "data", "ocr", "_tmp_soat.png")


def day_so(text):
    out = []
    for m in SO.findall(text):
        d = re.sub(r"\D", "", m)
        if len(d) >= 6:
            out.append(d)
    return out


def gan_nhat(x, pool):
    from rapidfuzz.distance import Levenshtein
    return min(pool, key=lambda y: Levenshtein.distance(x, y)) if pool else None


def main():
    import pymupdf
    files = sorted(f for f in os.listdir(OCR) if f.endswith(".json"))
    t0, n = time.time(), 0
    for f in files:
        p = os.path.join(OCR, f)
        d = json.load(open(p, encoding="utf-8"))
        dk = "Đăng ký doanh nghiệp" in d["duong_dan"]
        chon = [k for k in d["khoi"] if k["text"] and (dk or (k.get("tin_cay") or 0) < 80) and "soat_so" not in k]
        if not chon or d["dinh_dang"] != "pdf":
            continue
        pdf = pymupdf.open(long_path(os.path.join(str(DATASET_DIR), d["duong_dan"])))
        for k in chon:
            pdf[k["trang"] - 1].get_pixmap(dpi=200, colorspace=pymupdf.csGRAY).save(TMP)
            pd_txt = ocr_paddle(TMP)
            ts, ps = day_so(k["text"]), day_so(pd_txt)
            lech = [{"tesseract": x, "paddle_gan_nhat": gan_nhat(x, ps)} for x in ts if x not in ps]
            k["soat_so"] = {"khop": sum(1 for x in ts if x in ps), "lech": lech,
                            "chi_paddle": [x for x in ps if x not in ts]}
            n += 1
            print(f"  {n} {d['duong_dan'][-45:]} tr.{k['trang']}: khớp {k['soat_so']['khop']}, lệch {len(lech)}"
                  f"  ({time.time() - t0:.0f}s)", flush=True)
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    if os.path.exists(TMP):
        os.remove(TMP)
    print("đã soát", n, "trang")


if __name__ == "__main__":
    main()
