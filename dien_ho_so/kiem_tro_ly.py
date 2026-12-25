import datetime as dt
import json
import tempfile
from pathlib import Path

from dien_ho_so import dien, tro_ly
from dien_ho_so.ban_do import chu_doan
from dien_ho_so.doc_tin_nhan import LoiModel

TL = {}


def goi(tin, _):
    if tin not in TL:
        raise LoiModel("hết lượt (giả lập)")
    y, f = TL[tin]
    return json.dumps({"y_dinh": y, "truong": f}, ensure_ascii=False)


def m(tin, y, **f):
    TL[tin] = (y, f)
    return tin


def chu(f):
    return "\n".join(chu_doan(p) for p in dien.docx.Document(f).element.body.iter(dien.W + "p"))


def main():
    dien.RA = Path(tempfile.mkdtemp())
    app, kq = tro_ly.dung(goi), []
    ok = lambda ten, d: kq.append((ten, bool(d)))
    CHOT = dt.date(2028, 6, 30)
    nay = [CHOT]
    g = lambda tin, phien: tro_ly.gui(app, tin, phien, hom_nay=nay[0])

    r = g(m("KH022 giờ cần giấy tờ gì?", "de_cu", ma_kh="KH022"), "a")
    ok("đề cử đúng giai đoạn", "Nộp hồ sơ sang tên" in r["tra_loi"] and "Đơn đăng ký biến động" in r["tra_loi"])
    ok("  hỏi xong chỉ đề cử, chưa làm file", not r["cho_duyet"] and not r["phieu"] and "dang_ky_bien_dong" in [x["giay"] for x in r["goi_y"]])
    r = g(m("điền giúp tôi luôn", "dien_giay"), "a")
    ok("lượt sau nhớ khách, tự chọn giấy của giai đoạn", r["cho_duyet"] and "KH022_dang_ky_bien_dong" in r["tra_loi"])
    r = g("đồng ý", "a")
    ok("đồng ý thì xuất file", len(r["tep"]) == 1 and "Đặng Trà Hà" in chu(r["tep"][0]) and not r["cho_duyet"])
    ok("đồng ý lần hai không xuất lại", not g("đồng ý", "a")["tep"])
    r = g(m("KH048 cần làm giấy gì", "de_cu", ma_kh="KH048"), "a")
    ok("đổi khách", "KH048" in r["tra_loi"] and "KH022" not in r["tra_loi"])

    r = g(m("lập hợp đồng mua bán cho KH001", "dien_giay", ma_kh="KH001", giay="hdmb"), "b")
    ok("hồ sơ lấp ô thiếu", r["cho_duyet"] and "Số CCCD" not in r["tra_loi"])
    r = g("dia_diem = Hà Nội\nhd.so_ban = 04", "b")
    ok("bổ sung khi đang chờ duyệt", r["cho_duyet"] and "Nơi lập giấy" not in r["tra_loi"])
    r = g("hd.gia = abc", "b")
    ok("giá trị sai bị từ chối, giá trị đã nhập còn nguyên", "chưa đúng" in r["tra_loi"] and not r["tep"] and r["cho_duyet"])
    r = g("đồng ý", "b")
    c = chu(r["tep"][0]) if r["tep"] else ""
    ok("hợp đồng có CCCD, địa chỉ từ hồ sơ và nơi lập vừa nhập", "001091763486" in c and "Trần Duy Hưng" in c and "tại Hà Nội" in " ".join(c.split()))

    r = g(m("KH001 đổi địa chỉ thành 5 phố Thử, sinh 01/01/1990, lập phiếu thu", "dien_giay", ma_kh="KH001", dia_chi="5 phố Thử", ngay_sinh="01/01/1990", giay="phieu_thu"), "c")
    ok("ngày sinh khác hồ sơ thì hỏi, địa chỉ mới thì chỉ lưu ý", "PHẢI XÁC NHẬN Ngày sinh" in r["tra_loi"] and "PHẢI XÁC NHẬN Địa chỉ" not in r["tra_loi"])
    r = g("ok", "c")
    ok("còn mục phải xác nhận thì không xuất", not r["tep"] and "Còn chỗ phải xác nhận" in r["tra_loi"])
    g(m("nhắn thêm: điện thoại không đổi", "dien_giay"), "c")
    r = g("đồng ý", "c")
    ok("nhắn tin khác không làm mất mục phải xác nhận", not r["tep"])
    g("nhắn thêm: điện thoại không đổi", "c")
    g("mua.ngay_sinh = 14/03/1991", "c")
    r = g("đồng ý", "c")
    c = chu(r["tep"][0]) if r["tep"] else ""
    ok("trả lời xong thì xuất, dùng địa chỉ mới", "14/03/1991" in c and "5 phố Thử" in c)

    g(m("Khách mới Lưu Thị Bịa, sđt 0900000123, giữ chỗ 100 triệu căn AB1-02, làm thỏa thuận giữ chỗ", "dien_giay", ho_ten="Lưu Thị Bịa", sdt="0900000123", so_tien=100000000, ma_can="AB1-02", giay="giu_cho"), "d")
    r = g(m("sinh ngày 04/09/1991, địa chỉ 7 phố Bịa", "dien_giay", ngay_sinh="04/09/1991", dia_chi="7 phố Bịa"), "d")
    ok("khách mới: cộng dồn thông tin qua hai tin", r["cho_duyet"])
    r = g("đồng ý", "d")
    c = chu(r["tep"][0]) if r["tep"] else ""
    ok("  file có đủ thông tin của hai tin", all(x in c for x in ("Lưu Thị Bịa", "7 phố Bịa", "100.000.000", "Một trăm triệu đồng")))
    r = g(m("giờ làm phiếu thu cọc", "dien_giay", giay="phieu_thu"), "d")
    ok("sang giấy khác: không mang tiền giữ chỗ sang tiền cọc", r["cho_duyet"] and "[dc.tien]" in r["tra_loi"])
    r = g("đồng ý", "d")
    ok("  file phiếu thu không có 100.000.000", r["tep"] and "100.000.000" not in chu(r["tep"][0]))

    r = g(m("làm giấy ủy quyền cho KH001", "dien_giay", ma_kh="KH001", giay="uy_quyen"), "e")
    ok("giấy ủy quyền: dùng mẫu trong kho", [p["giay"] for p in r["phieu"]] == ["uy_quyen"] and Path(r["phieu"][0]["mau"]).suffix == ".docx")
    r = g(m("điền giấy cho KH029", "dien_giay", ma_kh="KH029"), "e")
    ok("khách tạm dừng", not r["cho_duyet"] and "mất" in r["tra_loi"])
    r = g(m("KH999 cần giấy gì", "de_cu", ma_kh="KH999"), "e")
    ok("mã khách không có", "KH999" in r["tra_loi"] and not r["cho_duyet"])
    r = g(m("cọc 10% có đúng luật không?", "hoi_dap"), "e")
    ok("câu hỏi luật chuyển đi nơi khác", "hỏi đáp" in r["tra_loi"])
    r = g("tin này model lỗi", "e")
    ok("model lỗi thì báo, không điền", "Chưa đọc được" in r["tra_loi"] and not r["cho_duyet"])
    r = g(m("KH001 lập phiếu thu và phụ lục tiến độ thanh toán", "dien_giay", ma_kh="KH001", giay="phieu_thu"), "f")
    ok("hai giấy trong một tin", "KH001_phieu_thu" in r["tra_loi"] and "KH001_pl_tien_do" in r["tra_loi"])
    ok("hủy", "Đã hủy" in g("hủy", "f")["tra_loi"])
    r = g(m("thông báo thanh toán đợt 3 cho KH022", "dien_giay", ma_kh="KH022", giay="thong_bao_thanh_toan"), "g")
    r = g("đồng ý", "g")
    ok("đợt thanh toán lấy từ tin nhắn", r["tep"] and "3" in chu(r["tep"][0]))
    r = g(m("khách mới muốn vay, sắp ký hợp đồng mua bán thì cần giấy gì?", "de_cu"), "h")
    ok("khách mới: đề cử theo mốc nêu trong câu", "Ký hợp đồng mua bán" in r["tra_loi"] and "vay" in r["tra_loi"].lower())

    G = lambda r: [p["giay"] for p in r["phieu"]]
    gt = lambda r, giay, k: next((x["gia_tri"] for p in r["phieu"] if p["giay"] == giay for x in p["muc"] if x["khoa"] == k), None)
    g(m("Khách mới Lưu Thị Bịa giữ chỗ 100 triệu căn AB1-02, làm thỏa thuận giữ chỗ", "dien_giay", ho_ten="Lưu Thị Bịa", so_tien=100000000, ma_can="AB1-02", giay="giu_cho"), "i")
    r = g(m("cần thêm phiếu thu tiền cọc 200 triệu", "de_cu", so_tien=200000000, giay="phieu_thu"), "i")
    ok("cần thêm giấy khác: cộng vào bộ, mỗi giấy giữ số tiền của mình", G(r) == ["giu_cho", "phieu_thu"] and gt(r, "giu_cho", "gc.tien") == "100.000.000" and gt(r, "phieu_thu", "dc.tien") == "200.000.000")
    r = g(m("thỏa thuận giữ chỗ sửa lại 120 triệu", "dien_giay", so_tien=120000000, giay="giu_cho"), "i")
    ok("  sửa tiền giấy trước: giấy sau không đổi", G(r) == ["giu_cho", "phieu_thu"] and gt(r, "giu_cho", "gc.tien") == "120.000.000" and gt(r, "phieu_thu", "dc.tien") == "200.000.000")
    ids = [p["id"] for p in r["phieu"]]
    r = g(m("đặt cọc bao nhiêu là đúng luật?", "hoi_dap"), "i")
    ok("  hỏi xen ngang: bản nháp còn nguyên", r["cho_duyet"] and [p["id"] for p in r["phieu"]] == ids and "hỏi đáp" in r["tra_loi"])
    r = g("tin này model lỗi", "i")
    ok("  model lỗi: bản nháp còn nguyên", r["cho_duyet"] and [p["id"] for p in r["phieu"]] == ids and "Chưa đọc được" in r["tra_loi"])
    r = g(m("giờ cần giấy gì nữa?", "de_cu"), "i")
    ok("  hỏi cần giấy gì: gợi ý giấy chưa soạn, bản nháp còn nguyên", [p["id"] for p in r["phieu"]] == ids and r["goi_y"] and not {x["giay"] for x in r["goi_y"]} & {"giu_cho", "phieu_thu"})
    r = g("sửa nơi lập giấy thành Hà Nội", "i")
    ok("  sửa theo tên mục, không cần model", gt(r, "phieu_thu", "dia_diem") == "Hà Nội" and gt(r, "giu_cho", "gc.tien") == "120.000.000")
    ok("  tên mục mơ hồ hoặc tiền viết chữ thì để model đọc", not tro_ly.sua_theo_nhan(r["phieu"], "ngày sinh là 01/01/1990") and not tro_ly.sua_theo_nhan(r["phieu"], "số tiền giữ chỗ là 3 tỷ"))
    r = g("bỏ thỏa thuận giữ chỗ", "i")
    ok("  bỏ một giấy", G(r) == ["phieu_thu"] and gt(r, "phieu_thu", "dc.tien") == "200.000.000")
    p = r["phieu"][0]
    f = dien.xuat(p, p["ma_xac_nhan"], dien.RA / "nhap", nhap=True)
    r = g("đồng ý", "i")
    ok("  bản nháp tô vàng, cùng chữ với bản chính; bản chính không tô", chu(f) == chu(r["tep"][0]) and b"FFF2B3" in __import__("zipfile").ZipFile(f).read("word/document.xml") and b"FFF2B3" not in __import__("zipfile").ZipFile(r["tep"][0]).read("word/document.xml"))
    r = g(m("KH048 cần giấy gì?", "de_cu", ma_kh="KH048"), "i")
    ok("đổi khách: không mang bản nháp cũ sang", all(p["ma_kh"] == "KH048" for p in r["phieu"]))

    nay[0] = None
    ngay = lambda n: f"{dt.date.today() + dt.timedelta(n):%d/%m/%Y}"
    r = g(m("KH001 lập phiếu thu", "dien_giay", ma_kh="KH001", giay="phieu_thu"), "k")
    ok("không nêu ngày: lấy hôm nay, có báo lại", gt(r, "phieu_thu", "lap") == ngay(0) and f"Ngày lập giấy: {ngay(0)} (hôm nay)" in r["tra_loi"])
    ok("  CSDL có ngày ký khác thì lưu ý", any("trong CSDL là" in x for x in r["phieu"][0]["luu_y"]))
    ok("  hồ sơ khách vẫn đọc đủ", gt(r, "phieu_thu", "mua.cccd") == "001091763486")
    r = g("sửa ngày lập giấy thành 05/01/2027", "k")
    ok("  sửa ngày lập", gt(r, "phieu_thu", "lap") == "05/01/2027")
    r = g("đồng ý", "k")
    c = " ".join(chu(r["tep"][0]).split()) if r["tep"] else ""
    ok("  file Word ghi đúng ngày đã sửa", "ngày 05 tháng 01 năm 2027" in c)
    r = g(m("mai lập phiếu thu cho KH001", "dien_giay", ma_kh="KH001", giay="phieu_thu"), "l")
    ok("nêu 'mai': ngày mai, vẫn đọc đủ hồ sơ", gt(r, "phieu_thu", "lap") == ngay(1) and gt(r, "phieu_thu", "mua.cccd") == "001091763486")
    r = g(m("lập phiếu thu ngày 15/3 cho KH001", "dien_giay", ma_kh="KH001", giay="phieu_thu"), "n")
    ok("nêu ngày thiếu năm: hiểu là năm nay", gt(r, "phieu_thu", "lap") == f"15/03/{dt.date.today().year}")
    r = g(m("thứ hai tuần sau ký, lập phiếu thu cho KH001", "dien_giay", ma_kh="KH001", giay="phieu_thu"), "o")
    ok("nêu thời điểm mơ hồ: hỏi lại, không tự lấy hôm nay", "PHẢI XÁC NHẬN Ngày lập giấy" in r["tra_loi"])
    g(m("KH022 cần giấy gì vậy?", "de_cu", ma_kh="KH022"), "q")
    r = g(m("điền giúp tôi luôn", "dien_giay"), "q")
    ok("đề cử rồi bảo điền: cũng ghi hôm nay", r["phieu"] and {gt(r, p["giay"], "lap") for p in r["phieu"]} - {None} == {ngay(0)})

    nay[0] = dt.date(2026, 12, 23)
    r = g(m("KH022 đang cần giấy gì?", "de_cu", ma_kh="KH022"), "u")
    ok("KH022 tại 23/12/2026: còn ở bước giữ chỗ", "Giai đoạn: Giữ chỗ" in r["tra_loi"] and [x["giay"] for x in r["goi_y"] if x.get("bat_buoc")] == ["phieu_thong_tin", "kiem_tra_trung"])
    r = g(m("làm hợp đồng mua bán cho KH022", "dien_giay", ma_kh="KH022", giay="hdmb"), "u")
    ok("  chưa ký: số, ngày ký, tiền cọc đã nhận để trống; giá vẫn có", all(gt(r, "hdmb", k) is None for k in ("hd.so", "hd.so_dc", "dc.ngay", "dc.tien")) and gt(r, "hdmb", "hd.gia"))
    r = g(m("làm phụ lục tiến độ cho KH001", "dien_giay", ma_kh="KH001", giay="pl_tien_do"), "v")
    ok("  KH001 đã ký từ trước: số và ngày ký vẫn có", gt(r, "pl_tien_do", "hd.so") == "HĐMB-001/2025/HP")
    ok("  số đã nộp chỉ biết tại 30/06/2028: để trống", gt(r, "pl_tien_do", "tt.da_nop") is None)
    r = g(m("điền giấy giúp KH029", "dien_giay", ma_kh="KH029"), "x")
    ok("  KH029 chưa bị tạm dừng (sự việc xảy ra năm 2028)", r["cho_duyet"])
    sau, bg = [], ("bg.ngay",)
    for i in range(1, 51):
        for y in ("hdmb", "pl_san_pham", "giu_cho", "phieu_thu", "du_dk_ban_giao", "thong_bao_thanh_toan", "giao_nhan_gcn"):
            for x in dien.soan(y, f"KH{i:03d}", hom_nay=nay[0])["muc"]:
                d = str(x["gia_tri"] or "")
                if x["khoa"] not in bg and (len(d) == 10 and d[2:3] == "/" and dt.datetime.strptime(d, "%d/%m/%Y").date() > nay[0] or x["khoa"].startswith("hd.so") and "/202" in d and int(d.split("/")[1]) > 2026):
                    sau.append((i, y, x["khoa"], d))
    ok(f"  50 khách × 7 giấy: không còn ngày hay số giấy nào sau hôm nay, trừ ngày bàn giao dự kiến {sau[:3] or ''}", not sau)
    nay[0] = None

    for i, t in enumerate(("mai ký thỏa thuận giữ chỗ 100 triệu căn AB1-02", "ngày mai giữ chỗ")):
        r = g(m(f"Khách mới Lưu Thị Bịa, {t}", "dien_giay", ho_ten="Lưu Thị Bịa", giay="giu_cho", **({"so_tien": 100000000} if i == 0 else {})), f"mai{i}")
        ok(f"khách mới, '{t[:22]}…': ngày mai tính từ ngày thật", gt(r, "giu_cho", "lap") == ngay(1))
    from dien_ho_so.de_cu import de_cu, theo_thu_tu
    xep = {f"KH{i:03d}": [x["ve_tien"] for _, x in theo_thu_tu(de_cu(f"KH{i:03d}", CHOT))] for i in range(1, 51)}
    ok("50 khách: không có hồ sơ về tiền nào đứng trước hồ sơ giải quyết việc", all(v == sorted(v) for v in xep.values()) and sum(len(v) > sum(v) > 0 for v in xep.values()) > 5)
    r = g(m("khách mới Lưu Thị Bịa chuẩn bị đặt cọc cần giấy gì?", "de_cu", ho_ten="Lưu Thị Bịa"), "r")
    c = r["tra_loi"]
    ok("  phiếu thu nằm trong phần về tiền", c.find("Phiếu thu tiền") > c.find("Hồ sơ về tiền (làm sau)") > 0)
    r = g(m("khách mới Lưu Thị Bịa sắp ký hợp đồng mua bán cần giấy gì?", "de_cu", ho_ten="Lưu Thị Bịa"), "s")
    de = [x["giay"] for x in r["goi_y"]]
    ok("ký hợp đồng: đề cử hợp đồng và phụ lục trước", de[:1] == ["hdmb"] and {"pl_gia_ban", "pl_tien_do"} <= set(de))
    ok("mọi tên giấy đều nhận ra", all(tro_ly.tim_giay(f"Điền {x['ten']} cho KH001") == [k] for k, x in json.loads((dien.DU_LIEU / "ban_do_o.json").read_text(encoding="utf-8")).items() if k != "uy_quyen"))

    for ten, d in kq:
        print("đạt " if d else "HỎNG", ten)
    raise SystemExit(0 if all(d for _, d in kq) else 1)


if __name__ == "__main__":
    main()
