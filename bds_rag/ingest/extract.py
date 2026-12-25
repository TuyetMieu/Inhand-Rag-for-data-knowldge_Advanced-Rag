import csv
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR, long_path

MANIFEST = os.path.join(ROOT, "data", "data_manifest.csv")
OUT = os.path.join(ROOT, "data", "text")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


def _p_text(p):
    out = []

    def walk(el):
        for ch in el:
            tag = ch.tag
            if tag == MC_FALLBACK:
                continue
            if tag == W + "t":
                out.append(ch.text or "")
            elif tag == W + "tab":
                out.append("\t")
            elif tag in (W + "br", W + "cr"):
                out.append("\n")
            elif tag == W + "p":
                if out and not out[-1].endswith("\n"):
                    out.append("\n")
                walk(ch)
                continue
            walk(ch)
    walk(p)
    return "".join(out).strip()


def _cell_text(tc):
    return " ".join(t for t in (_p_text(p) for p in tc.iter(W + "p")) if t).strip()


def _table_lines(tbl):
    rows = []
    for tr in tbl.findall(W + "tr"):
        cells, seen = [], set()
        for tc in tr.findall(W + "tc"):
            t = _cell_text(tc)
            if t and t in seen:
                continue
            seen.add(t)
            cells.append(t)
        if any(cells):
            rows.append(cells)
    if not rows:
        return []
    head = rows[0]
    lines = []
    ncol = max(len(r) for r in rows)
    def la_nhan(x):
        return bool(x) and (x.rstrip().endswith(":") or len(x) <= 45)
    cap = ncol == 2 or (ncol == 4 and sum(1 for r in rows if len(r) == 4 and la_nhan(r[0]) and la_nhan(r[2]))
                         >= 0.6 * len(rows))
    if cap:
        for r in rows:
            parts = []
            for i in range(0, len(r), 2):
                k, v = r[i], (r[i + 1] if i + 1 < len(r) else "")
                if k and v:
                    parts.append(f"{k.rstrip(': ')}: {v}")
                elif k or v:
                    parts.append(k or v)
            if parts:
                lines.append("; ".join(parts))
        return lines
    if len(rows) > 1 and len(head) > 1 and all(head) and len(head) == ncol:
        lines.append(" | ".join(head))
        for r in rows[1:]:
            pairs = [f"{h}: {v}" for h, v in zip(head, r) if v]
            if pairs:
                lines.append("; ".join(pairs))
    else:
        for r in rows:
            lines.append(" | ".join(c for c in r if c))
    return lines


def doc_docx(path):
    import docx
    d = docx.Document(path)
    khoi = []
    for el in d.element.body:
        if el.tag == W + "p":
            t = _p_text(el)
            if t:
                khoi.append({"loai": "doan", "text": t})
        elif el.tag == W + "tbl":
            lines = _table_lines(el)
            if lines:
                khoi.append({"loai": "bang", "text": "\n".join(lines)})
    return khoi


def _v(x):
    if x is None:
        return ""
    if hasattr(x, "strftime"):
        return x.strftime("%d/%m/%Y")
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x).strip()


def doc_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    khoi = []
    for ws in wb.worksheets:
        rows = [[_v(c) for c in r] for r in ws.iter_rows(values_only=True)]
        rows = [r for r in rows if any(r)]
        if not rows:
            continue
        head = rows[0]
        lines = [" | ".join(h for h in head if h)]
        for r in rows[1:]:
            pairs = [f"{h or f'Cột {i + 1}'}: {v}" for i, (h, v) in enumerate(zip(head + [""] * len(r), r)) if v]
            if pairs:
                lines.append("; ".join(pairs))
        khoi.append({"loai": "sheet", "sheet": ws.title, "text": "\n".join(lines)})
    wb.close()
    return khoi


def doc_pdf(path):
    import pymupdf
    d = pymupdf.open(path)
    return [{"loai": "trang", "trang": i + 1, "text": pg.get_text("text").strip()} for i, pg in enumerate(d)]


def one(row):
    sha, fmt = row["sha256"], row["dinh_dang"]
    out = os.path.join(OUT, sha + ".json")
    rec = {"sha256": sha, "duong_dan": row["duong_dan"], "dinh_dang": fmt, "trang_thai": "ok", "khoi": []}
    path = long_path(os.path.join(str(DATASET_DIR), row["duong_dan"]))
    t0 = time.time()
    try:
        if fmt == "pdf" and row["can_ocr"] == "co":
            rec["trang_thai"] = "cho_ocr"
        elif fmt == "docx":
            rec["khoi"] = doc_docx(path)
        elif fmt == "xlsx":
            rec["khoi"] = doc_xlsx(path)
        elif fmt == "pdf":
            rec["khoi"] = doc_pdf(path)
        else:
            rec["trang_thai"] = "loi"
            rec["loi"] = f"chưa hỗ trợ định dạng {fmt}"
    except Exception as e:
        rec["trang_thai"] = "loi"
        rec["loi"] = f"{type(e).__name__}: {e}"
    rec["so_ky_tu"] = sum(len(k["text"]) for k in rec["khoi"])
    rec["giay"] = round(time.time() - t0, 2)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    return sha, rec["trang_thai"], rec["so_ky_tu"], rec.get("loi", ""), row["duong_dan"]


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = [r for r in csv.DictReader(open(MANIFEST, encoding="utf-8-sig"))
            if r["nap"] == "co" and r["dich"].startswith("qdrant")]
    uniq = {}
    for r in rows:
        uniq.setdefault(r["sha256"], r)
    todo = [r for s, r in uniq.items() if "--lam-moi" in sys.argv or not os.path.exists(os.path.join(OUT, s + ".json"))]
    print(f"{len(rows)} file nạp, {len(uniq)} nội dung khác nhau, cần trích {len(todo)}", flush=True)
    t0 = time.time()
    res = []
    with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 2)) as ex:
        for i, r in enumerate(ex.map(one, todo, chunksize=16), 1):
            res.append(r)
            if i % 1000 == 0:
                print(f"  {i}/{len(todo)}  {time.time() - t0:.0f}s", flush=True)
    from collections import Counter
    print("trạng thái:", Counter(r[1] for r in res), f"| {time.time() - t0:.0f}s")
    rong = [r for r in res if r[1] == "ok" and r[2] < 50]
    print("ít chữ (<50 ký tự):", len(rong))
    for r in rong[:10]:
        print("   ", r[2], r[4][-90:])
    for r in [r for r in res if r[1] == "loi"][:20]:
        print("  LỖI", r[3][:120], r[4][-80:])


if __name__ == "__main__":
    main()
