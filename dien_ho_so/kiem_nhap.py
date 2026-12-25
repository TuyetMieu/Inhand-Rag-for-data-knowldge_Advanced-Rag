import datetime as dt
import io
import shutil
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

import cv2
import docx
import fitz
import numpy as np
import openpyxl
from PIL import Image, ImageDraw, ImageFont

from dien_ho_so import cau_hinh, dien, tim_tai_lieu
from dien_ho_so.gom_du_lieu import Gom
from dien_ho_so.nhap_tai_lieu import api, kho

from config import DATASET_DIR, long_path
from db import truy_van as q

NAY = dt.date(2026, 12, 24)
TAM = Path(tempfile.mkdtemp(prefix="kiem_nhap_"))
PHIEU = ["PHIẾU THÔNG TIN KHÁCH HÀNG", "Mã khách hàng: KH045", "Họ và tên: Bùi Thu Vy", "Ngày sinh: 03/02/1991", "Số CCCD: 001191000111", "Email: thu.vy.moi@example.com",
         "Địa chỉ liên hệ: Số 5 phố Thử Nghiệm, phường Mẫu, Hà Nội"]


def word(ten, dong):
    d = docx.Document()
    for x in dong:
        d.add_paragraph(x)
    d.save(long_path(TAM / ten))
    return str(TAM / ten)


def anh(dong, w=1400, h=1000):
    im = Image.new("RGB", (w, h), "white")
    ve, f = ImageDraw.Draw(im), ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 34)
    for i, x in enumerate(dong):
        ve.text((90, 80 + i * 62), x, font=f, fill="black")
    return im


def main():
    cau_hinh.KHO_TAI_LIEU, dien.RA = TAM / "kho", TAM / "xuat"
    cau_hinh.hom_nay = lambda: NAY
    kq = []
    ok = lambda ten, d: kq.append((ten, bool(d)))

    (TAM / "rong.pdf").write_bytes(b"")
    (TAM / "hong.pdf").write_bytes(b"%PDF-1.7\n" + b"rac " * 300)
    (TAM / "gia_word.docx").write_bytes(b"day khong phai file word " * 40)
    (TAM / "chuong_trinh.exe").write_bytes(b"MZ" + bytes(500))
    (TAM / "doi_duoi.jpg").write_bytes(b"MZ" + bytes(501))
    b = Path(word("cat.docx", PHIEU)).read_bytes()
    (TAM / "cat.docx").write_bytes(b[:len(b) // 2])
    d = fitz.open()
    d.new_page().insert_text((72, 72), "bi mat")
    d.save(TAM / "mat_khau.pdf", encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="abc", owner_pw="xyz")
    with zipfile.ZipFile(TAM / "bom.docx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", b"0" * (700 * 2 ** 20))
    anh(PHIEU).resize((140, 100)).resize((1400, 1000)).save(TAM / "mo.png")
    ten = ["rong.pdf", "hong.pdf", "gia_word.docx", "chuong_trinh.exe", "doi_duoi.jpg", "cat.docx", "mat_khau.pdf", "bom.docx", "mo.png", "khong_ton_tai.pdf"]
    r = {x["ten"]: x for x in api.nhan_file([TAM / t for t in ten])}
    for t in ten:
        x = r[t]
        ok(f"{t}: báo lỗi rõ ràng", x["trang_thai"] == "loi" and x["loi"] and "Chưa xử lý được" not in x["loi"])
        print(f"   {t}: {x['trang_thai']} – {x['loi']} {x['canh_bao']}")
    ok("  nói đúng là có mật khẩu", "mật khẩu" in (r["mat_khau.pdf"]["loi"] or ""))
    ok("file lỗi không để lại gì trong kho", not kho.ds())

    f1, buoc = word("phieu KH045.docx", PHIEU), []
    shutil.copy(f1, TAM / "ban sao.docx")
    r = api.nhan_file([f1, TAM / "ban sao.docx"], tien_do=buoc.append)
    ok("hai file cùng nội dung trong một lượt chỉ nhận một", sorted(x["trang_thai"] for x in r) == ["cho_duyet", "trung"])
    ma = next(x["ma"] for x in r if x["ma"])
    ok("đưa lại file đang chờ duyệt thì báo trùng", api.nhan_file([f1])[0]["trang_thai"] == "trung")
    ok("có báo tiến độ tới 100%", buoc and max(x["ti_le"] for x in buoc) == 1.0 and {"tep", "thu_tu", "tong", "buoc", "ti_le"} <= set(buoc[0]))
    g = q._q("SELECT duong_dan, ma_kh FROM tai_lieu WHERE sha256 IS NOT NULL AND duong_dan LIKE '%%.docx' LIMIT 1")[0]
    x = api.nhan_file([Path(DATASET_DIR) / g["duong_dan"]])[0]
    ok("file đã có trong hồ sơ gốc thì báo trùng", x["trang_thai"] == "trung" and x["trung_voi"]["ma_kh"] == g["ma_kh"])
    ok("bản lưu giữ nguyên từng byte", Path(kho.lay(ma)["duong_dan"]).read_bytes() == Path(f1).read_bytes())

    h = threading.Event()
    h.set()
    ok("hủy trước khi chạy", api.nhan_file([word("huy.docx", PHIEU + ["x"])], huy=h)[0]["trang_thai"] == "huy")
    d = fitz.open()
    for i in range(6):
        p = d.new_page()
        m = io.BytesIO()
        anh([f"TRANG THỬ SỐ {i + 1}", "Mã khách hàng: KH045", f"Số tiền: {i + 1}.000.000 đồng"]).save(m, "PNG")
        p.insert_image(p.rect, stream=m.getvalue())
    d.save(TAM / "scan6.pdf")
    h, dem = threading.Event(), []

    def dung_lai(t):
        dem.append(t)
        if t["ti_le"] > 0.1:
            h.set()
    truoc = len(kho.ds())
    ok("hủy giữa lúc đọc ảnh, không lưu gì", api.nhan_file([TAM / "scan6.pdf"], dung_lai, h)[0]["trang_thai"] == "huy" and len(kho.ds()) == truoc)
    x = api.nhan_file([TAM / "scan6.pdf"])[0]
    ok("PDF quét nhiều trang: đủ 6 trang, đúng thứ tự", x["ma"] and [t["trang"] for t in api.xem(x["ma"])["trang"]] == [1, 2, 3, 4, 5, 6] and "6" in api.xem(x["ma"])["chu"][-1]["chu"])
    d = fitz.open()
    d.new_page().insert_text((72, 100), "HOP DONG DAT COC\nMa khach hang: KH045 co chu san trong file, khong can quet lai trang nay.\nNoi dung trang mot du dai de nhan la trang co chu.")
    m = io.BytesIO()
    anh(["TRANG HAI LÀ ẢNH QUÉT", "Mã khách hàng: KH045"]).save(m, "PNG")
    p = d.new_page()
    p.insert_image(p.rect, stream=m.getvalue())
    d.save(TAM / "tron.pdf")
    t = api.xem(api.nhan_file([TAM / "tron.pdf"])[0]["ma"])["trang"]
    ok("chỉ quét chữ ở trang không có chữ", [y["nguon"] for y in t] == ["chu", "ocr"])

    dai = TAM / ("t" * 90) / ("m" * 90)
    Path(long_path(dai)).mkdir(parents=True)
    f = dai / ("Phiếu thông tin rất dài " * 5 + ".docx").replace(" .", ".")
    word("tam.docx", PHIEU + ["Ghi chú: bản khác"])
    shutil.copy(TAM / "tam.docx", long_path(f))
    x = api.nhan_file([f])[0]
    ok(f"đường dẫn dài {len(str(f))} ký tự", x["trang_thai"] == "cho_duyet")
    api.sua_muc(x["ma"], "ho_ten", "Bùi Thu Vy")
    for y in api.xem(x["ma"])["muc"]:
        if y["trang_thai"] == "can_hoi":
            api.sua_muc(x["ma"], y["khoa"], y["gia_tri"])
    api.duyet(x["ma"])
    ok("  tên lưu trong kho đã rút ngắn", len(Path(api.xem(x["ma"])["duong_dan"]).name) < 80)
    api.go_bo(x["ma"])

    wb = openpyxl.Workbook()
    for a in (("Mã khách hàng:", "KH045"), ("Họ và tên:", "Bùi Thu Vy"), ("Số tiền", 15000000)):
        wb.active.append(a)
    wb.save(TAM / "bang.xlsx")
    m = {y["khoa"]: y["gia_tri"] for y in api.xem(api.nhan_file([TAM / "bang.xlsx"])[0]["ma"])["muc"]}
    ok("Excel: nhãn và giá trị ở hai ô", m.get("ma_kh") == "KH045" and m.get("ho_ten") == "Bùi Thu Vy")

    im = anh(PHIEU)
    qr = cv2.QRCodeEncoder.create().encode("001191000222||Bùi Thu Vy|03021991|Nữ|Số 9 phố QR, Hà Nội|05062022")
    im.paste(Image.fromarray(np.kron(qr, np.ones((7, 7), np.uint8))), (980, 620))
    im.rotate(90, expand=True).save(TAM / "xoay.png")
    x = api.xem(api.nhan_file([TAM / "xoay.png"])[0]["ma"])
    m = {y["khoa"]: y for y in x["muc"]}
    ok("ảnh xoay ngang vẫn đọc được", m["ma_kh"]["gia_tri"] == "KH045" and m["ho_ten"]["gia_tri"] == "Bùi Thu Vy")
    ok("mã QR trên thẻ được ưu tiên hơn chữ quét", m["cccd"]["gia_tri"] == "001191000222")

    x = api.xem(ma)
    m = {y["khoa"]: y for y in x["muc"]}
    ok("tách đủ mục", all(m[k]["gia_tri"] == v for k, v in {"ma_kh": "KH045", "ho_ten": "Bùi Thu Vy", "ngay_sinh": "03/02/1991", "cccd": "001191000111", "email": "thu.vy.moi@example.com"}.items()))
    ok("mục nào cũng có trang và dòng gốc", all(y["trang"] == 1 and y["trich"] for y in x["muc"] if y["khoa"] != "loai"))
    ok("CCCD khác CSDL thì hỏi", m["cccd"]["trang_thai"] == "can_hoi" and m["cccd"]["khac_csdl"])
    r = api.duyet(ma)
    ok("còn mục phải hỏi thì chưa duyệt được", not r["ok"] and r["con_hoi"] and kho.lay(ma)["trang_thai"] == "cho_duyet")
    ok("chưa duyệt thì không dùng để điền giấy", not api.cho_dien("KH045", None, NAY))
    for k, v in (("cccd", "123"), ("ngay_sinh", "31/02/1990"), ("sdt", "12"), ("ma_kh", "KH999"), ("khong_co", "x")):
        try:
            api.sua_muc(ma, k, v)
            ok(f"giá trị sai {k}={v} bị từ chối", False)
        except ValueError:
            ok(f"giá trị sai {k}={v} bị từ chối", True)
    doi = {y["khoa"]: y for y in api.sua_muc(ma, "ma_kh", "KH001")["muc"]}
    ok("đổi khách thì đối chiếu lại với khách mới", "Nguyễn Minh Anh" == doi["ho_ten"]["csdl"] and doi["ngay_sinh"]["trang_thai"] == "can_hoi")
    api.sua_muc(ma, "ma_kh", "kh45")
    api.sua_muc(ma, "cccd", None)
    for y in api.xem(ma)["muc"]:
        if y["trang_thai"] == "can_hoi":
            api.sua_muc(ma, y["khoa"], y["gia_tri"])
    ok("trả lời hết thì duyệt được", api.duyet(ma)["ok"])
    ok("file nằm trong thư mục của khách, bản chờ đã dọn", "KH045" in api.xem(ma)["duong_dan"] and not list((TAM / "kho/cho_duyet").glob(ma + "*")))
    try:
        api.sua_muc(ma, "email", "a@b.vn")
        ok("đã duyệt thì không sửa được", False)
    except ValueError:
        ok("đã duyệt thì không sửa được", True)

    g = Gom("phieu_thong_tin", "KH045", None, {}, "", hom_nay=NAY)
    dung = g.nguon.get("mua.email", "").startswith("Tài liệu bạn đưa vào: phieu KH045.docx, trang 1")
    ok("điền giấy lấy từ tài liệu vừa duyệt, ghi rõ nguồn", g.v.get("mua.email") == "thu.vy.moi@example.com" and dung)
    ok("mục đã bỏ không được dùng", g.v.get("mua.cccd") != "001191000111")
    g = Gom("phieu_thong_tin", "KH045", None, {"mua.email": "tay@example.com"}, "", hom_nay=NAY)
    ok("nhân viên tự gõ thì theo nhân viên", g.v.get("mua.email") == "tay@example.com")
    f2 = word("phieu 2.docx", [y.replace("thu.vy.moi", "khac.han") for y in PHIEU if "CCCD" not in y])
    m2 = api.nhan_file([f2])[0]["ma"]
    for y in api.xem(m2)["muc"]:
        if y["trang_thai"] == "can_hoi":
            api.sua_muc(m2, y["khoa"], y["gia_tri"])
    api.duyet(m2)
    p = dien.soan("phieu_thong_tin", "KH045", dat={}, hom_nay=NAY)
    e = next(y for y in p["muc"] if y["khoa"] == "mua.email")
    ok("hai tài liệu ghi khác nhau thì hỏi, không tự chọn", e["trang_thai"] == "hoi_lai" and "khac.han" in e["gia_tri"] + e["ly_do"] and "Tài liệu bạn đưa vào" in e["nguon"])
    api.go_bo(m2)
    ok("gỡ tài liệu duyệt nhầm thì hết ảnh hưởng", not next(y for y in dien.soan("phieu_thong_tin", "KH045", dat={}, hom_nay=NAY)["muc"] if y["khoa"] == "mua.email")["trang_thai"] == "hoi_lai")
    m3 = api.nhan_file([word("hop dong.docx", ["HỢP ĐỒNG ĐẶT CỌC", "Số: HĐC-045/2027/HP", "Hôm nay, ngày 06 tháng 01 năm 2027", "Bên mua: ông/bà Bùi Thu Vy, mã khách KH045", "Số tiền đặt cọc là: 999.000.000 đồng"])])[0]["ma"]
    v = {y["khoa"]: y for y in api.xem(m3)["muc"]}
    ok("giấy ghi ngày sau hôm nay thì hỏi", v["ngay_giay"]["trang_thai"] == "can_hoi" and "sau hôm nay" in v["ngay_giay"]["ly_do"])
    ok("số tiền khác CSDL thì hỏi và nêu số của CSDL", v["so_tien"]["trang_thai"] == "can_hoi" and v["so_tien"]["khac_csdl"])
    api.tu_choi(m3)
    ok("từ chối: xóa bản chép, file gốc còn nguyên", (TAM / "hop dong.docx").exists() and not kho.lay(m3)["tep"] and not kho.lay(m3)["du_lieu"])
    ok("từ chối rồi thì đưa lại được", api.nhan_file([TAM / "hop dong.docx"])[0]["trang_thai"] == "cho_duyet")

    k = tim_tai_lieu.tim("KH045", "giấy tôi vừa đưa vào", NAY)
    ok("tìm được tài liệu vừa đưa vào", [t["ma"] for n in k["nhom"] for t in n["ds"]] == [ma])
    k = tim_tai_lieu.tim("KH008", "hợp đồng cọc", NAY)
    ok("giấy ghi ngày sau hôm nay phải là dự kiến", k["tong"] and all(t["du_kien"] for n in k["nhom"] for t in n["ds"]))
    xa = max((r["duong_dan"] for r in q._q("SELECT duong_dan FROM tai_lieu WHERE duong_dan LIKE '%%.docx'")), key=len)
    m = tim_tai_lieu.de_mo(Path(DATASET_DIR) / xa)
    ok(f"mở được file có đường dẫn {len(str(Path(DATASET_DIR) / xa))} ký tự qua bản chép tạm", Path(m).exists() and len(m) < 240 and not m.startswith(str(DATASET_DIR)))
    a, b = tim_tai_lieu.luu_ban_sao(Path(DATASET_DIR) / xa, TAM), tim_tai_lieu.luu_ban_sao(Path(DATASET_DIR) / xa, TAM)
    ok("lưu bản sao không ghi đè", a != b)
    for bay in ("C:/Windows/win.ini", str(cau_hinh.BDS_RAG / ".env"), str(Path(DATASET_DIR) / "Mock Data" / ".." / ".." / "bds_rag" / ".env")):
        try:
            tim_tai_lieu.de_mo(bay)
            ok(f"không mở file ngoài hồ sơ: {bay[-25:]}", False)
        except ValueError:
            ok(f"không mở file ngoài hồ sơ: {bay[-25:]}", True)

    for t, d in kq:
        print("OK  " if d else "HỎNG", t)
    print(f"{sum(d for _, d in kq)}/{len(kq)} đạt")
    shutil.rmtree(long_path(TAM), ignore_errors=True)
    sys.exit(not all(d for _, d in kq))


if __name__ == "__main__":
    main()
