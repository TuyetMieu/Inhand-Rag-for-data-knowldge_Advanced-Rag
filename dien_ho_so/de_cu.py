import datetime as dt
import os
import re
import sys

from dien_ho_so import cau_hinh
from dien_ho_so.danh_muc import doc

from db import truy_van as q
from tools.doi_chieu import plain

TEN_MOC = {"giu_cho": "Giữ chỗ", "dat_coc": "Đặt cọc", "ky_hdmb": "Ký hợp đồng mua bán", "thanh_toan": "Thanh toán theo tiến độ",
           "ban_giao": "Bàn giao", "nop_ho_so_sang_ten": "Nộp hồ sơ sang tên", "nhan_gcn": "Nhận Giấy chứng nhận"}
GIAI_DOAN = {"giu_cho": 1, "dat_coc": 1, "ky_hdmb": 2, "ban_giao": 4, "nop_ho_so_sang_ten": 5, "nhan_gcn": 5}
DOT_THEO_MOC = {"ban_giao": 4, "nhan_gcn": 5}
LOAI_NGUOI_MUA = {"ket_hon", "doc_than", "tai_san_rieng", "dong_so_huu", "doanh_nghiep"}

NGOAI_MAU = {
    "E4": "Hồ sơ sang tên bị trả: phải sửa tờ khai rồi khách ký lại; dùng lại mẫu đơn đăng ký biến động.",
    "E5": "Bên mua đã mất: cần văn bản khai nhận/thỏa thuận phân chia di sản có công chứng, Form Data không có mẫu này. "
          "Chưa điền giấy sang tên cho đến khi xác định được người thừa kế.",
}


def ho_so_khach(ma_kh, ngay=None):
    ngay = ngay or cau_hinh.hom_nay()
    from dien_ho_so import khach_moi
    kh = q._khach(ma_kh)
    if khach_moi.la_moi(ma_kh):
        k = q._q("SELECT * FROM khach_hang WHERE ma_kh = %s", ma_kh)[0]
        hn = {"Đã kết hôn": {"ket_hon"}, "Độc thân": {"doc_than"}}.get(k["tinh_trang_hon_nhan"], set())
        return {"ma_kh": ma_kh, "ho_ten": kh["ho_ten"], "ma_can": None, "canh_bao": None, "khach_moi": True, "ngay_tham_chieu": ngay.isoformat(), "ngay_chot_du_lieu": None, "tinh_trang_tai_ngay_chot": None,
                "moc": [{"thu_tu": 1, "buoc": "giu_cho", "ten_buoc": "Giữ chỗ", "trang_thai": "chưa thực hiện", "ngay_thuc_te": q.NA, "ngay_du_kien": None}]}, hn | ({"uy_quyen"} if k["co_uy_quyen"] else set())
    td, hd, vay = q.get_tien_do(ma_kh, ngay), q.get_hop_dong(ma_kh), q.get_khoan_vay(ma_kh)
    mua = hd["ben_mua"]
    dk = {"ket_hon" if mua["tinh_trang_hon_nhan"] == "Đã kết hôn" else "doc_than"}
    if vay["co_vay"]:
        dk.add("vay")
    if any(h["qua_moi_gioi"] for h in hd["hop_dong"]):
        dk.add("moi_gioi")
    if mua["co_uy_quyen"]:
        dk.add("uy_quyen")
    dk.add("chung_cu" if hd["can_ho"]["loai_can"] == "Chung cư" else "thap_tang")
    return td, dk


NHOM = (("bat_buoc", "Bắt buộc"), ("theo_truong_hop", "Theo trường hợp"), ("bo_sung", "Bổ sung"))
VE_TIEN = re.compile(r"chung tu nhan tien|ho so gia ban|hoa hong|tien dat coc|bang gia|thu tien|nhan tien|nghia vu (?:thanh toan|tai chinh)|nguon tien"
                     r"|tai khoan thanh toan|uu dai|nop ho so bao tri|nop thue")


def ve_tien(x):
    return x["moc"] == "thanh_toan" or "vay" in x["dieu_kien"] or bool(VE_TIEN.search(plain(x["duong_dan"].split("/", 1)[1])))


def theo_thu_tu(k):
    return [(n, x) for tien in (False, True) for n, _ in NHOM for x in k[n] if x["ve_tien"] == tien]


def _loc(moc_can, dk):
    ds = [{**x, "ve_tien": ve_tien(x)} for x in doc() if x["moc"] in moc_can and set(x["dieu_kien"]) <= dk]
    return sorted(ds, key=lambda x: (x["ve_tien"], moc_can.index(x["moc"]), not x["bat_buoc"], not x["dieu_kien"], x["id"]))


def _da_co(ma_kh, ngay):
    thu_muc, tep = {}, {}
    for r in q._q("SELECT giai_doan, dot, duong_dan FROM tai_lieu WHERE ma_kh = %s AND giai_doan > 0 "
                  "AND da_phat_sinh AND ngay_giay <= %s", ma_kh, ngay):
        p = r["duong_dan"].split("/")
        thu_muc.setdefault((r["giai_doan"], plain(p[-2])), []).append(r["duong_dan"])
        tep.setdefault((r["giai_doan"], plain(p[-2]), _ten(p[-1])), []).append(r["duong_dan"])
    return thu_muc, tep


def _ten(f):
    return plain(os.path.splitext(f)[0]).lstrip("0123456789-_. ").strip(" .")


def _gan_da_co(ds, ma_kh, ngay):
    thu_muc, tep = _da_co(ma_kh, ngay)
    for x in ds:
        p = x["duong_dan"].split("/")
        k = (x["giai_doan"], plain(p[-2]))
        x["da_co"] = [] if x["moc"] == "thanh_toan" else (
            tep.get((*k, _ten(p[-1])), []) if x["nhieu_mau_cung_thu_muc"] else thu_muc.get(k, []))
    return ds


def _chia(ds):
    dung = [x for x in ds if not x["canh_bao"]]
    return {"bat_buoc": [x for x in dung if x["bat_buoc"]],
            "theo_truong_hop": [x for x in dung if not x["bat_buoc"] and x["dieu_kien"]],
            "bo_sung": [x for x in dung if not x["bat_buoc"] and not x["dieu_kien"]],
            "can_xem_lai_mau": [x for x in ds if x["canh_bao"]]}


def de_cu(ma_kh, ngay=None, them=()):
    td, dk = ho_so_khach(ma_kh, ngay)
    if td.get("khach_moi"):
        k = de_cu_khach_moi("giu_cho", (dk - LOAI_NGUOI_MUA if set(them) & LOAI_NGUOI_MUA else dk) | set(them))
        _gan_da_co([x for n in ("bat_buoc", "theo_truong_hop", "bo_sung", "can_xem_lai_mau") for x in k[n]], ma_kh, dt.date.fromisoformat(td["ngay_tham_chieu"]))
        return {**k, "ma_kh": ma_kh, "ho_ten": td["ho_ten"], "ngay_tham_chieu": td["ngay_tham_chieu"], "ngay_du_kien": None, "luu_y": ["Khách mới, chưa có căn và hợp đồng trong dữ liệu."]}
    ma, tt = td["ma_kh"], td["tinh_trang_tai_ngay_chot"]
    ref, chot = td["ngay_tham_chieu"], td["ngay_chot_du_lieu"]
    them = set(them)
    if them & LOAI_NGUOI_MUA:
        dk = (dk - LOAI_NGUOI_MUA) | (them & LOAI_NGUOI_MUA)
    dk |= them
    luu_y = [td["canh_bao"]] if td["canh_bao"] else []
    tiep = next((m for m in td["moc"] if m["trang_thai"] != "đã xong"), None)
    kq = {"ma_kh": ma, "ho_ten": td["ho_ten"], "ngay_tham_chieu": ref, "dieu_kien": sorted(dk), "luu_y": luu_y,
          "tam_dung": False}
    if tiep is None:
        return {**kq, "moc": None, "ten_moc": "Đã hoàn tất", "giai_doan": None, "dot": None, **_chia([])}

    moc, dot = tiep["buoc"], None
    can = [moc]
    if moc in DOT_THEO_MOC:
        dot = DOT_THEO_MOC[moc]
        if ref == chot:
            dot = (tt["da_nop_den_dot"] or 0) + 1
            if dot > DOT_THEO_MOC[moc]:
                dot = None
        else:
            luu_y.append("CSDL không có ngày nộp từng đợt nên số đợt chỉ suy theo mốc, chưa chắc chắn.")
        if dot:
            can.insert(0, "thanh_toan")
    if ref == chot:
        if tt["ly_do_vuong"]:
            luu_y.append("Đang vướng: " + tt["ly_do_vuong"])
        nhom = q._q("SELECT nhom FROM tinh_trang WHERE ma_kh = %s", ma)[0]["nhom"]
        if nhom == "E1":
            dk.add("tra_cham")
        if nhom in NGOAI_MAU:
            luu_y.append(NGOAI_MAU[nhom])
        kq["tam_dung"] = nhom == "E5"
    kq["dieu_kien"] = sorted(dk)
    ds = _gan_da_co(_loc(can, dk), ma, dt.date.fromisoformat(ref))
    return {**kq, "moc": moc, "ten_moc": TEN_MOC[moc], "giai_doan": GIAI_DOAN[moc], "dot": dot,
            "ngay_du_kien": tiep["ngay_du_kien"], "han_nop": tiep.get("han_nop"), **_chia(ds)}


def de_cu_khach_moi(moc="giu_cho", dieu_kien=()):
    if moc not in GIAI_DOAN:
        raise ValueError(f"Mốc không hợp lệ: {moc!r} (dùng {', '.join(GIAI_DOAN)})")
    ds = [{**x, "da_co": []} for x in _loc([moc], set(dieu_kien))]
    return {"ma_kh": None, "ho_ten": None, "moc": moc, "ten_moc": TEN_MOC[moc], "giai_doan": GIAI_DOAN[moc], "dot": None,
            "dieu_kien": sorted(dieu_kien), "luu_y": [], "tam_dung": False, **_chia(ds)}


def in_ra(k):
    print(f"{k['ma_kh'] or 'Khách mới'} – {k['ho_ten'] or ''} | mốc tiếp theo: {k['ten_moc']}"
          + (f" (đợt {k['dot']})" if k["dot"] else "") + f" | điều kiện: {', '.join(k['dieu_kien'])}")
    if k["tam_dung"]:
        print("  TẠM DỪNG: chưa được điền giấy cho khách này")
    for s in k["luu_y"]:
        print("  Lưu ý:", s)
    for nhom, ten in [("bat_buoc", "BẮT BUỘC"), ("theo_truong_hop", "THEO TRƯỜNG HỢP"), ("bo_sung", "BỔ SUNG"),
                      ("can_xem_lai_mau", "MẪU CẦN XEM LẠI (không đề cử)")]:
        if k[nhom]:
            print(f"  {ten}")
        for x in k[nhom]:
            print(f"    [{'đã có' if x['da_co'] else 'cần làm'}] {x['id']} {x['ten']}"
                  + (f" (điền được: {x['ma_ban_do']})" if x["ma_ban_do"] and not x["khoa_dien"] else " (KHÓA ĐIỀN: mẫu cần pháp chế sửa)" if x["khoa_dien"]
                     else "" if x["dien_duoc"] else " (mẫu không có chỗ trống)") + (f" – {x['canh_bao']}" if x["canh_bao"] else ""))


if __name__ == "__main__":
    in_ra(de_cu(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
