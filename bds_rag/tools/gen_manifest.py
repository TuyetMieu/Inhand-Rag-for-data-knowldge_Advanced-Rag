import csv
import hashlib
import json
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR
from tools.gen_metadata import stage_of, type_key, norm

LP = "\\\\?\\"
DS = str(DATASET_DIR)
TEMPLATE_IMAGES = ("customer feedback template", "customer receipt template", "new red book template",
                   "real estate profile design", "bản vẽ sơ đồ vị trí")
COLS = ["duong_dan", "khu_vuc", "ma_kh", "stage", "tranche", "loai_giay", "dinh_dang", "kich_thuoc",
        "sha256", "co_lop_chu", "nap", "dich", "can_ocr", "ly_do", "ban_dung_chung"]


def pdf_has_text(path):
    import pymupdf
    try:
        d = pymupdf.open(path)
        n = min(3, d.page_count)
        return sum(len(d[i].get_text().strip()) for i in range(n)) > 200 * n
    except Exception:
        return False


def main():
    reg = yaml.safe_load(open(os.path.join(ROOT, "registry_luat.yaml"), encoding="utf-8"))
    law_files = {f: v["id"] for v in reg["van_ban"] for f in v["files"]}
    law_skip = {f: v["id"] for v in reg["van_ban"] for f in v.get("ban_goc_khong_nap", [])}
    rows, first_seen = [], {}
    for dp, dn, fn in sorted(os.walk(LP + DS)):
        dn.sort()
        for f in sorted(fn):
            full = os.path.join(dp, f)
            rel = full[len(LP + DS) + 1:].replace("\\", "/")
            parts = rel.split("/")
            area = parts[0] if len(parts) > 1 else "(gốc)"
            ext = os.path.splitext(f)[1].lower().lstrip(".")
            h = hashlib.sha256(open(full, "rb").read()).hexdigest()
            r = dict(duong_dan=rel, khu_vuc=area, ma_kh="", stage="", tranche="", loai_giay="", dinh_dang=ext,
                     kich_thuoc=os.path.getsize(full), sha256=h, co_lop_chu="", nap="khong", dich="",
                     can_ocr="", ly_do="", ban_dung_chung="")
            if ext == "pdf":
                r["co_lop_chu"] = "co" if pdf_has_text(full) else "khong"
            if f == ".DS_Store" or f.startswith("~$"):
                r["ly_do"] = "file rác hệ thống"
            elif area == "Dataset Luật":
                sub = "/".join(parts[1:])
                if sub in law_files:
                    r.update(nap="co", dich="qdrant:luat", loai_giay=law_files[sub],
                             can_ocr="co" if r["co_lop_chu"] == "khong" or ext == "doc" else "khong",
                             ly_do="văn bản trong registry_luat.yaml")
                elif sub in law_skip:
                    r.update(loai_giay=law_skip[sub], ly_do="bản scan gốc; đã nạp bản hợp nhất có chữ")
                else:
                    r["ly_do"] = "không có trong registry_luat.yaml (danh sách nguồn, ghi chú)"
            elif area == "Mock Data" and len(parts) > 2 and re.match(r"KH\d{3}", parts[1]):
                code = parts[1][:5]
                inner = "/".join(parts[2:])
                st = stage_of(parts[2]) if len(parts) > 3 else 0
                m = re.search(r"Đợt\s*(\d)", inner, re.I)
                r.update(ma_kh=code, stage=st, tranche=m.group(1) if m else "",
                         loai_giay=norm(parts[-2]) if len(parts) > 3 else "")
                low = f.lower()
                if inner.startswith("00_Quan_ly_ho_so/metadata_"):
                    r["ly_do"] = "metadata, dùng làm payload khi nạp"
                elif ext in ("md", "txt"):
                    r["ly_do"] = "tóm tắt/đối chiếu do người soạn, có giả định; chỉ dùng đối chiếu"
                elif ext in ("png", "jpg", "jpeg", "svg") and any(t in low for t in TEMPLATE_IMAGES):
                    r["ly_do"] = "ảnh mẫu thiết kế, không phải giấy tờ của khách"
                elif ext in ("png", "jpg", "jpeg", "svg"):
                    r["ly_do"] = "sơ đồ/ảnh minh họa, không có văn bản để nạp"
                elif ext in ("docx", "xlsx", "pdf"):
                    key = h
                    if key in first_seen and first_seen[key][1] != code:
                        r.update(ly_do="nội dung y hệt bản đã nạp ở khách khác (mẫu dùng chung)",
                                 ban_dung_chung=first_seen[key][0])
                    else:
                        first_seen.setdefault(key, (rel, code))
                        r.update(nap="co", dich="qdrant:hoso",
                                 can_ocr="co" if ext == "pdf" and r["co_lop_chu"] == "khong" else "khong",
                                 ly_do="giấy tờ hồ sơ khách")
                else:
                    r["ly_do"] = f"định dạng .{ext} không nạp"
            elif area == "Mock Data":
                r["ly_do"] = "bản cũ KH001–KH020 dạng zip, đã có thư mục đang dùng" if ext == "zip" else "ngoài thư mục khách"
            elif area == "Data":
                r.update(nap="co", dich="sqlite", ly_do="Excel master 50 khách -> DB tiến độ") if ext == "xlsx" \
                    else r.update(ly_do="ngoài phạm vi")
            elif area == "Form Data":
                r["ly_do"] = "mẫu trắng; dùng để dựng hồ sơ còn thiếu, không nạp RAG"
            elif area == "RAGdemo":
                r["ly_do"] = "demo Luật SHTT, ngoài phạm vi BĐS; giữ làm cấu hình A khi đánh giá"
            else:
                r["ly_do"] = "ngoài phạm vi"
            rows.append(r)
    shared = {r["ban_dung_chung"] for r in rows if r["ban_dung_chung"]}
    for r in rows:
        if r["duong_dan"] in shared:
            r["ly_do"] += "; nội dung dùng chung nhiều khách (mẫu trắng/giấy CĐT)"
    out = os.path.join(ROOT, "data", "data_manifest.csv")
    with open(out, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    import collections
    print(len(rows), "file;", collections.Counter((r["khu_vuc"], r["nap"]) for r in rows))
    print("nạp theo đích:", collections.Counter(r["dich"] for r in rows if r["nap"] == "co"))
    print("cần OCR:", sum(1 for r in rows if r["can_ocr"] == "co"))
    missing = [f for f in list(law_files) + list(law_skip) if not os.path.exists(LP + os.path.join(DS, "Dataset Luật", f.replace("/", os.sep)))]
    print("registry trỏ tới file không tồn tại:", missing)


if __name__ == "__main__":
    main()
