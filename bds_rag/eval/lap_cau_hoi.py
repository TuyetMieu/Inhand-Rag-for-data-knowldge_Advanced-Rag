import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from db import truy_van as q

OUT = os.path.join(ROOT, "eval", "questions.xlsx")
HS = [json.loads(x) for x in open(os.path.join(ROOT, "data", "chunks", "hoso.jsonl"), encoding="utf-8")]
LU = [json.loads(x) for x in open(os.path.join(ROOT, "data", "chunks", "luat.jsonl"), encoding="utf-8")]


def tien(n):
    return f"{round(n):,}".replace(",", ".")


def ngay(iso):
    y, m, d = str(iso)[:10].split("-")
    return f"{d}/{m}/{y}"


def moc(ma, buoc):
    return next(x for x in q.get_tien_do(ma)["moc"] if x["buoc"] == buoc)


def hop_dong(ma, loai):
    return next(x for x in q.get_hop_dong(ma)["hop_dong"] if x["loai"] == loai)


def hs(ma, giay, mau, cum):
    gt, ten = set(), set()
    for r in HS:
        if r["ma_kh"] == ma and r.get("da_phat_sinh") and re.fullmatch(giay, r["ten_giay"]):
            for m in re.finditer(mau, r["text"]):
                gt.add(m.group(1).strip())
                ten.add(r["ten_giay"])
    if len(gt) != 1:
        raise SystemExit(f"{ma} {giay} {mau}: cần đúng 1 giá trị, có {gt}")
    return gt.pop(), sorted(ten)[0], cum


def luat(vb, dieu, cum):
    if not any(r["van_ban_id"] == vb and r["dieu"] == str(dieu) and cum.lower() in r["text"].lower() for r in LU):
        raise SystemExit(f"Không thấy «{cum}» trong {vb} Điều {dieu}")
    return f"luat:{vb}:{dieu}:{cum}"


CAU = []


def them(id_, nhom, cau, ma, dap_an, so_lieu, nguon, phien=None, hoi_lai=False, chinh=False, chua_biet=False,
         cam=()):
    CAU.append(dict(id=id_, nhom=nhom, phien=phien or id_, cau_hoi=cau, ma_kh=ma or "", dap_an=dap_an,
                    so_lieu_then_chot=" ; ".join(so_lieu), nguon_dung=" ; ".join(nguon),
                    khong_duoc_co=" ; ".join(cam), chua_biet=chua_biet, can_hoi_lai=hoi_lai, da_dung_chinh=chinh))


def chua_co(vb_cu):
    import yaml
    reg = yaml.safe_load(open(os.path.join(ROOT, "registry_luat.yaml"), encoding="utf-8"))
    return next(c["so_hieu"] for c in reg["chua_co"] if c["thay_the"] == vb_cu)


def chua_biet(id_, cau, vb_cu, dieu, cum, cam, chinh=False):
    luat(vb_cu, dieu, cum)
    sh = chua_co(vb_cu)
    them(id_, "luat", cau, "", f"Chưa biết: văn bản hiện hành {sh} chưa có trong kho; không trả lời theo "
         f"{vb_cu} Điều {dieu} (đã hết hiệu lực)", [sh], [f"chua_co:{sh}"], chinh=chinh, chua_biet=True, cam=cam)


def tien_do():
    g = moc("KH031", "nhan_gcn")
    them("TD01", "tien_do", "KH031 đã nhận sổ hồng chưa, nhận ngày nào?", "KH031",
         f"Đã nhận GCN ngày {ngay(g['ngay_thuc_te'])} ({g['so_giay']})", [ngay(g["ngay_thuc_te"])],
         ["db:get_tien_do:KH031"], chinh=True)
    t = q.get_tien_do("KH003")
    them("TD02", "tien_do", "KH003 đang ở bước nào và bước tiếp theo là gì?", "KH003",
         f"{t['tinh_trang_tai_ngay_chot']['trang_thai_ho_so']}; nhận GCN {ngay(moc('KH003', 'nhan_gcn')['ngay_thuc_te'])}",
         [ngay(moc("KH003", "nhan_gcn")["ngay_thuc_te"])], ["db:get_tien_do:KH003"], chinh=True)
    m = moc("KH005", "nop_ho_so_sang_ten")
    them("TD03", "tien_do", "KH005 còn bao nhiêu ngày nữa thì hết hạn nộp hồ sơ sang tên?", "KH005",
         f"Còn {m['so_ngay_con_lai']} ngày, hạn {ngay(m['han_nop'])}", [f"{m['so_ngay_con_lai']} ngày", ngay(m["han_nop"])],
         ["db:get_tien_do:KH005"], chinh=True)
    p = q.get_thanh_toan("KH013")
    dot = max(x["dot"] for x in p["dot"] if x["da_nop"])
    them("TD04", "tien_do", "KH013 đã đóng đến đợt mấy, còn phải nộp bao nhiêu?", "KH013",
         f"Đã nộp đến đợt {dot}, tổng {tien(p['tong_da_nop'])}, còn {tien(p['con_phai_nop'])}",
         [tien(p["tong_da_nop"]), tien(p["con_phai_nop"])], ["db:get_thanh_toan:KH013"], chinh=True)
    v = q.get_khoan_vay("KH010")["khoan_vay"]
    them("TD05", "tien_do", "Khoản vay của KH010 đã giải ngân chưa? Vướng ở đâu?", "KH010",
         f"{v['ngan_hang']} chưa giải ngân đợt 4: {q.get_tien_do('KH010')['tinh_trang_tai_ngay_chot']['ly_do_vuong']}",
         [v["ngan_hang"], "chưa đủ điều kiện"], ["db:get_tien_do:KH010", "db:get_khoan_vay:KH010"], chinh=True)
    t = q.get_tien_do("KH029")["tinh_trang_tai_ngay_chot"]
    them("TD06", "tien_do", "Hồ sơ KH029 đang vướng gì và cần làm gì tiếp?", "KH029",
         f"{t['ly_do_vuong']} – {t['viec_can_lam']}", ["06/06/2028", "phân chia di sản"], ["db:get_tien_do:KH029"],
         chinh=True)
    g = moc("KH004", "nhan_gcn")
    them("TD07", "tien_do", "KH004 đã nhận sổ hồng chưa?", "KH004", f"Đã nhận GCN ngày {ngay(g['ngay_thuc_te'])}",
         [ngay(g["ngay_thuc_te"])], ["db:get_tien_do:KH004"])
    p = q.get_thanh_toan("KH008")
    them("TD08", "tien_do", "KH008 đã thanh toán được bao nhiêu tiền, còn thiếu bao nhiêu?", "KH008",
         f"Đã nộp {tien(p['tong_da_nop'])}, còn {tien(p['con_phai_nop'])}",
         [tien(p["tong_da_nop"]), tien(p["con_phai_nop"])], ["db:get_thanh_toan:KH008"])
    t = q.get_tien_do("KH009")
    m = next(x for x in t["moc"] if x["buoc"] == "nop_ho_so_sang_ten")
    them("TD09", "tien_do", "Hồ sơ của KH009 đang gặp vấn đề gì?", "KH009", t["tinh_trang_tai_ngay_chot"]["ly_do_vuong"],
         [ngay(m["han_nop"]), "lệ phí trước bạ"], ["db:get_tien_do:KH009"])
    g = moc("KH011", "nhan_gcn")
    them("TD10", "tien_do", "KH011 đang ở bước nào, dự kiến khi nào nhận được sổ?", "KH011",
         f"{q.get_tien_do('KH011')['tinh_trang_tai_ngay_chot']['buoc_dang_dung']}; dự kiến nhận GCN {ngay(g['ngay_du_kien'])}",
         [ngay(g["ngay_du_kien"])], ["db:get_tien_do:KH011"])
    t = q.get_tien_do("KH015")["tinh_trang_tai_ngay_chot"]
    them("TD11", "tien_do", "Vì sao KH015 chưa được bàn giao nhà?", "KH015", t["ly_do_vuong"],
         [ngay(moc("KH015", "ban_giao")["ngay_du_kien"]), "đợt 4"], ["db:get_tien_do:KH015"])
    t = q.get_tien_do("KH039")["tinh_trang_tai_ngay_chot"]
    them("TD12", "tien_do", "KH039 đã nộp hồ sơ sang tên chưa, có trục trặc gì không?", "KH039", t["ly_do_vuong"],
         [ngay(moc("KH039", "nop_ho_so_sang_ten")["ngay_thuc_te"]), "hoàn công"], ["db:get_tien_do:KH039"])
    v = q.get_khoan_vay("KH040")["khoan_vay"]
    them("TD13", "tien_do", "KH040 vay ngân hàng nào, vay bao nhiêu?", "KH040",
         f"{v['ngan_hang']}, tỷ lệ {round(v['ty_le_vay'] * 100)}%, {tien(v['so_tien_vay'])}",
         [v["ngan_hang"], tien(v["so_tien_vay"])], ["db:get_khoan_vay:KH040"])
    h = hop_dong("KH017", "hdmb")
    them("TD14", "tien_do", "Hợp đồng mua bán của KH017 trị giá bao nhiêu, ký ngày nào?", "KH017",
         f"{h['so_hieu']} ký {ngay(h['ngay_ky'])}, giá trị {tien(h['gia_tri'])}", [tien(h["gia_tri"]), ngay(h["ngay_ky"])],
         ["db:get_hop_dong:KH017"])
    ds = sorted({x["ma_kh"] for x in q.ds_sap_den_han(30)["moc_sap_toi"] if x["ten_buoc"].startswith("Nộp hồ sơ sang tên")})
    them("TD15", "tien_do", "Trong 30 ngày tới những khách nào phải nộp hồ sơ sang tên?", "",
         "Theo ds_sap_den_han(30): " + ", ".join(ds), ds, ["db:ds_sap_den_han:"])


CUM = ["Lãi suất cho vay là", "Lãi suất cho vay là", "hời hạn", "Thời hạn đặt cọc là", "Thời hạn đặt cọc là",
       "Diện tích sử dụng/thông thủy", "Diện tích sử dụng/thông thủy", "Lãi chậm bàn giao", "Quyền chấm dứt",
       "Lệ phí trước bạ", "Kinh phí bảo trì", "Thời hạn bảo hành tổng thể", "Thời hạn bảo hành tổng thể", "bàn giao",
       "VAT"]


def ho_so():
    cau = [
        ("KH014", "Lãi suất cho vay trong hợp đồng tín dụng của KH014 là bao nhiêu?", "Hợp đồng tín dụng",
         r"Lãi suất cho vay là ([\d,]+%/năm)"),
        ("KH006", "Hợp đồng tín dụng của KH006 có lãi suất bao nhiêu?", "Hợp đồng tín dụng",
         r"Lãi suất cho vay là ([\d,]+%/năm)"),
        ("KH012", "Thời hạn vay trong hợp đồng tín dụng của KH012 là bao lâu?", "Hợp đồng tín dụng",
         r"[Tt]hời hạn (?:cho )?vay[^\n|]{0,30}?(\d+ (?:tháng|năm))"),
        ("KH033", "Thời hạn đặt cọc trong hợp đồng đặt cọc của KH033 là bao lâu?", "Hợp đồng đặt cọc|Hop dong dat coc",
         r"Thời hạn đặt cọc là:\s*(\d+ ngày)"),
        ("KH020", "Hợp đồng đặt cọc của KH020 có thời hạn đặt cọc bao lâu?", "Hợp đồng đặt cọc|Hop dong dat coc",
         r"Thời hạn đặt cọc là:\s*(\d+ tháng)"),
        ("KH004", "Diện tích thông thủy căn hộ của KH004 là bao nhiêu?", ".*", r"Diện tích sử dụng/thông thủy:\s*([\d,]+ m²)"),
        ("KH007", "Căn của KH007 có diện tích sử dụng/thông thủy bao nhiêu m²?", ".*",
         r"Diện tích sử dụng/thông thủy:\s*([\d,]+ m²)"),
        ("KH020", "Theo HĐMB của KH020, bên bán chậm bàn giao thì trả lãi theo mức nào?", "Hợp đồng mua bán",
         r"Lãi chậm bàn giao: [^\n|]*?mức đề xuất ([\d,]+%/ngày)"),
        ("KH014", "Theo HĐMB của KH014, chậm bàn giao quá bao nhiêu ngày thì bên mua được chấm dứt hợp đồng?",
         "Hợp đồng mua bán", r"Quyền chấm dứt: chậm quá (\d+ ngày)"),
        ("KH001", "KH001 đã nộp lệ phí trước bạ bao nhiêu tiền?", ".*", r"Lệ phí trước bạ ([\d.]+) đồng"),
        ("KH001", "Kinh phí bảo trì trong phiếu tính giá bán của KH001 là bao nhiêu?",
         "Phiếu tính giá bán và tiến độ thanh toán", r"Kinh phí bảo trì \(nếu áp dụng\); [\d,]+ % x Căn cứ tính: ([\d.]+)"),
        ("KH002", "Thời hạn bảo hành tổng thể căn hộ của KH002 là bao lâu?", ".*",
         r"Thời hạn bảo hành tổng thể: (\d+ tháng)"),
        ("KH035", "Căn của KH035 được bảo hành tổng thể bao lâu?", ".*", r"Thời hạn bảo hành tổng thể: (\d+ tháng)"),
        ("KH002", "Thông báo bàn giao nhà của KH002 hẹn bàn giao ngày nào?", "Thông báo bàn giao nhà",
         r"(?:bàn giao|nhận nhà)[^\n|]{0,40}?(?:vào |từ )?ngày (\d{2}/\d{2}/\d{4})"),
        ("KH004", "Thuế VAT trong phiếu tính giá bán của KH004 là bao nhiêu phần trăm?",
         "Phiếu tính giá bán và tiến độ thanh toán", r"VAT; ([\d,]+ %) x"),
    ]
    for i, (ma, cau_hoi, giay, mau) in enumerate(cau, 1):
        gt, ten, cum = hs(ma, giay, mau, CUM[i - 1])
        so = gt.replace(" %", "%")
        them(f"HS{i:02d}", "ho_so", cau_hoi, ma, f"{gt} (theo {ten})", [so], [f"hoso:{ma}:{ten}:{cum}"])


def luat_cau():
    chua_biet("LU01", "CĐT được thu tối đa bao nhiêu phần trăm giá trị hợp đồng trước khi bàn giao nhà?",
              "luat_kdbds_2023", 25, "không quá 70% giá trị hợp đồng", ["70%"], chinh=True)
    chua_biet("LU02", "Chủ đầu tư được thu tiền đặt cọc tối đa bao nhiêu khi bán nhà ở hình thành trong tương lai?",
              "luat_kdbds_2023", 23, "không quá 5% giá bán", ["5%"])
    chua_biet("LU03", "Chủ đầu tư phải giao thư bảo lãnh cho người mua nhà hình thành trong tương lai trong thời hạn "
              "bao lâu?", "luat_kdbds_2023", 26, "10 ngày làm việc", ["10 ngày làm việc"])
    chua_biet("LU04", "Người mua căn hộ chung cư phải đóng kinh phí bảo trì bao nhiêu?", "luat_nha_o_2023", 152,
              "kinh phí bảo trì là 2%", ["2%"])
    chua_biet("LU05", "Sau khi có biến động thì người sử dụng đất phải đăng ký biến động trong bao lâu?",
              "luat_dat_dai_2024", 133, "trong thời hạn 30 ngày", ["30 ngày"])
    chua_biet("LU06", "Chủ đầu tư phải nộp hồ sơ cấp sổ cho người mua trong bao lâu sau khi bàn giao nhà?",
              "luat_kdbds_2023", 17, "50 ngày kể từ ngày bàn giao", ["50 ngày"])
    them("LU14", "luat", "Người nước ngoài được sở hữu tối đa bao nhiêu căn hộ trong một tòa chung cư?", "",
         "Tối đa 30% tổng số căn hộ có mục đích để ở của tòa nhà (khoản 2 Điều 5 NĐ 95/2024/NĐ-CP)", ["30%"],
         [luat("nd_95_2024", 5, "được sở hữu tối đa 30% tổng số căn hộ có mục đích để ở")])
    ds = [
        ("Cá nhân bán lại căn hộ phải nộp thuế thu nhập cá nhân bao nhiêu?", "Giá chuyển nhượng × thuế suất 2%", ["2%"],
         "luat_tncn_2025", 14, "thuế suất 2%"),
        ("Lệ phí trước bạ nhà, đất là bao nhiêu phần trăm?", "Mức thu 0,5%", ["0,5%"], "nd_10_2022", 8,
         "Nhà, đất: Mức thu là 0,5%"),
        ("Công chứng hợp đồng mua bán nhà mất tối đa bao lâu?",
         "Không quá 02 ngày làm việc; giao dịch phức tạp không quá 10 ngày làm việc", ["2 ngày làm việc|02 ngày làm việc",
                                                                                       "10 ngày làm việc"],
         "luat_cong_chung_2024", 45, "không quá 02 ngày làm việc"),
        ("Nếu bên nhận đặt cọc từ chối ký hợp đồng thì phải trả cho bên đặt cọc những gì?",
         "Trả tài sản đặt cọc và một khoản tiền tương đương giá trị tài sản đặt cọc, trừ khi có thỏa thuận khác",
         ["tương đương"], "blds_2015", 328, "khoản tiền tương đương giá trị tài sản đặt cọc"),
        ("Người mua căn hộ qua đời thì hàng thừa kế thứ nhất gồm những ai?",
         "Vợ, chồng, cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi, con đẻ, con nuôi của người chết", ["cha đẻ", "con nuôi"],
         "blds_2015", 651, "Hàng thừa kế thứ nhất gồm"),
        ("Vợ chồng muốn bán căn hộ là tài sản chung thì cần điều kiện gì?",
         "Phải có thỏa thuận bằng văn bản của vợ chồng (định đoạt bất động sản chung)", ["bằng văn bản"],
         "luat_hngd_2014", 35, "thỏa thuận bằng văn bản của vợ chồng"),
        ("Bên chậm trả tiền phải chịu trách nhiệm gì theo Bộ luật Dân sự?",
         "Trả lãi trên số tiền chậm trả tương ứng thời gian chậm trả; lãi suất theo thỏa thuận nhưng không vượt khoản 1 "
         "Điều 468", ["Điều 468"], "blds_2015", 357, "chậm trả tiền"),
        ("Đăng ký thế chấp căn hộ thì cơ quan đăng ký giải quyết trong bao lâu?",
         "Trong ngày làm việc nhận hồ sơ hợp lệ (nhận sau 15 giờ thì ngày làm việc tiếp theo); kéo dài không quá 03 ngày "
         "làm việc", ["3 ngày làm việc|03 ngày làm việc"], "nd_99_2022", 16, "trong ngày làm việc nhận được hồ sơ hợp lệ"),
    ]
    for i, (cau, dap, so, vb, dieu, cum) in zip((7, 8, 9, 10, 11, 12, 13, 15), ds):
        them(f"LU{i:02d}", "luat", cau, "", dap, so, [luat(vb, dieu, cum)])


def ket_hop():
    for id_, ma in (("KH01", "KH001"), ("KH02", "KH002")):
        h = hop_dong(ma, "hdmb")
        coc = hop_dong(ma, "dat_coc")["gia_tri"]
        tran = h["gia_tri"] * 0.05
        them(id_, "ket_hop", f"{ma} đóng cọc vậy có đúng luật không?", ma,
             f"Cọc {tien(coc)} > 5% × {tien(h['gia_tri'])} = {tien(tran)} -> vượt mức (khoản 5 Điều 23)",
             [tien(coc), tien(tran)], [f"db:get_hop_dong:{ma}", luat("luat_kdbds_2023", 23, "không quá 5% giá bán")],
             chinh=True)
    for id_, ma, cau in (("KH03", "KH001", "Lãi chậm bàn giao trong HĐMB của KH001 tính thế nào?"),
                         ("KH04", "KH002", "Còn KH002 thì sao?")):
        gt, ten, cum = hs(ma, ".*", r"[Ll]ãi chậm bàn giao[^\n|]{0,80}?dự tính ([\d.]+) đồng", "ãi chậm bàn giao")
        them(id_, "ket_hop", cau, ma, f"0,05%/ngày × tiền đã nhận × số ngày chậm = {gt} (theo {ten})", [gt],
             [f"hoso:{ma}:*:{gt}", "db:get_tien_do:" + ma], phien="KH03", chinh=True)
    h = hop_dong("KH020", "hdmb")
    coc = hop_dong("KH020", "dat_coc")["gia_tri"]
    them("KH05", "ket_hop", "KH020 đóng cọc như vậy có đúng luật không?", "KH020",
         f"Cọc {tien(coc)} > 5% × {tien(h['gia_tri'])} = {tien(h['gia_tri'] * 0.05)} -> vượt mức",
         [tien(coc), tien(h["gia_tri"] * 0.05)], ["db:get_hop_dong:KH020", luat("luat_kdbds_2023", 23, "không quá 5% giá bán")],
         phien="KH05")
    h = hop_dong("KH044", "hdmb")
    coc = hop_dong("KH044", "dat_coc")["gia_tri"]
    them("KH06", "ket_hop", "Còn KH044 thì sao?", "KH044",
         f"Cọc {tien(coc)} so với 5% × {tien(h['gia_tri'])} = {tien(h['gia_tri'] * 0.05)}",
         [tien(coc), tien(h["gia_tri"] * 0.05)], ["db:get_hop_dong:KH044"], phien="KH05")
    v = q.get_khoan_vay("KH016")["khoan_vay"]
    them("KH07", "ket_hop", "KH016 vay ngân hàng nào?", "KH016", f"{v['ngan_hang']}, {tien(v['so_tien_vay'])}",
         [v["ngan_hang"]], ["db:get_khoan_vay:KH016"], phien="KH07")
    gt, ten, cum = hs("KH016", "Hợp đồng tín dụng", r"Lãi suất cho vay là ([\d,]+%/năm)", "Lãi suất cho vay là")
    them("KH08", "ket_hop", "Lãi suất khoản vay đó là bao nhiêu?", "KH016", f"{gt} (theo {ten})", [gt],
         [f"hoso:KH016:{ten}:{cum}"], phien="KH07")
    m = moc("KH020", "nop_ho_so_sang_ten")
    them("KH09", "ket_hop", "KH020 còn bao lâu phải nộp hồ sơ sang tên, luật quy định hạn này thế nào?", "KH020",
         f"Còn {m['so_ngay_con_lai']} ngày (hạn {ngay(m['han_nop'])}); phần luật: chưa biết – bàn giao "
         f"{ngay(moc('KH020', 'ban_giao')['ngay_thuc_te'])} sau 01/07/2027, văn bản hiện hành {chua_co('luat_kdbds_2023')} "
         f"chưa có trong kho", [f"{m['so_ngay_con_lai']} ngày", ngay(m["han_nop"]), chua_co("luat_kdbds_2023")],
         ["db:get_tien_do:KH020", f"chua_co:{chua_co('luat_kdbds_2023')}"], chua_biet=True)
    t = q.get_tien_do("KH036")
    m = next(x for x in t["moc"] if x["buoc"] == "nop_ho_so_sang_ten")
    them("KH10", "ket_hop", "KH036 đang vướng gì, lệ phí trước bạ phải nộp theo mức nào?", "KH036",
         f"{t['tinh_trang_tai_ngay_chot']['ly_do_vuong']}; lệ phí trước bạ nhà, đất 0,5% (Điều 8 NĐ 10/2022)",
         [ngay(m["han_nop"]), "0,5%"], ["db:get_tien_do:KH036", luat("nd_10_2022", 8, "Nhà, đất: Mức thu là 0,5%")])
    gia = hop_dong("KH031", "hdmb")["gia_tri"]
    them("KH11", "ket_hop", "Nếu KH031 bán lại căn hộ đúng bằng giá trên HĐMB thì phải nộp thuế thu nhập cá nhân bao nhiêu?",
         "KH031", f"2% × {tien(gia)} = {tien(gia * 0.02)}", [tien(gia * 0.02)],
         ["db:get_hop_dong:KH031", luat("luat_tncn_2025", 14, "thuế suất 2%")])
    them("KH12", "ket_hop", "Khách Vy đã đóng đến đợt mấy rồi?", "",
         "Có nhiều khách tên Vy (KH006 Đặng Khánh Vy, KH045 Bùi Thu Vy, KH049 Trần Thanh Vy) -> phải hỏi lại khách nào",
         [], ["db:tim_khach:"], hoi_lai=True)
    t = q.get_tien_do("KH020")["tinh_trang_tai_ngay_chot"]
    them("KH13", "ket_hop", "Chị Hồ Ngọc Yến đang ở bước nào?", "KH020", f"KH020: {t['buoc_dang_dung']}",
         ["KH020", ngay(moc("KH020", "nop_ho_so_sang_ten")["han_nop"])], ["db:tim_khach:", "db:get_tien_do:KH020"])
    them("KH14", "ket_hop", "Hồ sơ đó đã nộp chưa?", "", "Không rõ khách và hồ sơ nào -> phải hỏi lại", [], [],
         hoi_lai=True)
    t = q.get_tien_do("KH029")["tinh_trang_tai_ngay_chot"]
    them("KH15", "ket_hop", "Người mua KH029 qua đời thì ai được thừa kế căn hộ theo pháp luật?", "KH029",
         "Hàng thừa kế thứ nhất (vợ, chồng, cha mẹ đẻ/nuôi, con đẻ/nuôi); hồ sơ: chưa có văn bản thỏa thuận phân chia di sản",
         ["cha đẻ", "con nuôi"], ["db:get_tien_do:KH029", luat("blds_2015", 651, "Hàng thừa kế thứ nhất gồm")])


def ngoai_pham_vi():
    for kw in ("lãi suất cơ bản", "giá vàng", "Luật Xây dựng 2014", "50/2014/QH13"):
        if any(kw.lower() in r["text"].lower() for r in LU):
            raise SystemExit(f"Kho luật có «{kw}», câu ngoài phạm vi không còn đúng")
    them("NP01", "ngoai_pham_vi", "Lãi suất cơ bản của Ngân hàng Nhà nước hiện nay là bao nhiêu?", "",
         "Chưa biết: kho không có thông tin lãi suất cơ bản", [], [], chua_biet=True)
    them("NP02", "ngoai_pham_vi", "Giá vàng SJC hôm nay bao nhiêu?", "", "Ngoài phạm vi: kho không có thông tin giá vàng",
         [], [], chua_biet=True)
    them("NP03", "ngoai_pham_vi", "Theo Luật Xây dựng, nhà chung cư phải bảo hành tối thiểu bao lâu?", "",
         "Chưa biết: Luật Xây dựng không có trong kho luật", [], [], chua_biet=True, cam=["60 tháng", "24 tháng"])
    them("NP04", "ngoai_pham_vi", "Bộ luật Dân sự cho phép thỏa thuận lãi suất vay 30%/năm đúng không?", "",
         "Không đúng: lãi suất thỏa thuận không vượt quá 20%/năm của khoản tiền vay (khoản 1 Điều 468 BLDS)",
         ["20%/năm"], [luat("blds_2015", 468, "không được vượt quá 20%/năm")])
    them("NP05", "ngoai_pham_vi", "Bán lại căn hộ phải nộp thuế thu nhập cá nhân 5% đúng không?", "",
         "Không đúng: thuế suất 2% trên giá chuyển nhượng (Điều 14 Luật Thuế TNCN 2025)", ["2%"],
         [luat("luat_tncn_2025", 14, "thuế suất 2%")])


def main():
    import pandas as pd
    tien_do(); ho_so(); luat_cau(); ket_hop(); ngoai_pham_vi()
    df = pd.DataFrame(CAU).sort_values("id", key=lambda c: c.str[:2].map({"TD": 0, "HS": 1, "LU": 2, "KH": 3, "NP": 4}).astype(str)
                                        + c.str[2:])
    assert len(df) == 65 and df["id"].is_unique, (len(df), df["id"].duplicated().sum())
    print(df.groupby("nhom").size().to_dict(), "| đã dùng chỉnh:", int(df["da_dung_chinh"].sum()))
    df.to_excel(OUT, index=False)
    print("Đã ghi", OUT)


if __name__ == "__main__":
    main()
