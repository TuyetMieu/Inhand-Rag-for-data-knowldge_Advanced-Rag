import datetime as dt
import tempfile
from pathlib import Path

from dien_ho_so import cau_hinh, dien, khach_moi, kiem_dien, tinh_huong, tu_soan as S
from dien_ho_so import tro_ly_ho_so as H
from dien_ho_so.dien import soan, xuat
from tro_ly_chung.dieu_phoi import doc_buoc, trich_buoc
from tro_ly_chung.goi_api import LoiModel

NAY = dt.date(2026, 12, 24)
CAN = {"ma_bds": "HN-051", "tieu_de": "Nhà Đống Đa", "dia_chi": "12 Ngõ Thử, Đống Đa, Hà Nội", "loai": "nhà riêng", "dien_tich_m2": 40, "gia_vnd": 2_700_000_000, "gia_tu_vnd": None, "gia_den_vnd": None, "phap_ly": None, "canh_bao": []}
HONG, GUI = [], []


def ok(ten, dung, them=""):
    print("đạt " if dung else "HỎNG", ten, "" if dung else them)
    HONG.extend([] if dung else [ten])


def gia(d):
    def goi(tl, tn, model=None, **k):
        GUI.append("\n".join(x["content"] for x in tn))
        if d is None:
            raise LoiModel("tắt model")
        return {"chu": "", "json": d, "model": "gia"}
    return goi


def main():
    dien.RA = Path(tempfile.mkdtemp())
    cau, luat = "cọc 300 triệu, trả lại 80 triệu trước 05/01/2027", "Điều 328. Đặt cọc"
    for chu, dat in (("Bên A trả lại cho Bên B 80 triệu đồng trước ngày 05/01/2027.", True), ("Bên A trả lại {huy.tra} đồng.", True), ("Theo Điều 328, hai bên xử lý tiền cọc.", True), ("Bên A chịu phạt 8% giá trị.", False),
                     ("Bên A trả thêm 500 triệu đồng.", False), ("Theo Điều 999 của luật, hợp đồng vô hiệu.", False), ("Bên A là {ban.ten_la_hoac}.", False), ("Bên A là [tên bên A] và ký tên.", False), ("Bên A báo trước ba mươi ngày cho Bên B.", False),
                     ("Căn cứ Nghị định 99/2099/NĐ-CP, hai bên thỏa thuận.", False)):
        ok(f"đoạn: {chu[:44]}", bool(S.kiem_doan(chu, cau, luat)[0]) == dat, S.kiem_doan(chu, cau, luat))
    ok("ủy quyền: không cho thêm quyền nhận tiền", S._them_quyen("uy_quyen_mua", 1, "Bên B được nhận tiền mua nhà.", "nhờ em trai ký thay") and not S._them_quyen("uy_quyen_mua", 1, "Bên B được nhận tiền cọc.", "cho em trai ký và nhận tiền"))
    ok("ô đọc từ lời: chỉ nhận giá trị có thật", S.kiem_o({"huy.tra": "80000000", "huy.han": "05/01/2027", "dc.tien": "999000000", "uq.ho_ten": "Người Lạ"}, {"huy.tra", "huy.han", "dc.tien", "uq.ho_ten"}, cau, NAY) == {"huy.tra": "80000000", "huy.han": "05/01/2027"})

    for g in S.KHUNG:
        for kh, ml in ((None, None), ("KH008", None), ("KH022", {"can": CAN, "giu": {"ban.dai_dien": ("Lê Văn Cũ", "Bạn nhắn")}})):
            p = soan(g, kh, hom_nay=NAY, mua_lai=ml)
            f = xuat(p, p["ma_xac_nhan"], dien.RA)
            loi = kiem_dien.kiem(p, f)
            ok(f"{g} {kh} {'mua lại' if ml else ''}", not loi, loi[:3])
    ok("kho luật có đủ điều làm căn cứ", all(len(S.can_cu(g, "2026-12-24")) == len(k["can"]) for g, k in S.KHUNG.items()))

    with khach_moi.dung_thu():
        ma = khach_moi.tao({"ho_ten": "Trần Văn Thử", "cccd": "001085011111", "sdt": "0912345678"}, NAY)

        def h(tin, phien, goi=None, **k):
            return H.tra_loi({"tin": tin, "phien": phien, "hom_nay": "2026-12-24", "phieu": {"ma_kh": ma, "bds": [CAN]}, **k}, goi)
        d = {"muc": [{"so": 2, "doan": ["Lý do chấm dứt: bên bán đổi ý, không bán nữa."]}, {"so": 3, "doan": ["Bên A trả lại cho Bên B {huy.tra} đồng, chậm nhất ngày {huy.han}.", "Bên A trả thêm 700 triệu đồng."]}], "o": {"dc.tien": "300000000", "huy.tra": "80000000", "huy.han": "05/01/2027"}}
        r = h("Làm biên bản hủy cọc, cọc 300 triệu, trả lại 80 triệu trước 05/01/2027, bên bán đổi ý", "a", gia(d))
        p = r["them"]["phieu_soan"][0]
        gt = {m["khoa"]: m["gia_tri"] for m in p["muc"]}
        ok("hủy cọc: soạn được, số tiền và ngày đúng", p["giay"] == "huy_coc" and gt["huy.tra"] == "80.000.000" and gt["huy.han"] == "05/01/2027" and gt["dc.tien"] == "300.000.000", gt)
        ok("  đoạn có số lạ bị bỏ", "700" not in str(p["than"]) and "Đã bỏ 1 đoạn" in r["tra_loi"])
        ok("  cảnh báo trả lại ít hơn tiền cọc", any("220.000.000" in x for x in r["canh_bao"]), r["canh_bao"])
        ok("  tên, CCCD, điện thoại khách không gửi cho model", not any(x in "".join(GUI) for x in ("Trần Văn Thử", "001085011111", "0912345678")))
        r = h("bỏ mục 4", "a", gia(None))
        ok("bỏ mục 4: không cần model", len(r["them"]["phieu_soan"][0]["than"]["muc"]) == 4 and r["them"]["cho_duyet"], r["tra_loi"])
        r = h("sửa mục 2 đoạn 1 thành Lý do: hai bên không thống nhất được ngày bàn giao.", "a", gia(None))
        ok("sửa nguyên văn một đoạn", r["them"]["phieu_soan"][0]["than"]["muc"][1] == {"ten": "Lý do chấm dứt", "doan": ["Lý do: hai bên không thống nhất được ngày bàn giao."], "nguon": "Bạn sửa"}, r["tra_loi"])
        n = len(GUI)
        r = h("thêm điều khoản hai bên giữ kín nội dung thỏa thuận", "a", gia({"muc": [{"so": 5, "ten": "Bảo mật", "doan": ["Hai bên giữ kín nội dung thỏa thuận này."]}]}))
        ok("thêm điều khoản bằng chat", r["them"]["phieu_soan"][0]["than"]["muc"][-1]["ten"] == "Bảo mật", r["tra_loi"])
        ok("  đoạn người dùng tự gõ không gửi lên model", "ngày bàn giao" not in "".join(GUI[n:]))
        r = h("thêm điều khoản phạt", "a", gia({"muc": [{"so": 6, "ten": "Phạt", "doan": ["Bên vi phạm chịu phạt 8% giá trị."]}]}))
        ok("điều khoản có số tự nghĩ ra: không thêm, nói lý do", len(r["them"]["phieu_soan"][0]["than"]["muc"]) == 5 and "Chưa sửa được" in r["tra_loi"], r["tra_loi"])
        r = h("đồng ý", "a", gia(None))
        ok("đồng ý: có file Word", len(r["tep"]) == 1 and Path(r["tep"][0]).exists(), r["tra_loi"])
        r = h("soạn giấy ủy quyền", "d", gia(None))
        ok("ủy quyền: lấy mẫu trong kho, không tự soạn", [x["giay"] for x in r["them"]["phieu_soan"]] == ["uy_quyen"] and "theo dàn ý" not in r["tra_loi"], r["tra_loi"])
        r = h("soạn hợp đồng thuê nhà", "b", gia(None))
        ok("kho không có mẫu thì nói rõ", "Kho không có mẫu" in r["tra_loi"], r["tra_loi"])
        ok("model lỗi: vẫn có giấy từ câu mẫu và nói rõ", r["them"]["phieu_soan"] and "câu mẫu soạn sẵn" in r["tra_loi"], r["tra_loi"])
        ok("làm sổ đỏ: từ chối, nói nơi cấp", h("làm giúp tôi cái sổ đỏ", "c", gia(None))["trang_thai"] == "khong_co")

    for tin, can in (("soạn hợp đồng ủy quyền", ["uy_quyen"]), ("làm giấy ủy quyền cho chủ nhà bán nhà", ["uq_ban"]), ("soạn hợp đồng thuê nhà", ["thue_nha"]), ("viết thư tư vấn cho khách", ["thu_tu_van"]), ("làm phụ lục sửa đổi hợp đồng", ["pl_sua_doi"]),
                     ("soạn đơn xin gia hạn thanh toán", ["don_gia_han"]), ("viết thông báo nhắc thanh toán", ["tb_nhac_tt"]), ("làm văn bản đồng ý của vợ", ["dong_y_vc"]), ("làm biên bản bàn giao chìa khóa", ["bg_thiet_bi"]), ("soạn thông báo bàn giao nhà", ["tb_nhan_nha"]),
                     ("soạn hợp đồng môi giới", ["moi_gioi"]), ("lập biên bản yêu cầu sửa chữa", ["yeu_cau_sua"]), ("soạn biên bản xem nhà", ["dan_khach"]), ("soạn hợp đồng đặt cọc", []), ("cho tôi giấy ủy quyền của KH008", []), ("hợp đồng thuê nhà cần công chứng không", []),
                     ("thủ tục làm sổ đỏ thế nào", []), ("làm sổ hồng giúp tôi", None), ("thêm khách mới CCCD 001080000999", []), ("tìm nhà cho thuê ở Cầu Giấy", [])):
        ok(f"tên giấy: {tin}", H.giay_moi(tin) == can, H.giay_moi(tin))

    for tin, can in (("Vợ chồng khách gật đầu rồi, chủ nhà bảo đưa trước 100 triệu cho chắc", "dat_coc"), ("Hai bên hẹn thứ 6 ra phòng công chứng", "ky_hd"), ("Khách chuyển nốt tiền rồi, chủ nhà đưa chìa khóa", "nhan_nha"), ("ngân hàng báo mai giải ngân", "thanh_toan"),
                     ("khách xem xong thấy ổn", "chon_can"), ("khách chưa đưa trước đồng nào", None), ("khách chưa nhận chìa khóa", None), ("tìm nhà cho khách ở quận Ba Đình", None), ("ký hợp đồng đặt cọc 200 triệu", "dat_coc")):
        ok(f"bước: {tin}", doc_buoc(tin) == can, doc_buoc(tin))
    ok("nêu đúng chữ làm căn cứ", trich_buoc("Chủ nhà bảo đưa trước 100 triệu cho chắc", "dat_coc") == "đưa trước 100 triệu", trich_buoc("Chủ nhà bảo đưa trước 100 triệu cho chắc", "dat_coc"))
    for tin, can in (("Khách bận đi nước ngoài, nhờ em trai ký thay", ["ky_thay_mua"]), ("chủ nhà ở nước ngoài nên con gái ký thay", ["ky_thay_ban"]), ("khách định vay ngân hàng 2 tỷ", ["vay"]), ("khách không vay", []), ("vợ khách không có mặt để ký", ["vo_chong"]),
                     ("hai bên muốn hủy cọc", ["huy_coc"]), ("khách chưa xoay kịp tiền đợt 2", ["tra_cham"]), ("nhận nhà thì thấy thấm trần", ["loi_nha"]), ("tìm nhà thuê", []), ("mua nhà ở Đống Đa", [])):
        ok(f"tình huống: {tin}", list(tinh_huong.xet(tin)) == can, tinh_huong.xet(tin))
    print("Tất cả đạt" if not HONG else f"{len(HONG)} lỗi: {HONG}")
    raise SystemExit(bool(HONG))


if __name__ == "__main__":
    cau_hinh.hom_nay = lambda: NAY
    main()
