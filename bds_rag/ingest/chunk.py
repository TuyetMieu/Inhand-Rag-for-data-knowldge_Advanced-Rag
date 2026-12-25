import collections
import csv
import glob
import json
import os
import re
import sys
import uuid

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR, long_path
from ingest.clean import CAU_TRUC
from ingest.loc_rac import loc_khoi


def _co_so_hieu(c):
    from ingest import chuan_hoa_ocr as ch
    c["so_hieu_chua_xac_minh"] = sorted({x["so_hieu_ocr"] for x in ch.sua_so_hieu(c["text"], [], None, chi_kiem=True)}) \
        if c.get("da_chuan_hoa") else []

OUT = os.path.join(ROOT, "data", "chunks")
NS = uuid.UUID("6f1c2a7e-6c1b-4d0e-9a51-2b6f0c1d9e11")
MAX = 1800
GOM = 1600
TEN_LOAI = {"luat": "Luật", "nghi_dinh": "Nghị định", "nghi_quyet": "Nghị quyết", "thong_tu": "Thông tư",
            "bo_luat": "Bộ luật"}

DIEU = re.compile(r"^Điều\s+(\d+[a-zđ]?)\.\s*(.*)$")
DIEU_GIUA = re.compile(r"(?<=\S)\s*[,.;:]?\s+(Điều\s+(\d+)\.\s+[A-ZĐÂĂÊÔƠƯÁÀẢÃẠ])")
CHUONG = re.compile(r"^(Chương|CHƯƠNG)\s+([IVXLC]+)\b(.*)$")
MUC = re.compile(r"^(Mục|MỤC)\s+(\d+)(.*)$")
KHOAN = re.compile(r"^(\d+[a-z]?)\.\s")
DIEM = re.compile(r"^([a-zđ]\d?)\)\s")
KET = re.compile(r"^(Nơi nhận|TM\.\s|KT\.\s|PHỤ LỤC|Phụ lục\s+[IVX\d]|Mẫu số)")


PII_12 = re.compile(r"(?<![\w.,])\d{12}(?![\w.,])")
PII_CMND = re.compile(r"(?i)(cmnd|chứng minh)[^\n\d]{0,40}(?<![\w.,])(\d{9})(?![\w.,])")
PII_TK = re.compile(r"(?i)(tài khoản|\bstk\b|\btk số)[^\n\d]{0,40}(\d[\d \-]{4,24}\d)")


PII_DEM = collections.Counter()


def pii(text):
    loai = set()
    for m in PII_TK.finditer(text):
        if 8 <= len(re.sub(r"\D", "", m.group(2))) <= 19:
            loai.add("tai_khoan")
    for m in PII_12.finditer(text):
        if not re.search(r"(?i)tài khoản[^\n\d]{0,40}$", text[max(0, m.start() - 60):m.start()]):
            loai.add("cccd")
    if PII_CMND.search(text):
        loai.add("cmnd")
    return bool(loai), sorted(loai)


def pid(*parts):
    return str(uuid.uuid5(NS, "|".join(map(str, parts))))


def _cat_theo(lines, pattern, max_len):
    groups, cur = [], []
    for l in lines:
        if pattern.match(l) and cur:
            groups.append(cur)
            cur = []
        cur.append(l)
    if cur:
        groups.append(cur)
    packs, buf = [], []
    for g in groups:
        g_len = sum(len(x) + 1 for x in g)
        if buf and sum(len(x) + 1 for x in buf) + g_len > max_len:
            packs.append(buf)
            buf = []
        buf += g
    if buf:
        packs.append(buf)
    return packs


def _theo_do_dai(lines, max_len):
    packs, buf = [], []
    for l in lines:
        while len(l) > max_len:
            cut = max(l.rfind(". ", 0, max_len), l.rfind("; ", 0, max_len))
            cut = cut + 1 if cut > max_len // 2 else max_len
            if buf:
                packs.append(buf)
                buf = []
            packs.append([l[:cut].strip()])
            l = l[cut:].strip()
        if buf and sum(len(x) + 1 for x in buf) + len(l) > max_len:
            packs.append(buf)
            buf = []
        buf.append(l)
    if buf:
        packs.append(buf)
    return packs


def _nho_lai(lines, max_len):
    out = []
    for p in _cat_theo(lines, KHOAN, max_len):
        if sum(len(x) + 1 for x in p) <= max_len * 1.3:
            out.append(p)
            continue
        for q in _cat_theo(p, DIEM, max_len):
            out += _theo_do_dai(q, max_len) if sum(len(x) + 1 for x in q) > max_len * 1.3 else [q]
    return out


def _khoan_cua(lines):
    ks = [KHOAN.match(l).group(1) for l in lines if KHOAN.match(l)]
    return f"{ks[0]}–{ks[-1]}" if len(ks) > 1 else (ks[0] if ks else None)


def chunks_luat(d, vb):
    joined, map_tr = [], []
    for t in d["trang"]:
        first = True
        for l in t["text"].splitlines():
            l = l.strip()
            if not l:
                continue
            if first and joined and not CAU_TRUC.match(l) and not joined[-1].isupper() \
                    and (l[0].islower() or not re.search(r"[.:;!?]$", joined[-1])):
                joined[-1] += " " + l
            else:
                joined.append(l)
                map_tr.append((t["file"], t["trang"]))
            first = False
    ten_vb = f"{vb.get('ten', '')} {vb.get('so_hieu', '')}".strip()
    if vb.get("loai") in TEN_LOAI and not vb.get("ten", "").startswith(TEN_LOAI[vb["loai"]]):
        ten_vb = f"{TEN_LOAI[vb['loai']]} {ten_vb}"
    base = {"collection": "luat", "van_ban_id": vb["id"], "so_hieu": vb.get("so_hieu"), "ten_van_ban": vb.get("ten"),
            "loai_van_ban": vb.get("loai"), "hieu_luc_tu": str(vb.get("hieu_luc_tu") or "") or None,
            "het_hieu_luc": str(vb.get("het_hieu_luc") or "") or None,
            "sua_doi_boi": vb.get("sua_doi_boi") or [], "huong_dan_cho": vb.get("huong_dan_cho") or [],
            "nguon_chu": "ocr" if vb.get("can_ocr") else "lop_chu", "da_chuan_hoa": bool(vb.get("can_ocr"))}
    prev, i = 0, 0
    while i < len(joined):
        m0 = DIEU.match(joined[i])
        if m0:
            prev = int(re.match(r"\d+", m0.group(1)).group())
        else:
            for m in DIEU_GIUA.finditer(joined[i]):
                if int(m.group(2)) != prev + 1:
                    continue
                truoc = joined[i][:m.start(1)].rstrip()
                tu_truoc = truoc.split()[-1] if truoc.split() else ""
                if tu_truoc and (tu_truoc[-1].isdigit() or tu_truoc.islower()):
                    continue
                joined[i:i + 1] = [truoc.rstrip(" ,;"), joined[i][m.start(1):]]
                map_tr.insert(i + 1, map_tr[i])
                break
        i += 1
    so_ke = [None] * len(joined)
    nxt = None
    for k in range(len(joined) - 1, -1, -1):
        so_ke[k] = nxt
        m0 = DIEU.match(joined[k].strip())
        if m0:
            nxt = int(re.match(r"\d+", m0.group(1)).group())
    dang = 0
    units, cur, chuong, muc, ket = [], {"loai": "mo_dau", "lines": [], "idx": []}, None, None, False
    for i, l in enumerate(joined):
        s = l.strip()
        if not s:
            continue
        m_ch, m_muc, m_d = CHUONG.match(s), MUC.match(s), DIEU.match(s)
        noi_tiep = so_ke[i] is not None and dang < so_ke[i] <= dang + 3
        if not ket and KET.match(s) and not noi_tiep and cur["loai"] in ("dieu", "dieu_sd") and len(units) > 0:
            units.append(cur)
            cur, ket = {"loai": "ket", "lines": [], "idx": []}, True
        if not ket and m_ch:
            chuong = f"Chương {m_ch.group(2)}" + (f" {m_ch.group(3).strip()}" if m_ch.group(3).strip() else "")
            muc = None
        elif not ket and m_muc:
            muc = f"Mục {m_muc.group(2)}" + (f" {m_muc.group(3).strip(' .')}" if m_muc.group(3).strip(" .") else "")
        if not ket and m_d:
            n_d = int(re.match(r"\d+", m_d.group(1)).group())
            sd = dang > 0 and n_d < dang
            if not sd:
                dang = n_d
            units.append(cur)
            cur = {"loai": "dieu_sd" if sd else "dieu", "so": m_d.group(1), "tieu_de": m_d.group(2).strip(), "chuong": chuong, "muc": muc,
                   "lines": [], "idx": []}
        cur["lines"].append(s)
        cur["idx"].append(i)
    units.append(cur)
    out = []
    for u in units:
        if not u["lines"]:
            continue
        if u["loai"] in ("dieu", "dieu_sd"):
            head = f"Điều {u['so']}. {u['tieu_de']}".strip()
            if u["loai"] == "dieu_sd":
                head = f"[Điều của văn bản sửa đổi, trích trong văn bản hợp nhất] {head}"
            body = u["lines"]
            packs = [body] if sum(len(x) + 1 for x in body) <= MAX * 1.3 else _nho_lai(body[1:], MAX)
            for k, p in enumerate(packs):
                if k > 0 or p[0] != body[0]:
                    p = [head + " (tiếp)" if k else head] + p
                ctx = " – ".join(x for x in [ten_vb, u["chuong"], head] if x)
                rec = dict(base, dieu=u["so"], tieu_de_dieu=u["tieu_de"], chuong=u["chuong"], muc=u["muc"],
                           khoan=_khoan_cua(p), phan="dieu" if u["loai"] == "dieu" else "van_ban_sua_doi")
                out.append((ctx, p, u, rec))
        else:
            nhan = "Phần mở đầu (căn cứ ban hành)" if u["loai"] == "mo_dau" else "Phần kết, phụ lục, mẫu biểu"
            for p in _theo_do_dai(u["lines"], MAX):
                rec = dict(base, dieu=None, tieu_de_dieu=None, chuong=None, muc=None, khoan=None, phan=u["loai"])
                out.append((f"{ten_vb} – {nhan}", p, u, rec))
    res = []
    for n, (ctx, p, u, rec) in enumerate(out):
        idx = [u["idx"][u["lines"].index(x)] for x in p if x in u["lines"]] or u["idx"][:1]
        tr = [map_tr[i] for i in idx]
        rec.update(id=pid("luat", vb["id"], n), stt=n, file=tr[0][0], trang_tu=tr[0][1], trang_den=tr[-1][1],
                   text=f"[{ctx}]\n" + "\n".join(p), so_ky_tu=sum(len(x) + 1 for x in p))
        rec["co_pii"], rec["loai_pii"] = pii(rec["text"])
        res.append(rec)
    return res


MARKER = re.compile(r"^\[(KH\d{3}|TÀI LIỆU MÔ PHỎNG)[^\]]*\]$")
DIEU_HS = re.compile(r"^(ĐIỀU|Điều)\s+\d+[\.:]?\s")
MUC_HS = re.compile(r"^([IVX]+\.|PHẦN\s|MỤC\s)\s*\S")
GD = {1: "GĐ1", 2: "GĐ2", 3: "GĐ3", 4: "GĐ4", 5: "GĐ5"}


def _meta_kh():
    by = {}
    for f in glob.glob(os.path.join(str(DATASET_DIR), "Mock Data", "KH*", "00_Quan_ly_ho_so", "metadata_KH*.json")):
        d = json.load(open(long_path(f), encoding="utf-8"))
        for t in d.get("tai_lieu", []):
            if t.get("sha256"):
                by.setdefault(t["sha256"], t)
    return by


_PS = None


def _phat_sinh(rows):
    global _PS
    if _PS is None:
        p = os.path.join(ROOT, "data", "phat_sinh_tai_lieu.csv")
        _PS = {r["duong_dan"]: r for r in csv.DictReader(open(p, encoding="utf-8-sig"))} if os.path.exists(p) else {}
    xs = [_PS[r["duong_dan"]] for r in rows if r["duong_dan"] in _PS]
    if not xs:
        return True, None
    co = [x for x in xs if x["da_phat_sinh"] == "co"]
    return bool(co), min((co or xs), key=lambda x: x["ngay_giay"][6:] + x["ngay_giay"][3:5] + x["ngay_giay"][:2])["ngay_giay"]


def _ten_giay(path):
    s = os.path.splitext(os.path.basename(path))[0]
    s = re.sub(r"^(KH\d{3}-[A-Z0-9-]+_|\d+\s*[-_.]\s*|BS-)", "", s).strip(" .")
    return s[:1].upper() + s[1:]


def chunks_hoso(sha, rows, rec_text, meta):
    r0 = rows[0]
    ma_kh = sorted({r["ma_kh"] for r in rows if r["ma_kh"]})
    st = int(r0["stage"]) if r0["stage"].isdigit() else None
    m = meta.get(sha, {})
    ten = _ten_giay(r0["duong_dan"])
    mo_phong = None
    khoi = []
    for k in rec_text["khoi"]:
        t = k["text"].strip()
        if not khoi and MARKER.match(t.split("\n")[0]):
            mo_phong = t.split("\n")[0].strip("[]")
            t = "\n".join(t.split("\n")[1:]).strip()
            if not t:
                continue
        khoi.append((k.get("loai"), k.get("sheet"), t))
    base = {"collection": "hoso", "sha256": sha, "ma_kh": ma_kh[0] if len(ma_kh) == 1 else "MAU", "ds_ma_kh": ma_kh,
            "duong_dan": [r["duong_dan"] for r in rows], "stage": st, "tranche": r0["tranche"] or None,
            "loai_giay": r0["loai_giay"], "ten_giay": ten, "dinh_dang": r0["dinh_dang"],
            "tai_lieu_id": m.get("id"), "ngay": m.get("date"), "required": m.get("required"),
            "status": m.get("status"), "signers": m.get("signers"), "issuer": m.get("issuer"),
            "ghi_chu_mo_phong": mo_phong, "nguon_chu": rec_text.get("nguon_chu", "lop_chu"),
            "da_chuan_hoa": rec_text.get("nguon_chu") == "ocr"}
    base["da_phat_sinh"], base["ngay_giay"] = _phat_sinh(rows)
    kh_txt = base["ma_kh"] if base["ma_kh"] != "MAU" else "Mẫu dùng chung " + ",".join(ma_kh[:3])
    ctx0 = " – ".join(x for x in [kh_txt, GD.get(st), ten] if x)
    packs = []
    if any(l == "sheet" for l, _, _ in khoi):
        for _, sheet, t in khoi:
            L = t.split("\n")
            head, body = L[0], L[1:]
            for p in _theo_do_dai(body or [""], GOM - len(head)):
                packs.append((f"sheet {sheet}", [head] + p))
    else:
        lines = []
        for loai, _, t in khoi:
            lines += [x.strip() for x in t.split("\n") if x.strip()] if loai == "bang" else [t]
        total = sum(len(x) + 1 for x in lines)
        if total <= GOM * 1.4:
            packs.append((None, lines))
        else:
            is_hd = sum(1 for l in lines if DIEU_HS.match(l)) >= 3
            pat = DIEU_HS if is_hd else MUC_HS
            for p in _cat_theo(lines, pat, GOM):
                if sum(len(x) + 1 for x in p) > MAX * 1.3:
                    for q in _theo_do_dai(p, GOM):
                        packs.append((None, q))
                else:
                    packs.append((None, p))
    res = []
    for n, (nhan, p) in enumerate(packs):
        if not any(x.strip() for x in p):
            continue
        dieu = next((re.match(r"^(ĐIỀU|Điều)\s+(\d+)", l).group(2) for l in p if DIEU_HS.match(l)), None)
        muc = nhan or (f"Điều {dieu}" if dieu else (f"phần {n + 1}/{len(packs)}" if len(packs) > 1 else None))
        ctx = " – ".join(x for x in [ctx0, muc] if x)
        txt = f"[{ctx}]\n" + "\n".join(p)
        co, loai = pii(txt)
        res.append(dict(base, id=pid("hoso", sha, n), stt=n, so_doan=len(packs), muc=muc,
                        text=txt, so_ky_tu=sum(len(x) + 1 for x in p), co_pii=co, loai_pii=loai))
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    reg = yaml.safe_load(open(os.path.join(ROOT, "registry_luat.yaml"), encoding="utf-8"))
    bc = {"luat": {}, "hoso_theo_kh": collections.Counter(), "cho_ocr": [], "rong": []}
    n_luat = 0
    with open(os.path.join(OUT, "luat.jsonl"), "w", encoding="utf-8") as f:
        for vb in reg["van_ban"]:
            p = os.path.join(ROOT, "data", "clean", "luat", vb["id"] + ".json")
            d = json.load(open(p, encoding="utf-8"))
            if d["thieu"]:
                bc["cho_ocr"].append(vb["id"])
                continue
            cs = chunks_luat(d, vb)
            bc["luat"][vb["id"]] = len(cs)
            n_luat += len(cs)
            for c in cs:
                _co_so_hieu(c)
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
    rows = collections.defaultdict(list)
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "data_manifest.csv"), encoding="utf-8-sig")):
        if r["nap"] == "co" and r["dich"] == "qdrant:hoso":
            rows[r["sha256"]].append(r)
    meta = _meta_kh()
    n_hs = 0
    with open(os.path.join(OUT, "hoso.jsonl"), "w", encoding="utf-8") as f:
        for sha, rs in rows.items():
            src = None
            for base in ("ocr", "text"):
                pth = os.path.join(ROOT, "data", base, sha + ".json")
                if os.path.exists(pth):
                    t = json.load(open(pth, encoding="utf-8"))
                    if base == "ocr" and (t.get("duyet") or {}).get("ket_qua") != "dong_y":
                        continue
                    if t["trang_thai"] == "ok":
                        t["nguon_chu"] = "ocr" if base == "ocr" else "lop_chu"
                        if base == "ocr":
                            from ingest import chuan_hoa_ocr as ch
                            nk = []
                            for i, k in enumerate(t["khoi"]):
                                k["text"] = ch.sua_van_ban_tho(loc_khoi(k)[0], ch.mh("hoso"), nk,
                                                               (rs[0]["duong_dan"], k.get("trang", i + 1)))
                            ch.ghi_nhat_ky(sha, nk)
                        src = t
                        break
            if src is None:
                bc["cho_ocr"].append(rs[0]["duong_dan"])
                continue
            cs = chunks_hoso(sha, rs, src, meta)
            if not cs:
                bc["rong"].append(rs[0]["duong_dan"])
            for c in cs:
                bc["hoso_theo_kh"][c["ma_kh"]] += 1
                PII_DEM["doan_co_pii"] += c["co_pii"]
                for x in c["loai_pii"]:
                    PII_DEM[x] += 1
                _co_so_hieu(c)
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
            n_hs += len(cs)
        from ingest.nap_bo_sung import cat_doan, danh_muc
        for rec in danh_muc():
            for c in cat_doan(rec):
                bc["hoso_theo_kh"][c["ma_kh"]] += 1
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
                n_hs += 1
    bc["tong"] = {"luat": n_luat, "hoso": n_hs}
    bc["co_pii"] = dict(PII_DEM)
    json.dump(bc, open(os.path.join(OUT, "bao_cao.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("đoạn luật:", n_luat, "| đoạn hồ sơ:", n_hs, "| chờ OCR:", len(bc["cho_ocr"]), "| rỗng:", len(bc["rong"]))
    print("theo văn bản:", bc["luat"])


if __name__ == "__main__":
    main()
