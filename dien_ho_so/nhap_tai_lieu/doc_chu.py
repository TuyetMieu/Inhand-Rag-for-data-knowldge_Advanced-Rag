import collections
import io
import os
import re
import subprocess
import tempfile
import threading
import unicodedata
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from dien_ho_so import cau_hinh
from dien_ho_so.nhap_tai_lieu import dinh_dang, doc_api
from config import long_path
from ingest.extract import W, _p_text, _table_lines, _v
from ingest.ocr import TESS, TESSDATA

TOI_DA_MB, TOI_DA_TRANG, TOI_DA_DONG_XLSX, TOI_DA_GIAI_NEN = 60, 200, 5000, 400 * 2 ** 20
IT_CHU = 25
ANH_CA_TRANG, ANH_DANG_KE, CHU_LAN_TRANG_QUET = 0.5, 0.15, 600
QUA_MO = 45
DO_HON, DAU_NHO, DAU_TO = 40, 0.07, 0.4
CANH_DAI = 3300
SO_LUONG = max(2, min(10, (os.cpu_count() or 4) // 2))
_CHO = threading.BoundedSemaphore(SO_LUONG)


class LoiFile(Exception):
    pass


class DaHuy(Exception):
    pass


def bi_huy(huy):
    return bool(huy and (huy.is_set() if hasattr(huy, "is_set") else huy()))


def loai_file(b, ten):
    duoi = os.path.splitext(ten)[1].lower()
    if not b:
        raise LoiFile("File rỗng, không có nội dung")
    if b[:1024].find(b"%PDF") >= 0:
        return "pdf"
    if b[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                ten_z = set(z.namelist())
                if sum(x.file_size for x in z.infolist()) > TOI_DA_GIAI_NEN:
                    raise LoiFile("File nén bất thường (giải nén ra quá lớn) nên không mở")
        except zipfile.BadZipFile:
            raise LoiFile("File Word/Excel bị hỏng, không mở được. Hãy lưu lại từ bản gốc rồi đưa vào lại") from None
        if "word/document.xml" in ten_z:
            return "docx"
        if "xl/workbook.xml" in ten_z:
            return "xlsx"
        raise LoiFile("Đây là file nén hoặc loại file chưa hỗ trợ. Nhận PDF, ảnh, Word (.docx), Excel (.xlsx)")
    if b[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        if "EncryptedPackage".encode("utf-16-le") in b:
            raise LoiFile("File có mật khẩu. Hãy mở bằng mật khẩu, lưu một bản không đặt mật khẩu rồi đưa vào lại")
        raise LoiFile("File Word/Excel đời cũ (.doc, .xls). Hãy mở và lưu lại thành .docx hoặc .xlsx")
    if b[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1", b"ftyphevc"):
        raise LoiFile("Ảnh HEIC của iPhone chưa đọc được. Hãy lưu ảnh thành JPG rồi đưa vào lại")
    if b[:3] == b"\xff\xd8\xff" or b[:8] == b"\x89PNG\r\n\x1a\n" or b[:4] in (b"II*\0", b"MM\0*") or b[:2] == b"BM" or (b[:4] == b"RIFF" and b[8:12] == b"WEBP"):
        return "anh"
    if duoi in (".pdf", ".docx", ".xlsx", ".docm", ".xlsm", ".jpg", ".jpeg", ".png"):
        raise LoiFile(f"File bị hỏng: nội dung không phải {duoi}")
    raise LoiFile(f"Chưa hỗ trợ loại file {duoi or 'này'}. Nhận PDF, ảnh, Word (.docx), Excel (.xlsx)")


def loc_dau_do(m):
    """Ảnh RGB → ảnh xám đã xóa nét con dấu đỏ. Chỉ xóa trong khung hình đỏ to cỡ con dấu; chữ in đỏ nằm ngoài dấu giữ nguyên."""
    import cv2
    xam = cv2.cvtColor(m, cv2.COLOR_RGB2GRAY)
    t = min(1.0, 1200 / max(xam.shape))
    n = cv2.resize(m, None, fx=t, fy=t, interpolation=cv2.INTER_AREA).astype(np.int16)
    do = n[..., 0] - n[..., 1:].max(axis=2)
    nen = max(0, int(np.median(do)))
    k = cv2.morphologyEx((do > nen + DO_HON).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    canh = max(k.shape)
    for x, y, w, h, _ in cv2.connectedComponentsWithStats(k)[2][1:]:
        if min(w, h) < DAU_NHO * canh or max(w, h) > DAU_TO * canh:
            continue
        o = np.s_[max(0, int((y - 4) / t)):int((y + h + 4) / t) + 1, max(0, int((x - 4) / t)):int((x + w + 4) / t) + 1]
        v, g = m[o].astype(np.int16), xam[o]
        r, d = v[..., 0], v[..., 0] - v[..., 1:].max(axis=2) - nen
        net, giay = d > DO_HON, d < 12
        if not net.any() or not giay.any():
            continue
        sang = float(np.median(g[giay]))
        moi = np.minimum(r * (sang / max(float(np.median(r[net])), 1.0)), sang)
        xam[o] = np.where(d >= 12, np.maximum(moi, g), g).astype(np.uint8)
    return xam


def _xam(im):
    from PIL import ImageOps
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        from PIL import Image
        im = im.convert("RGBA")
        nen = Image.new("RGBA", im.size, "white")
        im = Image.alpha_composite(nen, im)
    if im.mode in ("RGB", "RGBA", "CMYK", "YCbCr"):
        return loc_dau_do(np.asarray(im.convert("RGB")))
    return np.asarray(im.convert("L"))


def _co_chuan(a):
    import cv2
    t = CANH_DAI / max(a.shape)
    if 0.85 < t < 1.15:
        return a
    return cv2.resize(a, None, fx=min(t, 4), fy=min(t, 4), interpolation=cv2.INTER_CUBIC if t > 1 else cv2.INTER_AREA)


def goc_nghieng(a):
    import cv2
    n = cv2.resize(a, None, fx=900 / max(a.shape), fy=900 / max(a.shape), interpolation=cv2.INTER_AREA)
    m = cv2.adaptiveThreshold(n, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 12)
    h, w = m.shape

    def diem(g):
        x = cv2.warpAffine(m, cv2.getRotationMatrix2D((w / 2, h / 2), g, 1), (w, h)).sum(axis=1, dtype=np.float64)
        return float(((x[1:] - x[:-1]) ** 2).sum())
    tho = max(np.arange(-8, 8.1, 1), key=diem)
    return float(max(np.arange(tho - 0.8, tho + 0.81, 0.2), key=diem))


def _xoay(a, g):
    import cv2
    h, w = a.shape
    return a if abs(g) < 0.15 else cv2.warpAffine(a, cv2.getRotationMatrix2D((w / 2, h / 2), g, 1), (w, h), flags=cv2.INTER_CUBIC, borderValue=255)


def lam_ro(a):
    import cv2
    nen = cv2.medianBlur(cv2.dilate(cv2.resize(a, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA), np.ones((9, 9), np.uint8)), 31)
    nen = cv2.resize(nen, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(cv2.divide(a, nen, scale=255), (3, 3), 0)


def _doc_qr(a):
    import cv2
    try:
        s, *_ = cv2.QRCodeDetector().detectAndDecode(a)
    except (cv2.error, UnicodeDecodeError):
        return None
    return s if s and re.match(r"\d{12}\|", s) else None


def _tesseract(a, huy=None):
    import cv2
    if bi_huy(huy):
        raise DaHuy
    env = dict(os.environ, TESSDATA_PREFIX=TESSDATA, OMP_THREAD_LIMIT="1")
    with _CHO, tempfile.TemporaryDirectory() as td:
        if bi_huy(huy):
            raise DaHuy
        p = os.path.join(td, "p.png")
        with open(p, "wb") as f:
            f.write(cv2.imencode(".png", a)[1].tobytes())
        r = subprocess.run([TESS, p, "stdout", "-l", "vie", "--psm", "3", "--dpi", "300", "tsv"], capture_output=True, env=env, timeout=180,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise LoiFile("Bộ đọc ảnh (Tesseract) báo lỗi: " + r.stderr.decode("utf-8", "replace")[:200])
    g = collections.OrderedDict()
    for x in r.stdout.decode("utf-8", "replace").splitlines()[1:]:
        c = x.split("\t")
        if len(c) == 12 and c[11].strip() and float(c[10]) >= 0:
            g.setdefault(tuple(c[2:5]), []).append((unicodedata.normalize("NFC", c[11].strip()), float(c[10])))
    return [(" ".join(t for t, _ in ds), ds) for ds in g.values()]


def _diem(kq):
    w = [(len(re.sub(r"\W", "", t)), c) for _, ds in kq for t, c in ds]
    n = sum(x for x, _ in w)
    return (sum(x * c for x, c in w) / n if n else 0.0), n


def ocr_anh(a, huy=None):
    a = _co_chuan(a)
    g = goc_nghieng(a)
    kq = _tesseract(_xoay(a, g), huy)
    d, n = _diem(kq)
    huong = 0
    if d < 70 or n < 30:
        with ThreadPoolExecutor(3) as ex:
            thu = list(ex.map(lambda k: (k, _tesseract(np.rot90(a, k), huy)), (1, 2, 3)))
        for k, x in thu:
            d2, n2 = _diem(x)
            if d2 * min(n2, 400) > max(d, 1) * min(n, 400) * 1.15:
                kq, d, n, huong = x, d2, n2, k
        if huong:
            a = np.ascontiguousarray(np.rot90(a, huong))
            g = goc_nghieng(a)
            x = _tesseract(_xoay(a, g), huy) if abs(g) >= 0.15 else kq
            if _diem(x)[0] > d:
                kq, (d, n) = x, _diem(x)
    if d < 88:
        x = _tesseract(_xoay(lam_ro(a), g), huy)
        d2, n2 = _diem(x)
        if d2 > d and n2 >= 0.8 * n:
            kq, d, n = x, d2, n2
    return kq, round(d, 1), round(huong * 90 + g, 1)


def _doc_mot(n, a, huy, api):
    if not api:
        return (*ocr_anh(a, huy), "tesseract")
    hong = False
    try:
        kq, d, g = ocr_anh(a, huy)
    except (FileNotFoundError, LoiFile):
        kq, d, g, hong = [], 0.0, 0.0, True
    k = round(g / 90)
    x = api.doc(n, _xoay(np.ascontiguousarray(np.rot90(_co_chuan(a), k)), g - 90 * k), kq, d)
    if bi_huy(huy):
        raise DaHuy
    if x is None:
        if hong:
            raise LoiFile(f"Trang {n}: model chưa đọc ({api.loi.get(n) or 'đã dùng hết số trang cho phép mỗi file'}) và Tesseract trên máy chưa cài hoặc bị lỗi")
        return kq, d, g, "tesseract"
    x, ten = x
    return x, round(_diem(x)[0], 1), g, ten


def _lam_trang(viec, tien_do, huy, tong, api=None):
    xong, khoa = [0], threading.Lock()

    def mot(v):
        n, lay = v
        if bi_huy(huy):
            raise DaHuy
        a = lay()
        ra = (*_doc_mot(n, a, huy, api), _doc_qr(a))
        with khoa:
            xong[0] += 1
            if tien_do:
                tien_do(f"Đang đọc ảnh: {xong[0]}/{len(viec)} trang", (tong - len(viec) + xong[0]) / tong)
        return n, ra
    if not viec:
        return {}
    with ThreadPoolExecutor(min(SO_LUONG, len(viec))) as ex:
        ds = [ex.submit(mot, v) for v in viec]
        try:
            return dict(f.result() for f in ds)
        except BaseException:
            for f in ds:
                f.cancel()
            raise


def _dong_pdf(pg):
    ds = sorted(pg.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    hang = []
    for w in ds:
        y, cao = (w[1] + w[3]) / 2, w[3] - w[1]
        if hang and abs(hang[-1][0] - y) < 0.45 * min(cao, hang[-1][1]) + 0.5:
            hang[-1][2].append(w)
        else:
            hang.append([y, cao, [w]])
    ra = []
    for _, cao, ws in hang:
        ws.sort(key=lambda w: w[0])
        s = ws[0][4]
        for a, b in zip(ws, ws[1:]):
            s += ("\t" if b[0] - a[2] > 1.2 * cao else " ") + b[4]
        ra.append(unicodedata.normalize("NFC", s))
    return ra


def _phan_anh(pg):
    import pymupdf
    s = sum(abs((pymupdf.Rect(x["bbox"]) & pg.rect).get_area()) for x in pg.get_image_info() if pymupdf.Rect(x["bbox"]).intersects(pg.rect))
    return min(1.0, s / max(pg.rect.get_area(), 1))


def _pdf(b, tien_do, huy, cb):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    try:
        d = pymupdf.open(stream=b, filetype="pdf")
        n = 0 if d.needs_pass else d.page_count
    except Exception:
        raise LoiFile("File PDF bị hỏng, không mở được. Hãy xin hoặc xuất lại bản khác") from None
    if d.needs_pass:
        raise LoiFile("File có mật khẩu. Hãy mở bằng mật khẩu, lưu một bản không đặt mật khẩu rồi đưa vào lại")
    if not n:
        raise LoiFile("File PDF bị hỏng hoặc không có trang nào")
    if n > TOI_DA_TRANG:
        raise LoiFile(f"File có {n} trang, vượt mức {TOI_DA_TRANG} trang. Hãy tách nhỏ rồi đưa vào")
    chu, viec, khoa = {}, [], threading.Lock()
    for i, pg in enumerate(d, 1):
        if bi_huy(huy):
            raise DaHuy
        x = _dong_pdf(pg)
        so, anh = sum(len(re.sub(r"\W", "", s)) for s in x), _phan_anh(pg)
        if so >= IT_CHU and not (anh >= ANH_CA_TRANG and so < CHU_LAN_TRANG_QUET):
            chu[i] = x
            if ANH_DANG_KE <= anh < ANH_CA_TRANG:
                cb.append(f"Trang {i} có ảnh chèn giữa chữ, chữ trong ảnh chưa được đọc")
        elif pg.get_images() or len(pg.get_drawings()) > 20:
            def lay(i=i):
                with khoa:
                    pg = d[i - 1]
                    p = pg.get_pixmap(dpi=min(300, int(72 * 4500 / max(pg.rect.width, pg.rect.height, 1))), colorspace=pymupdf.csRGB)
                    m = np.frombuffer(p.samples, np.uint8).reshape(p.height, p.stride)[:, :p.width * 3].reshape(p.height, p.width, 3).copy()
                return loc_dau_do(m)
            viec.append((i, lay))
        else:
            chu[i] = x
            if not x:
                cb.append(f"Trang {i} trắng")
    return chu, viec, n


def _docx(b, cb):
    from lxml import etree
    from PIL import Image
    an_toan = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
    z = zipfile.ZipFile(io.BytesIO(b))
    try:
        than = etree.fromstring(z.read("word/document.xml"), an_toan).find(W + "body")
        if than is None:
            raise ValueError
    except Exception:
        raise LoiFile("File Word bị hỏng, không đọc được nội dung") from None
    ten = z.namelist()
    if any("vbaProject" in x for x in ten):
        cb.append("File có macro: app chỉ đọc chữ, macro không được chạy")
    dong = []

    def di(cha):
        for el in cha:
            if el.tag == W + "p":
                dong.extend(x for x in _p_text(el).split("\n") if x.strip())
            elif el.tag == W + "tbl":
                dong.extend(y for x in _table_lines(el) for y in x.split("\n"))
            elif el.tag in (W + "sdt", W + "sdtContent"):
                di(el)
    di(than)
    dong = [unicodedata.normalize("NFC", x) for x in dong]
    it, viec = sum(len(x) for x in dong) < 50, []
    for x in sorted(x for x in ten if x.startswith("word/media/")):
        try:
            with Image.open(io.BytesIO(z.read(x))) as im:
                w, h = im.size
        except Exception:
            continue
        if min(w, h) >= (300 if it else 500) and max(w, h) >= 600:
            viec.append((len(viec) + 2, lambda x=x: _xam(Image.open(io.BytesIO(z.read(x))))))
    if len(viec) > 20:
        cb.append(f"File Word có {len(viec)} ảnh lớn, chỉ đọc 20 ảnh đầu")
    if viec and not it:
        cb.append("File Word có ảnh kèm theo; chữ trong ảnh được đọc bằng OCR (tính là trang 2 trở đi)")
    return {1: dong}, viec[:20], 1 + len(viec[:20])


def _xlsx(b, cb):
    import openpyxl
    z = zipfile.ZipFile(io.BytesIO(b))
    if any("vbaProject" in x for x in z.namelist()):
        cb.append("File có macro: app chỉ đọc chữ, macro không được chạy")
    try:
        wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True, keep_links=False)
        chu, con = {}, TOI_DA_DONG_XLSX
        for i, ws in enumerate(wb.worksheets, 1):
            dong, dau = [f"[Trang tính: {ws.title}]"], None
            for r in ws.iter_rows(values_only=True, max_row=TOI_DA_DONG_XLSX * 2, max_col=200):
                r = [_v(x) for x in r]
                co = [x for x in r if x]
                if not co:
                    continue
                if con <= 0:
                    cb.append(f"File Excel dài, chỉ đọc {TOI_DA_DONG_XLSX} dòng đầu")
                    break
                con -= 1
                if dau and len(co) > 2:
                    dong.append("; ".join(f"{h}: {x}" if h else x for h, x in zip(dau + [""] * len(r), r) if x))
                elif len(co) == 2:
                    dong.append(f"{co[0].rstrip(': ')}: {co[1]}")
                else:
                    dong.append(" | ".join(co))
                    if len(co) > 2:
                        dau = r
            chu[i] = [unicodedata.normalize("NFC", " ".join(x.split("\n"))) for x in dong]
        wb.close()
    except LoiFile:
        raise
    except Exception:
        raise LoiFile("File Excel bị hỏng, không đọc được nội dung") from None
    return chu, [], len(chu)


def _anh(b, cb):
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(b))
        n = min(getattr(im, "n_frames", 1), TOI_DA_TRANG)
        if im.width * im.height > 150_000_000:
            raise LoiFile("Ảnh quá lớn (trên 150 triệu điểm ảnh). Hãy giảm kích thước rồi đưa vào lại")
        ds = []
        for i in range(n):
            im.seek(i)
            ds.append(_xam(im))
    except LoiFile:
        raise
    except Exception:
        raise LoiFile("Ảnh bị hỏng, không mở được. Hãy chụp hoặc gửi lại") from None
    if min(ds[0].shape) < 250:
        raise LoiFile(f"Ảnh quá nhỏ ({ds[0].shape[1]}×{ds[0].shape[0]} điểm ảnh), không đọc được chữ. Hãy chụp lại gần hơn")
    return {}, [(i, lambda a=a: a) for i, a in enumerate(ds, 1)], n


def doc_bytes(b, ten, tien_do=None, huy=None, goi=None):
    if len(b) > TOI_DA_MB * 2 ** 20:
        raise LoiFile(f"File nặng {len(b) / 2 ** 20:.0f} MB, vượt mức {TOI_DA_MB} MB")
    kieu, cb = loai_file(b, ten), []
    chu, viec, n = _pdf(b, tien_do, huy, cb) if kieu == "pdf" else {"docx": _docx, "xlsx": _xlsx, "anh": _anh}[kieu](b, cb)
    if tien_do and viec:
        tien_do(f"Đang đọc ảnh: 0/{len(viec)} trang", (n - len(viec)) / n)
    api = doc_api.Luot(goi, lambda: bi_huy(huy)) if viec and (goi or doc_api.bat()) else None
    ocr = _lam_trang(viec, tien_do, huy, n, api)
    if api:
        cb += api.canh_bao()
    dong, trang, qr = [], [], []
    for i in range(1, n + 1):
        if i in ocr:
            kq, d, g, may_doc, q = ocr[i]
            if d < 35 and sum(len(re.sub(r"\W", "", x)) for x, _ in kq) < 40 and n > 1:
                cb.append(f"Trang {i} trắng hoặc không có chữ")
                trang.append({"trang": i, "nguon": "trang", "tin_cay": None, "xoay": 0})
                continue
            trang.append({"trang": i, "nguon": "ocr", "tin_cay": d, "xoay": g, "may_doc": may_doc})
            dong += [[i, j, s, [[t, round(c)] for t, c in ds]] for j, (s, ds) in enumerate(kq, 1)]
            qr += [[i, q]] if q else []
        else:
            trang.append({"trang": i, "nguon": "chu", "tin_cay": None, "xoay": 0})
            dong += [[i, j, s, None] for j, s in enumerate((x for x in chu.get(i, []) if x.strip()), 1)]
    if not dong:
        raise LoiFile("Không thấy chữ nào trong file. Nếu là ảnh chụp thì chụp lại rõ hơn, đủ sáng, thẳng góc")
    cb += dinh_dang.ha_tin(dong)
    o = [t for t in trang if t["nguon"] == "ocr"]
    if o and len(o) == len([t for t in trang if t["nguon"] == "ocr" or chu.get(t["trang"])]):
        tb = sum(t["tin_cay"] for t in o) / len(o)
        so = sum(len(re.sub(r"\W", "", x[2])) for x in dong)
        if tb < QUA_MO or so < 15:
            raise LoiFile("Ảnh quá mờ, không đọc được chắc chắn. Hãy chụp lại: đủ sáng, thẳng góc, giấy chiếm gần hết khung hình")
    for t in o:
        if t["tin_cay"] < 70:
            cb.append(f"Trang {t['trang']} mờ hoặc nhiều nhiễu (độ rõ {t['tin_cay']:.0f}/100), hãy soát kỹ")
    return {"kieu": kieu, "dong": dong, "trang": trang, "canh_bao": cb, "qr": qr}


def doc_file(duong_dan, tien_do=None, huy=None):
    with open(long_path(duong_dan), "rb") as f:
        b = f.read(TOI_DA_MB * 2 ** 20 + 1)
    return doc_bytes(b, os.path.basename(str(duong_dan)), tien_do, huy)
