import csv
import json
import os
import re
import sqlite3
import statistics
import unicodedata
from pathlib import Path

DAY = Path(__file__).resolve().parent
GOC, DB = DAY / "goc", DAY / "bds.sqlite"
NGAY_TAI = "2026-12-24"
TY, TRIEU = 10**9, 10**6
QUAN = ["Ba Đình", "Hoàn Kiếm", "Tây Hồ", "Long Biên", "Cầu Giấy", "Đống Đa", "Hai Bà Trưng", "Hoàng Mai", "Thanh Xuân", "Hà Đông", "Nam Từ Liêm",
        "Bắc Từ Liêm", "Thanh Trì", "Gia Lâm", "Đông Anh", "Sóc Sơn", "Mê Linh", "Hoài Đức", "Đan Phượng", "Quốc Oai", "Thạch Thất", "Chương Mỹ",
        "Thanh Oai", "Thường Tín", "Phú Xuyên", "Ứng Hòa", "Mỹ Đức", "Ba Vì", "Phúc Thọ", "Sơn Tây"]
LOAI = {"chung_cu": "Căn hộ chung cư", "nha_rieng": "Nhà riêng", "nha_mat_pho": "Nhà mặt phố", "lien_ke_phan_lo": "Nhà liền kề, phân lô",
        "biet_thu": "Biệt thự", "ccmn": "Nhà chung cư mini cho thuê phòng", "toa_nha": "Tòa nhà", "dat": "Đất"}
PHAP_LY = {"co_so": "Tin nêu có sổ", "hdmb": "Hợp đồng mua bán, chưa nêu có sổ", "vi_bang": "Mua bán vi bằng", "dat_o_mot_phan": "Đất ở chỉ một phần",
           "chua_ro_so": "Có nói về pháp lý nhưng không nêu sổ", "khong_neu": "Không nêu pháp lý"}
COT = {"ma_bds": "TEXT PRIMARY KEY", "bo": "TEXT", "stt": "INTEGER", "dong": "INTEGER", "tieu_de": "TEXT", "dia_chi": "TEXT", "khu": "TEXT",
       "quan": "TEXT", "quan_suy_luan": "TEXT", "loai": "TEXT", "loai_can": "TEXT", "muc_dich": "TEXT",
       "gia_vnd": "INTEGER", "gia_tu": "INTEGER", "gia_den": "INTEGER", "gia_tu_ho": "INTEGER", "gia_den_tim": "INTEGER", "muc_gia": "TEXT", "gia_goc": "TEXT",
       "gia_thue": "INTEGER", "giam_gia": "TEXT", "dt_m2": "REAL", "dt_tu": "REAL", "dt_den": "REAL", "dt_gan_dung": "INTEGER", "dt_goc": "TEXT",
       "dat_o_m2": "REAL", "dt_san_m2": "REAL", "don_gia_tu": "INTEGER", "don_gia_den": "INTEGER", "don_gia_goc": "INTEGER",
       "so_tang": "REAL", "ngu_tu": "INTEGER", "ngu_den": "INTEGER", "so_phong": "INTEGER", "so_wc": "INTEGER", "mat_tien_m": "REAL",
       "thang_may": "INTEGER", "o_to": "INTEGER", "dang_khai_thac": "INTEGER", "dong_tien_thang": "INTEGER", "phap_ly": "TEXT", "phap_ly_goc": "TEXT", "san_sang": "TEXT",
       "nghi_trung": "TEXT", "trung_het": "INTEGER", "thieu": "TEXT", "co": "TEXT", "canh_bao": "TEXT", "chu_goc": "TEXT", "tim_dia_chi": "TEXT", "tim": "TEXT", "tim_dau": "TEXT"}


def bo_dau(s):
    return "".join("d" if c in "đĐ" else unicodedata.normalize("NFD", c)[0].lower() for c in unicodedata.normalize("NFC", s or ""))


def tu_tron(s):
    k = " " + " ".join(re.findall(r"[a-z0-9]+", bo_dau(s))) + " "
    k = re.sub(r" vin ?smart(?: ?city)? ", " vinhomes smart city ", k)
    return re.sub(r" vin ?homes? ", " vinhomes ", k)


def tach_vi_tri(tieu_de, dia_chi):
    trong, gan = [], []
    for s, la_ten in ((tieu_de, True), (dia_chi, False)):
        ca = re.search(r"(?i)^(nhà|đất|căn hộ)( xây mới| mới)? (gần|kề)\b" if la_ten else r"(?i)\bcách .*\d+km", s)
        for p in [s] if ca else re.split(r"[,(/)]|\s[–-]\s", s):
            m = None if ca else re.search(r"(?i)(?<!liền )\b(gần|sát|cạnh|đối diện|kề|cách)\b", p)
            if ca or m:
                trong.append("" if ca else p[:m.start()])
                gan.append(p if ca else p[m.start():])
            else:
                trong.append(p)
    return " . ".join(trong), " . ".join(gan)


def tu_tron_dau(s):
    return " " + " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", s or "").lower())) + " "


def so(s):
    return float(s.replace(",", "."))


def trong(s):
    return not s.strip() or bo_dau(s).strip() in ("khong", "khong neu ro")


def ty(x):
    return round(x * TY)


def doc_gia(chinh, khoang):
    goc = " | ".join(x for x in (chinh, khoang) if not trong(x)) or "Không nêu"
    r = dict(gia_vnd=None, gia_tu=None, gia_den=None, gia_tu_ho=0, gia_den_tim=None, muc_gia="khong_neu", gia_goc=goc, gia_thue=None, giam_gia=None, don_gia_goc=None)
    a, b = bo_dau(chinh), bo_dau(khoang)
    m = re.search(r"gia thue ([\d.,]+) trieu/thang", a)
    if m:
        return {**r, "gia_thue": round(so(m[1]) * TRIEU), "muc_gia": "gia_thue"}
    lich_su = r"(?:chu )?(?:da ha|giam thang|da giam sau|tung chao|cat lo)[^|()]*"
    m = re.search(lich_su, a)
    if m:
        r["giam_gia"] = chinh[m.start():m.end()].strip(" ,")
    a = re.sub(lich_su, "", a)
    m = re.search(r"don gia ([\d.,]+) trieu/m", a)
    if m:
        n = re.search(r"~\s*([\d.,]+) ty", b)
        return {**r, "don_gia_goc": round(so(m[1]) * TRIEU), "muc_gia": "tu_don_gia", "gia_den": ty(so(n[1])) if n else None}
    ca = f"{'' if a.startswith('khong') else a} | {b if not trong(khoang) else ''}"
    m = re.search(r"(\d+)[.,]x ty", ca)
    if m:
        lo, hi = ty(int(m[1])), ty(int(m[1]) + 0.99)
        return {**r, "gia_tu": lo, "gia_den": hi, "gia_den_tim": hi, "muc_gia": "khoang"}
    m = re.search(r"\b(\d)x ty", ca)
    if m:
        lo, hi = ty(int(m[1]) * 10), ty(int(m[1]) * 10 + 9.99)
        return {**r, "gia_tu": lo, "gia_den": hi, "gia_den_tim": hi, "muc_gia": "khoang"}
    m = re.match(r"\s*([\d.,]+) ty", a)
    if m and not re.search(r"\b(hon|tu|nhinh|tren)\b", a):
        g = ty(so(m[1]))
        return {**r, "gia_vnd": g, "gia_tu": g, "gia_den": g, "gia_den_tim": g, "muc_gia": "chinh_xac"}
    m = re.search(r"([\d.,]*\d)\s*\+?\s*ty(?: (\d+) trieu)?", ca)
    if m and re.search(r"hon|tu |nhinh|tren|nhu|xiu|>|\+", ca):
        x = so(m[1]) + (int(m[2]) / 1000 if m[2] else 0)
        cao = max(x + 1, x * 1.1) if x == int(x) else x * 1.1
        return {**r, "gia_tu": ty(x), "gia_tu_ho": int(not re.search(r"\btu [\d]", ca)), "gia_den_tim": ty(cao) - 1, "muc_gia": "tro_len"}
    if m:
        r["muc_gia"] = "chua_doc_duoc"
    return r


def doc_dien_tich(s):
    k = bo_dau(s).replace("²", "2")
    r = dict(dt_m2=None, dt_tu=None, dt_den=None, dt_gan_dung=0, dt_goc=s, dat_o_m2=None, dt_san_m2=None)
    if trong(s):
        return r
    if "tong dien tich" in k and "san" in k:
        return {**r, "dt_san_m2": so(re.search(r"([\d.,]+)m2", k)[1])}
    m = re.search(r"([\d.,]+)m2 dat o", k)
    if m:
        r["dat_o_m2"] = so(m[1])
    m = re.search(r"([\d.,]+)/([\d.,]+)m2", k)
    if m:
        return {**r, "dt_tu": so(m[1]), "dt_den": so(m[2])}
    m = re.search(r"([\d.,]+)\s*m2", k) or re.fullmatch(r"\s*([\d.,]+)\s*", k)
    if m:
        x = so(m[1])
        gan = int(bool(re.match(r"(khoang|gan|hon)\b", k)))
        return {**r, "dt_m2": None if gan else x, "dt_tu": x, "dt_den": x, "dt_gan_dung": gan}
    return r


def doc_loai(tieu_de, mat_tien):
    t, m = bo_dau(tieu_de), bo_dau(mat_tien)
    for l, mau, cho in (("dat", r"^dat\b", t), ("chung_cu", r"^(chung cu|can ho)", t), ("ccmn", r"ccmn", t), ("biet_thu", r"biet thu", t),
                        ("nha_mat_pho", r"mat pho|mat duong", t), ("lien_ke_phan_lo", r"phan lo|lien ke", t + " | " + m), ("toa_nha", r"^toa nha", t)):
        if re.search(mau, cho):
            return l
    return "nha_rieng"


def doc_phap_ly(s):
    k = bo_dau(s)
    if trong(s):
        return "khong_neu"
    if "vi bang" in k:
        return "vi_bang"
    if "hop dong mua ban" in k:
        return "hdmb"
    if re.search(r"co [\d.]+m² dat o", k):
        return "dat_o_mot_phan"
    return "co_so" if re.search(r"\bsổ\b", s.lower()) else "chua_ro_so"


def canh_bao(b, chu, k):
    r, ban = [], b["muc_dich"] == "ban"
    pl = b["phap_ly"]
    if pl == "vi_bang":
        r.append(f"Tin ghi \"{b['phap_ly_goc']}\", không nêu có sổ. Cần kiểm tra kỹ giá trị pháp lý của việc mua bán bằng vi bằng trước khi đặt cọc.")
    elif pl == "hdmb":
        r.append("Tin ghi hợp đồng mua bán, chưa nêu có sổ. Cần hỏi điều kiện chuyển nhượng hợp đồng và thời điểm cấp sổ.")
    elif pl == "dat_o_mot_phan":
        r.append(f"Chỉ {so_vn(b['dat_o_m2'])} m² là đất ở trong tổng {so_vn(b['dt_tu'])} m²; tin không nêu loại đất của phần còn lại và không nêu có sổ.")
    elif pl == "chua_ro_so":
        r.append(f"Tin chỉ ghi \"{b['phap_ly_goc']}\", không nói rõ có sổ hay không.")
    elif pl == "khong_neu" and ban:
        r.append("Tin không nêu giấy tờ pháp lý. Cần yêu cầu xem sổ trước khi đặt cọc.")
    if "the chap" in k:
        r.append("Sổ đang thế chấp ngân hàng theo tin rao. Cần làm rõ việc tất toán và giải chấp trước khi giao tiền.")
    if "dang hoan thien thu tuc" in k:
        r.append("Tin ghi đang hoàn thiện thủ tục, chưa sẵn sàng giao dịch.")
    if b["dang_khai_thac"]:
        r.append("Tin cho biết đang cho thuê hoặc có thu nhập từ cho thuê. Con số là lời người đăng; cần xem hợp đồng thuê và cách bàn giao.")
    if re.search(r"quy hoach mo duong|mo rong$|pho dinh cong mo rong|sap quy hoach", k):
        r.append("Tin có nhắc tới quy hoạch hoặc mở đường quanh khu vực. Cần xin thông tin quy hoạch của thửa đất.")
    if re.search(r"khong (co |lo )?quy hoach|khong quy hoach|noi khong voi quy hoach", k):
        r.append("Việc \"không dính quy hoạch\" là lời của người đăng, chưa được kiểm chứng.")
    if b["dt_tu"] and b["dt_den"] and b["dt_tu"] != b["dt_den"]:
        r.append(f"Diện tích ghi \"{b['dt_goc']}\" mà không giải thích hai con số. Cần đối chiếu với diện tích trên sổ.")
    m = re.search(r"so do \(xay dung ([\d.,]+)m²", k)
    if m:
        r.append(f"Diện tích xây dựng {m[1]} m² lớn hơn {so_vn(b['dt_tu'])} m² trên sổ theo tin rao. Cần kiểm tra phần chênh lệch.")
    if re.search(r"xay them duoc|dua ra", k):
        r.append("Tin nêu có phần diện tích đua ra hoặc xây thêm từ tầng 2. Cần kiểm tra giấy phép xây dựng.")
    if b["loai"] == "ccmn":
        r.append("Nhà nhiều phòng cho thuê. Cần kiểm tra giấy phép xây dựng và hồ sơ phòng cháy chữa cháy.")
    return r


def so_vn(x, le=2):
    return f"{x:,.{le}f}".rstrip("0").rstrip(".").replace(",", "_").replace(".", ",").replace("_", ".") if le else f"{x:,.0f}".replace(",", ".")


def dem_phong(*cot):
    k = bo_dau(cot[0])
    ngu = phong = None
    m = re.match(r"(\d+)(?:[–-](\d+))? phong ngu", k) or re.match(r"(\d+)(?:[–-](\d+))? phong ngu", bo_dau(cot[1]))
    if m:
        ngu = (int(m[1]), int(m[2] or m[1]))
    m = not ngu and re.match(r"(\d+) phong", k)
    if m:
        phong = int(m[1])
    m = re.search(r"(\d+)\+? wc", k) or re.search(r"(\d+) ve sinh", k)
    return dict(ngu_tu=ngu and ngu[0], ngu_den=ngu and ngu[1], so_phong=phong or None, so_wc=int(m[1]) if m else None)


def chung(b, chu):
    k = bo_dau(" . ".join(chu.values()))
    if b["muc_gia"] == "tu_don_gia" and b["dt_tu"]:
        b["gia_tu"] = round(b["don_gia_goc"] * b["dt_tu"])
        b["gia_den"] = b["gia_den_tim"] = max(b["gia_den"] or 0, b["gia_tu"])
    if b["gia_tu"] and b["dt_tu"] and b["phap_ly"] != "dat_o_mot_phan":
        b["don_gia_tu"] = round(b["gia_tu"] / b["dt_den"])
        b["don_gia_den"] = round(b["gia_den"] / b["dt_tu"]) if b["gia_den"] else None
    m = re.search(r"(?:dong tien|cho thue|doanh thu)[^,;.|]*?([\d.,]*\d) trieu/thang", k)
    b["dong_tien_thang"] = round(so(m[1]) * TRIEU) if m and b["muc_dich"] == "ban" else None
    b["dang_khai_thac"] = int(b["muc_dich"] == "ban" and bool(b["dong_tien_thang"] or "dang cho thue" in k))
    b["o_to"] = 1 if re.search(r"gara o to|o to (tranh|do cua|sat cua|vao|di thang|ngu|dung do|chay vong|tai tranh)|do duoc 2-3 o to|duong rong o to|slot o to", re.sub(r"\d+m ra mat (duong )?o to tranh|\d o to tranh nhau", "", k)) else None
    b["quan"] = b["quan_suy_luan"] = None
    dc = next((x for x in ([q for q in QUAN if re.search(rf"\b{q}\b", b[c])] for c in ("dia_chi", "tieu_de")) if x), [])
    co = []
    if len(dc) == 1:
        b["quan"] = dc[0]
    elif dc:
        co.append("Địa chỉ nhắc nhiều quận: " + ", ".join(dc))
    if b["bo"] == "VSC":
        b["quan_suy_luan"] = "Nam Từ Liêm"
        co.append("Tin chỉ ghi phường Tây Mỗ; quận Nam Từ Liêm (tên cũ) là suy luận")
    elif not b["quan"] and "phu cat" in k:
        b["quan_suy_luan"] = "Quốc Oai"
        co.append("Tin không nêu quận, huyện; Quốc Oai (tên cũ) là suy luận từ địa danh Phú Cát")
    elif re.search(r"khu vuc cach .*\d+km", bo_dau(b["dia_chi"])):
        b["quan_suy_luan"], b["quan"] = b["quan"], None
        co.append(f"Địa chỉ chỉ tả theo khoảng cách nên {b['quan_suy_luan']} chưa chắc là nơi có nhà")
    if b["muc_gia"] in ("khoang", "tro_len"):
        co.append("Giá chỉ nêu ước chừng")
    if b["muc_gia"] == "chua_doc_duoc":
        co.append("Có chữ về giá nhưng chưa đọc được, cần người xem")
    if b["dt_gan_dung"]:
        co.append("Diện tích ghi gần đúng")
    b["tim_dia_chi"], b["tim"] = tu_tron(tach_vi_tri(b["tieu_de"], b["dia_chi"])[0]), tu_tron(" . ".join(chu.values()))
    b["tim_dau"] = tu_tron_dau(" . ".join(chu.values()))
    can = {"giá": b["gia_tu"] or b["gia_thue"], "diện tích": b["dt_tu"], "pháp lý": None if b["phap_ly"] == "khong_neu" else 1,
           "quận": b["quan"], "địa chỉ cụ thể": 1}
    if b["loai"] not in ("chung_cu", "dat"):
        can["số tầng"] = b["so_tang"]
    if b["loai"] != "dat":
        can["số phòng ngủ"] = 1 if b["ngu_tu"] is not None else None
    b["thieu"], b["co"], b["canh_bao"] = [x for x, v in can.items() if v is None], co, canh_bao(b, chu, k)
    b["chu_goc"], b["nghi_trung"], b["trung_het"] = chu, [], 0
    return {c: b.get(c) for c in COT}


def tin_hn(dong, dau, o):
    chu = dict(zip(dau, o))
    stt, tieu_de, dia_chi, _, dt, mat_tien, gia, khoang, _, tang, _, phong, may, _, _, pl, san = o
    loai = doc_loai(tieu_de, mat_tien)
    kt, km = bo_dau(tang), bo_dau(may)
    m = None if loai in ("chung_cu", "dat") else re.search(r"([\d.]+) tang", kt)
    mt = re.search(r"mat tien[^,.\d]{0,12}(?:rong )?(\d[\d.]*)m", bo_dau(mat_tien))
    pl_loai = doc_phap_ly(pl)
    return chung(dict(ma_bds=f"HN-{int(stt):03d}", bo="HN", stt=int(stt), dong=dong, tieu_de=tieu_de, dia_chi=dia_chi, khu=None, loai=loai, loai_can=None,
                      muc_dich="thue" if bo_dau(tieu_de).startswith("cho thue") or "gia thue" in bo_dau(gia) else "ban",
                      **doc_gia(gia, khoang), **doc_dien_tich(dt), so_tang=float(m[1]) if m else None, mat_tien_m=float(mt[1]) if mt else None,
                      **dem_phong(phong, ""), thang_may=0 if re.search(r"chua co thang|co the lap", km) else 1 if "thang may" in km else None,
                      phap_ly=pl_loai, phap_ly_goc=pl, san_sang=san), chu)


def tin_vsc(dong, dau, o):
    chu = dict(zip(dau, o))
    stt, tieu_de, dia_chi, can, dt, gia, _, don_gia, _, pl, san = o
    g, x = ty(so(gia)), so(dt)
    k = bo_dau(can)
    ngu = 0 if k == "studio" else int(re.match(r"(\d+)pn", k)[1])
    wc = re.search(r"(\d+)wc", k)
    return chung(dict(ma_bds=f"VSC-{int(stt):02d}", bo="VSC", stt=int(stt), dong=dong, tieu_de=tieu_de + " (Vinhomes Smart City)", dia_chi=dia_chi, khu="Vinhomes Smart City",
                      loai="chung_cu", loai_can=can, muc_dich="ban", gia_vnd=g, gia_tu=g, gia_den=g, gia_tu_ho=0, gia_den_tim=g, muc_gia="chinh_xac",
                      gia_goc=f"{gia} tỷ (khoảng {o[6]})", gia_thue=None, giam_gia=None, don_gia_goc=round(so(don_gia) * TRIEU),
                      dt_m2=x, dt_tu=x, dt_den=x, dt_gan_dung=0, dt_goc=f"{dt} m² sử dụng", ngu_tu=ngu, ngu_den=ngu, so_wc=int(wc[1]) if wc else None,
                      phap_ly=doc_phap_ly(pl), phap_ly_goc=pl, san_sang=san), chu)


def danh_dau_trung(ds):
    nhom = {}
    for b in ds:
        if b["bo"] == "HN" and b["dt_tu"]:
            nhom.setdefault((bo_dau(b["dia_chi"]), b["dt_goc"], b["so_tang"]), []).append(b)
    for n in nhom.values():
        for b in n if len(n) > 1 else ():
            b["nghi_trung"] = [x["ma_bds"] for x in n if x is not b]
            b["trung_het"] = int(any(x["stt"] < b["stt"] and list(x["chu_goc"].values())[2:] == list(b["chu_goc"].values())[2:] for x in n))
            gia = {x["gia_goc"] for x in n}
            b["co"].append(f"Nghi trùng với {', '.join(b['nghi_trung'])}" + (" (cùng địa chỉ nhưng khác giá)" if len(gia) > 1 else " (nội dung giống hệt)"))


def doc_csv(thu_muc=GOC):
    with open(Path(thu_muc) / "gid0.csv", encoding="utf-8-sig", newline="") as f:
        a = list(csv.reader(f))
    with open(Path(thu_muc) / "gid1001.csv", encoding="utf-8-sig", newline="") as f:
        v = list(csv.reader(f))
    dv = next(i for i, x in enumerate(v) if x[0] == "STT")
    if len(a[0]) != 17 or a[0][6] != "Mức giá chính xác" or len(v[dv]) != 11 or not v[dv][5].startswith("Mức giá chính xác"):
        raise SystemExit("Sheet đã đổi cột; cần sửa nap_du_lieu.py trước khi nạp")
    ds = [tin_hn(i + 2, a[0], x) for i, x in enumerate(a[1:]) if x[0].strip()]
    ds += [tin_vsc(dv + i + 2, v[dv], x) for i, x in enumerate(v[dv + 1:]) if x[0].strip()]
    danh_dau_trung(ds)
    return ds, v[2]


def ghi(ds, db=DB, ngay=NGAY_TAI):
    tam = Path(str(db) + ".moi")
    tam.unlink(missing_ok=True)
    c = sqlite3.connect(tam)
    c.execute("CREATE TABLE bds (" + ", ".join(f"{k} {v}" for k, v in COT.items()) + ")")
    c.execute("CREATE TABLE thong_tin (khoa TEXT PRIMARY KEY, gia_tri TEXT)")
    c.executemany(f"INSERT INTO bds VALUES ({', '.join('?' * len(COT))})",
                  [[json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for v in b.values()] for b in ds])
    c.execute("INSERT INTO thong_tin VALUES ('ngay_tai', ?)", (ngay,))
    c.commit()
    c.close()
    os.replace(tam, db)


def bao_cao(ds, tong):
    hn, v = [b for b in ds if b["bo"] == "HN"], [b for b in ds if b["bo"] == "VSC"]
    dem = lambda n, k: ", ".join(f"{x}: {sum(b[k] == x for b in n)}" for x in dict.fromkeys(b[k] for b in n))
    ma = lambda n: ", ".join(b["ma_bds"] for b in n) or "không có"
    d = [f"Tổng {len(ds)} tin: {len(hn)} tin Hà Nội, {len(v)} căn Vinhomes Smart City", f"Giá (Hà Nội): {dem(hn, 'muc_gia')}",
         "Không nêu giá: " + ma([b for b in ds if b["muc_gia"] == "khong_neu"]), "Chưa đọc được giá: " + ma([b for b in ds if b["muc_gia"] == "chua_doc_duoc"]),
         "Cho thuê: " + ma([b for b in ds if b["muc_dich"] == "thue"]), f"Pháp lý (Hà Nội): {dem(hn, 'phap_ly')}", f"Pháp lý (Vinhomes): {dem(v, 'phap_ly')}",
         "Vi bằng: " + ma([b for b in ds if b["phap_ly"] == "vi_bang"]), "Quận suy luận (Hà Nội): " + ma([b for b in hn if b["quan_suy_luan"]]),
         "Nghi trùng: " + "; ".join(f"{b['ma_bds']} ~ {', '.join(b['nghi_trung'])}" for b in ds if b["nghi_trung"])]
    for t in ("giá", "diện tích", "pháp lý", "quận", "số tầng", "số phòng ngủ"):
        d.append(f"Thiếu {t}: {sum(t in b['thieu'] for b in hn)}/{len(hn)} tin Hà Nội")
    for b in v:
        if abs(b["gia_vnd"] / b["dt_m2"] - b["don_gia_goc"]) > 0.051 * TRIEU:
            d.append(f"{b['ma_bds']}: đơn giá trong sheet {b['don_gia_goc'] / TRIEU:.1f}, tính lại {b['gia_vnd'] / b['dt_m2'] / TRIEU:.2f} triệu/m²")
        lo, hi = map(float, re.findall(r"\d+\.\d+", b["chu_goc"]["Khoảng giá ước chừng"])[:2])
        if not lo <= b["gia_vnd"] / TY <= hi:
            d.append(f"{b['ma_bds']}: giá nằm ngoài khoảng giá ghi cùng dòng")
    g, s = [b["gia_vnd"] / TY for b in v], [b["dt_m2"] for b in v]
    tinh = {"Tổng số căn": len(v), "Diện tích trung bình": statistics.mean(s), "Giá trung bình": statistics.mean(g),
            "Đơn giá trung bình": statistics.mean(x / y for x, y in zip(g, s)) * 1000, "Căn sẵn sàng giao dịch": sum(b["san_sang"] == "Sẵn sàng giao dịch" for b in v)}
    for (ten, x), o in zip(tinh.items(), tong[::2]):
        ghi_so = so(re.search(r"[\d,]+", o)[0])
        le = len(re.search(r"[\d,]+", o)[0].partition(",")[2])
        d.append(f"Vinhomes - {ten}: sheet ghi {o!r}, tính lại {x:.3f}".rstrip("0").rstrip(".") + (" -> khớp" if abs(x - ghi_so) <= 0.5 * 10**-le + 1e-9 else " -> LỆCH"))
    return d


if __name__ == "__main__":
    ds, tong = doc_csv()
    ghi(ds)
    print("\n".join(bao_cao(ds, tong)))
