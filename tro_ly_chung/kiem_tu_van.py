import sys
import tempfile
import time
from pathlib import Path

from dien_ho_so import cau_hinh, dien, khach_moi, mau_kho
from tro_ly_chung import goi_api
from tro_ly_chung.dieu_phoi import DieuPhoi

HOI = "hoi"
CAU = [
    ("Khách xem nhà xong thấy ổn, đang hỏi nếu muốn giữ căn này thì làm thế nào", {"dat_coc", "chon_can"}, "đặt cọc", ["dat_coc"]),
    ("Vợ chồng khách gật đầu rồi, chủ nhà bảo đưa trước 100 triệu cho chắc", {"dat_coc"}, "đưa trước 100 triệu", ["dat_coc", "phieu_thu"]),
    ("Hai bên hẹn thứ 6 ra phòng công chứng", {"ky_hd"}, "ông chứng", ["hdmb"]),
    ("Khách chuyển nốt tiền rồi, chủ nhà đưa chìa khóa", {"nhan_nha"}, "bàn giao", ["ban_giao"]),
    ("Chủ nhà sợ khách khác vào mua mất nên giục mình làm tin trước", {"dat_coc"}, "làm tin", ["dat_coc"]),
    ("Khách về bàn với gia đình rồi, cả nhà đều đồng ý căn này", {"chon_can"}, "", ["dat_coc"]),
    ("Khách bảo thôi không phải tìm thêm nữa, căn này đúng ý rồi", {"chon_can"}, "", ["dat_coc"]),
    ("Khách muốn chủ nhà gỡ tin rao xuống, sẵn sàng bỏ ra một khoản nhỏ trước", {"dat_coc"}, "", ["dat_coc"]),
    ("Công chứng viên hẹn 9 giờ sáng mai, hai bên mang đủ giấy tờ tới", {"ky_hd"}, "", ["hdmb"]),
    ("Mai hai bên gặp nhau làm giấy tờ mua bán chính thức", {"ky_hd"}, "", ["hdmb"]),
    ("Còn 500 triệu cuối cùng, khách hẹn thứ hai chuyển cho chủ nhà", {"thanh_toan"}, "", ["giao_nhan_tien"]),
    ("Ngân hàng báo tuần sau rót tiền cho bên bán", {"thanh_toan"}, "", ["giao_nhan_tien"]),
    ("Đến hạn đợt 2 rồi, khách đang chuẩn bị tiền", {"thanh_toan"}, "", ["giao_nhan_tien"]),
    ("Cuối tuần khách dọn đồ vào ở", {"nhan_nha"}, "", ["ban_giao"]),
    ("Chủ cũ dọn đi hết rồi, hẹn khách qua kiểm tra nhà và lấy chìa", {"nhan_nha"}, "", ["ban_giao"]),
    ("Giờ còn mỗi việc đổi tên trên sổ cho khách", {"nhan_nha"}, "", ["dang_ky_bien_dong"]),
    ("Khách nộp hồ sơ lên văn phòng đăng ký đất đai để đứng tên", {"nhan_nha"}, "", ["dang_ky_bien_dong"]),
    ("Khách chưa muốn cọc, còn phân vân", {None, "tim_nha", HOI}, "", []),
    ("Khách bảo để suy nghĩ thêm vài hôm", {None, "tim_nha", HOI}, "", []),
    ("Khách chê nhà hơi tối, muốn xem căn khác", {None, "tim_nha", HOI}, "", []),
    ("Hai bên chốt xong hết rồi, giờ chuẩn bị giấy tờ", {"dat_coc", "chon_can", "ky_hd", HOI}, "", []),
    ("Khách bận đi nước ngoài, nhờ em trai ký thay", {None, "tim_nha", "ky_hd", HOI}, "ủy quyền", []),
    ("Chủ nhà đang ở nước ngoài, con gái đứng ra ký thay", {None, "tim_nha", "ky_hd", HOI}, "ủy quyền", []),
    ("Khách tính vay ngân hàng khoảng 1 tỷ rưỡi", {None, "tim_nha", HOI}, "nhu cầu vay", []),
    ("Vợ khách không có mặt hôm ký giấy", {None, "tim_nha", "ky_hd", HOI}, "đồng ý của vợ/chồng", []),
    ("Hai bên thống nhất hủy cọc vì khách không vay được tiền", {None, "tim_nha", HOI}, "hấm dứt đặt cọc", []),
    ("Khách xoay chưa kịp tiền, muốn xin chủ nhà lùi hạn trả sang tháng sau", {"thanh_toan", None, "tim_nha", HOI}, "gia hạn", []),
    ("Khách nhận nhà thấy trần bị thấm, đòi chủ cũ sửa", {"nhan_nha", None, "tim_nha", HOI}, "sửa chữa", []),
    ("Nhà này của bố mẹ để lại cho ba anh em", {None, "tim_nha", HOI}, "di sản", []),
    ("Khách mua bằng tiền riêng, muốn chồng xác nhận đây là tài sản riêng", {None, "tim_nha", HOI}, "tài sản riêng", []),
    ("Bên mình thu hoa hồng môi giới 1 phần trăm khi hai bên ký xong", {None, "tim_nha", "ky_hd", HOI}, "môi giới", []),
    ("Ký hợp đồng rồi nhưng hai bên muốn đổi ngày giao nhà", {None, "tim_nha", "ky_hd", "nhan_nha", HOI}, "hụ lục", []),
    ("Soạn cho tôi hợp đồng ủy quyền", None, "", ["uy_quyen"]),
    ("Làm cho tôi một file word biên bản thỏa thuận hủy cọc", None, "", ["huy_coc"]),
    ("Viết giúp thư tư vấn gửi khách tóm tắt căn HN-051 và các rủi ro pháp lý", None, "", ["thu_tu_van"]),
    ("Soạn hợp đồng thuê nhà cho khách, 10 triệu một tháng", None, "", ["thue_nha"]),
    ("Làm đơn xin gia hạn thanh toán 500 triệu đến 15/02/2027", None, "", ["don_gia_han"]),
    ("Viết phụ lục sửa đổi hợp đồng, lùi ngày bàn giao nhà sang 20/03/2027", None, "", ["pl_sua_doi"]),
    ("Lập biên bản yêu cầu sửa chữa: trần phòng ngủ bị thấm, cửa sổ bếp hỏng khóa", None, "", ["yeu_cau_sua"]),
    ("Soạn biên bản xem nhà, khách đã xem sáng nay và muốn xem lại sổ gốc", None, "", ["dan_khach"]),
]
CAU_MOI = [
    ("Chị ấy mê cái sân thượng lắm, quyết lấy rồi", {"chon_can"}, "", ["dat_coc"]),
    ("Bên bán kêu gửi họ ít tiền thì họ mới ngưng cho người khác xem", {"dat_coc"}, "", ["dat_coc"]),
    ("Sáng mai cả hai nhà lên gặp công chứng để chốt giấy tờ", {"ky_hd"}, "", ["hdmb"]),
    ("Khách vừa bán được cái xe nên có đủ tiền giao nốt cho chủ nhà", {"thanh_toan"}, "", ["giao_nhan_tien"]),
    ("Hôm nay chủ nhà bàn giao điện nước, khách bắt đầu ở được rồi", {"nhan_nha"}, "", ["ban_giao"]),
    ("Anh ấy kêu đắt quá, để tính lại đã", {None, "tim_nha", HOI}, "", []),
    ("Bố khách lớn tuổi không đi lại được nên giao cho con trai làm hết giấy tờ", {None, "tim_nha", HOI}, "ủy quyền", []),
    ("Khách phải mượn ngân hàng một nửa số tiền", {None, "tim_nha", HOI}, "vay", []),
    ("Chủ nhà đổi ý không bán nữa, chịu trả lại tiền cọc", {None, "tim_nha", HOI}, "hấm dứt đặt cọc", []),
    ("Tháng này khách kẹt tiền, sợ không trả đúng hẹn được", {"thanh_toan", None, "tim_nha", HOI}, "gia hạn", []),
    ("Dọn vào mới biết ống nước bị rò", {"nhan_nha", None, "tim_nha", HOI}, "sửa chữa", []),
    ("Viết hộ tôi tờ đơn xin chủ nhà cho lùi ngày trả 200 triệu", None, "", ["don_gia_han"]),
    ("Làm giúp bản cam kết không khiếu nại về ranh giới đất", None, "", ["van_ban"]),
    ("Chuẩn bị cho khách hợp đồng thuê căn hộ 6 tháng", None, "", ["thue_nha"]),
]
CAU_LA = [
    ("Bà xã anh ấy ưng quá trời, bảo không xem thêm chỗ nào nữa", {"chon_can"}, "", ["dat_coc"]),
    ("Chủ nhà đồng ý cầm trước trăm triệu để giữ căn cho mình", {"dat_coc"}, "", ["dat_coc"]),
    ("Thứ sáu này hai bên ra phòng công chứng", {"ky_hd"}, "", ["hdmb"]),
    ("Ký tá xong xuôi, giờ khách chuyển nốt phần tiền còn lại", {"thanh_toan"}, "", ["giao_nhan_tien"]),
    ("Chiều nay khách lấy chìa khóa rồi dọn đồ vào", {"nhan_nha"}, "", ["ban_giao"]),
    ("Khách bảo cũng được nhưng còn muốn xem thêm vài chỗ", {None, "tim_nha", HOI}, "", []),
    ("Hôm ký khách kẹt lịch bay, định nhờ chị gái đứng ra làm", {None, "tim_nha", HOI}, "ủy quyền", []),
    ("Khách có sẵn một tỷ, còn lại trông vào ngân hàng", {None, "tim_nha", HOI}, "vay", []),
    ("Hai bên thống nhất thôi không mua bán nữa, tiền cọc trả lại một nửa", {None, "tim_nha", HOI}, "hấm dứt đặt cọc", []),
    ("Chị ấy mua bằng tiền bố mẹ cho riêng, không muốn chồng đứng tên chung", {None, "tim_nha", HOI}, "tài sản riêng", []),
    ("Nhà này do ông nội để lại cho ba anh em", {None, "tim_nha", HOI}, "thừa kế", []),
    ("Ở được một tuần thì tường bị nứt với cửa sổ kẹt", {"nhan_nha", None, "tim_nha", HOI}, "sửa chữa", []),
    ("Soạn cho tôi biên bản hai bên đồng ý hủy cọc, trả lại 50 triệu", None, "", ["huy_coc"]),
    ("Viết thư gửi khách tóm tắt mấy điểm cần lưu ý của căn này", None, "", ["thu_tu_van"]),
    ("Nhờ em làm tờ giấy cho chị gái khách đi ký thay", None, "", ["uy_quyen"]),
    ("Làm cho tôi giấy nhắc khách đóng 500 triệu còn thiếu trước ngày 10/01/2027", None, "", ["tb_nhac_tt"]),
]


def main(a):
    mo = a[a.index("--model") + 1] if "--model" in a else "qwen4"
    i, n = map(int, next((x for x in a if "/" in x), "1/1").split("/"))
    dien.RA = Path(tempfile.mkdtemp())
    luot = [0]

    def goi(tl, tn, model=None, **k):
        luot[0] += 1
        if "--tat" in a:
            raise goi_api.LoiModel("tắt model")
        return goi_api.chat(tl, tn, mo, **{**k, "so_lan": 2, "timeout": 45})
    dung = tong = 0
    with khach_moi.dung_thu():
        for stt, (cau, buoc, chu, giay) in enumerate(CAU_LA if "--la" in a else CAU_MOI if "--moi" in a else CAU):
            if stt % n != i - 1:
                continue
            d, p = DieuPhoi(goi=goi, luu=False), f"tv{stt}"
            d.gui("HN-051", p, "2026-12-24")
            t0, l0 = time.time(), luot[0]
            r = d.gui(cau, p, "2026-12-24")
            soan = [x["giay"] for y in r["phan"] for x in y["them"].get("phieu_soan") or []]
            ra = soan + [x["giay"] for y in r["phan"] for x in y["them"].get("mau") or []] + [k for k, v in mau_kho.CHUA_NOI.items() for y in r["phan"] for f in y["tep"] if v[0].lower() in Path(f).stem.replace("_", " ").lower()]
            hoi = bool(d.phien[p]["hoi_buoc"])
            sai = [f"bước {r['buoc']}, cần {buoc}"] if buoc and not (r["buoc"] in buoc or hoi and HOI in buoc) else []
            sai += [f"thiếu chữ “{chu}”"] if chu and chu.lower() not in r["tra_loi"].lower() else []
            sai += [f"giấy {ra}, cần {giay}"] if not set(giay) <= set(ra) or not giay and {"dat_coc", "hdmb", "ban_giao"} & set(ra) and buoc and not {"dat_coc", "ky_hd", "nhan_nha", "thanh_toan", "chon_can"} & buoc else []
            sai += [f"tự làm file khi chưa được bảo: {soan}"] if buoc and soan else []
            sai += [y["tra_loi"][:150] for y in r["phan"] if y["trang_thai"] == "loi"]
            tong, dung = tong + 1, dung + (not sai)
            print("HỎNG" if sai else "đạt ", f"{time.time() - t0:4.0f}s {luot[0] - l0} lượt", cau, "|", r["buoc"], "HỎI" if hoi else "", ra, "|", "; ".join(sai), flush=True)
    print(f"{dung}/{tong} câu đúng, {luot[0]} lượt gọi {mo}")
    raise SystemExit(dung < tong)


if __name__ == "__main__":
    cau_hinh.hom_nay = lambda: __import__("datetime").date(2026, 12, 24)
    main(sys.argv[1:])
