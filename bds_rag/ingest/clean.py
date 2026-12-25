import json
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TEXT = os.path.join(ROOT, "data", "text")
OCR = os.path.join(ROOT, "data", "ocr")
OUT = os.path.join(ROOT, "data", "clean", "luat")

HEADER = re.compile(r"^\s*CÔNG\s*BÁO\s*/\s*Số[^\n]*$", re.M)
XEM_TIEP = re.compile(r"^\s*\(Xem tiếp Công báo số[^)]*\)\s*$", re.M)
KY_SO = re.compile(r"^\s*(Người ký|Cơ quan|Email|Thời gian ký)\s*:.*$", re.M)
SO_TRANG = re.compile(r"^\s*\d{1,4}\s*$")
CAU_TRUC = re.compile(r"^(Điều\s+\d+[a-zđ]?\.|Chương\s+[IVXLC]+\b(?!\s+(của|này|và))|Mục\s+\d+(\.|\s*$)|Phần\s+thứ|PHẦN\s|CHƯƠNG\s|MỤC\s|\d+[a-z]?\.\s|"
                      r"[a-zđ]\)\s|[a-zđ]\d?\)\s|-\s|\+\s|•|Mẫu số|PHỤ LỤC|Phụ lục|Nơi nhận|TM\.|KT\.|"
                      r"CỘNG HÒA|Độc lập|Căn cứ)")


def bo_dau_cuoi_trang(text):
    text = HEADER.sub("", text)
    text = XEM_TIEP.sub("", text)
    text = KY_SO.sub("", text)
    lines = [l.rstrip() for l in text.splitlines()]
    idx = [i for i, l in enumerate(lines) if l.strip()]
    for i in idx[:3] + idx[-3:]:
        if SO_TRANG.match(lines[i]):
            lines[i] = ""
    return "\n".join(lines)


def noi_dong(text):
    out = []
    for raw in text.splitlines():
        l = raw.strip()
        if not l:
            if out and out[-1] != "":
                out.append("")
            continue
        tiep = l[0].islower() and not CAU_TRUC.match(l)
        if out and out[-1] and not CAU_TRUC.match(l) and not out[-1].isupper() \
                and (tiep or not re.search(r"[.:;!?]$", out[-1])):
            out[-1] = out[-1] + " " + l
        else:
            if out and out[-1] == "" and len(out) > 1 and not CAU_TRUC.match(l) and not re.search(r"[.:;!?]$", out[-2]):
                out.pop()
                out[-1] = out[-1] + " " + l
                continue
            out.append(l)
    return "\n".join(out).strip()


def _trang_cua(rel, sha):
    for base in (OCR, TEXT):
        f = os.path.join(base, sha + ".json")
        if os.path.exists(f):
            d = json.load(open(f, encoding="utf-8"))
            if base == OCR and (d.get("duyet") or {}).get("ket_qua") != "dong_y":
                continue
            if d.get("trang_thai") == "ok" and d["khoi"]:
                if base == OCR:
                    from ingest.loc_rac import loc_khoi
                    return [(k.get("trang", i + 1), loc_khoi(k)[0]) for i, k in enumerate(d["khoi"])], True
                return [(k.get("trang", i + 1), k["text"]) for i, k in enumerate(d["khoi"])], False
    return None


def _giong(a, b):
    from rapidfuzz import fuzz
    a, b = re.sub(r"\s+", " ", a), re.sub(r"\s+", " ", b)
    return len(a) > 200 and fuzz.ratio(a, b) > 90


def lam_sach_luat(vb, sha_of):
    from ingest import chuan_hoa_ocr as ch
    trang, thieu, nk = [], [], []
    for rel in vb["files"]:
        sha = sha_of.get("Dataset Luật/" + rel)
        kq = _trang_cua(rel, sha) if sha else None
        if kq is None:
            thieu.append(rel)
            continue
        pages, la_ocr = kq
        if la_ocr:
            pages = ch.doc_lai_neu_dao(rel, sha, pages, nk)
        for k, (so, txt) in enumerate(pages):
            txt = bo_dau_cuoi_trang(txt)
            if k == 0 and trang and _giong(trang[-1]["_tho"], txt):
                continue
            trang.append({"file": rel, "trang": so, "_tho": txt, "_ocr": la_ocr})
    co_ocr = any(t["_ocr"] for t in trang)
    if co_ocr:
        tam = [{"file": t["file"], "trang": t["trang"], "text": t["_tho"]} for t in trang]
        ch.sua_dieu(tam, nk)
        for t, x in zip(trang, tam):
            t["_tho"] = x["text"]
    full = "\f".join(t["_tho"] for t in trang)
    parts = [noi_dong(p) for p in full.split("\f")]
    for t, p in zip(trang, parts):
        t["text"] = ch.sua_van_ban_tho(p, ch.mh("luat"), nk, (t["file"], t["trang"])) if t["_ocr"] else p
        del t["_tho"], t["_ocr"]
    if co_ocr:
        ch.ghi_nhat_ky(vb["id"], nk)
    return {"id": vb["id"], "so_hieu": vb.get("so_hieu"), "ten": vb.get("ten"), "loai": vb.get("loai"),
            "files": vb["files"], "thieu": thieu, "trang": trang}


def main():
    import csv
    os.makedirs(OUT, exist_ok=True)
    reg = yaml.safe_load(open(os.path.join(ROOT, "registry_luat.yaml"), encoding="utf-8"))
    sha_of = {r["duong_dan"]: r["sha256"] for r in csv.DictReader(open(os.path.join(ROOT, "data", "data_manifest.csv"),
                                                                       encoding="utf-8-sig"))}
    for vb in reg["van_ban"]:
        d = lam_sach_luat(vb, sha_of)
        json.dump(d, open(os.path.join(OUT, vb["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        n = sum(len(t["text"]) for t in d["trang"])
        print(f"{vb['id']:<22} {len(d['trang']):>4} trang {n:>8} ký tự" + (f"  CHỜ OCR: {d['thieu']}" if d["thieu"] else ""))


if __name__ == "__main__":
    main()
