import datetime as dt
import re
import sys
import tempfile
from pathlib import Path

from dien_ho_so import dien, tu_soan
from dien_ho_so.ban_do import GAP, W, chu_doan, docx
from dien_ho_so.dien import DUOI_SO, KhongDien, soan, xuat

from db import truy_van as q

GIAY = ["phieu_thong_tin", "giu_cho", "kiem_tra_trung", "dat_coc", "phieu_thu", "da_nhan_coc", "hdmb", "pl_san_pham", "pl_gia_ban", "pl_tien_do", "thong_bao_thanh_toan",
        "ban_giao", "du_dk_ban_giao", "dang_ky_bien_dong", "giao_nhan_gcn", *tu_soan.MOI]
DAT = {"dia_diem": "Hà Nội", "mua.dia_chi": "Số 1 phố Kiểm Thử, Hà Nội", "mua.ngay_sinh": "01/02/1980", "mua.ngay_cap": "03/04/2021", "mua.cccd": "001080000999",
       "mua.sdt": "0900000999", "mua.email": "kiem.thu@example.com", "tb.dot": "2", "dc.den": "05/06/2027", "tb.han": "07/08/2027"}
THEM_DONG = {("da_nhan_coc", 8), ("hdmb", 80), ("dat_coc", 30), ("dat_coc", 37)}
ep = lambda s: re.sub(r"[\s.…]+", "", s)


def kiem_tu_soan(p, f):
    d, gt = docx.Document(f), {}
    chu = "\n".join(chu_doan(x) for x in d.element.body.iter(W + "p"))
    for i, j, _, c in p["o"]:
        gt.setdefault(i, {})[j] = c
    loi = ["còn dấu ngoặc: " + m for m in re.findall(r"\{[^}]*\}?", chu)] + ([] if tu_soan.NHAN_NHAP in d.sections[0].header.paragraphs[0].text else ["thiếu dòng bản nháp"])
    tu = 0
    for i, (kieu, c) in enumerate(p["khoi"]):
        if isinstance(c, str) and c:
            n = iter(range(1, 99))
            can = tu_soan.O.sub(lambda m: gt.get(i, {}).get(next(n), tu_soan.CHAM), c)
            vt = chu.find(can, tu)
            loi += [f"thiếu hoặc sai chỗ: {can[:60]}"] if vt < 0 else []
            tu = max(tu, vt)
    return loi


def kiem(p, f):
    if p.get("khoi"):
        return kiem_tu_soan(p, f)
    loi = []
    goc = [chu_doan(x) for x in docx.Document(dien.ban_do(p["giay"])["path"]).element.body.iter(W + "p")]
    ra = [chu_doan(x) for x in docx.Document(f).element.body.iter(W + "p")]
    if p["giay"] == "hdmb" and any(o[0] == "+5" for o in p["o"]):
        them = ra[77:82]
        ra = ra[:77] + ra[82:]
        can = {o[1]: o[3] for o in p["o"] if o[0] == "+5"}
        if them[0].strip() != "5" or any(them[i].strip() != c for i, c in can.items()):
            loi.append(f"dòng đợt 5 sai: {them}")
    if len(goc) != len(ra):
        return [f"số đoạn {len(goc)} -> {len(ra)}"]
    gt = {}
    for n, i, _, c in p["o"]:
        gt.setdefault(n, {})[i] = c
    sua = {n for n, *_ in p["in_san"]}
    for n, (a, b) in enumerate(zip(goc, ra)):
        v = gt.get(n, {})
        if not v and n not in sua:
            if a != b and not (p["tich"] and "□ Căn hộ" in a and b.count("☑") == 1 and b.replace("☑", "□") == a and "☑ " + p["tich"] in b):
                loi.append(f"đoạn {n} bị đổi ngoài ý muốn: {b[:80]!r}")
            continue
        manh, cuoi = [], 0
        for i, g in enumerate(GAP.finditer(a), 1):
            manh += [("in", a[cuoi:g.start()]), ("o", v.get(i))]
            cuoi = g.end()
        manh.append(("in", a[cuoi:]))
        if (p["giay"], n) in DUOI_SO and 1 in v:
            manh = manh[:2]
        for _, mau, viet in [x for x in p["in_san"] if x[0] == n]:
            manh = [(k, re.sub(mau, viet, t) if k == "in" and t else t) for k, t in manh] if n != 26 or p["giay"] != "phieu_thu" else manh
        if n in sua and n == 26 and p["giay"] == "phieu_thu":
            nam = [x[2] for x in p["in_san"] if x[0] == 26]
            manh = [("in", re.sub(r"/2026(?! đến)", f"/{nam[-1]}", t).replace("/2026 đến", f"/{nam[0]} đến") if k == "in" and t else t) for k, t in manh]
        if p["giay"] == "giao_nhan_tien":
            manh = [(k, t + "đồng" if k == "o" and t and re.fullmatch(r"\d{1,3}(\.\d{3})+", t) else t) for k, t in manh]
        can = "".join(ep(t or "") for _, t in manh)
        if (p["giay"], n) in THEM_DONG and v:
            can += "đồng"
        if ep(b) != can:
            loi.append(f"đoạn {n}: cần {can[:110]!r} | có {ep(b)[:110]!r}")
        for i, c in v.items():
            if c not in b:
                loi.append(f"đoạn {n} ô {i}: thiếu {c!r}")
        if re.search(r"[A-Za-zÀ-ỹ:]\d{2}(?=\D|$)", b) and re.search(r"(ngày|tháng|năm)\d", b):
            loi.append(f"đoạn {n}: dính chữ {b[:80]!r}")
        if (p["giay"], n) == ("dat_coc", 4):
            continue
        thieu = sum(1 for i, _ in enumerate(GAP.finditer(a), 1) if i not in v)
        if thieu > len(re.findall(r"[.…_]{2,}|…", b)) and not ((p["giay"], n) in DUOI_SO and 1 in v):
            loi.append(f"đoạn {n}: ô thiếu bị mất dấu chấm {b[:80]!r}")
    return loi


def main():
    a, b = map(int, (sys.argv[1] if len(sys.argv) > 1 else "1/1").split("/"))
    kh = [r["ma_kh"] for r in q._q("SELECT ma_kh FROM khach_hang ORDER BY ma_kh")][a - 1::b]
    n = o = khoa = 0
    loi = []
    with tempfile.TemporaryDirectory() as tm:
        for ma in kh:
            for giay in GIAY:
                for dat, nay in (({}, None), (DAT, None), ({}, dt.date(2028, 6, 30)), (DAT, dt.date(2028, 6, 30))):
                    try:
                        p = soan(giay, ma, dat=dat, hom_nay=nay)
                        f = xuat(p, p["ma_xac_nhan"], Path(tm))
                    except KhongDien as e:
                        khoa += 1
                        if "tạm dừng" not in str(e):
                            loi.append((ma, giay, str(e)[:150]))
                        continue
                    n, o = n + 1, o + len(p["o"])
                    loi += [(ma, giay, bool(dat), str(nay), x) for x in kiem(p, f)]
                    f.unlink()
    print(f"phần {a}/{b}: {n} file, {o} ô đã ghi, {khoa} lượt bị chặn, {len(loi)} lỗi")
    for x in loi[:8]:
        print("  ", x)


if __name__ == "__main__":
    main()
