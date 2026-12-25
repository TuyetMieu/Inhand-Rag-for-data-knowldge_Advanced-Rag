import json
import re
import sqlite3
import statistics
from contextlib import closing

from du_lieu_dat.nap_du_lieu import DB, LOAI, PHAP_LY, QUAN, TRIEU, TY, bo_dau, so_vn, tu_tron, tu_tron_dau

NHA = ["nha_rieng", "nha_mat_pho", "lien_ke_phan_lo", "biet_thu", "ccmn", "toa_nha"]
SAP_XEP = {"gia_tang": "gia_tu IS NULL, gia_tu", "gia_giam": "gia_tu IS NULL, gia_den_tim DESC", "dt_tang": "dt_tu IS NULL, dt_tu", "dt_giam": "dt_tu IS NULL, dt_den DESC",
           "don_gia_tang": "don_gia_tu IS NULL, don_gia_tu", "don_gia_giam": "don_gia_tu IS NULL, COALESCE(don_gia_den, don_gia_tu) DESC"}
COT_JSON = ("nghi_trung", "thieu", "co", "canh_bao", "chu_goc")


def hoi(sql, ts=()):
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as c:
        c.row_factory = sqlite3.Row
        r = [dict(x) for x in c.execute(sql, ts)]
    for b in r:
        for k in COT_JSON:
            if isinstance(b.get(k), str):
                b[k] = json.loads(b[k])
    return r


def lay(ma):
    d = {b["ma_bds"]: b for b in hoi(f"SELECT * FROM bds WHERE ma_bds IN ({','.join('?' * len(ma))})", list(ma))}
    return [d[m] for m in ma if m in d]


def dem_tin():
    return hoi("SELECT COUNT(*) n FROM bds")[0]["n"]


def ngay_tai():
    return hoi("SELECT gia_tri FROM thong_tin WHERE khoa = 'ngay_tai'")[0]["gia_tri"]


def tien(v):
    return f"{so_vn(v / TY)} tỷ" if v >= TY else f"{so_vn(v / TRIEU, 1)} triệu"


def khoang_chu(tu, den, tu_ho, den_ho, f):
    if tu is not None and den is not None:
        return f(tu) if tu == den else f"từ {f(tu)} đến {f(den)}"
    return f"{'trên' if tu_ho else 'từ'} {f(tu)}{'' if tu_ho else ' trở lên'}" if tu is not None else f"{'dưới' if den_ho else 'không quá'} {f(den)}"


def _khoang(cot_tu, cot_den, cot_tim, loc, k, tu_ho_cot="0", ha="0"):
    tu, den, tu_ho, den_ho = loc.get(k + "_tu"), loc.get(k + "_den"), loc.get(k + "_tu_ho"), loc.get(k + "_den_ho")
    loai, chac, p1, p2 = [], [f"{ha} = 0"], [], []
    if den is not None:
        loai.append(f"{cot_tu} > ? OR ({cot_tu} = ? AND ({tu_ho_cot} = 1 OR {int(bool(den_ho))} = 1))")
        p1 += [den, den]
        chac.append(f"{cot_den} IS NOT NULL AND {cot_den} {'<' if den_ho else '<='} ?")
        p2.append(den)
    if tu is not None:
        loai.append(f"{cot_tim} {'<=' if tu_ho else '<'} ?")
        p1.append(tu)
        chac.append(f"({cot_tu} > ? OR ({cot_tu} = ? AND ({tu_ho_cot} = 1 OR {int(bool(tu_ho))} = 0)))")
        p2 += [tu, tu]
    return f"CASE WHEN {cot_tu} IS NULL THEN 1 WHEN {' OR '.join(loai)} THEN 0 WHEN {' AND '.join(chac)} THEN 3 ELSE 2 END", p1 + p2


def dieu_kien(loc):
    r, co = [], lambda k: loc.get(k + "_tu") is not None or loc.get(k + "_den") is not None
    q = lambda ds: ",".join("?" * len(ds))
    tu = lambda k, f: khoang_chu(loc.get(k + "_tu"), loc.get(k + "_den"), loc.get(k + "_tu_ho"), loc.get(k + "_den_ho"), f)
    md = loc.get("muc_dich") or ("ban" if co("gia") or co("don_gia") else "thue" if co("thue") else None)
    if md:
        r.append(("muc_dich", "tin bán" if md == "ban" else "tin cho thuê", "CASE WHEN muc_dich = ? THEN 3 ELSE 0 END", [md]))
    if loc.get("ma"):
        r.append(("ma", f"trong {len(loc['ma'])} tin vừa hiện", f"CASE WHEN ma_bds IN ({q(loc['ma'])}) THEN 3 ELSE 0 END", list(loc["ma"])))
    if loc.get("bo"):
        r.append(("bo", "Vinhomes Smart City", "CASE WHEN bo = ? THEN 3 ELSE 0 END", [loc["bo"]]))
    if loc.get("quan"):
        a = loc["quan"]
        r.append(("quan", "quận/huyện " + ", ".join(a), f"CASE WHEN quan IN ({q(a)}) THEN 3 WHEN quan_suy_luan IN ({q(a)}) THEN 2 WHEN quan IS NULL AND quan_suy_luan IS NULL THEN 1 ELSE 0 END", a + a))
    if loc.get("quan_tru"):
        a = loc["quan_tru"]
        r.append(("quan_tru", "không ở " + ", ".join(a), f"CASE WHEN quan IN ({q(a)}) THEN 0 WHEN quan_suy_luan IN ({q(a)}) THEN 2 WHEN quan IS NULL AND quan_suy_luan IS NULL THEN 1 ELSE 3 END", a + a))
    if loc.get("khu"):
        a = [f"%{tu_tron(x)}%" for x in loc["khu"]]
        moi = lambda c: "(" + " OR ".join([f"{c} LIKE ?"] * len(a)) + ")"
        r.append(("khu", "địa danh " + " hoặc ".join(loc["khu"]), f"CASE WHEN {moi('tim_dia_chi')} THEN 3 ELSE 0 END", a))
    if loc.get("gan"):
        a = [f"%{tu_tron(x)}%" for x in loc["gan"]]
        r.append(("gan", "ở hoặc gần " + ", ".join(loc["gan"]), "CASE WHEN " + " OR ".join(["tim LIKE ?"] * len(a)) + " THEN 3 ELSE 0 END", a))
    if loc.get("loai"):
        r.append(("loai", "loại: " + ("nhà (không gồm chung cư, đất)" if loc["loai"] == NHA else ", ".join(LOAI[x].lower() for x in loc["loai"])), f"CASE WHEN loai IN ({q(loc['loai'])}) THEN 3 ELSE 0 END", list(loc["loai"])))
    if loc.get("loai_tru"):
        r.append(("loai_tru", "trừ " + ", ".join(LOAI[x].lower() for x in loc["loai_tru"]), f"CASE WHEN loai IN ({q(loc['loai_tru'])}) THEN 0 ELSE 3 END", list(loc["loai_tru"])))
    if loc.get("can"):
        r.append(("can", f"căn {loc['can']}", "CASE WHEN REPLACE(LOWER(loai_can), '1k', '1') = ? THEN 3 ELSE 0 END", [loc["can"].lower()]))
    if co("gia"):
        s, p = _khoang("gia_tu", "gia_den", "gia_den_tim", loc, "gia", "gia_tu_ho")
        r.append(("gia", "giá " + (f"khoảng {tien(loc['gia_quanh'])} (" if loc.get("gia_quanh") else "") + tu("gia", tien) + (")" if loc.get("gia_quanh") else ""), s, p))
    if co("thue"):
        s, p = _khoang("gia_thue", "gia_thue", "gia_thue", loc, "thue")
        r.append(("thue", "giá thuê " + tu("thue", tien) + "/tháng", s, p))
    if co("don_gia"):
        s, p = _khoang("don_gia_tu", "don_gia_den", "(gia_den_tim / dt_tu)", loc, "don_gia")
        r.append(("don_gia", "đơn giá " + tu("don_gia", tien) + "/m²", s, p))
    if co("dt"):
        s, p = _khoang("dt_tu", "dt_den", "dt_den", loc, "dt", ha="dt_gan_dung")
        r.append(("dt", "diện tích " + tu("dt", lambda x: so_vn(x) + " m²"), s, p))
    if co("ngu"):
        s, p = _khoang("ngu_tu", "ngu_den", "ngu_den", loc, "ngu")
        r.append(("ngu", tu("ngu", lambda x: f"{x} phòng ngủ"), f"CASE WHEN loai = 'dat' THEN 0 ELSE {s} END", p))
    if co("tang"):
        s, p = _khoang("so_tang", "so_tang", "so_tang", loc, "tang")
        r.append(("tang", tu("tang", lambda x: so_vn(x) + " tầng"), f"CASE WHEN loai IN ('dat', 'chung_cu') THEN 0 ELSE {s} END", p))
    for k, cot, f in (("wc", "so_wc", lambda x: f"{x} vệ sinh"), ("mt", "mat_tien_m", lambda x: f"mặt tiền {so_vn(x)} m")):
        if co(k):
            s, p = _khoang(cot, cot, cot, loc, k)
            r.append((k, tu(k, f), s, p))
    if loc.get("phap_ly") == "chua_co_so":
        r.append(("phap_ly", "chưa có sổ", "CASE WHEN phap_ly IN ('vi_bang', 'hdmb') THEN 3 WHEN phap_ly = 'co_so' THEN 0 ELSE 1 END", []))
    elif loc.get("phap_ly"):
        k = loc["phap_ly"]
        chua = "'khong_neu', 'chua_ro_so', 'dat_o_mot_phan'" if k == "co_so" else "''"
        r.append(("phap_ly", PHAP_LY[k].lower(), f"CASE WHEN phap_ly = ? THEN 3 WHEN phap_ly IN ({chua}) THEN 1 ELSE 0 END", [k]))
    for k, chu in (("thang_may", "thang máy"), ("o_to", "ô tô tới nhà hoặc có chỗ đỗ")):
        if loc.get(k) is not None:
            r.append((k, ("có " if loc[k] else "không có ") + chu, f"CASE WHEN {k} IS NULL THEN {1 if loc[k] else 2} WHEN {k} = ? THEN 3 ELSE 0 END", [int(loc[k])]))
    if loc.get("khai_thac"):
        r.append(("khai_thac", "đang cho thuê hoặc có thu nhập", "CASE WHEN dang_khai_thac = 1 THEN 3 ELSE 0 END", []))
    for x in loc.get("tu_khoa") or ():
        dau = bo_dau(x) != x.lower()
        r.append(("tu_khoa", f"tin có nhắc \"{x}\"", f"CASE WHEN {'tim_dau' if dau else 'tim'} LIKE ? THEN 3 ELSE 0 END", [f"%{(tu_tron_dau if dau else tu_tron)(x)}%"]))
    return r


def tim(loc):
    dk = dieu_kien(loc)
    chon = "".join(f", {s} AS dk{i}" for i, (_, _, s, _) in enumerate(dk))
    loai = " AND ".join(f"dk{i} > 0" for i in range(len(dk))) or "1"
    sx = SAP_XEP.get(loc.get("sap_xep") or "gia_tang", SAP_XEP["gia_tang"])
    ds = hoi(f"SELECT * FROM (SELECT *{chon} FROM bds) WHERE {loai} ORDER BY {sx}, bo, stt", [p for d in dk for p in d[3]])
    r = {"khop": [], "co_the": [], "thieu": [], "dk": [d[1] for d in dk]}
    for b in ds:
        muc = [b.pop(f"dk{i}") for i in range(len(dk))]
        thap = min(muc, default=3)
        b["vi"] = [(dk[i][0], m) for i, m in enumerate(muc) if m < 3]
        r[{3: "khop", 2: "co_the", 1: "thieu"}[thap]].append(b)
    return r


SAI_SO = (0.20, 0.25)
_LECH = {"gia": ("giá", "gia_tu", "gia_den", "cao hơn", "thấp hơn"), "thue": ("giá thuê", "gia_thue", "gia_thue", "cao hơn", "thấp hơn"), "don_gia": ("đơn giá", "don_gia_tu", "don_gia_den", "cao hơn", "thấp hơn"),
         "dt": ("diện tích", "dt_tu", "dt_den", "rộng hơn", "nhỏ hơn"), "mt": ("mặt tiền", "mat_tien_m", "mat_tien_m", "rộng hơn", "hẹp hơn")}


def lech(b, loc):
    r = []
    for k, (ten, c1, c2, tren, duoi) in _LECH.items():
        tu, den, g = loc.get(k + "_tu"), loc.get(k + "_den"), loc.get(k + "_quanh")
        a, z = b.get(c1), b.get(c2) or b.get(c1)
        if tu is None and den is None or not a:
            continue
        moc, x = (g, a) if g else (den, a) if den is not None and a > den else (tu, z) if tu is not None and z < tu else (None, None)
        if moc and x != moc:
            t = x / moc - 1
            r.append((k, t, f"{ten} {tren if t > 0 else duoi} {so_vn(abs(t) * 100, 1)}%"))
    return r


def tim_gan(loc, it_nhat=3):
    khoa = [k for k in _LECH if loc.get(k + "_tu") is not None or loc.get(k + "_den") is not None]
    if not khoa:
        return [], None
    da, ds = {b["ma_bds"] for n in ("khop", "co_the", "thieu") for b in tim(loc)[n]}, []
    md = loc.get("muc_dich") or ("ban" if {"gia", "don_gia"} & set(khoa) else "thue" if "thue" in khoa else None)
    for s in SAI_SO:
        rong = {**loc, **({"muc_dich": md} if md else {})}
        for k in khoa:
            g = loc.get(k + "_quanh")
            for dau, he in (("_tu", 1 - s), ("_den", 1 + s)):
                if loc.get(k + dau) is not None:
                    v = (g or loc[k + dau]) * he
                    rong[k + dau] = min(v, loc[k + dau]) if dau == "_tu" else max(v, loc[k + dau])
                    rong.pop(k + dau + "_ho", None)
            rong.pop(k + "_quanh", None)
        kq, ds = tim(rong), []
        for b in kq["khop"] + kq["co_the"]:
            le = lech(b, loc)
            if b["ma_bds"] not in da and not b["trung_het"] and le and all(abs(t) <= s + 1e-9 for _, t, _ in le):
                ds.append({**b, "lech": le})
        if len(ds) >= it_nhat:
            break
    return sorted(ds, key=lambda b: sum(abs(t) for _, t, _ in b["lech"])), s


NOI = ("quan", "khu", "bo", "gan")


def gan_nhat(loc, n=3):
    gia = next((k for k in ("gia", "thue") if loc.get(k + "_tu") is not None or loc.get(k + "_den") is not None), None)
    so = lambda k: re.compile(rf"{k}_(?:tu|den|quanh)(?:_ho)?$")
    bo_gia = {k: v for k, v in loc.items() if not (gia and so(gia).match(k)) and k != "sap_xep"}
    md = loc.get("muc_dich") or ("thue" if gia == "thue" else "ban")
    noi, ra, da = {k: loc[k] for k in NOI if loc.get(k)}, [], set()
    het = lambda l, them=(): [b for x in ("khop", "co_the", *them) for b in tim({**l, "muc_dich": md})[x] if not b["trung_het"]]
    cot = "gia_thue" if gia == "thue" else "gia_tu"
    moc = loc.get(f"{gia}_quanh") or loc.get(f"{gia}_den") or loc.get(f"{gia}_tu") if gia else None

    def them(ten, ds):
        ds = [{**b, "lech": lech(b, loc)} for b in ds if b["ma_bds"] not in da][:n]
        ds = ds[:1] + [b for b in ds[1:] if all(abs(t) <= 1 for _, t, _ in b["lech"])]
        da.update(b["ma_bds"] for b in ds)
        if ds:
            ra.append((ten, ds))
    if noi:
        for l, ten in ((bo_gia, "Đúng khu vực, giá gần nhất" if gia else "Đúng khu vực"), ({**noi, **({"loai": loc["loai"]} if loc.get("loai") else {})}, "Đúng khu vực, chưa đạt các điều kiện khác"), (noi, "Đúng khu vực, khác loại nhà")):
            ds = [b for b in het(l) if not gia or b[cot]]
            if ds and (gia or l is not bo_gia):
                them(ten, sorted(ds, key=lambda b: abs(b[cot] - moc)) if gia else ds)
                break
    xa = {k: v for k, v in loc.items() if k not in NOI}
    if noi and set(xa) - {"muc_dich", "sap_xep"}:
        ds = het(xa)
        if gia:
            ds = sorted((b for b in ds if b[cot]), key=lambda b: abs(b[cot] - moc))
            ds += [b for b in tim_gan(xa)[0] if b["ma_bds"] not in {x["ma_bds"] for x in ds}] if len(ds) < n else []
        them("Đúng tầm tiền, ở khu vực khác" if gia else "Đúng yêu cầu, ở khu vực khác", ds)
    elif not noi and gia:
        them("Giá gần nhất", sorted((b for b in het(bo_gia) if b[cot]), key=lambda b: abs(b[cot] - moc)))
    return ra


def giong(ma, loc=None):
    g = lay([ma])[0]
    so = [(k, g[c]) for k, c in (("gia", "gia_vnd"), ("thue", "gia_thue"), ("dt", "dt_m2")) if g[c]]
    thieu = [x for x, c in (("giá", g["gia_vnd"] or g["gia_thue"]), ("diện tích", g["dt_m2"])) if not c]
    if not so:
        return [], None, thieu
    for s in SAI_SO:
        rong = {"muc_dich": g["muc_dich"], "loai": [g["loai"]], **{k + d: v * h for k, v in so for d, h in (("_tu", 1 - s), ("_den", 1 + s))}, **(loc or {})}
        goc = {k2: v for k, v0 in so for k2, v in ((k + "_quanh", v0), (k + "_tu", v0), (k + "_den", v0))}
        kq = tim(rong)
        ds = [{**b, "lech": le} for b in kq["khop"] + kq["co_the"] for le in [lech(b, goc)]
              if b["ma_bds"] != ma and not b["trung_het"] and all(abs(t) <= s + 1e-9 for _, t, _ in le)]
        if len(ds) >= 3:
            break
    noi = g["quan"] or g["quan_suy_luan"]
    return sorted(ds, key=lambda b: ((b["quan"] or b["quan_suy_luan"]) != noi, sum(abs(t) for _, t, _ in b["lech"]))), s, thieu


def chi_o_gan(loc):
    ten = loc.get("khu") or (["Vinhomes Smart City"] if loc.get("bo") == "VSC" else None)
    if not ten:
        return []
    trong = {b["ma_bds"] for b in hoi("SELECT ma_bds FROM bds WHERE " + " OR ".join(["tim_dia_chi LIKE ?"] * len(ten)), [f"%{tu_tron(x)}%" for x in ten])}
    kq = tim({**{k: v for k, v in loc.items() if k not in ("khu", "bo")}, "gan": ten})
    return [b["ma_bds"] for n in ("khop", "co_the", "thieu") for b in kq[n] if b["ma_bds"] not in trong]


def goi_y_noi(loc):
    r = []
    for k in dict.fromkeys(d[0] for d in dieu_kien(loc)):
        if k in ("muc_dich", "ma"):
            continue
        bo = {x: v for x, v in loc.items() if x != k and not re.fullmatch(rf"{k}_(tu|den)(_ho)?", x)}
        if k == "gia":
            bo["muc_dich"] = "ban"
        ds = [b for b in tim(bo)["khop"] if k != "gia" or b["gia_tu"]]
        if k == "gia":
            trong = {b["ma_bds"] for b in tim(loc)["co_the"]}
            ds = [b for b in ds if b["ma_bds"] not in trong]
        if not ds:
            continue
        ten = next(d[1] for d in dieu_kien(loc) if d[0] == k)
        if k == "gia":
            tren = loc.get("gia_den")
            xa = lambda b: b["gia_tu"] - tren if tren is not None and b["gia_tu"] >= tren else abs((loc.get("gia_tu") or 0) - b["gia_tu"])
            g = min(ds, key=xa)
            r.append(f"Bỏ \"{ten}\": thêm {len(ds)} tin nêu giá, gần nhất là {g['ma_bds']} giá {hien_gia(g)}")
        else:
            r.append(f"Bỏ \"{ten}\": có {len(ds)} tin")
    return r


def hien_gia(b):
    m = b["muc_gia"]
    if m == "chinh_xac":
        return tien(b["gia_vnd"])
    if m == "gia_thue":
        return f"cho thuê {tien(b['gia_thue'])}/tháng"
    if m == "tu_don_gia":
        return f"khoảng {tien(b['gia_tu'])} (tính từ đơn giá {tien(b['don_gia_goc'])}/m²)"
    return f"\"{b['gia_goc'].split(' | ')[-1]}\" (tin chỉ nêu ước chừng)" if m in ("khoang", "tro_len") else "chưa nêu giá"


def hien_don_gia(b):
    a, z = b["don_gia_tu"], b["don_gia_den"]
    if not a:
        return None
    f = lambda v: so_vn(v / TRIEU, 1)
    dau = "khoảng " if b["dt_gan_dung"] or b["muc_gia"] == "tu_don_gia" else ""
    return dau + (f"từ {f(a)} triệu/m² trở lên" if z is None else f"{f(a)} triệu/m²" if f(a) == f(z) else f"{f(a)} đến {f(z)} triệu/m²")


def thong_ke(loc, chi_so="gia", nhom=None):
    kq = tim({**loc, "muc_dich": loc.get("muc_dich") or "ban"})
    ds = kq["khop"] + ([b for b in kq["co_the"] if all(k == "quan" for k, _ in b["vi"])] if loc.get("quan") else [])
    goc = [b for b in ds if not b["trung_het"]]
    v = {"gia": lambda b: b["gia_vnd"], "dien_tich": lambda b: b["dt_m2"], "don_gia": lambda b: b["gia_vnd"] / b["dt_m2"] if b["gia_vnd"] and b["dt_m2"] else None}[chi_so]
    co = [(b, v(b)) for b in goc if v(b) is not None]
    khoa = {"quan": lambda b: b["quan"] or (b["quan_suy_luan"] + " (suy luận)" if b["quan_suy_luan"] else "Không nêu quận"), "loai": lambda b: LOAI[b["loai"]]}.get(nhom, lambda b: "")
    nh = {}
    for b, x in co:
        nh.setdefault(khoa(b), []).append((b, x))
    dong = []
    for ten, a in sorted(nh.items(), key=lambda x: (-len(x[1]), x[0])):
        s = [x for _, x in a]
        dong.append({"nhom": ten, "so_tin": len(a), "trung_binh": statistics.mean(s), "trung_vi": statistics.median(s), "thap_nhat": min(s), "cao_nhat": max(s),
                     "ma_thap": min(a, key=lambda x: x[1])[0]["ma_bds"], "ma_cao": max(a, key=lambda x: x[1])[0]["ma_bds"]})
    return {"tong": len(ds), "dung": len(co), "bo_qua": [b["ma_bds"] for b in goc if v(b) is None], "trung": [b["ma_bds"] for b in ds if b["trung_het"]], "dong": dong,
            "ma": [b["ma_bds"] for b in ds], "ma_dung": [b["ma_bds"] for b, _ in co], "dk": kq["dk"]}
