import datetime
import hashlib
import json
import os
import re
import sys
import unicodedata

import docx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATASET_DIR

LP = "\\\\?\\"
MOCK = os.path.join(str(DATASET_DIR), "Mock Data")
TODAY = datetime.date.today().strftime("%d/%m/%Y")
DATE_RE = re.compile(r"[^\W\d_][^\n,]{0,40},\s*ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.I)


def stage_of(top):
    m = re.match(r"(?:Giai đoạn\s*|0)(\d)", top)
    return int(m.group(1)) if m else 0


def norm(s):
    s = unicodedata.normalize("NFC", s.lower())
    s = re.sub(r"^[\d\s\.\-_]+", "", s)
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"kh\d{3}[-_ ]*", "", s)
    return re.sub(r"[\s_]+", " ", s).strip(" .-")


def type_key(rel):
    parts = rel.replace("\\", "/").split("/")
    return f"{stage_of(parts[0])}|" + "/".join(norm(x) for x in parts[1:-1])


def docx_text(path):
    d = docx.Document(path)
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for r in t.rows:
            parts.append(" | ".join(c.text for c in r.cells))
    return "\n".join(parts)


def kh002_catalog():
    p = [os.path.join(MOCK, d, "00_Quan_ly_ho_so", "metadata_KH002.json") for d in os.listdir(MOCK) if d.startswith("KH002")][0]
    m = json.load(open(p, encoding="utf-8"))
    return {type_key(t["source_file"]): t["required"] for t in m["tai_lieu"] if t.get("source_file")}, m


def build(folder, code, catalog, template):
    base = os.path.join(MOCK, folder)
    items, n = [], {}
    for dp, dn, fn in sorted(os.walk(LP + base)):
        dn.sort()
        for f in sorted(fn):
            full = os.path.join(dp, f)
            rel = full[len(LP + base) + 1:].replace("\\", "/")
            if rel.startswith("00_Quan_ly_ho_so/metadata_"):
                continue
            parts = rel.split("/")
            st = stage_of(parts[0]) if len(parts) > 1 else 0
            m = re.search(r"Đợt\s*(\d)", rel, re.I)
            ext = os.path.splitext(f)[1].lower()
            date, date_src = None, None
            if ext == ".docx":
                try:
                    dm = DATE_RE.search(docx_text(full))
                    if dm:
                        date = f"{int(dm.group(1)):02d}/{int(dm.group(2)):02d}/{dm.group(3)}"
                        date_src = "dòng địa danh, ngày trong văn bản"
                except Exception:
                    date_src = "không đọc được docx"
            k = type_key(rel)
            n[st] = n.get(st, 0) + 1
            items.append({
                "id": f"{code}-G{st}-{n[st]:03d}" if st else f"{code}-QL-{n[st]:03d}",
                "file": rel,
                "stage": st,
                "tranche": int(m.group(1)) if m else None,
                "loai_giay": norm(parts[-2]) if len(parts) > 1 else norm(os.path.splitext(f)[0]),
                "nhom_loai_giay": k,
                "date": date,
                "date_nguon": date_src,
                "issuer": None,
                "signers": None,
                "status": None,
                "required": catalog.get(k, "Quản lý" if st == 0 else None),
                "dinh_dang": ext.lstrip(".") or None,
                "sha256": hashlib.sha256(open(full, "rb").read()).hexdigest(),
            })
    return {
        "ma_ho_so": code,
        "phien_ban": "1-tu-dong",
        "ngay_ra_soat": TODAY,
        "loai_du_lieu": template.get("loai_du_lieu"),
        "document_provenance": template.get("document_provenance"),
        "sinh_tu_dong": True,
        "ghi_chu": "Sinh tự động từ cấu trúc thư mục và nội dung file. issuer, signers, status để trống vì không "
                   "suy ra chắc chắn được; required lấy theo phân loại cùng loại giấy trong metadata_KH002.json.",
        "so_tai_lieu": len(items),
        "tai_lieu": items,
    }


def main():
    catalog, template = kh002_catalog()
    done = []
    for folder in sorted(os.listdir(MOCK)):
        m = re.match(r"KH\d{3}", folder)
        if not m or not os.path.isdir(os.path.join(MOCK, folder)):
            continue
        code = m.group(0)
        out_dir = os.path.join(MOCK, folder, "00_Quan_ly_ho_so")
        out = os.path.join(out_dir, f"metadata_{code}.json")
        if os.path.exists(LP + out):
            cu = json.load(open(LP + out, encoding="utf-8"))
            if not ("--lam-moi" in sys.argv and cu.get("sinh_tu_dong")):
                continue
        meta = build(folder, code, catalog, template)
        os.makedirs(LP + out_dir, exist_ok=True)
        with open(LP + out, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
        n_date = sum(1 for t in meta["tai_lieu"] if t["date"])
        n_req = sum(1 for t in meta["tai_lieu"] if t["required"])
        done.append(code)
        print(code, meta["so_tai_lieu"], "tài liệu; có ngày", n_date, "; có required", n_req, flush=True)
    print("Đã sinh", len(done))


if __name__ == "__main__":
    main()
