import io
import os
import sys

import pymupdf
from PIL import Image, ImageDraw, ImageFont

from dien_ho_so.nhap_tai_lieu import doc_api as A, doc_chu as C
from tro_ly_chung.goi_api import HetMienPhi, LoiModel, kiem_mien_phi, mo_hinh, noi_chay

DONG = ["PHIẾU THU TIỀN ĐẶT CỌC", "Họ và tên: Bùi Thu Vy", "Số CCCD: 001191000111", "Số tiền: 50.000.000 đồng", "Lý do nộp: đặt cọc mua căn hộ"]


def anh(dong=DONG):
    im = Image.new("RGB", (1400, 1000), "white")
    ve, f = ImageDraw.Draw(im), ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 34)
    for i, x in enumerate(dong):
        ve.text((90, 80 + i * 62), x, font=f, fill="black")
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def pdf(n):
    d = pymupdf.open()
    for _ in range(n):
        p = d.new_page(width=700, height=500)
        p.insert_image(p.rect, stream=anh())
    return d.tobytes()


def may(dong, tin=92.0):
    return lambda a, huy=None: [(s, [(t, tin) for t in s.split()]) for s in dong]


def khong_co(a, huy=None):
    raise FileNotFoundError


def tra(chu, ra=100):
    def goi(tro_ly, nd, **k):
        goi.lan.append((nd, k))
        if isinstance(chu, Exception):
            raise chu
        return {"chu": chu, "ra": ra}
    goi.lan = []
    return goi


def main():
    kq, goc, os.environ["OCR_API"], os.environ["OCR_API_TOI_DA_TRANG"] = [], C._tesseract, "", "10"
    ok = lambda ten, d: kq.append((ten, bool(d)))
    A.MOI_PHUT = 10 ** 6
    chu = lambda d: [x[2] for x in d["dong"]]
    tin = lambda d, t: next(c for x in d["dong"] for w, c in x[3] if w == t)

    C._tesseract, g = may(DONG), tra("\n".join(DONG))
    d = C.doc_bytes(anh(), "a.png", goi=g)
    ok("đọc bằng Nemotron, giữ đúng dạng dữ liệu cũ", chu(d) == DONG and d["trang"][0]["may_doc"] == "nemotron" and d["trang"][0]["nguon"] == "ocr")
    ok("hai máy đọc giống nhau thì độ chắc cao", tin(d, "001191000111") == 95 and not d["canh_bao"])
    nd, k = g.lan[0]
    ok("gửi đúng model, có ảnh kèm theo", len(g.lan) == 1 and k["model"] == "nemotron" and nd[1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))

    d = C.doc_bytes(anh(), "a.png", goi=tra("\n".join(DONG).replace("50.000.000", "56.000.000")))
    ok("số tiền hai máy đọc khác nhau thì dưới ngưỡng phải hỏi", tin(d, "56.000.000") < 85 and tin(d, "001191000111") == 95)
    d = C.doc_bytes(anh(), "a.png", goi=tra("\n".join(DONG).replace("001191000111", "0011910[?]111")))
    ok("chỗ model ghi không rõ thì độ chắc thấp", tin(d, "0011910[?]111") == 30)

    for ten, g in (("lỗi mạng", tra(LoiModel("mất mạng"))), ("trả lời bị cắt", tra("\n".join(DONG), A.TOI_DA_CHU)), ("chép lặp", tra("\n".join(DONG + ["lặp dòng"] * 9))), ("bỏ sót chữ", tra(DONG[0]))):
        d = C.doc_bytes(anh(), "a.png", goi=g)
        ok(f"{ten}: quay về Tesseract và báo", chu(d) == DONG and d["trang"][0]["may_doc"] == "tesseract" and "Tesseract" in " ".join(d["canh_bao"]))

    g = tra(HetMienPhi("luot", "Hết lượt miễn phí hôm nay"))
    d = C.doc_bytes(pdf(8), "a.pdf", goi=g)
    ok("hết lượt thì thôi gọi tiếp, đủ trang", len(g.lan) < 8 and len(d["trang"]) == 8 and all(t["may_doc"] == "tesseract" for t in d["trang"]))
    os.environ["OCR_API_TOI_DA_TRANG"] = "2"
    g = tra("\n".join(DONG))
    d = C.doc_bytes(pdf(5), "a.pdf", goi=g)
    ok("không gửi quá số trang cho phép, có báo", len(g.lan) == 2 and sum(t["may_doc"] == "nemotron" for t in d["trang"]) == 2 and "giữ lượt" in " ".join(d["canh_bao"]))

    C._tesseract = khong_co
    d = C.doc_bytes(anh(), "a.png", goi=tra("\n".join(DONG)))
    ok("chưa cài Tesseract vẫn đọc được, nhưng mục nào cũng phải hỏi", chu(d) == DONG and tin(d, "001191000111") < 85)
    try:
        C.doc_bytes(pdf(5), "a.pdf", goi=tra("\n".join(DONG)))
        ok("chưa cài Tesseract, quá số trang: báo lỗi chứ không coi là trang trắng", False)
    except C.LoiFile as e:
        ok("chưa cài Tesseract, quá số trang: báo lỗi chứ không coi là trang trắng", "Tesseract" in str(e))

    os.environ["OCR_API_TOI_DA_TRANG"] = "10"
    C._tesseract = lambda a, huy=None: [] if a.mean() > 254.9 else may(DONG)(a)
    p = pymupdf.open(stream=pdf(1), filetype="pdf")
    t = p.new_page(width=700, height=500)
    b = io.BytesIO()
    Image.new("RGB", (1400, 1000), "white").save(b, "PNG")
    t.insert_image(t.rect, stream=b.getvalue())
    d = C.doc_bytes(p.tobytes(), "a.pdf", goi=lambda tl, nd, **k: {"chu": "[TRỐNG]" if len(nd[1]["content"][1]["image_url"]["url"]) < 60000 else "\n".join(DONG), "ra": 9})
    ok("trang trắng không làm hỏng cả file", chu(d) == DONG and "Trang 2 trắng" in " ".join(d["canh_bao"]))

    C._tesseract = may(DONG)
    A.chat, cu = tra("\n".join(DONG)), A.chat
    d = C.doc_bytes(anh(), "a.png")
    ok("chưa bật OCR_API thì không gửi gì lên mạng", not A.chat.lan and d["trang"][0]["may_doc"] == "tesseract" and "không gửi" in A.cau_rieng_tu())
    os.environ["OCR_API"] = "nemotron"
    C.doc_bytes(anh(), "a.png")
    ok("bật rồi thì gửi, và app nói rõ là có gửi", len(A.chat.lan) == 1 and "được gửi lên OpenRouter" in A.cau_rieng_tu())
    os.environ["OCR_API"] = "nemotron_nvidia"
    d = C.doc_bytes(anh(), "a.png")
    ok("chọn NVIDIA thì gọi đúng nơi và app ghi đúng tên", A.chat.lan[-1][1]["model"] == d["trang"][0]["may_doc"] == "nemotron_nvidia" and "NVIDIA" in A.cau_rieng_tu())
    ok("model khai trong mo_hinh.json, qua được chốt miễn phí", all(kiem_mien_phi(mo_hinh(m)) is None and noi_chay(mo_hinh(m)) == n for m, n in A.NOI.items()))
    os.environ["OCR_API"] = ""

    def trang(chu_that, ti_le):
        d = pymupdf.open()
        p = d.new_page(width=700, height=500)
        p.insert_image(pymupdf.Rect(0, 0, 700 * ti_le, 500), stream=anh(), keep_proportion=False)
        for i in range(0, len(chu_that), 90):
            p.insert_text((20, 400 + i / 90 * 8), chu_that[i:i + 90], fontsize=6)
        return C.doc_bytes(d.tobytes(), "a.pdf")
    ky = "Nguoi ky: CONG TY MO PHONG. Ngay ky: 01/12/2026 09:15:00. Da ky so hop le."
    ok("trang quét có lẫn chữ ký số vẫn được đọc ảnh", trang(ky, 1)["trang"][0]["nguon"] == "ocr")
    ok("bản quét đã có sẵn lớp chữ đầy đủ thì không đọc lại", trang("noi dung day du " * 60, 1)["trang"][0]["nguon"] == "chu")
    d = trang(ky, 0.3)
    ok("ảnh chèn giữa trang chữ thì báo chưa đọc ảnh", d["trang"][0]["nguon"] == "chu" and "chưa được đọc" in " ".join(d["canh_bao"]))
    os.environ["OCR_API"], cu_goi = "nemotron, groq_qwen", A.chat

    def chuoi(loi, groq="\n".join(DONG)):
        def goi(tl, nd, **k):
            goi.lan.append(k)
            x = loi if k["model"] == "nemotron" else groq
            if isinstance(x, Exception):
                raise x
            return {"chu": x, "ra": 9}
        goi.lan = []
        return goi
    A.chat = chuoi(LoiModel("đang bận"))
    d = C.doc_bytes(pdf(6), "a.pdf")
    ok("Nemotron lỗi thì sang Groq, có báo", all(t["may_doc"] == "groq_qwen" for t in d["trang"]) and "Qwen3.8 (Groq) thay" in " ".join(d["canh_bao"]))
    ok("Nemotron lỗi hai lần thì thôi thử trong file đó", sum(k["model"] == "nemotron" for k in A.chat.lan) <= 4)
    ok("Groq nhận giới hạn chữ riêng để không vượt 8.000 token/phút", all(k["max_tokens"] == 4000 for k in A.chat.lan if k["model"] == "groq_qwen"))
    A.chat = chuoi("\n".join(DONG))
    d = C.doc_bytes(anh(), "a.png")
    ok("Nemotron chạy tốt thì không gọi Groq", len(A.chat.lan) == 1 and not d["canh_bao"])
    A.chat = chuoi(HetMienPhi("luot", "hết lượt"), LoiModel("mất mạng"))
    d = C.doc_bytes(anh(), "a.png")
    ok("cả hai lỗi thì về Tesseract, nêu đủ lý do", d["trang"][0]["may_doc"] == "tesseract" and "hết lượt" in d["canh_bao"][0] and "mất mạng" in d["canh_bao"][0])
    A.chat = cu_goi
    os.environ["OCR_API"] = "viet_sai"
    n = len(A.chat.lan)
    C.doc_bytes(anh(), "a.png")
    ok("ghi sai tên thì không gửi gì", len(A.chat.lan) == n)
    A.chat, C._tesseract = cu, goc

    ok("bảng và Markdown đổi về dòng chữ", A.tach_dong("```\n**BẢNG**\n| Đợt | Số tiền |\n|---|---|\n| 1 | 5.000.000 |\n```") == ["BẢNG", "Đợt\tSố tiền", "1\t5.000.000"])
    s, ds = A.cham(["Đợt\tSố tiền"], [])[0][0]
    ok("vị trí từng từ khớp với dòng", len(s) == sum(len(t) + 1 for t, _ in ds) - 1)

    import cv2
    import numpy as np

    def trang(nen="white", dau=None, chu_do=False):
        im = Image.new("RGB", (1200, 1600), nen)
        ve, f = ImageDraw.Draw(im), ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 34)
        ve.text((100, 100), "58274163", font=f, fill=(200, 30, 40) if chu_do else "black")
        if dau:
            ve.ellipse(dau, outline=(210, 45, 55), width=9)
        ve.text((300, 790), "685.500.000", font=f, fill="black")
        return np.asarray(im)

    def xam(m):
        return cv2.cvtColor(m, cv2.COLOR_RGB2GRAY)
    x = C.loc_dau_do(trang(dau=(290, 690, 510, 910)))
    ok("nét dấu đỏ sáng gần bằng giấy, chữ đen giữ nguyên", x[690:780, 290:510].min() > 235 and x[790:830, 320:480].min() < 30)
    x = C.loc_dau_do(trang((250, 215, 215), (290, 690, 510, 910)))
    ok("giấy hồng vẫn lọc được dấu", int(x[695:780, 290:510].min()) > 200)
    m = trang(chu_do=True, dau=(290, 690, 510, 910))
    ok("chữ in đỏ ngoài dấu không bị đụng tới", (C.loc_dau_do(m)[80:160] == xam(m)[80:160]).all())
    for ten, m in (("trang không có dấu", trang()), ("giấy hồng không dấu", trang((250, 215, 215))), ("khung đỏ to bằng cả trang", trang(dau=(20, 20, 1180, 1580)))):
        ok(ten + " giữ nguyên từng điểm ảnh", (C.loc_dau_do(m) == xam(m)).all())

    from db import truy_van as q
    from dien_ho_so.nhap_tai_lieu import dinh_dang as F, doi_chieu, truong
    for x in ("đến hết ngày 16/01/2", "cấp ngày 36/01/2027", "sinh ngày 27/13/1988", "Ngày sinh: 27/09/198", "cấp ngày 08/2021", "Hôm nay, ngày 18 tháng 11 năm 202", "Số tiền: 685.500.00 đồng", "Giá: 8.936.750. đồng",
              "Số tiền: 685500.000 đồng", "Số tiền: 685.5OO.000 đồng", "Số CCCD: 00118803627, cấp ngày 14/03/2022", "CCCD số 0011880362791", "Số điện thoại: 0903 586 21"):
        ok("bắt được: " + x, len(F.soat(x)) == 1)
    for x in ("Số CCCD: 001188036279, cấp ngày 14/03/2022", "CCCD: 001 188 036 279 cấp 14/03/2022", "Số CMND: 012345678", "Giá: 8.936.750.000 đồng.", "tổng cộng 8.936.750.", "Số điện thoại: +84 903 586 217", "Điện thoại: 024 3825 1234",
              "Hotline điện thoại: 1900 6868", "Luật số 31/2024/QH15", "Nghị định 96/2024/NĐ-CP", "Số: HĐC-073/2026/MP", "Địa chỉ: Số 12/34/5 ngõ Văn Chương", "Mục 4.1.2 và 5.3", "diện tích 68,4 m²", "lãi 0,03%/ngày", "tháng 01/2027",
              "ngày ... tháng ... năm ...", "tài khoản số 1903.6875.5201", "Điện thoại: 0903586217 - 0912345678", "ngày 18.11.2026", "từ 15/01/2027 đến 20/04/2027", "Căn cước công dân số: 001188036279 do Cục Cảnh sát cấp"):
        ok("không báo nhầm: " + x, not F.soat(x))
    mau = ["HỢP ĐỒNG ĐẶT CỌC", "Hôm nay, ngày 18 tháng 11 năm 2026, tại Hà Nội", "BÊN ĐẶT CỌC (BÊN A)", "Họ và tên: Đỗ Nguyễn Khánh Huyền", "Ngày sinh: 27/09/1988", "Số CCCD: 001188036279, cấp ngày 14/03/2022", "Số điện thoại: 0903 586 217",
           "Số tiền đặt cọc: 685.500.000 đồng", "Số tiền còn lại: 8.251.250.000 đồng"]
    cu_q, q._q = q._q, lambda *a, **k: []
    truong._khach.cache_clear(), truong._can.cache_clear()

    def lay(cu_, moi, anh_=True):
        dong = [[1, i, s, [[t, 96] for t in s.split()] if anh_ else None] for i, s in enumerate((x.replace(cu_, moi) for x in mau), 1)]
        bao = F.ha_tin(dong)
        r = truong.trich(dong, "a.jpg")
        return {x["khoa"]: x for x in doi_chieu.xet(r["muc"], r["loai"], "")}, bao
    m, bao = lay("", "")
    ok("giấy đúng định dạng thì không hỏi thêm", not bao and [k for k, x in m.items() if x["trang_thai"] == "can_hoi"] == ["ma_kh"])
    for khoa, a, b in (("ngay_sinh", "27/09/1988", "27/09/198"), ("cccd", "001188036279", "00118803627"), ("ngay_cap", "14/03/2022", "14/03/20"), ("sdt", "0903 586 217", "0903 586 21"), ("so_tien", "685.500.000", "685.500.00"), ("ngay_giay", "năm 2026", "năm 202")):
        m, bao = lay(a, b)
        ok(f"{khoa} đọc cụt thì hỏi, nêu lý do", khoa in m and m[khoa]["gia_tri"] is None and m[khoa]["trang_thai"] == "can_hoi" and b in m[khoa]["ly_do"] and len(bao) == 1)
        ok(f"{khoa} đọc cụt không kéo theo mục khác", {k for k, x in m.items() if x["trang_thai"] == "can_hoi"} == {"ma_kh", khoa})
    m, bao = lay("27/09/1988", "27/09/198", False)
    ok("chữ có sẵn trong file (không phải ảnh) thì không soát", not bao and "ngay_sinh" not in m)
    q._q = cu_q

    for t, d in kq:
        print("OK  " if d else "HỎNG", t)
    print(f"{sum(d for _, d in kq)}/{len(kq)} đạt")
    sys.exit(not all(d for _, d in kq))


if __name__ == "__main__":
    main()
