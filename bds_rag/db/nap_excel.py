import csv
import datetime as dt
import glob
import json
import os
import re
import sys
import unicodedata

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR, NGAY_CHOT_DU_LIEU, POSTGRES_URL, long_path

XLSX = os.path.join(str(DATASET_DIR), "Data", "Du_lieu_mau_100_final.xlsx")
DONG_TD = 3
NA = "[chưa có dữ liệu]"


def che(s):
    if s in (None, ""):
        return None
    d = re.sub(r"\D", "", str(s))
    return d[:3] + "*" * max(len(d) - 6, 0) + d[-3:] if len(d) > 6 else "*" * len(d)


def khong_dau(s):
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def ngay(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    return None


def so(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return round(v)
    d = re.sub(r"[^\d]", "", str(v))
    return int(d) if d else None


def bang(wb, ten, hang=DONG_TD):
    ws = wb[ten]
    hd = [c.value for c in ws[hang]]
    out = {}
    for r in range(hang + 1, ws.max_row + 1):
        k = ws.cell(r, 1).value
        if isinstance(k, str) and re.match(r"^KH\d{3}$", k):
            out[k] = (r, {h: ws.cell(r, j + 1).value for j, h in enumerate(hd) if h})
    return out


def doc_du_lieu():
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    kh, mua, gd, tt, bg = (bang(wb, x) for x in ("TT_Khách", "TT_Mua", "TK_Giao dịch", "TĐ_Thanh toán", "Bàn giao"))
    lk = {x["ma_kh"]: x for x in csv.DictReader(open(os.path.join(ROOT, "data", "doi_lich", "lich_khach.csv"),
                                                      encoding="utf-8-sig"))}
    R = {t: [] for t in ("can_ho", "khach_hang", "tinh_trang", "hop_dong", "thanh_toan", "moc_tien_do", "khoan_vay",
                         "su_kien_bo_sung", "tai_lieu", "cau_hinh")}
    ws = wb["Bang_gia_100_can"]
    hd = [c.value for c in ws[1]]
    can = {}
    for r in range(2, ws.max_row + 1):
        x = {h: ws.cell(r, j + 1).value for j, h in enumerate(hd) if h}
        if not x.get("Mã căn"):
            continue
        g = lambda *ks: next((x[k] for k in x if k and any(k.replace("\n", " ").startswith(kk) for kk in ks)), None)
        can[x["Mã căn"]] = dict(ma_can=x["Mã căn"], du_an=None, phan_khu=x.get("Phân khu"), truc_duong=None,
                                loai_hinh=x.get("Loại Hình"), loai_can=x.get("Loại căn"), tcbg=x.get("TCBG"),
                                dt_dat_m2=g("DT đất"), dtxd_m2=g("DTXD"), gia_truoc_vat=so(g("Giá bán trước")),
                                vat=so(x.get("VAT")), kpbt=so(x.get("KPBT")), gia_gom_vat_kpbt=so(g("Giá bán gồm")),
                                gia_tts=so(x.get("Giá TTS")), don_gia_tts_m2=so(g("Đơn giá")),
                                tinh_trang=x.get("Tình trạng"), nguon=f"Bang_gia_100_can, dòng {r}")
    for k, (r, x) in mua.items():
        can[x["Mã căn"]] = dict(ma_can=x["Mã căn"], du_an=x.get("Dự án"), phan_khu=x.get("Phân khu"),
                                truc_duong=x.get("Trục đường"), loai_hinh=x.get("Loại hình"), loai_can=x.get("Loại căn"),
                                tcbg=x.get("TCBG"), dt_dat_m2=x.get("DT đất (m²)"), dtxd_m2=x.get("DTXD (m²)"),
                                gia_truoc_vat=so(x.get("Giá bán trước VAT")), vat=so(x.get("VAT")),
                                kpbt=so(x.get("KPBT")), gia_gom_vat_kpbt=so(x.get("Giá bán gồm VAT và KPBT")),
                                gia_tts=so(x.get("Giá TTS")), don_gia_tts_m2=so(x.get("Đơn giá TTS/m²")),
                                tinh_trang=x.get("Tình trạng sản phẩm"), nguon=f"TT_Mua, dòng {r}")
    for c in can.values():
        for f in ("dt_dat_m2", "dtxd_m2"):
            c[f] = float(c[f]) if c[f] not in (None, "", "-") else None
    R["can_ho"] = list(can.values())
    for k in sorted(kh):
        r, x = kh[k]
        uq = str(x.get("Có ủy quyền?") or "").strip().lower() == "có"
        R["khach_hang"].append(dict(
            ma_kh=k, ho_ten=x["Họ và tên"], ho_ten_khong_dau=khong_dau(x["Họ và tên"]), gioi_tinh=x.get("Giới tính"),
            cccd_che=che(x.get("CCCD")), noi_cap_cccd=x.get("Nơi cấp CCCD"), sdt_che=che(x.get("SĐT")),
            tinh_trang_hon_nhan=x.get("Tình trạng hôn nhân"), ho_ten_vo_chong=x.get("Họ tên vợ/chồng"),
            cccd_vo_chong_che=che(x.get("CCCD vợ/chồng")), co_uy_quyen=uq,
            nguoi_duoc_uy_quyen=x.get("Người được ủy quyền") if uq else None,
            so_van_ban_uy_quyen=x.get("Số văn bản ủy quyền") if uq else None,
            ma_can=mua[k][1]["Mã căn"] if k in mua else None, nguon=f"TT_Khách, dòng {r}"))
        rb, b = bg[k]
        rt, t = tt[k]
        R["tinh_trang"].append(dict(
            ma_kh=k, nhom=lk[k]["nhom"], trang_thai_ho_so=b["Trạng thái hồ sơ"], nhom_trang_thai=b["Nhóm trạng thái"],
            buoc_dang_dung=b.get("Bước đang dừng"), ly_do_vuong=b.get("Lý do vướng"),
            viec_can_lam=b.get("Việc cần làm để tiếp tục"), da_nop_den_dot=so(t.get("Đã nộp đến đợt")),
            nguon=f"Bàn giao, dòng {rb}; TĐ_Thanh toán, dòng {rt}; data/doi_lich/lich_khach.csv"))
        rg, g = gd[k]
        src = f"TK_Giao dịch, dòng {rg}"
        for loai, n, s, v in (("giu_cho", "Ngày giữ chỗ", "Số phiếu giữ chỗ", "Tiền giữ chỗ"),
                              ("dat_coc", "Ngày đặt cọc", "Số HĐ đặt cọc", "Tiền đặt cọc"),
                              ("hdmb", "Ngày ký HĐMB", "Số HĐMB", "Giá trị HĐMB")):
            hd_ = dict(ma_kh=k, loai=loai, so_hieu=g[s], ngay_ky=ngay(g[n]), gia_tri=so(g[v]), qua_moi_gioi=None,
                       dai_ly=None, moi_gioi=None, nguon=src)
            if loai == "hdmb":
                hd_.update(qua_moi_gioi=str(g.get("Qua môi giới?") or "").lower() == "có", dai_ly=g.get("Đại lý"),
                           moi_gioi=g.get("Môi giới"))
            R["hop_dong"].append(hd_)
        gia_hd = so(g["Giá trị HĐMB"])
        cot_dot = [h for h in t if h and re.match(r"^(Đợt \d|Bàn giao|Nhận GCN)\s*-", h)]
        da_nop = so(t.get("Đã nộp đến đợt")) or 0
        for i, h in enumerate(cot_dot, 1):
            tien = so(t[h])
            R["thanh_toan"].append(dict(ma_kh=k, dot=i, ten_dot=h.split(" - ")[0].strip(),
                                        ty_le=round(tien / gia_hd, 4) if tien and gia_hd else None, so_tien=tien,
                                        da_nop=i <= da_nop, han_thanh_toan=None, ngay_tra=None,
                                        lich_ap_dung=t.get("Lịch áp dụng"), nguon=f"TĐ_Thanh toán, dòng {rt}, cột {h}"))
        for i, (buoc, ten, tt_, dk, sg, gc, nguon) in enumerate((
                ("giu_cho", "Giữ chỗ", g["Ngày giữ chỗ"], None, g["Số phiếu giữ chỗ"], None, src),
                ("dat_coc", "Đặt cọc", g["Ngày đặt cọc"], None, g["Số HĐ đặt cọc"], None, src),
                ("ky_hdmb", "Ký hợp đồng mua bán", g["Ngày ký HĐMB"], None, g["Số HĐMB"], None, src),
                ("ban_giao", "Bàn giao", b.get("Ngày bàn giao"), b.get("Ngày dự kiến bàn giao"), None, None,
                 f"Bàn giao, dòng {rb}"),
                ("nop_ho_so_sang_ten", "Nộp hồ sơ sang tên (đăng ký biến động)", b.get("Ngày nộp hồ sơ sang tên"),
                 b.get("Ngày nộp hồ sơ dự kiến"), b.get("Số hồ sơ đăng ký biến động"), b.get("Ghi chú ngày nộp hồ sơ"),
                 f"Bàn giao, dòng {rb}"),
                ("nhan_gcn", "Nhận Giấy chứng nhận", b.get("Ngày nhận GCN"), b.get("Ngày nhận GCN dự kiến"),
                 b.get("Số GCN mới"), None, f"Bàn giao, dòng {rb}")), 1):
            R["moc_tien_do"].append(dict(ma_kh=k, thu_tu=i, buoc=buoc, ten_buoc=ten, ngay_thuc_te=ngay(tt_),
                                         ngay_du_kien=ngay(dk), so_giay=sg if ngay(tt_) else None, ghi_chu=gc,
                                         nguon=nguon))
        if str(g.get("Vay ngân hàng?") or "").strip().lower() == "có":
            tl = g.get("Tỷ lệ vay")
            R["khoan_vay"].append(dict(ma_kh=k, ngan_hang=g.get("Ngân hàng"),
                                       ty_le_vay=float(tl) if tl not in (None, "") else None,
                                       so_tien_vay=so(g.get("Số tiền vay")), nguon=src))
    ws = wb["TH_bo_sung"]
    for r in range(DONG_TD + 1, ws.max_row + 1):
        v = [ws.cell(r, j).value for j in range(1, 7)]
        if v[0] and v[3]:
            R["su_kien_bo_sung"].append(dict(ma_kh=v[0], tinh_huong=v[1], nhom_thong_tin=v[2], truong=v[3],
                                             gia_tri=None if v[4] is None else str(v[4]), ghi_chu=v[5],
                                             nguon=f"TH_bo_sung, dòng {r}"))
    ps = {x["duong_dan"]: x for x in csv.DictReader(open(os.path.join(ROOT, "data", "phat_sinh_tai_lieu.csv"),
                                                           encoding="utf-8-sig"))}
    for f in sorted(glob.glob(os.path.join(str(DATASET_DIR), "Mock Data", "KH*", "00_Quan_ly_ho_so", "metadata_KH*.json"))):
        thu_muc = os.path.basename(os.path.dirname(os.path.dirname(f)))
        d = json.load(open(long_path(f), encoding="utf-8"))
        for x in d.get("tai_lieu", []):
            dd = f"Mock Data/{thu_muc}/{x['file']}"
            p = ps.get(dd)
            R["tai_lieu"].append(dict(
                id=x["id"], ma_kh=d["ma_ho_so"], duong_dan=dd, giai_doan=x.get("stage"),
                dot=None if x.get("tranche") is None else str(x["tranche"]), loai_giay=x.get("loai_giay"),
                ngay_metadata=x.get("date"),
                ngay_giay=dt.datetime.strptime(p["ngay_giay"], "%d/%m/%Y").date() if p else None,
                da_phat_sinh=(p["da_phat_sinh"] == "co") if p else None, bat_buoc=x.get("required"),
                trang_thai=x.get("status"), sha256=x.get("sha256"),
                nguon=f"Mock Data/{thu_muc}/00_Quan_ly_ho_so/{os.path.basename(f)}"))
    from ingest.nap_bo_sung import danh_muc, dong_tai_lieu
    R["tai_lieu"] += [dong_tai_lieu(x) for x in danh_muc()]
    R["cau_hinh"] = [
        dict(khoa="ngay_chot_du_lieu", gia_tri=NGAY_CHOT_DU_LIEU,
             ghi_chu="\"Hôm nay\" của bộ dữ liệu mô phỏng: trạng thái, ngày thực tế/dự kiến tính tại ngày này"),
        dict(khoa="nguon_excel", gia_tri="dataset/Data/Du_lieu_mau_100_final.xlsx", ghi_chu=None),
        dict(khoa="thoi_gian_nap", gia_tri=dt.datetime.now().isoformat(timespec="seconds"), ghi_chu=None),
        dict(khoa="han_thanh_toan", gia_tri=NA, ghi_chu="Hạn và ngày trả từng đợt: làm sau (theo yêu cầu)")]
    from rag.cai_dat import MO_TA, lay
    R["cau_hinh"] += [dict(khoa="giao_dien_" + k, gia_tri=str(v), ghi_chu=MO_TA[k]) for k, v in lay().items()]
    return R


THU_TU = ["cau_hinh", "can_ho", "khach_hang", "tinh_trang", "hop_dong", "thanh_toan", "moc_tien_do", "khoan_vay",
          "su_kien_bo_sung", "tai_lieu"]


def main():
    import psycopg
    if not POSTGRES_URL:
        raise SystemExit("Chưa có POSTGRES_URL trong .env (xem .env.example).")
    R = doc_du_lieu()
    with psycopg.connect(POSTGRES_URL) as cn:
        cn.execute(open(os.path.join(ROOT, "db", "schema.sql"), encoding="utf-8").read())
        for t in THU_TU:
            rows = R[t]
            if not rows:
                continue
            cot = list(rows[0].keys())
            with cn.cursor() as cur:
                cur.executemany(f"INSERT INTO {t} ({', '.join(cot)}) VALUES ({', '.join(['%s'] * len(cot))})",
                                [[r[c] for c in cot] for r in rows])
            print(f"  {t}: {len(rows)} dòng")
        cn.execute(open(os.path.join(ROOT, "db", "trigger.sql"), encoding="utf-8").read())
    print("xong")


if __name__ == "__main__":
    main()
