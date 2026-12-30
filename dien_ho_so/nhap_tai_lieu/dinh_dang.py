"""Soát định dạng ngày, số tiền, CCCD, số điện thoại trên chữ do OCR đọc ra. Sai kiểu thì phải hỏi lại dù máy đọc báo chắc chắn."""
import datetime as dt
import re

from dien_ho_so.doc_tin_nhan import kd

TIN_HONG, TOI_DA_BAO = 40, 6
_NGAY = re.compile(r"(?<![\w/.,\-])(\d{1,4})\s?/\s?(\d{1,4})\s?/(?:\s?(\d{1,6}))?(?![\w/\-])")
_NGAY_THIEU = re.compile(r"\bngay:?\s+(\d{1,2}\s?/\s?\d{4}|\d{4,8})(?![\w/])")
_NGAY_CHU = re.compile(r"\bngay\s+(\w{1,4})\s+thang\s+(\w{1,4})\s+nam\s+(\w{1,6})")
_DIA_CHI = re.compile(r"dia chi|thuong tru|cho o|noi o|tru so|\b(?:ngo|ngach|hem|kiet|so nha|duong|pho)\b")
_TIEN = re.compile(r"(?<![\w.,/\-])[1-9][\dOoIl]*(?:\s?[.,]\s?[\dOoIl]+)+(?:\s?[.,](?=\s*(?:dong|vnd|d)\b))?(?![\w%/\-])")
_TIEN_DUNG = re.compile(r"\d{1,3}(?:[.,]\d{3})+|\d{1,3}(?:\.\d{3})+,\d{1,2}|\d{1,3}(?:,\d{3})+\.\d{1,2}")
_DON_VI = re.compile(r"\s*\(?(?:dong|vnd|d)\b")
_CCCD = re.compile(r"(?:cccd|cmnd|can cuoc|dinh danh)[^\d\n:]{0,40}[:\s]\s*(?=\d)")
_SDT = re.compile(r"(?:dien thoai|\bsdt|so dt|di dong)[^\d\n:]{0,35}[:\s]\s*(?=[\d+(])")
_CUM_SO = re.compile(r"[\d+(][\d()+]*(?:[ .\-][\d()]+(?![\d/]))*(?!\d)")


def _phang(s):
    return "".join(k if len(k := kd(c)) == 1 else c for c in s)


def _ngay_dung(d, m, y):
    try:
        return len(y) == 4 and 1900 <= dt.date(int(y), int(m), int(d)).year <= 2100
    except ValueError:
        return False


def _cum(k, a):
    m = _CUM_SO.match(k, a)
    return (m[0], m.start(), m.end()) if m else None


def _du_12(s):
    """Cụm số đầu dòng có đúng 12 chữ số, kể cả khi viết cách quãng và theo sau là một số khác."""
    n = 0
    for x in re.split(r"[ .\-]", s):
        n += len(re.sub(r"\D", "", x))
        if n >= 12:
            break
    return n


def soat(s):
    """Một dòng chữ → [(loại, đầu, cuối, lý do)] của các chỗ sai định dạng."""
    k, ra = _phang(s), []
    for m in _NGAY.finditer(k):
        truoc = k[:m.start()]
        if _DIA_CHI.search(truoc) and not re.search(r"(?:ngay|sinh|cap)\W{0,3}$", truoc) or _ngay_dung(m[1], m[2], m[3] or ""):
            continue
        ra.append(("ngay", m.start(), m.end(), "ngày không đúng dạng ngày/tháng/năm (năm đủ 4 số)"))
    for m in _NGAY_THIEU.finditer(k):
        ra.append(("ngay", m.start(1), m.end(1), "ngày bị thiếu số hoặc mất dấu /"))
    for m in _NGAY_CHU.finditer(k):
        if any(c.isdigit() for c in m[0]) and not _ngay_dung(*(re.sub("[ilo]", lambda c: "0" if c[0] == "o" else "1", x) for x in m.groups())):
            ra.append(("ngay", m.start(), m.end(), "ngày tháng năm không hợp lệ hoặc bị thiếu số"))
    for m in _TIEN.finditer(k):
        t = re.sub(r"\s", "", m[0])
        nhom, dv = re.split(r"[.,]", t), _DON_VI.match(k, m.end())
        if _TIEN_DUNG.fullmatch(t) or re.search(r"tai khoan|\bstk\b", k[max(0, m.start() - 40):m.start()]) or re.fullmatch(r"\d{1,2}\.\d{1,2}\.\d{4}", t):
            continue
        if len(nhom) == 2 and not (dv and len(nhom[1]) >= 2 and len(t) >= 6) or len(nhom) > 2 and not dv and max(map(len, nhom[1:])) < 3:
            continue
        ra.append(("tien", m.start(), m.end(), "số tiền không đúng kiểu nhóm 3 chữ số"))
    for m in _CCCD.finditer(k):
        x = _cum(k, m.end())
        if x and (n := _du_12(x[0])) != 12 and n >= 5 and not (n == 9 and "cmnd" in m[0]) and k[x[2]:x[2] + 1] != "/":
            ra.append(("cccd", x[1], x[2], f"CCCD phải đủ 12 chữ số, máy đọc được {n}"))
    for m in _SDT.finditer(k):
        x = _cum(k, m.end())
        so = re.sub(r"\D", "", x[0]) if x else ""
        so = "0" + so[2:] if so.startswith("84") and len(so) >= 10 else so
        if len(so) >= 5 and not so.startswith("1") and not (so.startswith("0") and 10 <= len(so) <= 11):
            ra.append(("sdt", x[1], x[2], f"số điện thoại phải có 10 chữ số, máy đọc được {len(so)}"))
    return sorted(ra, key=lambda x: x[1])


def ha_tin(dong):
    """Hạ độ chắc của các từ sai định dạng (chỉ dòng đọc từ ảnh), trả về lời cảnh báo cho người dùng."""
    bao = []
    for t, _, s, w in dong:
        if w is None:
            continue
        for _, a, b, ly in soat(s):
            p = 0
            for x in w:
                if p < b and p + len(x[0]) > a:
                    x[1] = min(x[1], TIN_HONG)
                p += len(x[0]) + 1
            bao.append(f"Trang {t}: “{s[a:b].strip()}” – {ly}, hãy xem lại bản gốc")
    bao = list(dict.fromkeys(bao))
    return bao[:TOI_DA_BAO] + ([f"Còn {len(bao) - TOI_DA_BAO} chỗ khác sai định dạng số hoặc ngày, hãy soát kỹ"] if len(bao) > TOI_DA_BAO else [])
