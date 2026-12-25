import os
import tempfile
from pathlib import Path

from dien_ho_so import dien, khach_moi, mau_kho, tinh_huong
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import LoiModel

CAU = [
    ("tôi có 1 khách hàng tên là Phạm Vũ Khánh mua 1 căn nhà ở Cầu Giấy với số tiền là 5 tỷ", "Phạm Vũ Khánh", True, "tim_nha"),
    ("Tôi có khách tên Nguyễn Hải Đăng muốn mua nhà ở Cầu Giấy tầm 5 tỷ", "Nguyễn Hải Đăng", True, "tim_nha"),
    ("có anh Trần Minh Quân cần tìm nhà Đống Đa dưới 7 tỷ", "Trần Minh Quân", True, "tim_nha"),
    ("khách hàng Lê Thị Mai muốn mua chung cư 2 phòng ngủ khoảng 4 tỷ", "Lê Thị Mai", True, "tim_nha"),
    ("mình có một khách tên Đỗ Văn Hùng, ngân sách 6 tỷ, thích Hoàng Mai", "Đỗ Văn Hùng", True, "tim_nha"),
    ("Khách mới Vũ Ngọc Anh, 0912000111, tìm nhà Hà Đông 3 tỷ", "Vũ Ngọc Anh", True, "tim_nha"),
    ("tôi có khách tên Bùi Thanh Tùng muốn mua căn nhà ở Tây Hồ giá 8 tỷ", "Bùi Thanh Tùng", True, "tim_nha"),
    ("có chị Hoàng Thu Hà muốn mua nhà ở Ba Đình với giá 10 tỷ", "Hoàng Thu Hà", True, "tim_nha"),
    ("Thêm khách Ngô Đức Long, cần mua nhà Thanh Xuân tầm 9 tỷ", "Ngô Đức Long", True, "tim_nha"),
    ("tôi đang có khách tên là Phan Thị Lan mua nhà Long Biên khoảng 5 tỷ rưỡi", "Phan Thị Lan", True, "tim_nha"),
    ("khách tên Đặng Quốc Bảo muốn mua đất ở Quốc Oai", "Đặng Quốc Bảo", True, "tim_nha"),
    ("tôi có 1 khách tên Mai Phương Thảo, tài chính 5 tỷ, muốn ở Cầu Giấy", "Mai Phương Thảo", True, "tim_nha"),
    ("tôi có khách tên Trịnh Công Minh muốn mua nhà", "Trịnh Công Minh", False, "tim_nha"),
    ("có khách mới tên Tạ Thị Yến", "Tạ Thị Yến", False, "tim_nha"),
    ("tìm nhà ở Cầu Giấy 5 tỷ", None, True, "tim_nha"),
    ("khách cần nhà Cầu Giấy tầm 5 tỷ", None, True, "tim_nha"),
    ("nhà mặt tiền ở Đống Đa", None, True, "tim_nha"),
    ("có khách muốn mua nhà 5 tỷ ở Cầu Giấy", None, True, "tim_nha"),
    ("tôi có khách tên Lý Gia Huy ưng căn HN-060, muốn đặt cọc", "Lý Gia Huy", True, "dat_coc"),
    ("cọc rồi đổi ý có mất tiền không?", None, False, None),
    ("mua nhà cần giấy tờ gì?", None, False, None),
    ("hợp đồng đặt cọc có phải công chứng không?", None, False, None),
    ("luật quy định đặt cọc thế nào", None, False, None),
    ("nếu khách bỏ cọc thì sao", None, False, None),
    ("chào em", None, False, None),
]


def main():
    dien.RA, hong = Path(tempfile.mkdtemp()), 0

    def tat(*_a, **_k):
        raise LoiModel("tắt model")
    for g in {g for b, _ in tinh_huong.BUOC_ML.values() for g, _ in b} | {g for x in tinh_huong.BANG.values() for g, _ in x[3]}:
        if not os.path.isfile(mau_kho._tep(g)):
            hong += 1
            print("HỎNG không có file trong kho:", g)
    with khach_moi.dung_thu():
        dp = DieuPhoi(goi=tat)
        for i, (cau, ten, can, buoc) in enumerate(CAU):
            r = dp.gui(cau, str(i), "2026-12-24")
            bds = [b["ma_bds"] for p in r["phan"] if p["tro_ly"] == "dat" for b in p["phieu"].get("bds") or []]
            mau = [x["giay"] for p in r["phan"] for x in p["them"].get("mau") or []]
            tao = [p["them"].get("khach_vua_tao") for p in r["phan"] if p["them"].get("khach_vua_tao")]
            sai = [f"khách: cần {ten}, ra {tao}"] if bool(ten) != bool(tao) or ten and f"– {ten} " not in r["tra_loi"] else []
            sai += [f"căn: {bds}"] if can != bool(bds) else []
            sai += [f"bước {r['buoc']}, cần {buoc}"] if r["buoc"] != buoc else []
            sai += ["thiếu dòng giai đoạn"] if buoc and "Giai đoạn: " not in r["tra_loi"] else []
            sai += [f"đề cử {mau}"] if bool(buoc) != bool(mau) else []
            sai += ["tự làm file"] if r["cho_duyet"] else []
            hong += bool(sai)
            print("HỎNG" if sai else "đạt ", cau, "|", bds[:3], mau, "|", "; ".join(sai), r["chon"][0])
        for i in range(1, 51):
            r = dp.gui(f"KH{i:03d} giờ cần giấy tờ gì?", f"k{i}", "2026-12-24")
            thieu = [x["giay"] for p in r["phan"] for x in p["them"].get("goi_y") or [] if not mau_kho.co(x["giay"]) or not os.path.isfile(mau_kho._tep(x["giay"]))]
            hong += bool(thieu)
            if thieu:
                print("HỎNG", f"KH{i:03d}", "giấy không có trong kho:", thieu)
    print("Tất cả đạt" if not hong else f"{hong} lỗi")
    raise SystemExit(bool(hong))


if __name__ == "__main__":
    main()
