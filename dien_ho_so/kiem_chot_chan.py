import datetime as dt
import tempfile
from pathlib import Path

from dien_ho_so import dien, kiem_dien
from dien_ho_so.dien import KhongDien, soan, xuat
from dien_ho_so.doc_tin_nhan import chuan_hoa

HN = dt.date(2026, 12, 22)


def doc(tin, **f):
    return chuan_hoa({"y_dinh": "dien_giay", "truong": f}, tin, HN)


def tt(p, k):
    return next((x["trang_thai"] for x in p["muc"] if x["khoa"] == k), None)


def bi_chan(fn):
    try:
        fn()
    except KhongDien:
        return True
    return False


def main():
    kq = []
    tm = Path(tempfile.mkdtemp())
    s = lambda giay, kh, tin, dat=None, **f: soan(giay, kh, tin, dat, HN, doc(tin, **f))
    t = "KH001 cccd 001080000999, số 0900000999, địa chỉ 5 phố Thử"
    p = s("phieu_thong_tin", "KH001", t, ma_kh="KH001", cccd="001080000999", sdt="0900000999", dia_chi="5 phố Thử")
    kq += [("CCCD khác bản che -> phải hỏi", tt(p, "mua.cccd") == "hoi_lai"), ("SĐT khác bản che -> phải hỏi", tt(p, "mua.sdt") == "hoi_lai"),
           ("địa chỉ mới -> điền", tt(p, "mua.dia_chi") == "co"), ("còn chỗ hỏi -> không cho xuất", bi_chan(lambda: xuat(p, p["ma_xac_nhan"], tm))),
           ("giá trị chưa chắc không nằm trong ô sẽ ghi", not any("001080000999" in o[3] for o in p["o"]))]
    p2 = s("phieu_thong_tin", "KH001", t, {"mua.cccd": "001080000486", "mua.sdt": "0900000851"}, ma_kh="KH001", cccd="001080000999", sdt="0900000999", dia_chi="5 phố Thử")
    f = xuat(p2, p2["ma_xac_nhan"], tm)
    kq += [("người dùng trả lời -> xuất được", f.exists()), ("mã đổi khi giá trị đổi", p["ma_xac_nhan"] != p2["ma_xac_nhan"]), ("file đúng nội dung", kiem_dien.kiem(p2, f) == []),
           ("mã sai -> không xuất", bi_chan(lambda: xuat(p2, "ABCDEF", tm)))]
    p2["o"][0][3] = "sửa lén"
    kq.append(("sửa phiếu sau khi xác nhận -> không xuất", bi_chan(lambda: xuat(p2, p2["ma_xac_nhan"], tm))))
    t = "KH001 cọc 50 triệu, lập phiếu thu"
    p = s("phieu_thu", "KH001", t, ma_kh="KH001", so_tien=50000000)
    kq.append(("tiền khác CSDL -> phải hỏi", tt(p, "dc.tien") == "hoi_lai" and tt(p, "dc.tien_chu") != "hoi_lai"))
    kq.append(("tiền bằng chữ không được ghi khi số tiền còn phải hỏi", not any(o[2] == "dc.tien_chu" for o in p["o"])))
    kq.append(("tin nhắn của khách khác -> chặn", bi_chan(lambda: s("giu_cho", "KH002", "KH001 giữ chỗ", ma_kh="KH001"))))
    kq += [("khách tạm dừng", bi_chan(lambda: soan("dang_ky_bien_dong", "KH029", hom_nay=dt.date(2028, 6, 30))))]
    t = "Khách mới Lưu Thị Bịa, sinh 04/09/1991, sđt 0900000123, mai ký giữ chỗ 100tr căn AB1-02"
    p = s("giu_cho", None, t, ho_ten="Lưu Thị Bịa", ngay_sinh="4/9/91", sdt="0900000123", so_tien=100000000, ma_can="AB1-02")
    f = xuat(p, p["ma_xac_nhan"], tm)
    c = " ".join(dien.docx.Document(f).tables[1].cell(0, 1).text.split())
    kq += [("khách mới điền được từ tin nhắn", kiem_dien.kiem(p, f) == [] and "Lưu Thị Bịa" in c), ("ngày mai được tính", any(o[3] == "23" for o in p["o"]))]
    p = soan("thong_bao_thanh_toan", "KH001", dat={"tb.dot": "7"})
    kq.append(("đợt không có trong lịch -> phải hỏi", tt(p, "tb.dot") == "hoi_lai"))
    p = soan("hdmb", "KH001")
    f = xuat(p, p["ma_xac_nhan"], tm)
    d = dien.docx.Document(f)
    q = list(d.element.body.iter(dien.W + "p"))
    for n, cu, moi in [(18, "Nguyễn", "Trần"), (100, "Bên", "Ben")]:
        s0 = dien._nut(q[n])[1]
        if cu in s0:
            a = s0.index(cu)
            dien._thay(q[n], a, a + len(cu), moi)
    d.save(f)
    kq.append(("bộ kiểm bắt được lỗi gài", len(kiem_dien.kiem(p, f)) >= 1))
    for x in tm.rglob("*.docx"):
        x.unlink()
    for ten, ok in kq:
        print("đạt " if ok else "HỎNG", ten)
    raise SystemExit(0 if all(ok for _, ok in kq) else 1)


if __name__ == "__main__":
    main()
