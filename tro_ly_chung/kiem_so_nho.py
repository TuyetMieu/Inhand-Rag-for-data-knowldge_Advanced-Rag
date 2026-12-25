import json
import sys
import tempfile
import uuid
from pathlib import Path

import dien_ho_so.tro_ly_ho_so
from dien_ho_so import dien, khach_moi
from tro_ly_chung import so_nho
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import LoiModel

dien.RA = Path(tempfile.mkdtemp())

DAT, SAI = [], []


def dung(ten, dk, them=""):
    (DAT if dk else SAI).append(ten)
    print("  đạt " if dk else "  SAI ", ten, "" if dk else str(them)[:700])


def tat(*a, **k):
    raise LoiModel("model tắt")


CAN = [{"ma_bds": "HN-017", "tieu_de": "Nhà trung tâm Cầu Giấy 30m²", "dia_chi": "Trung tâm Cầu Giấy", "dien_tich_m2": 30.0, "gia_vnd": 7500000000},
       {"ma_bds": "HN-035", "tieu_de": "Nhà phân lô Dương Quảng Hàm – Cầu Giấy", "dia_chi": "Khu phân lô Dương Quảng Hàm, Cầu Giấy", "dien_tich_m2": 47.0, "gia_vnd": 20000000000},
       {"ma_bds": "HN-060", "tieu_de": "Nhà gần đường 381 Nguyễn Khang – Công viên Cầu Giấy – Đường Láng", "dia_chi": "Khu vực Nguyễn Khang / Đường Láng (Cầu Giấy)", "dien_tich_m2": 50.0, "gia_vnd": 7400000000},
       {"ma_bds": "HN-011", "tieu_de": "Phân lô Phạm Tuấn Tài – Cầu Giấy", "dia_chi": "Khu phân lô Phạm Tuấn Tài, Cầu Giấy", "dien_tich_m2": None, "gia_vnd": None},
       {"ma_bds": "HN-065", "tieu_de": "Nhà mặt phố Trung Kính Đôi – Cầu Giấy", "dia_chi": "Trung Kính Đôi (Cầu Giấy)", "dien_tich_m2": 81.0, "gia_vnd": None}]


class Cuoc:
    def __init__(self, dau=True):
        self.d, self.id = DieuPhoi(goi=tat), uuid.uuid4().hex
        if dau:
            self.d.nap_phien(self.id, {"phieu": {"bds": json.loads(json.dumps(CAN))}, "buoc": "tim_nha", "cau": [], "da_xem": {}})

    def __call__(self, *cau, **k):
        for t in cau:
            r = self.d.gui(t, phien=self.id, hom_nay="2026-12-25", **k)
        return r

    def bam(self, giay="dat_coc"):
        return self(f"Soạn {giay}", soan_buoc={"giay": [giay]})


def o(r):
    return {m["khoa"]: str(m["gia_tri"]) for p in r["phan"] for f in p["them"].get("phieu_soan") or [] for m in f["muc"] if m["gia_tri"]}


def ten_can():
    print("Nhận ra căn theo lời người dùng")
    for t, tl, can in (("nhà trung tâm cầu giấy", False, ["HN-017"]), ("Nhà trung tâm cầu giấy 30m2 thì có dính tới tranh chấp gì không?", False, ["HN-017"]), ("căn Dương Quảng Hàm", False, ["HN-035"]),
                       ("căn phân lô", False, ["HN-035", "HN-011"]), ("căn phân lô 47m2", False, ["HN-035"]), ("nhà ở Cầu Giấy", False, []), ("căn 7,4 tỷ", False, ["HN-060"]), ("2", True, ["HN-035"]), ("2", False, []),
                       ("căn thứ ba", False, ["HN-060"]), ("hn 65", False, ["HN-065"]), ("khách có 5 tỷ thì vay thêm bao nhiêu", False, []), ("trung kính đôi nhé", False, ["HN-065"]), ("căn 9 tỷ", False, [])):
        r = so_nho.tim_can(t, CAN, tl)
        dung(f"“{t}”" + (" (đang trả lời)" if tl else "") + f" → {can or 'không rõ'}", r == can, r)


def soan():
    print("Soạn giấy từ điều đã nhắn")
    c = Cuoc()
    r = c("Nhà trung tâm cầu giấy 30m2 thì có dính tới tranh chấp gì không?", "khách ưng và muốn đặt cọc")
    dung("“khách ưng, đặt cọc” hiểu là căn vừa bàn", r["can"] == "HN-017", r["can"])
    r = c.bam()
    dung("bấm tên giấy: soạn luôn, không hỏi căn", r["can"] == "HN-017" and "Lấy từ cuộc trò chuyện" in r["tra_loi"] and "sp.dia_chi" in o(r), r["tra_loi"])
    dung("giá rao không bị nói là giá chốt", "giá chốt" not in r["tra_loi"], r["tra_loi"])

    c = Cuoc()
    r = c("khách thích căn Dương Quảng Hàm", "chủ nhà tên Lê Văn Hải, CCCD 001085012345", "cọc 300 triệu, giá chốt 19,2 tỷ", "soạn hợp đồng đặt cọc")
    v = o(r)
    dung("gõ “soạn hợp đồng đặt cọc” ra bản nháp đúng căn", r["cho_duyet"] and r["can"] == "HN-035", r["tra_loi"])
    dung("đủ giá chốt, tiền cọc, chủ nhà", (v.get("hd.gia"), v.get("dc.tien"), v.get("ban.dai_dien"), v.get("ban.dd_cccd")) == ("19.200.000.000", "300.000.000", "Lê Văn Hải", "001085012345"), v)

    c = Cuoc()
    r = c("khách chốt căn HN-060 giá 7,2 tỷ", "chủ nhà tên Trần Thị Mai", "khách đặt cọc 200 triệu", "thôi chốt lại giá 7,1 tỷ", "nếu cọc 500 triệu rồi khách đổi ý thì sao?", "giá chốt 6 tỷ có được không?")
    r = c.bam()
    v = o(r)
    dung("nói sau thay nói trước; câu hỏi và câu “nếu” không tính", (v.get("hd.gia"), v.get("dc.tien")) == ("7.100.000.000", "200.000.000"), (v.get("hd.gia"), v.get("dc.tien")))
    c("đồng ý")
    r = c("mai ký hợp đồng công chứng")
    r = c.bam("hdmb")
    v = o(r)
    dung("sang bước ký vẫn nhớ giá và chủ nhà", (v.get("hd.gia"), v.get("ban.dai_dien")) == ("7.100.000.000", "Trần Thị Mai"), v)


def hoi_lai():
    print("Chưa rõ căn thì hỏi, trả lời xong soạn tiếp")
    c = Cuoc()
    r = c.bam()
    dung("chưa nói căn nào: đưa danh sách để chọn", "1. HN-017" in r["tra_loi"] and not r["cho_duyet"], r["tra_loi"])
    r = c("nhà trung tâm cầu giấy")
    dung("trả lời bằng tên căn: soạn tiếp luôn", r["can"] == "HN-017" and r["cho_duyet"], r["tra_loi"])
    c = Cuoc()
    c.bam()
    r = c("căn phân lô")
    dung("tên khớp hai căn: chỉ hỏi trong hai căn đó", "HN-035" in r["tra_loi"] and "HN-011" in r["tra_loi"] and "HN-017" not in r["tra_loi"], r["tra_loi"])
    r = c("2")
    dung("chọn số trong danh sách rút gọn", r["can"] == "HN-011" and r["cho_duyet"], (r["can"], r["tra_loi"]))
    c = Cuoc()
    c("căn trung tâm cầu giấy sổ thế nào?", "còn căn Trung Kính Đôi thì sao?")
    r = c.bam()
    dung("đã hỏi xem hai căn: không tự đoán", not r["cho_duyet"] and "HN-017" in r["tra_loi"] and "HN-065" in r["tra_loi"], r["tra_loi"])
    c = Cuoc()
    c.bam()
    r = c("đặt cọc rồi hủy thì sao?")
    dung("đang chờ căn mà hỏi chuyện khác: không ép soạn", not r["cho_duyet"], r["tra_loi"])
    c = Cuoc()
    r = c.bam("phieu_tu_van")
    dung("giấy không cần căn thì không hỏi", "Bạn muốn soạn giấy cho căn nào" not in r["tra_loi"], r["tra_loi"])


def doi_can():
    print("Đổi căn, và không lẫn người")
    c = Cuoc()
    c("khách chốt căn HN-017 giá 7,2 tỷ", "chủ nhà tên Lê Văn Hải", "khách đặt cọc 300 triệu", "khách đổi sang chốt căn HN-060")
    r = c.bam()
    v = o(r)
    dung("giá, cọc, chủ của căn cũ không sang căn mới", r["can"] == "HN-060" and "dc.tien" not in v and "ban.dai_dien" not in v and v.get("hd.gia") != "7.200.000.000", (r["can"], v))
    c = Cuoc()
    r = c("tôi có khách tên là Đỗ Thử Nghiệm đang muốn mua 1 căn nhà ở Cầu Giấy có số tiền từ 5 tỷ trở lên")
    ma = r["phieu"].get("ma_kh")
    dung("tạo khách trong schema tạm", bool(ma) and khach_moi._DUONG[0] is not None, r["tra_loi"])
    r = c("chủ nhà tên Lê Văn Hải, CCCD 001085012345")
    dung("CCCD chủ nhà không ghi vào khách mua", not khach_moi.day_du(ma).get("cccd"), khach_moi.day_du(ma))
    dung("chưa rõ căn: báo đã nhớ và hỏi căn", "ghi nhớ" in r["tra_loi"], r["tra_loi"])
    c("khách ưng căn HN-017, muốn đặt cọc")
    v = o(c.bam())
    dung("ngân sách 5 tỷ không thành giá chốt", v.get("hd.gia") == "7.500.000.000", v.get("hd.gia"))
    dung("chủ nhà nói trước khi chọn căn vẫn được điền", v.get("ban.dai_dien") == "Lê Văn Hải", v)


def mo_lai():
    print("Mở lại cuộc trò chuyện")
    c = Cuoc()
    c("khách chốt căn HN-060 giá 7,2 tỷ", "chủ nhà tên Trần Thị Mai")
    nho, m = json.loads(json.dumps(c.d.xuat_phien(c.id), default=str)), Cuoc(False)
    m.d.nap_phien(m.id, nho)
    v = o(m.bam())
    dung("tắt app mở lại vẫn nhớ", (v.get("hd.gia"), v.get("ban.dai_dien")) == ("7.200.000.000", "Trần Thị Mai"), v)
    m = Cuoc(False)
    m.d.nap_phien(m.id, {"phieu": {"bds": CAN}, "buoc": "dat_coc"}, ["muốn mua nhà ở Cầu Giấy từ 5 tỷ", "Nhà trung tâm cầu giấy 30m2 thì có dính tới tranh chấp gì không?", "khách ưng và muốn đặt cọc", "Soạn Hợp đồng đặt cọc"], "2026-12-25")
    r = m.bam()
    dung("cuộc trò chuyện cũ (như trong ảnh) đọc lại được", r["can"] == "HN-017" and r["cho_duyet"], r["tra_loi"])


if __name__ == "__main__":
    ten_can()
    with khach_moi.dung_thu():
        for f in (soan, hoi_lai, doi_can, mo_lai):
            f()
    print(f"\n{len(DAT)}/{len(DAT) + len(SAI)} đạt")
    sys.exit(bool(SAI))
