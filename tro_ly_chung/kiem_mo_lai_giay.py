import json
import tempfile
from pathlib import Path

from dien_ho_so import cau_hinh, dien, so_giay, tro_ly_ho_so
from dien_ho_so import khach_moi as K
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import LoiModel

NGAY, SO, HONG = "2026-12-25", [0], []


def ok(ten, dung, them=""):
    SO[0] += 1
    if not dung:
        HONG.append(ten)
        print("HỎNG", ten, str(them)[:500])


def tat_model(*a, **k):
    raise LoiModel("tắt model")


def tat_app():
    tro_ly_ho_so._LUI[0] = None
    tro_ly_ho_so._PHIEN.clear()


def chu_giay(phieu):
    return {p["giay"]: [x["chu"] for x in dien.dung(p)[1].dong()] for p in phieu}


class Cuoc:
    def __init__(self, ten, luu=False):
        self.ten, self.luu, self.d = ten, luu, DieuPhoi(goi=tat_model, luu=luu)

    def nhan(self, *tin, **k):
        for t in tin:
            r = self.d.gui(t, self.ten, NGAY, **k)
        return r

    def giay(self):
        return self.d.ban_nhap(self.ten)[0]

    def dong_mo(self):
        d = json.loads(json.dumps(self.d.xuat_phien(self.ten), ensure_ascii=False, default=str))
        tat_app()
        self.d = DieuPhoi(goi=tat_model, luu=self.luu)
        self.d.nap_phien(self.ten, d)
        return d


def giong_het(ten, c):
    truoc, chu = c.giay(), chu_giay(c.giay())
    c.dong_mo()
    sau = c.giay()
    ok(f"{ten}: mở lại giống hệt", truoc and [p["ma_xac_nhan"] for p in truoc] == [p["ma_xac_nhan"] for p in sau] and chu == chu_giay(sau), (len(truoc), len(sau)))
    f = [dien.xuat(p, p["ma_xac_nhan"], dien.RA / "nhap", nhap=True) for p in sau]
    ok(f"{ten}: dựng lại được file Word", f and all(Path(x).stat().st_size > 5000 for x in f))


def chua_co_khach():
    c = Cuoc("a")
    c.nhan("chọn căn HN-023", "soạn hợp đồng đặt cọc", "đặt cọc 200 triệu")
    giong_het("chưa có khách", c)
    c.nhan("sửa dòng 2 điều 7 thành hai bên giữ đúng lời hứa")
    giong_het("đã sửa một dòng", c)
    r = c.nhan("câu đó in đậm lên")
    ok("mở lại vẫn hiểu “câu đó”", "in đậm" in r["tra_loi"] and "giữ đúng lời hứa" in r["tra_loi"], r["tra_loi"])
    c.dong_mo()
    c.nhan("hoàn tác")
    r = c.nhan("hoàn tác")
    ok("mở lại rồi hoàn tác được", "đã hoàn tác" in r["tra_loi"] and not any("lời hứa" in x for x in chu_giay(c.giay())["dat_coc"]), r["tra_loi"])
    c.nhan("sửa điều 7 thành hai bên cùng cam kết giữ lời")
    c.dong_mo()
    r = c.nhan("đúng")
    ok("đang hỏi dở mà đóng app: mở lại trả lời tiếp được", any("cùng cam kết giữ lời" in x.lower() for x in chu_giay(c.giay())["dat_coc"]) and r["cho_duyet"], r["tra_loi"])
    c.nhan("hoàn tác")
    c.dong_mo()
    c.nhan("giá chốt 5 tỷ")
    ok("mở lại rồi điền thêm giá, tiền cọc cũ còn", {"dc.tien": "200.000.000", "hd.gia": "5.000.000.000"}.items() <= {m["khoa"]: m["gia_tri"] for m in c.giay()[0]["muc"]}.items(), [m for m in c.giay()[0]["muc"] if m["khoa"] in ("dc.tien", "hd.gia")])
    c.dong_mo()
    r = c.nhan("đồng ý")
    tep = [t for p in r["phan"] for t in p["tep"]]
    ok("mở lại rồi đồng ý: lưu file Word", tep and Path(tep[0]).exists() and not r["cho_duyet"], r["tra_loi"])
    d = c.dong_mo()
    ok("đã lưu xong: không còn bản nháp", d["nhap_giay"] is None and not c.giay())


def nhieu_giay():
    c = Cuoc("b")
    c.nhan("chọn căn HN-023", "soạn hợp đồng đặt cọc", "thêm phiếu thu vào", "sửa dòng 1 điều 7 thành chỉ sửa giấy cọc", giay_xem="dat_coc")
    ok("có nhiều giấy cùng lúc", len(c.giay()) >= 2, len(c.giay()))
    giong_het("nhiều giấy", c)


def da_huy():
    c = Cuoc("c")
    c.nhan("chọn căn HN-023", "soạn hợp đồng đặt cọc", "hủy")
    c.dong_mo()
    ok("đã hủy: mở lại không hiện bản nháp", not c.giay() and not c.d.phien["c"]["cho_duyet"])
    r = c.nhan("đồng ý")
    ok("đã hủy: đồng ý không sinh file", not [t for p in r["phan"] for t in p["tep"]], r["tra_loi"])


def co_khach():
    c = Cuoc("d", True)
    ma = K.ma_ke()
    c.nhan("có khách mới tên Trần Văn Bình, 0912345678, muốn mua nhà tầm 7 tỷ ở Cầu Giấy", "khách ưng căn HN-060", "soạn đi")
    giong_het("có khách", c)
    giay = c.giay()[0]["giay"]
    n = len(so_giay.cac_ban(ma, giay, "HN-060"))
    c.nhan("đặt cọc 300 triệu")
    ok("sửa tiếp sau khi mở lại: sổ thêm một bản", len(so_giay.cac_ban(ma, giay, "HN-060")) == n + 1, (n, len(so_giay.cac_ban(ma, giay, "HN-060"))))
    c.dong_mo()
    c.nhan("đồng ý")
    ok("lưu sau khi mở lại: sổ ghi đã lưu", so_giay.cac_ban(ma, giay, "HN-060")[0]["trang_thai"] == "da_luu", so_giay.cac_ban(ma, giay, "HN-060")[0]["trang_thai"])


def nhieu_cuoc():
    a, b = Cuoc("e"), Cuoc("f")
    b.d = a.d
    a.nhan("chọn căn HN-023", "soạn hợp đồng đặt cọc", "sửa dòng 1 điều 7 thành của cuộc a")
    b.nhan("chọn căn HN-051", "soạn giấy giao nhận tiền")
    da, db = (json.loads(json.dumps(x.d.xuat_phien(x.ten), default=str)) for x in (a, b))
    tat_app()
    d = DieuPhoi(goi=tat_model)
    d.nap_phien("f", db)
    d.nap_phien("e", da)
    ok("hai cuộc: mỗi cuộc giữ giấy riêng", [p["giay"] for p in d.ban_nhap("e")[0]] == ["dat_coc"] and [p["giay"] for p in d.ban_nhap("f")[0]] == ["giao_nhan_tien"])


def ban_cu():
    c = Cuoc("g")
    c.nhan("chọn căn HN-023")
    d = c.d.xuat_phien("g")
    d.pop("nhap_giay")
    tat_app()
    c.d = DieuPhoi(goi=tat_model)
    c.d.nap_phien("g", d)
    ok("cuộc cũ chưa có phần này: mở bình thường", c.giay() == [] and c.d.phien["g"]["can"]["ma_bds"] == "HN-023")


def main():
    tam = Path(tempfile.mkdtemp())
    cau_hinh.KHO_TAI_LIEU, dien.RA = tam / "kho", tam / "ra"
    cau_hinh.KHO_TAI_LIEU.mkdir()
    with K.dung_thu():
        for f in (chua_co_khach, nhieu_giay, da_huy, co_khach, nhieu_cuoc, ban_cu):
            f()
    print(f"{SO[0] - len(HONG)}/{SO[0]} đạt")
    raise SystemExit(bool(HONG))


if __name__ == "__main__":
    main()
