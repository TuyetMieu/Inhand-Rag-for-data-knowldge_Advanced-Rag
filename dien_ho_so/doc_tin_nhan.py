import datetime as dt
import json
import re
import sys
import unicodedata

from dien_ho_so import cau_hinh
from dien_ho_so.cau_hinh import GOC
from tro_ly_chung.goi_api import HetMienPhi, LoiModel, chat, co_lai as _co_lai, mo_hinh, noi_chay

GIAY = {"phieu_thong_tin", "giu_cho", "dat_coc", "phieu_thu", "hdmb", "thong_bao_thanh_toan", "ban_giao",
        "dang_ky_bien_dong", "uy_quyen"}
KHOA = {"ma_kh", "ma_can", "ho_ten", "gioi_tinh", "ngay_sinh", "cccd", "ngay_cap", "noi_cap", "dia_chi", "sdt", "email",
        "hon_nhan", "vo_chong", "cccd_vo_chong", "nguoi_uy_quyen", "so_tien", "ngay_ky", "giay"}
NHAN_THAN = {"ho_ten", "ngay_sinh", "cccd", "ngay_cap", "noi_cap", "dia_chi", "sdt", "email", "vo_chong", "cccd_vo_chong"}


def kd(s):
    s = unicodedata.normalize("NFD", str(s).lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def goi_model(tin, hom_nay, ten=None):
    he = (GOC / "loi_nhac_doc_tin.md").read_text(encoding="utf-8").replace("{HOM_NAY}", f"{hom_nay:%d/%m/%Y}")
    return chat("ho_so", [{"role": "system", "content": he}, {"role": "user", "content": tin}], ten, json_out=True, max_tokens=700)["chu"]


def cac_so_tien(tin):
    s, ra = kd(tin), set()
    so = lambda x: float(x.replace(",", "."))
    for m in re.finditer(r"(\d+(?:[.,]\d{1,3})?)\s*(?:ty|ti|toi)\b(?:\s*(\d{1,3})(?![\d.,/])\s*(trieu|tr)?\b)?", s):
        v = so(m[1]) * 1e9
        if not m[2]:
            ra.add(round(v))
        else:
            ra.add(round(v + int(m[2]) * (1e6 if m[3] else 10 ** (9 - len(m[2])))))
    for m in re.finditer(r"(\d+(?:[.,]\d{1,3})?)\s*(?:trieu|tr|cu)\b", s):
        ra.add(round(so(m[1]) * 1e6))
    for m in re.finditer(r"(?<![\d.,])\d{1,3}(?:[.,]\d{3}){1,4}(?![\d])|(?<!\d)\d{6,13}(?!\d)", s):
        ra.add(int(re.sub(r"\D", "", m[0])))
    return ra


def _nam(y, khoa, hom_nay):
    y = int(y)
    if y >= 100:
        return y
    if khoa == "ngay_sinh":
        return 1900 + y if 2000 + y > hom_nay.year - 18 else 2000 + y
    return 2000 + y


def _ngay(d, m, y):
    try:
        return dt.date(int(y), int(m), int(d))
    except ValueError:
        return None


_NGAY = re.compile(r"(?<!\d)(\d{1,2})\s*(?:[/.-]|thang)\s*(\d{1,2})\s*(?:[/.-]|nam)\s*(\d{4}|\d{2})(?!\d)")


def doc_ngay(v, khoa, hom_nay):
    m = _NGAY.search(kd(v))
    return _ngay(m[1], m[2], _nam(m[3], khoa, hom_nay)) if m else None


def cac_ngay(tin, khoa, hom_nay):
    return {_ngay(m[1], m[2], _nam(m[3], khoa, hom_nay)) for m in _NGAY.finditer(kd(tin))} - {None}


_LAP = r"\b(?:ky|lap|lam|de|ghi|viet|soan|xuat|dien)\b(?:(?!\b(?:sinh|cap|han|nop|den|het)\b)[^,.;\n]){0,45}?\bngay\s+(?:la\s+)?"
_NGAN = r"(\d{1,2})(?:\s*(?:[/-]|thang)\s*(\d{1,2}))?(?!\s*(?:[/.-]\s*)?\d|\s*(?:nam \d|ngay|nua|toi\b|thang))"


def ngay_ngan(s, hom_nay):
    m = re.fullmatch(_NGAN, kd(s).strip())
    return _ngay(m[1], m[2] or hom_nay.month, hom_nay.year) if m else None


def ngay_lap(tin, hom_nay):
    s = kd(tin)
    ra = {_ngay(m[1], m[2], _nam(m[3], "ngay_ky", hom_nay)) for m in re.finditer(_LAP + _NGAY.pattern, s)}
    return (ra | {ngay_ngan(m[0][m.start(1) - m.start():], hom_nay) for m in re.finditer(_LAP + _NGAN, s)}) - {None}


def ngay_tuong_doi(tin, hom_nay):
    s = kd(tin)
    m = re.search(r"\b(\d{1,2}) ngay (?:nua|toi)\b", s)
    if m:
        return hom_nay + dt.timedelta(int(m[1]))
    for mau, n in [(r"\b(?:ngay kia|ngay mot|mot ky)\b", 2), (r"\b(?:ngay mai|sang mai|chieu mai|mai ky|mai)\b(?! \w+ [a-z]+ (?:sinh|cccd))", 1),
                   (r"\b(?:hom nay|bua nay)\b", 0), (r"\bhom qua\b", -1)]:
        if re.search(mau, s if n != 1 else re.sub(r"\bho mai\b", "", _bo_ten(tin))):
            return hom_nay + dt.timedelta(n)
    return None


def _bo_ten(tin):
    return kd(re.sub(r"(?:[A-ZĐÀ-Ỹ]\w*\s+)+[A-ZĐÀ-Ỹ]\w*", " ", unicodedata.normalize("NFC", tin)))


def _co_trong(v, tin):
    t = set(re.findall(r"\w+", kd(tin)))
    w = re.findall(r"\w+", kd(v))
    return bool(w) and all(x in t for x in w)


def ma_kh_trong(tin):
    tin = re.sub(r"(?i)\bđóng\b", "nộp", unicodedata.normalize("NFC", tin))
    return {f"KH{int(x):03d}" for x in re.findall(r"\bkh\s*0*(\d{1,3})(?![\d.,/]*\d)(?!\s*(?:tr|trieu|ty|ti|toi|cu|k|dong(?! (?:coc|tien|du|dot|not|phi|thue))|ngay|thang|nam|can ho|nguoi|phong|m2|dot|%)\b)", kd(tin))} \
        | {f"KH{x}" for x in re.findall(r"\bkh(\d{3})\b(?! ?(?:tr|trieu|ty|ti|cu|k|dong(?! (?:coc|tien|du|dot|not|phi|thue)))\b)", kd(tin))}


def chuan_hoa(d, tin, hom_nay):
    r = {"y_dinh": d.get("y_dinh"), "truong": {}, "suy_ra": {}, "can_xac_nhan": [], "bo_qua": []}
    f = d.get("truong") if isinstance(d.get("truong"), dict) else {}
    so_lien = re.sub(r"(?<=\d)[ .\-](?=\d)", "", tin)
    ngo = lambda k, v, ly: r["can_xac_nhan"].append({"khoa": k, "gia_tri": v, "ly_do": ly})
    for k, v in f.items():
        if v in (None, "", [], {}):
            continue
        if k not in KHOA or isinstance(v, (list, dict)):
            r["bo_qua"].append(k)
            continue
        v = unicodedata.normalize("NFC", str(v)).strip()
        if k == "ma_kh":
            m = re.fullmatch(r"(?:KH)?\s*0*(\d{1,3})", v, re.I)
            if not m or not re.search(rf"(?<!\d)0*{int(m[1])}(?!\d)", tin):
                ngo(k, v, "không thấy mã khách này trong tin nhắn")
                continue
            v = f"KH{int(m[1]):03d}"
        elif k in ("cccd", "cccd_vo_chong", "sdt"):
            v = re.sub(r"\D", "", v)
            if not v or not re.search(rf"(?<!\d){v}(?!\d)", so_lien):
                ngo(k, v, "không thấy số này trong tin nhắn")
                continue
            if k == "sdt" and not re.fullmatch(r"0\d{9}", v):
                ngo(k, v, "số điện thoại phải gồm 10 chữ số, bắt đầu bằng 0")
                continue
            if k != "sdt" and len(v) != 12:
                ngo(k, v, f"CCCD phải đủ 12 chữ số, đang có {len(v)}")
                continue
        elif k == "so_tien":
            v = re.sub(r"\D", "", re.sub(r"[.,]0+$", "", v)) if not re.search(r"[a-zA-Z]", v) else ""
            if not v or int(v) not in cac_so_tien(tin):
                ngo(k, v or f[k], "số tiền không khớp tin nhắn; code đọc được: " + (", ".join(f"{x:,}".replace(",", ".") for x in sorted(cac_so_tien(tin))) or "không có"))
                continue
        elif k.startswith("ngay_"):
            n = doc_ngay(v, k, hom_nay) or (ngay_ngan(v, hom_nay) if k == "ngay_ky" else None)
            if n is None or n not in cac_ngay(tin, k, hom_nay) | {ngay_tuong_doi(tin, hom_nay)} | (ngay_lap(tin, hom_nay) if k == "ngay_ky" else set()):
                ngo(k, v, "ngày không khớp với ngày viết trong tin nhắn")
                continue
            if k != "ngay_ky" and n > hom_nay:
                ngo(k, f"{n:%d/%m/%Y}", "ngày này nằm trong tương lai")
                continue
            v = f"{n:%d/%m/%Y}"
        elif k == "email":
            if not re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", v) or v.lower() not in tin.lower():
                ngo(k, v, "email không khớp tin nhắn")
                continue
        elif k == "gioi_tinh":
            s = kd(v)
            if s not in ("nam", "nu") or not re.search(rf"\b{s}\b", re.sub(r"viet nam|\bnam (?:nay|sau|toi|\d)|\d+ nam", "", re.sub(r"năm", "", tin.lower()) if s == "nam" else kd(tin))):
                r["bo_qua"].append(k)
                continue
            v = {"nam": "Nam", "nu": "Nữ"}[s]
        elif k == "hon_nhan":
            v = "Độc thân" if re.search(r"doc than|chua (?:ket hon|vo|chong|lap gia dinh)", kd(tin)) else \
                "Đã kết hôn" if re.search(r"\b(?:vo|chong|ket hon|lap gia dinh)\b", kd(tin)) else None
            if not v:
                ngo(k, f[k], "tin nhắn không nói tình trạng hôn nhân")
                continue
        elif k == "giay":
            if v not in GIAY:
                r["bo_qua"].append(k)
                continue
        elif not _co_trong(v, tin):
            ngo(k, v, "không thấy nguyên văn trong tin nhắn")
            continue
        r["truong"][k] = v
    t = r["truong"]
    can = re.search(r"CẦN LẤY:([^\n]*)", tin)
    if can:
        xin = set(re.findall(r"\w+", can[1]))
        r["truong"] = {k: v for k, v in t.items() if k in xin}
        r["bo_qua"] += [k for k in t if k not in xin]
        r["y_dinh"] = "dien_giay"
        return r
    ma = ma_kh_trong(tin)
    if len(ma) == 1 and "ma_kh" not in t:
        t["ma_kh"] = ma.pop()
        r["suy_ra"]["ma_kh"] = "đọc thẳng từ tin nhắn"
        r["can_xac_nhan"] = [x for x in r["can_xac_nhan"] if x["khoa"] != "ma_kh"]
    if t.get("nguoi_uy_quyen"):
        for k in ("cccd", "ngay_sinh", "ngay_cap", "noi_cap", "sdt", "dia_chi", "email"):
            if k in t:
                ngo(k, t.pop(k), "tin nhắn có cả người được ủy quyền: thông tin này là của ai?")
    if t.get("vo_chong") and "hon_nhan" not in t:
        t["hon_nhan"] = "Đã kết hôn"
        r["suy_ra"]["hon_nhan"] = "tin nhắn có tên vợ/chồng"
    hoi = re.search(r"\?|\b(?:gi|nao|bao nhieu)\b", kd(tin))
    if r["y_dinh"] == "de_cu" and not hoi and (len(NHAN_THAN & set(t)) >= 2 or ("giay" in t and ({"ngay_ky", "so_tien"} & set(t) or ngay_tuong_doi(tin, hom_nay)))):
        r["y_dinh"] = "dien_giay"
        r["suy_ra"]["y_dinh"] = "tin nhắn đưa thông tin để điền, không hỏi"
    if r["y_dinh"] not in ("de_cu", "dien_giay", "hoi_dap"):
        r["y_dinh"] = "dien_giay" if t else "hoi_dap"
        r["suy_ra"]["y_dinh"] = "model không trả ý định hợp lệ"
    if r["y_dinh"] in ("dien_giay", "de_cu") and "ngay_ky" not in t:
        s, viet = kd(tin), ngay_lap(tin, hom_nay)
        n = ngay_tuong_doi(tin, hom_nay) if re.search(r"\b(?:(?<!dang )ky|lap|ban giao|dat coc|giu cho)\b", s) \
            or re.search(r"\b(?:lam|dien|soan|viet|xuat)\b", s) and not re.search(r"\b(?:nop|gap|hen|den|xem)\b", s) else None
        if len(viet) == 1:
            t["ngay_ky"] = f"{viet.pop():%d/%m/%Y}"
            r["suy_ra"]["ngay_ky"] = "đọc thẳng từ tin nhắn"
            r["can_xac_nhan"] = [x for x in r["can_xac_nhan"] if x["khoa"] != "ngay_ky"]
        elif any(x["khoa"] == "ngay_ky" for x in r["can_xac_nhan"]):
            pass
        elif n:
            t["ngay_ky"] = f"{n:%d/%m/%Y}"
            r["suy_ra"]["ngay_ky"] = f"tính từ hôm nay {hom_nay:%d/%m/%Y}"
        elif re.search(r"(?:tuần|tháng) (?:sau|tới|trước)|(?:đầu|giữa|cuối) (?:tuần|tháng)|(?<!phiếu )thứ (?:hai|ba|tư|năm|sáu|bảy|[2-7])\b|chủ nhật", tin.lower()) and r["y_dinh"] == "dien_giay":
            ngo("ngay_ky", "chưa rõ", "tin nhắn nói thời điểm nhưng không ra ngày cụ thể; hãy ghi ngày dạng 25/12/2026")
    tien = cac_so_tien(re.sub(r"(?<!\d)0\d(?:[ .\-]?\d){7,}", " ", tin))
    if r["y_dinh"] == "dien_giay" and "so_tien" not in t and len(tien) == 1 and not any(x["khoa"] == "so_tien" for x in r["can_xac_nhan"]):
        ngo("so_tien", f"{tien.pop():,}".replace(",", "."), "tin nhắn có số tiền này nhưng model không đọc ra: có phải số tiền của giấy không?")
    return r


def giai_json(tho):
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", (tho or "").strip())
    try:
        d = json.loads(s)
    except json.JSONDecodeError:
        d = None
    if not isinstance(d, dict):
        raise LoiModel("Model không trả JSON hợp lệ")
    return d


def doc_tin(tin, hom_nay=None, goi=goi_model):
    hom_nay = hom_nay or cau_hinh.hom_nay()
    tin = unicodedata.normalize("NFC", tin)
    return chuan_hoa(giai_json(goi(tin, hom_nay)), tin, hom_nay)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit('Cách dùng: python -m dien_ho_so.doc_tin_nhan "nội dung tin nhắn giả lập"')
    try:
        print(json.dumps(doc_tin(" ".join(sys.argv[1:])), ensure_ascii=False, indent=1))
    except LoiModel as e:
        raise SystemExit(f"Lỗi: {e}")
