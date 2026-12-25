import collections
import datetime as dt
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR, POSTGRES_URL, long_path
from db import truy_van as Q
from db.nap_excel import XLSX, bang, khong_dau, ngay, so


def main():
    import openpyxl
    import psycopg
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    gd, tt, bg, kh = (bang(wb, x) for x in ("TK_Giao dịch", "TĐ_Thanh toán", "Bàn giao", "TT_Khách"))
    loi = []
    dem = collections.Counter()
    nhom = collections.Counter()
    iso = lambda v: ngay(v).isoformat() if ngay(v) else None
    for k in sorted(gd):
        g, t, b = gd[k][1], tt[k][1], bg[k][1]
        td = Q.get_tien_do(k)
        moc = {m["buoc"]: m for m in td["moc"]}
        mong = {"giu_cho": (g["Ngày giữ chỗ"], None), "dat_coc": (g["Ngày đặt cọc"], None),
                "ky_hdmb": (g["Ngày ký HĐMB"], None),
                "ban_giao": (b.get("Ngày bàn giao"), b.get("Ngày dự kiến bàn giao")),
                "nop_ho_so_sang_ten": (b.get("Ngày nộp hồ sơ sang tên"), b.get("Ngày nộp hồ sơ dự kiến")),
                "nhan_gcn": (b.get("Ngày nhận GCN"), b.get("Ngày nhận GCN dự kiến"))}
        for buoc, (thuc, dk) in mong.items():
            m = moc[buoc]
            if (iso(thuc) or Q.NA) != m["ngay_thuc_te"] or iso(dk) != m["ngay_du_kien"]:
                loi.append((k, "mốc", buoc, iso(thuc), iso(dk), m["ngay_thuc_te"], m["ngay_du_kien"]))
            dem["moc"] += 1
        hd = {h["loai"]: h for h in Q.get_hop_dong(k)["hop_dong"]}
        for loai, (n, s, v) in {"giu_cho": ("Ngày giữ chỗ", "Số phiếu giữ chỗ", "Tiền giữ chỗ"),
                                "dat_coc": ("Ngày đặt cọc", "Số HĐ đặt cọc", "Tiền đặt cọc"),
                                "hdmb": ("Ngày ký HĐMB", "Số HĐMB", "Giá trị HĐMB")}.items():
            h = hd[loai]
            if (h["so_hieu"], h["ngay_ky"], h["gia_tri"]) != (g[s], iso(g[n]), so(g[v])):
                loi.append((k, "hợp đồng", loai, h))
            dem["hop_dong"] += 1
        tp = Q.get_thanh_toan(k)
        cot = [h for h in t if h and h.split(" - ")[0] in ("Đợt 1", "Đợt 2", "Đợt 3", "Bàn giao", "Nhận GCN")]
        da = so(t.get("Đã nộp đến đợt"))
        for d, h in zip(tp["dot"], cot):
            if d["so_tien"] != so(t[h]) or d["da_nop"] != (d["dot"] <= da):
                loi.append((k, "thanh toán", d["dot"]))
            dem["dot"] += 1
        if tp["tong_da_nop"] + tp["con_phai_nop"] != sum(so(t[h]) for h in cot):
            loi.append((k, "tổng thanh toán"))
        kv = Q.get_khoan_vay(k)
        co_vay = str(g.get("Vay ngân hàng?") or "").lower() == "có"
        if kv["co_vay"] != co_vay or (co_vay and (kv["khoan_vay"]["ngan_hang"], kv["khoan_vay"]["so_tien_vay"])
                                      != (g.get("Ngân hàng"), so(g.get("Số tiền vay")))):
            loi.append((k, "khoản vay", kv))
        dem["vay"] += co_vay
        tn = td["tinh_trang_tai_ngay_chot"]
        if tn["trang_thai_ho_so"] != b["Trạng thái hồ sơ"] or tn["ly_do_vuong"] != b.get("Lý do vướng"):
            loi.append((k, "tình trạng"))
        nhom[tn["nhom_trang_thai"]] += 1
        ten = kh[k][1]["Họ và tên"]
        for tk in (ten, khong_dau(ten), ten.split()[-1]):
            if k not in [x["ma_kh"] for x in Q.tim_khach(tk)]:
                loi.append((k, "tìm khách", tk))
        dem["tim"] += 3
    n_meta = 0
    for f in glob.glob(os.path.join(str(DATASET_DIR), "Mock Data", "KH*", "00_Quan_ly_ho_so", "metadata_KH*.json")):
        n_meta += len(json.load(open(long_path(f), encoding="utf-8")).get("tai_lieu", []))
    n_db = Q._q("SELECT count(*) AS n FROM tai_lieu")[0]["n"]
    if n_db != n_meta:
        loi.append(("tài liệu", n_db, n_meta))
    sd = Q.ds_sap_den_han(60)
    try:
        Q._cn().execute("UPDATE khach_hang SET ho_ten = ho_ten WHERE ma_kh = 'KH001'")
        loi.append(("bds_doc GHI ĐƯỢC – sai quyền",))
    except Exception as e:
        dem["chi_doc_ok"] = 1
        Q._CN = None
        _ = e
    with psycopg.connect(POSTGRES_URL) as cn:
        n0 = cn.execute("SELECT count(*) FROM nhat_ky").fetchone()[0]
        cn.execute("UPDATE cau_hinh SET ghi_chu = ghi_chu WHERE khoa = 'nguon_excel'")
        n1 = cn.execute("SELECT count(*) FROM nhat_ky").fetchone()[0]
        cn.rollback()
    if n1 != n0 + 1:
        loi.append(("trigger nhật ký không ghi", n0, n1))
    print("đã kiểm:", dict(dem), "| tài liệu:", n_db, "| nhóm tại ngày chốt:", dict(nhom))
    print(f"sắp đến trong 60 ngày từ ngày chốt: {len(sd['moc_sap_toi'])} mốc; hạn nộp hồ sơ sang tên:",
          [(h["ma_kh"], h["han_nop"], h["so_ngay_con_lai"]) for h in sd["han_nop_ho_so_sang_ten"]])
    print("LỖI:", len(loi))
    for x in loi[:30]:
        print("  ", x)
    return not loi


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
