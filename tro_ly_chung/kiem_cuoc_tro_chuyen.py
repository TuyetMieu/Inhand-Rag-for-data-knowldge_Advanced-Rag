import sys
import tempfile
from pathlib import Path

from dien_ho_so import cau_hinh, dien, mau_kho
from dien_ho_so import khach_moi as K
from tro_ly_chung.dieu_phoi import DieuPhoi, ho_so_chinh
from tro_ly_chung.goi_api import LoiModel

CUOC = {
    "từ tìm nhà tới nhận nhà": [
        ("có khách mới tên Trần Văn Bình, 0912345678, muốn mua nhà tầm 7 tỷ ở Cầu Giấy", dict(co=["ho_so", "dat"], buoc="tim_nha", chu="Đã tạo khách mới")),
        ("căn thứ 1 thì sao", dict(co=["dat"], chu="HN-060", dau=["khong_so"])),
        ("khách ưng căn này", dict(buoc="chon_can", can="HN-060", co=["ho_so"], chu="Hợp đồng đặt cọc", mau=["dat_coc", "phieu_thu"], cho_duyet=False)),
        ("soạn đi", dict(cho_duyet=True, nhap=["dat_coc", "phieu_thu"])),
        ("mai đi đặt cọc 300 triệu", dict(buoc="dat_coc", dau=["dat_coc"], chu="4,1%")),
        ("chủ nhà tên Lê Văn Cũ, CCCD 001080000999, địa chỉ 5 phố Huế, Hà Nội", dict(co=["ho_so"], chu="Lê Văn Cũ", nhap=["dat_coc", "phieu_thu"], o={"ban.dai_dien": "Lê Văn Cũ", "dc.tien": "300.000.000", "hd.gia": "7.400.000.000"})),
        ("CCCD của khách là 001080000777", dict(co=["ho_so"], chu="KHxxx", o={"mua.cccd": "001080000777"})),
        ("soạn đi", dict(cho_duyet=True)),
        ("đồng ý", dict(cho_duyet=False, tep=2)),
        ("tuần sau ký hợp đồng công chứng", dict(buoc="ky_hd", mau=["hdmb"], cho_duyet=False, co=["ho_so"], dau=["ky_hd"], chu="cần xử lý xong trước khi đi tiếp")),
        ("soạn đi", dict(nhap=["hdmb"], o={"ban.dai_dien": "Lê Văn Cũ", "dc.tien": "300.000.000", "dc.ngay": "24/12/2026"})),
        ("trả nốt tiền còn lại rồi nhận nhà", dict(buoc="nhan_nha", co=["ho_so"], dau=["sang_ten"], mau=["ban_giao", "dang_ky_bien_dong"], nhap=[])),
        ("soạn đi", dict(nhap=["hdmb", "ban_giao", "dang_ky_bien_dong"])),
    ],
    "căn vi bằng, chủ đòi cọc": [
        ("Tìm nhà dưới 3 tỷ ở Tây Hồ", dict(co=["dat"], dau=["vi_bang"], mau=["phieu_thong_tin"], cho_duyet=False)),
        ("ưng căn HN-051 rồi", dict(buoc="chon_can", can="HN-051", co=["dat", "ho_so"])),
        ("chủ nhà đòi đặt cọc 500 triệu, không có sổ, chỉ viết giấy tay", dict(buoc="dat_coc", dau=["khong_so", "giay_tay"], dau_tien="luat", chu="18,5%")),
        ("ok chốt, giờ làm gì tiếp", dict(co=["ho_so"], can="HN-051", chu="vi bằng")),
        ("bước tiếp theo là gì", dict(buoc="ky_hd", co=["ho_so"])),
    ],
    "không nhắc lại điều đã nhắc": [
        ("sổ đang thế chấp ngân hàng", dict(dau=["the_chap"])),
        ("chủ nhà nói lại là sổ đang thế chấp ngân hàng", dict(khong_dau=["the_chap"])),
    ],
    "mua căn dự án, soạn giấy": [
        ("có 1 khách mới", dict(co=["ho_so"], chu="họ tên")),
        ("Lê Thu Hà", dict(co=["ho_so"], chu="Đã tạo khách mới")),
        ("khách muốn mua căn dự án, sắp đặt cọc", dict(buoc="dat_coc", co=["ho_so"], dau=["dat_coc"], mau=["dat_coc", "phieu_thu", "da_nhan_coc"], cho_duyet=False)),
        ("soạn đi", dict(cho_duyet=True, khong=["luat"], nhap=["dat_coc", "phieu_thu", "da_nhan_coc"])),
        ("tìm nhà dưới 7 tỷ ở Hà Đông", dict(co=["dat"], khong=["ho_so"], cho_duyet=True)),
        ("đồng ý", dict(co=["ho_so"], cho_duyet=False, chu="Đã tạo", tep=3)),
        ("thanh toán đợt 1", dict(buoc="thanh_toan", mau=["thong_bao_thanh_toan"])),
        ("soạn đi", dict(nhap=["thong_bao_thanh_toan"], o={"tb.dot": "1"})),
    ],
    "trùng tên vẫn đi tiếp": [
        ("có khách mới tên Trần Văn Bình, 0912345678, tìm nhà tầm 7 tỷ ở Cầu Giấy", dict(chu="có thể khách này đã có")),
        ("ưng căn 1", dict(buoc="chon_can", can="HN-060", mau=["dat_coc", "phieu_thu"])),
        ("soạn đi", dict(nhap=["dat_coc", "phieu_thu"])),
        ("đặt cọc 300 triệu", dict(buoc="dat_coc", o={"dc.tien": "300.000.000"})),
        ("dùng KHxxx", dict(nhap=["dat_coc", "phieu_thu"], o={"mua.ho_ten": "Trần Văn Bình", "dc.tien": "300.000.000"})),
        ("trả đợt 1 500 triệu", dict(buoc="thanh_toan", mau=["giao_nhan_tien"])),
        ("soạn giấy giao nhận tiền", dict(o={"tra.tien": "500.000.000"})),
    ],
    "khách có mã sẵn": [
        ("KH022 mai đặt cọc", dict(buoc="dat_coc", can=None, mau=["dat_coc", "phieu_thu", "da_nhan_coc"], cho_duyet=False)),
        ("soạn đi", dict(nhap=["dat_coc", "phieu_thu", "da_nhan_coc"])),
        ("đồng ý", dict(cho_duyet=False, tep=3)),
        ("KH008 sắp ký hợp đồng", dict(buoc="ky_hd", mau=["hdmb", "pl_san_pham", "pl_gia_ban", "pl_tien_do"])),
        ("soạn đi", dict(nhap=["hdmb", "pl_san_pham", "pl_gia_ban", "pl_tien_do"])),
        ("KH008 đang tới bước nào rồi", dict(chu="Đang ở mốc")),
        ("KH008 thanh toán đợt 2", dict(buoc="thanh_toan")),
        ("soạn đi", dict(o={"tb.tien": "7.179.543.420"})),
        ("KH022 chuẩn bị nhận nhà", dict(buoc="nhan_nha", mau=["ban_giao", "dang_ky_bien_dong"])),
        ("soạn đi", dict(nhap=["ban_giao", "dang_ky_bien_dong"])),
        ("KH999 đặt cọc", dict(chu="Không có khách KH999")),
    ],
    "chọn căn chưa rõ": [
        ("tìm chung cư 2 ngủ dưới 4 tỷ", dict(co=["dat"])),
        ("chốt căn đó đi", dict(chu="Bạn chọn căn nào", khong=["ho_so"])),
        ("chọn căn số 2", dict(buoc="chon_can", can="VSC-17", co=["dat", "ho_so"])),
    ],
    "luật im lặng khi không cần": [
        ("tìm nhà 4 tầng ở Hoàng Mai dưới 6 tỷ", dict(co=["dat"], khong_muc="canh_bao")),
        ("cảm ơn em nhé", dict(khong=["luat", "dat", "ho_so"])),
        ("KH008 đang tới bước nào rồi", dict(co=["ho_so"], khong=["luat"])),
        ("KH022 giờ cần giấy tờ gì?", dict(co=["ho_so"], khong=["luat", "dat"])),
    ],
    "tìm sát điều kiện": [
        ("nhà tầm 6 tỷ ở Đống Đa", dict(co=["dat"], chu="16,7%")),
        ("tìm căn tương tự HN-017", dict(co=["dat"], chu="So với HN-017")),
    ],
    "một câu đủ ba việc": [
        ("tôi có 1 khách hàng tên là Phạm Vũ Khánh mua 1 căn nhà ở Cầu Giấy với số tiền là 5 tỷ", dict(co=["ho_so", "dat"], buoc="tim_nha", cho_duyet=False, mau=["phieu_thong_tin"], cac_chu=[" – Phạm Vũ Khánh và lưu vào cơ sở dữ liệu", "HN-060", "HN-017", "HN-025", "Giai đoạn: Tìm nhà", "Phiếu thông tin khách hàng"])),
        ("soạn đi", dict(cho_duyet=True, nhap=["phieu_thong_tin"], o={"mua.ho_ten": "Phạm Vũ Khánh"})),
        ("mai dẫn khách đi xem căn HN-060", dict(buoc="xem_nha", can="HN-060", mau=["phieu_tu_van", "dan_khach"])),
        ("khách ưng HN-060, muốn giữ căn", dict(buoc="chon_can", can="HN-060", mau=["dat_coc", "phieu_thu"], khong=["dat"])),
        ("khách còn phân vân", dict(buoc="chon_can", khong=["dat", "luat", "ho_so"])),
        ("nhà mặt tiền ở Đống Đa", dict(co=["dat"])),
    ],
    "ví dụ đã duyệt": [
        ("Khách ưng HN-060, muốn giữ căn", dict(buoc="chon_can", can="HN-060", co=["dat", "ho_so"], mau=["dat_coc", "phieu_thu"], chu="Giai đoạn: Đặt cọc")),
        ("Khách chê đắt, muốn căn rẻ hơn", dict(buoc="tim_nha", can=None, co=["dat"], mau=[], chu="Giai đoạn: Tìm nhà")),
        ("Khách bận, nhờ em trai ký thay", dict(buoc="tim_nha", khong=["dat"], mau=["uy_quyen"])),
        ("Khách đã mua 1 căn ở Cầu Giấy", dict(khong=["dat", "ho_so"], chu="Khách đang ở bước nào")),
    ],
    "đổi ý giữa chừng": [
        ("Tìm nhà dưới 3 tỷ ở Tây Hồ", dict(co=["dat"])),
        ("chốt căn HN-051", dict(buoc="chon_can", can="HN-051")),
        ("soạn đi", dict(cho_duyet=True)),
        ("thôi không mua căn đó nữa, tìm nhà dưới 7 tỷ ở Hà Đông", dict(co=["dat"], can=None, cho_duyet=False, chu="Đã bỏ bản nháp", buoc="tim_nha")),
    ],
    "nói vòng mà quy tắc nhận được": [
        ("nhà này của ông nội để lại, chưa chia", dict(dau=["dong_so_huu"], dau_tien="luat")),
        ("người bán là cháu của chủ nhà", dict(dau=["uy_quyen"])),
        ("tôi muốn bỏ cọc", dict(dau=["mat_coc"], co=["ho_so"], chu="chấm dứt đặt cọc")),
    ],
}


def main():
    tam = Path(tempfile.mkdtemp())
    cau_hinh.KHO_TAI_LIEU, dien.RA = tam / "kho", tam / "ra"
    cau_hinh.KHO_TAI_LIEU.mkdir()

    def tat(*_a, **_k):
        raise LoiModel("tắt model")
    hong = tong = 0
    with K.dung_thu():
        moi = K.ma_ke()
        for ten, ds in CUOC.items():
            d = DieuPhoi(goi=tat)
            for tin, y in ds:
                tin, y = tin.replace("KHxxx", moi), {k: v.replace("KHxxx", moi) if isinstance(v, str) else [x.replace("KHxxx", moi) for x in v] if k == "cac_chu" else v for k, v in y.items()}
                r = d.gui(tin, ten, "2026-12-24")
                luat = [p for p in r["phan"] if p["tro_ly"] == "luat"]
                tl, dau = [p["tro_ly"] for p in r["phan"]], [m for p in luat for m in p["them"].get("dau_hieu", [])]
                sai = [f"{k}: cần {y[k]}, ra {r[k2]}" for k, k2 in (("buoc", "buoc"), ("can", "can"), ("cho_duyet", "cho_duyet")) if k in y and r[k2] != y[k]]
                sai += [f"thiếu trợ lý {t}" for t in y.get("co", []) if t not in tl] + [f"thừa trợ lý {t}" for t in y.get("khong", []) if t in tl]
                sai += [f"sót dấu hiệu {m}" for m in y.get("dau", []) if m not in dau] + [f"nhắc lại {m}" for m in y.get("khong_dau", []) if m in dau]
                sai += ["thiếu chữ " + y["chu"]] if "chu" in y and y["chu"] not in r["tra_loi"] else []
                sai += [f"thiếu chữ {c}" for c in y.get("cac_chu", []) if c not in r["tra_loi"]]
                hs = (ho_so_chinh(r["phan"]) or {"them": {}})["them"]
                mau = [x["giay"] for p in r["phan"] for x in p["them"].get("mau") or []]
                sai += [f"đề cử: cần {y['mau']}, ra {mau}"] if "mau" in y and (mau[:len(y["mau"])] != y["mau"] or not y["mau"] and mau) else []
                sai += [f"mẫu không có thật: {x['ten']}" for p in r["phan"] for x in p["them"].get("mau") or [] if not Path(mau_kho._tep(x["giay"])).is_file()]
                muc = {m["khoa"]: m["gia_tri"] for x in hs.get("phieu_soan", []) for m in x["muc"]}
                ra = [x["giay"] for x in hs.get("phieu_soan", [])]
                sai += [f"nháp: cần {y['nhap']}, ra {ra}"] if "nhap" in y and ra != y["nhap"] else []
                sai += [f"ô {k}: cần {v}, ra {muc.get(k)}" for k, v in y.get("o", {}).items() if muc.get(k) != v]
                tep = [f for p in r["phan"] for f in p["tep"]]
                sai += [f"cần {y['tep']} file, ra {len(tep)}"] if "tep" in y and len([f for f in tep if Path(f).exists()]) != y["tep"] else []
                sai += ["luật phải đứng đầu"] if y.get("dau_tien") and tl[:1] != [y["dau_tien"]] else []
                sai += ["cảnh báo thừa"] if "khong_muc" in y and any(p["them"].get("muc") == y["khong_muc"] for p in luat) else []
                sai += [f"{p['tro_ly']} lỗi: {p['tra_loi'][:120]}" for p in r["phan"] if p["trang_thai"] == "loi"]
                tong, hong = tong + 1, hong + bool(sai)
                if sai or "-v" in sys.argv:
                    print("HỎNG" if sai else "đạt ", f"[{ten}] {tin}", "|", "; ".join(sai), "|", r["chon"], r["buoc"], r["can"], dau)
    print(f"{tong - hong}/{tong} câu đúng, {len(CUOC)} cuộc trò chuyện")
    raise SystemExit(bool(hong))


if __name__ == "__main__":
    main()
