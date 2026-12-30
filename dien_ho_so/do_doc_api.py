"""Đo đọc chữ trên giấy giả lập khó: python -X utf8 -m dien_ho_so.do_doc_api [tên ca …]. Ảnh thử lưu ở ket_qua/do_ocr/."""
import collections
import io
import os
import sys
import time

import cv2
import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFont

from dien_ho_so.cau_hinh import GOC
from dien_ho_so.nhap_tai_lieu import doc_chu as C

from ingest.ocr_bench import _lev, _norm

RA = GOC / "ket_qua" / "do_ocr"
W, H = 1654, 2339
KY = "Nguoi ky: CONG TY MO PHONG. Ngay ky: 18/11/2026 09:15:00"
COC = """[HỒ SƠ MÔ PHỎNG - KHÔNG CÓ GIÁ TRỊ PHÁP LÝ]
HỢP ĐỒNG ĐẶT CỌC
Số: HĐC-073/2026/MP
Hôm nay, ngày 18 tháng 11 năm 2026, tại Hà Nội, chúng tôi gồm:
BÊN ĐẶT CỌC (BÊN A)
Họ và tên: Đỗ Nguyễn Khánh Huyền
Ngày sinh: 27/09/1988
Số CCCD: 001188036279, cấp ngày 14/03/2022
Địa chỉ thường trú: Số 36 ngõ 175 phố Lạc Long Quân, Tây Hồ, Hà Nội
Số điện thoại: 0903 586 217
BÊN NHẬN ĐẶT CỌC (BÊN B)
Họ và tên: Trịnh Quốc Vượng
Số CCCD: 001079065983, cấp ngày 09/08/2021
Địa chỉ thường trú: Tổ 8, phường Ngọc Thụy, Long Biên, Hà Nội
Điều 1. Số tiền đặt cọc: 685.500.000 đồng
Bằng chữ: Sáu trăm tám mươi lăm triệu năm trăm nghìn đồng
Điều 2. Giá chuyển nhượng: 8.936.750.000 đồng
Điều 3. Thời hạn đặt cọc: đến hết ngày 16/01/2027""".split("\n")
DIEU = """[HỒ SƠ MÔ PHỎNG - KHÔNG CÓ GIÁ TRỊ PHÁP LÝ]
Điều 4. Quyền và nghĩa vụ của Bên A
4.1. Thanh toán đủ số tiền còn lại là 8.251.250.000 đồng cho Bên B trong thời hạn 30 ngày
kể từ ngày hai bên ký hợp đồng chuyển nhượng tại tổ chức hành nghề công chứng.
4.2. Được nhận bàn giao nhà, đất cùng toàn bộ giấy tờ bản gốc có liên quan đúng thời hạn.
4.3. Chịu lệ phí trước bạ theo mức 0,5% và phí công chứng, trừ khi có thỏa thuận khác.
4.4. Nếu từ chối giao kết hợp đồng thì số tiền đặt cọc 685.500.000 đồng thuộc về Bên B.
Điều 5. Quyền và nghĩa vụ của Bên B
5.1. Bảo đảm thửa đất số 147, tờ bản đồ số 32, diện tích 68,4 m² không có tranh chấp,
không bị kê biên và không thuộc diện quy hoạch phải thu hồi tại thời điểm ký hợp đồng này.
5.2. Nộp thuế thu nhập cá nhân 2% theo quy định, tương ứng 178.735.000 đồng.
5.3. Nếu từ chối giao kết thì phải trả lại tiền đặt cọc và một khoản tương đương, tổng cộng
là 1.371.000.000 đồng, chậm nhất trong 07 ngày kể từ ngày nhận được thông báo của Bên A.
Điều 6. Phương thức thanh toán
6.1. Chuyển khoản vào tài khoản số 19036875520148 mở tại ngân hàng do Bên B chỉ định.
6.2. Mỗi lần chậm thanh toán, Bên A chịu lãi 0,03%/ngày trên số tiền chậm trả.
Điều 7. Giải quyết tranh chấp
7.1. Hai bên ưu tiên thương lượng, hòa giải trên tinh thần tôn trọng quyền lợi của nhau.
7.2. Nếu không thương lượng được thì đưa ra Tòa án nhân dân có thẩm quyền giải quyết.
Hợp đồng gồm 04 trang, lập thành 03 bản có giá trị như nhau, mỗi bên giữ 01 bản.""".split("\n")
BANG = [["Đợt", "Hạn nộp", "Tỷ lệ", "Số tiền (đồng)", "Ghi chú"], ["1", "15/01/2027", "30%", "2.681.025.000", "Ký hợp đồng"], ["2", "20/04/2027", "20%", "1.787.350.000", "Xong móng"], ["3", "18/07/2027", "20%", "1.787.350.000", "Cất nóc"],
        ["4", "25/10/2027", "25%", "2.234.187.500", "Bàn giao"], ["5", "30/01/2028", "5%", "446.837.500", "Nhận sổ"]]


def chu(co, kieu="times"):
    return ImageFont.truetype(f"C:/Windows/Fonts/{kieu}.ttf", co)


def giay(dong, co=36, cach=88, kieu="times"):
    im = Image.new("RGB", (W, H), "white")
    ve = ImageDraw.Draw(im)
    for i, s in enumerate(dong):
        ve.text((130, 140 + i * cach), s, font=chu(co, kieu), fill=(20, 20, 20))
    return np.asarray(im)[:, :, ::-1].copy()


def bang():
    im = Image.new("RGB", (W, H), "white")
    ve, x = ImageDraw.Draw(im), [110, 240, 520, 680, 1080, 1540]
    ve.text((420, 150), "PHỤ LỤC TIẾN ĐỘ THANH TOÁN", font=chu(40), fill=0)
    for i, r in enumerate(BANG):
        for j, c in enumerate(r):
            ve.rectangle((x[j], 280 + i * 95, x[j + 1], 375 + i * 95), outline=(60, 60, 60), width=2)
            ve.text((x[j] + 16, 305 + i * 95), c, font=chu(34), fill=0)
    return np.asarray(im)[:, :, ::-1].copy()


def chup(a, manh=1.0):
    r = np.random.default_rng(5)
    goc = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    dich = np.float32([[210, 190], [W + 90, 120 + 90 * manh], [W + 190, H + 60], [90, H + 170]])
    m, co = cv2.getPerspectiveTransform(goc, dich), (W + 320, H + 300)
    nen = np.full((co[1], co[0], 3), (62, 84, 112), np.uint8)
    phu = cv2.warpPerspective(np.full((H, W), 255, np.uint8), m, co)
    anh = np.where(phu[..., None] > 127, cv2.warpPerspective(a, m, co), nen).astype(np.float32)
    y, x = np.mgrid[0:co[1], 0:co[0]]
    anh *= (1.0 - 0.45 * manh * (x / co[0]) * (y / co[1]) - 0.12)[..., None]
    return np.clip(cv2.GaussianBlur(anh, (0, 0), 1.1 * manh) + r.normal(0, 6, anh.shape), 0, 255).astype(np.uint8)


def dau_do(a):
    lop = np.full_like(a, 255)
    for tam in ((560, 1390), (900, 700)):
        cv2.circle(lop, tam, 190, (60, 50, 215), 9)
        cv2.circle(lop, tam, 135, (60, 50, 215), 4)
        cv2.putText(lop, "MO PHONG", (tam[0] - 118, tam[1] + 12), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (60, 50, 215), 7)
    return np.minimum(a, cv2.addWeighted(lop, 0.8, np.full_like(a, 255), 0.2, 0))


def dau_that(a, tam, mau=(45, 35, 200), hat=1):
    """Dấu gần giống thật hơn: mực loang không đều, chữ chạy vòng, sao ở giữa, nghiêng nhẹ."""
    r, k = np.random.default_rng(hat), 480
    im = Image.new("L", (k, k), 0)
    ve = ImageDraw.Draw(im)
    ve.ellipse((20, 20, k - 20, k - 20), outline=255, width=10)
    ve.ellipse((105, 105, k - 105, k - 105), outline=255, width=5)
    for i, c in enumerate("CÔNG TY CỔ PHẦN MÔ PHỎNG * HÀ NỘI * "):
        o = Image.new("L", (k, k), 0)
        ImageDraw.Draw(o).text((k // 2, 63), c, font=chu(44, "arialbd"), fill=255, anchor="mm")
        im.paste(255, mask=o.rotate(-i * 10))
    ve.regular_polygon((k // 2, k // 2, 60), 5, fill=255)
    muc = np.asarray(im.rotate(int(r.integers(-25, 25)))).astype(np.float32) / 255
    muc *= np.clip(cv2.resize(r.uniform(0.35, 1.25, (24, 24)).astype(np.float32), (k, k), interpolation=cv2.INTER_CUBIC), 0.25, 1)
    x, y = tam[0] - k // 2, tam[1] - k // 2
    o = a[y:y + k, x:x + k]
    o[:] = (o * (1 - muc[..., None] * (1 - np.float32(mau) / 255))).astype(np.uint8)
    return a


def so_do():
    """Dấu đè chữ, cộng số phát hành in đỏ nằm ngoài dấu: lọc dấu không được làm mất số này."""
    a = Image.fromarray(giay(COC)[:, :, ::-1])
    ImageDraw.Draw(a).text((950, 60), "Số phát hành: 58274163", font=chu(40), fill=(200, 30, 40))
    return dau_that(np.asarray(a)[:, :, ::-1].copy(), (620, 1480), hat=4)


def fax(a):
    x = cv2.resize(a, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA).astype(np.float32)
    x = cv2.GaussianBlur(x, (0, 0), 0.7) * 0.8 + 35 + np.random.default_rng(3).normal(0, 20, x.shape)
    return np.clip(x, 0, 255).astype(np.uint8)


def png(a, duoi=".jpg"):
    return cv2.imencode(duoi, a)[1].tobytes()


def pdf_ky_so(a):
    d = pymupdf.open()
    p = d.new_page(width=595, height=842)
    p.insert_image(p.rect, stream=png(a))
    p.insert_text((330, 815), KY, fontsize=7)
    return d.tobytes()


def cac_ca():
    bd = ["PHỤ LỤC TIẾN ĐỘ THANH TOÁN"] + [" ".join(r) for r in BANG]
    return {"scan_sach": (png(giay(COC)), "a.jpg", COC), "chup_nghieng": (png(chup(giay(COC))), "a.jpg", COC), "dau_do": (png(dau_do(giay(COC))), "a.jpg", COC),
            "fax_mo": (png(fax(giay(COC))), "a.jpg", COC), "xoay_ngang": (png(np.rot90(giay(COC)).copy()), "a.jpg", COC), "hop_dong_day": (png(giay(DIEU, 31, 92)), "a.jpg", DIEU),
            "bang_chup": (png(chup(bang(), 0.8)), "a.jpg", bd), "pdf_ky_so": (pdf_ky_so(giay(COC)), "a.pdf", [*COC, KY]),
            "dau_that": (png(dau_that(dau_that(giay(COC), (560, 1390)), (900, 760), hat=2)), "a.jpg", COC), "dau_chup": (png(chup(dau_that(giay(COC), (600, 1450), hat=3))), "a.jpg", COC),
            "chu_do": (png(so_do()), "a.jpg", ["Số phát hành: 58274163", *COC]), "dau_pdf": (pdf_ky_so(dau_that(giay(COC), (560, 1390))), "a.pdf", [*COC, KY])}


def so_trong(s):
    return [t for t in (x.strip(".,;:()%") for x in s.split()) if sum(c.isdigit() for c in t) >= 4]


def cham(d, dap):
    g, o = _norm(" ".join(dap)), _norm(" ".join(x[2] for x in d["dong"]))
    a, b = collections.Counter(so_trong(g)), collections.Counter(so_trong(o))
    sai_chac = [t for x in d["dong"] for t, c in x[3] or [] if c >= 90 and so_trong(t) and so_trong(t)[0] not in a]
    return {"cer": 100 * _lev(g, o) / len(g), "so": sum((a & b).values()), "tong": sum(a.values()), "thieu": list((a - b).elements()), "sai_chac": sai_chac, "may": "+".join(sorted({t.get("may_doc") or t["nguon"] for t in d["trang"]}))}


def main():
    RA.mkdir(parents=True, exist_ok=True)
    cai, ca, tong = os.environ.get("OCR_API"), cac_ca(), collections.defaultdict(list)
    for ten in sys.argv[1:] or ca:
        b, f, dap = ca[ten]
        (RA / (ten + f[1:])).write_bytes(b)
        for nhan in ("tesseract", "chuoi"):
            os.environ.pop("OCR_API", None)
            if nhan == "tesseract":
                os.environ["OCR_API"] = ""
            elif cai is not None:
                os.environ["OCR_API"] = cai
            t = time.time()
            try:
                d = C.doc_bytes(b, f)
                k = cham(d, dap)
            except C.LoiFile as e:
                print(f"{ten:13} {nhan:9} LỖI {e}", flush=True)
                continue
            tong[nhan].append(k)
            print(f"{ten:13} {nhan:9} đọc bằng {k['may']:10} sai chữ {k['cer']:5.1f}%  số đúng {k['so']}/{k['tong']}  {time.time() - t:5.1f} giây" + (f"  thiếu {k['thieu']}" if k["thieu"] else "") + (f"  SAI MÀ CHẮC {k['sai_chac']}" if k["sai_chac"] else ""), flush=True)
    for nhan, ds in tong.items():
        print(f"== {nhan}: {len(ds)} trang, sai chữ trung bình {sum(k['cer'] for k in ds) / len(ds):.1f}%, số đúng {sum(k['so'] for k in ds)}/{sum(k['tong'] for k in ds)}, số sai mà không hỏi {sum(len(k['sai_chac']) for k in ds)}")


if __name__ == "__main__":
    main()
