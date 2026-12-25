import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from db import truy_van as q

NHOM_TT = {"Đã hoàn thành": "Đã hoàn tất", "Chưa hoàn thành": "Đang làm",
           "Bị vướng – cần xử lý để tiếp tục": "Bị vướng"}
SO_MOC = 6


def ngay_chot():
    return q._ngay(None)


def tong_quan():
    ds = q._q("""
        SELECT k.ma_kh, k.ho_ten, k.ma_can, c.loai_hinh, t.nhom, t.trang_thai_ho_so, t.nhom_trang_thai,
               t.buoc_dang_dung, t.ly_do_vuong, t.viec_can_lam, t.da_nop_den_dot,
               h.so_hieu AS so_hdmb, h.gia_tri AS gia_tri_hdmb,
               (SELECT COALESCE(sum(so_tien) FILTER (WHERE da_nop), 0) FROM thanh_toan x WHERE x.ma_kh = k.ma_kh)
                   AS da_nop,
               (SELECT COALESCE(sum(so_tien), 0) FROM thanh_toan x WHERE x.ma_kh = k.ma_kh) AS tong_cac_dot,
               (SELECT count(*) FROM moc_tien_do m WHERE m.ma_kh = k.ma_kh AND m.ngay_thuc_te IS NOT NULL
                                                     AND m.ngay_thuc_te <= %s) AS so_moc_xong,
               v.ngan_hang, v.so_tien_vay,
               (SELECT count(*) FROM tai_lieu d WHERE d.ma_kh = k.ma_kh AND d.da_phat_sinh) AS so_giay
        FROM khach_hang k
        JOIN tinh_trang t USING (ma_kh)
        LEFT JOIN can_ho c ON c.ma_can = k.ma_can
        LEFT JOIN hop_dong h ON h.ma_kh = k.ma_kh AND h.loai = 'hdmb'
        LEFT JOIN khoan_vay v ON v.ma_kh = k.ma_kh
        ORDER BY k.ma_kh""", ngay_chot())
    for r in ds:
        r["trang_thai"] = NHOM_TT[r["nhom_trang_thai"]]
        r["pt_moc"] = round(100 * r["so_moc_xong"] / SO_MOC)
        r["pt_tien"] = round(100 * r["da_nop"] / r["gia_tri_hdmb"], 1) if r["gia_tri_hdmb"] else None
        r["con_phai_nop"] = r["tong_cac_dot"] - r["da_nop"]
    return ds


def chi_so(ds):
    tt = {}
    for r in ds:
        tt[r["trang_thai"]] = tt.get(r["trang_thai"], 0) + 1
    return {
        "so_khach": len(ds), "theo_trang_thai": tt,
        "tong_hdmb": sum(r["gia_tri_hdmb"] or 0 for r in ds), "da_thu": sum(r["da_nop"] for r in ds),
        "con_phai_thu": sum(r["con_phai_nop"] for r in ds),
        "so_vay": sum(1 for r in ds if r["ngan_hang"]), "tong_vay": sum(r["so_tien_vay"] or 0 for r in ds),
        "so_giay": sum(r["so_giay"] for r in ds),
    }


def canh_bao(so_ngay=30):
    return q.ds_sap_den_han(so_ngay)


def chi_tiet(ma):
    return {"tien_do": q.get_tien_do(ma), "thanh_toan": q.get_thanh_toan(ma), "hop_dong": q.get_hop_dong(ma),
            "khoan_vay": q.get_khoan_vay(ma),
            "giay": q._q("SELECT giai_doan, dot, loai_giay, ngay_giay, duong_dan FROM tai_lieu WHERE ma_kh = %s "
                         "AND da_phat_sinh ORDER BY giai_doan, dot NULLS FIRST, ngay_giay NULLS LAST", ma)}


def tien(n):
    return "" if n is None else f"{round(n):,}".replace(",", ".")


def ngay_vn(iso):
    if not iso or iso == q.NA:
        return iso or ""
    y, m, d = str(iso)[:10].split("-")
    return f"{d}/{m}/{y}"
