import datetime as dt
import os
import re
import sys
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import POSTGRES_URL_DOC
from db.nap_excel import khong_dau

NA = "[chưa có dữ liệu]"
HAN_NOP_HO_SO_NGAY = 50
_CN = None


def _cn():
    global _CN
    import psycopg
    from psycopg.rows import dict_row
    if _CN is None or _CN.closed:
        if not POSTGRES_URL_DOC:
            raise RuntimeError("Chưa có POSTGRES_URL_DOC trong .env")
        _CN = psycopg.connect(POSTGRES_URL_DOC, row_factory=dict_row, autocommit=True)
        _CN.execute("SET default_transaction_read_only = on")
    return _CN


def _q(sql, *a):
    return [{k: _v(v) for k, v in r.items()} for r in _cn().execute(sql, a).fetchall()]


def _v(v):
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def _ngay(x):
    if x is None:
        return dt.date.fromisoformat(_q("SELECT gia_tri FROM cau_hinh WHERE khoa = 'ngay_chot_du_lieu'")[0]["gia_tri"])
    if isinstance(x, dt.date):
        return x
    s = str(x).strip()
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
    return dt.date(int(m[3]), int(m[2]), int(m[1])) if m else dt.date.fromisoformat(s)


def _ma(ma_kh):
    m = re.match(r"^\s*(?:KH)?\s*(\d{1,3})\s*$", str(ma_kh), re.I)
    if not m:
        raise ValueError(f"Mã khách không hợp lệ: {ma_kh!r} (dạng KH001)")
    return f"KH{int(m[1]):03d}"


def _khach(ma):
    r = _q("SELECT k.ma_kh, k.ho_ten, k.ma_can, k.nguon FROM khach_hang k WHERE k.ma_kh = %s", ma)
    if not r:
        raise LookupError(f"Không có khách {ma}")
    return r[0]


def get_tien_do(ma_kh, ngay_tham_chieu=None):
    ma, ref = _ma(ma_kh), _ngay(ngay_tham_chieu)
    chot = _ngay(None)
    kh = _khach(ma)
    tt = _q("SELECT * FROM tinh_trang WHERE ma_kh = %s", ma)[0]
    moc = _q("SELECT thu_tu, buoc, ten_buoc, ngay_thuc_te, ngay_du_kien, so_giay, ghi_chu, nguon "
             "FROM moc_tien_do WHERE ma_kh = %s ORDER BY thu_tu", ma)
    ban_giao = next((m["ngay_thuc_te"] for m in moc if m["buoc"] == "ban_giao"), None)
    for m in moc:
        tt_ = dt.date.fromisoformat(m["ngay_thuc_te"]) if m["ngay_thuc_te"] else None
        dk = dt.date.fromisoformat(m["ngay_du_kien"]) if m["ngay_du_kien"] else None
        if tt_ and tt_ <= ref:
            m["trang_thai"] = "đã xong"
        elif tt_:
            m["trang_thai"] = "chưa đến (đã xảy ra sau ngày tham chiếu)"
        elif dk and dk > ref:
            m["trang_thai"] = "chưa đến (dự kiến)"
        elif dk:
            m["trang_thai"] = "quá ngày dự kiến, chưa thực hiện"
        else:
            m["trang_thai"] = "chưa thực hiện" + (f" – {tt['buoc_dang_dung']}" if tt["ly_do_vuong"] else "")
        for k in ("ngay_thuc_te", "ngay_du_kien", "so_giay"):
            if m[k] is None:
                m[k] = NA if k != "ngay_du_kien" else None
        if m["buoc"] == "nop_ho_so_sang_ten" and ban_giao and dt.date.fromisoformat(ban_giao) <= ref:
            han = dt.date.fromisoformat(ban_giao) + dt.timedelta(days=HAN_NOP_HO_SO_NGAY)
            m["han_nop"] = han.isoformat()
            if m["trang_thai"] != "đã xong":
                m["so_ngay_con_lai"] = (han - ref).days
    tiep = next((m for m in moc if m["trang_thai"] != "đã xong"), None)
    return {
        "ma_kh": ma, "ho_ten": kh["ho_ten"], "ma_can": kh["ma_can"], "ngay_tham_chieu": ref.isoformat(),
        "ngay_chot_du_lieu": chot.isoformat(),
        "canh_bao": ("Ngày tham chiếu sau ngày chốt dữ liệu: các mốc sau ngày chốt chỉ là dự kiến." if ref > chot else None),
        "moc": moc, "buoc_tiep_theo": tiep["ten_buoc"] if tiep else "Đã hoàn tất",
        "tinh_trang_tai_ngay_chot": {k: (tt[k] if tt[k] is not None else None) for k in
                                     ("trang_thai_ho_so", "nhom_trang_thai", "buoc_dang_dung", "ly_do_vuong",
                                      "viec_can_lam", "da_nop_den_dot", "nguon")},
    }


def get_thanh_toan(ma_kh):
    ma = _ma(ma_kh)
    kh = _khach(ma)
    dots = _q("SELECT dot, ten_dot, ty_le, so_tien, da_nop, han_thanh_toan, ngay_tra, lich_ap_dung, nguon "
              "FROM thanh_toan WHERE ma_kh = %s ORDER BY dot", ma)
    for d in dots:
        d["han_thanh_toan"] = d["han_thanh_toan"] or NA
        d["ngay_tra"] = d["ngay_tra"] or NA
    hd = _q("SELECT so_hieu, gia_tri FROM hop_dong WHERE ma_kh = %s AND loai = 'hdmb'", ma)[0]
    da = sum(d["so_tien"] for d in dots if d["da_nop"])
    return {"ma_kh": ma, "ho_ten": kh["ho_ten"], "so_hdmb": hd["so_hieu"], "gia_tri_hdmb": hd["gia_tri"],
            "dot": dots, "tong_da_nop": da, "con_phai_nop": sum(d["so_tien"] for d in dots) - da,
            "ngay_chot_du_lieu": _ngay(None).isoformat()}


def get_hop_dong(ma_kh):
    ma = _ma(ma_kh)
    kh = _khach(ma)
    hd = _q("SELECT loai, so_hieu, ngay_ky, gia_tri, qua_moi_gioi, dai_ly, moi_gioi, nguon FROM hop_dong "
            "WHERE ma_kh = %s ORDER BY CASE loai WHEN 'giu_cho' THEN 1 WHEN 'dat_coc' THEN 2 ELSE 3 END", ma)
    can = _q("SELECT * FROM can_ho WHERE ma_can = %s", kh["ma_can"])
    uq = _q("SELECT co_uy_quyen, nguoi_duoc_uy_quyen, so_van_ban_uy_quyen, tinh_trang_hon_nhan, ho_ten_vo_chong "
            "FROM khach_hang WHERE ma_kh = %s", ma)[0]
    return {"ma_kh": ma, "ho_ten": kh["ho_ten"], "hop_dong": hd, "can_ho": can[0] if can else NA, "ben_mua": uq}


def get_khoan_vay(ma_kh):
    ma = _ma(ma_kh)
    kh = _khach(ma)
    v = _q("SELECT ngan_hang, ty_le_vay, so_tien_vay, nguon FROM khoan_vay WHERE ma_kh = %s", ma)
    bs = _q("SELECT nhom_thong_tin, truong, gia_tri, nguon FROM su_kien_bo_sung WHERE ma_kh = %s AND "
            "nhom_thong_tin IN ('Ngân hàng', 'Tín dụng', 'Tất toán', 'Giải chấp') ORDER BY id", ma)
    return {"ma_kh": ma, "ho_ten": kh["ho_ten"], "co_vay": bool(v), "khoan_vay": v[0] if v else None,
            "thong_tin_bo_sung": bs}


def ds_sap_den_han(so_ngay=30, ngay_tham_chieu=None):
    ref = _ngay(ngay_tham_chieu)
    den = ref + dt.timedelta(days=int(so_ngay))
    rows = _q("""
        SELECT m.ma_kh, k.ho_ten, m.ten_buoc,
               COALESCE(CASE WHEN m.ngay_thuc_te > %s THEN m.ngay_thuc_te END,
                        CASE WHEN m.ngay_thuc_te IS NULL THEN m.ngay_du_kien END) AS ngay,
               CASE WHEN m.ngay_thuc_te > %s THEN 'thực tế' ELSE 'dự kiến' END AS loai_ngay, m.nguon
        FROM moc_tien_do m JOIN khach_hang k USING (ma_kh)
        WHERE COALESCE(CASE WHEN m.ngay_thuc_te > %s THEN m.ngay_thuc_te END,
                       CASE WHEN m.ngay_thuc_te IS NULL THEN m.ngay_du_kien END) BETWEEN %s AND %s
        ORDER BY ngay, ma_kh""", ref, ref, ref, ref + dt.timedelta(days=1), den)
    han = _q("""
        SELECT b.ma_kh, k.ho_ten, b.ngay_thuc_te + %s::int AS han_nop, b.nguon
        FROM moc_tien_do b JOIN khach_hang k USING (ma_kh)
        JOIN moc_tien_do n ON n.ma_kh = b.ma_kh AND n.buoc = 'nop_ho_so_sang_ten'
        WHERE b.buoc = 'ban_giao' AND b.ngay_thuc_te <= %s
          AND (n.ngay_thuc_te IS NULL OR n.ngay_thuc_te > %s)
          AND b.ngay_thuc_te + %s::int <= %s
        ORDER BY han_nop""", HAN_NOP_HO_SO_NGAY, ref, ref, HAN_NOP_HO_SO_NGAY, den)
    for h in han:
        h["so_ngay_con_lai"] = (dt.date.fromisoformat(h["han_nop"]) - ref).days
        h["qua_han"] = h["so_ngay_con_lai"] < 0
    return {"ngay_tham_chieu": ref.isoformat(), "den_ngay": den.isoformat(), "moc_sap_toi": rows,
            "han_nop_ho_so_sang_ten": han, "han_thanh_toan_tung_dot": NA}


def tim_khach(tu_khoa):
    s = str(tu_khoa).strip()
    if re.match(r"^(KH)?\s*\d{1,3}$", s, re.I):
        return _q("SELECT ma_kh, ho_ten, ma_can FROM khach_hang WHERE ma_kh = %s", _ma(s))
    r = _q("SELECT ma_kh, ho_ten, ma_can FROM khach_hang WHERE upper(ma_can) = upper(%s)", s)
    if r:
        return r
    tu = [w for w in khong_dau(s).split() if w]
    if not tu:
        return []
    dk = " AND ".join(["ho_ten_khong_dau ~ %s"] * len(tu))
    return _q(f"SELECT ma_kh, ho_ten, ma_can FROM khach_hang WHERE {dk} ORDER BY ma_kh",
              *[rf"\m{re.escape(w)}\M" for w in tu])
