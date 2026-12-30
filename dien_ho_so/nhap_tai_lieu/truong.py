import bisect
import collections
import datetime as dt
import difflib
import functools
import re
import unicodedata

from dien_ho_so import cau_hinh
from dien_ho_so.doc_tin_nhan import kd
from dien_ho_so.nhap_tai_lieu import dinh_dang
from db import truy_van as q
from tools.sinh_ho_so import doc_so

NHAN = {"ma_kh": "Khách hàng", "loai": "Loại giấy", "ngay_giay": "Ngày trên giấy", "so_hop_dong": "Số hợp đồng", "so_tien": "Số tiền", "ma_can": "Mã căn", "ho_ten": "Họ và tên",
        "ngay_sinh": "Ngày sinh", "gioi_tinh": "Giới tính", "cccd": "Số CCCD", "ngay_cap": "Ngày cấp CCCD", "noi_cap": "Nơi cấp CCCD", "dia_chi": "Địa chỉ thường trú",
        "dia_chi_lh": "Địa chỉ liên hệ", "sdt": "Số điện thoại", "email": "Email", "hon_nhan": "Tình trạng hôn nhân", "vo_chong": "Họ tên vợ/chồng", "cccd_vo_chong": "CCCD vợ/chồng"}
LOAI = {
    "gioi_thieu": ("Giấy giới thiệu", r"giay gioi thieu"),
    "uy_nhiem_chi": ("Ủy nhiệm chi", r"uy nhiem chi|lenh chuyen tien"),
    "xac_nhan_tien": ("Xác nhận tiền đã ghi có / sao kê", r"tien da ghi co|sao ke|giay bao co|bien lai chuyen (?:tien|khoan)"),
    "thong_bao_ban_giao": ("Thông báo bàn giao", r"thong bao (?:\w+ ){0,3}ban giao"),
    "thong_bao_thanh_toan": ("Thông báo thanh toán", r"thong bao (?:\w+ ){0,2}(?:thanh toan|nop tien)"),
    "pl_tien_do": ("Phụ lục tiến độ thanh toán", r"phu luc (?:\w+ )?tien do"),
    "pl_gia_ban": ("Phụ lục giá bán", r"phu luc (?:\w+ )?gia"),
    "phu_luc": ("Phụ lục hợp đồng", r"phu luc"),
    "da_nhan_coc": ("Xác nhận đã nhận đủ tiền cọc", r"xac nhan (?:da )?nhan (?:du )?(?:tien )?(?:dat )?coc|giay bien nhan tien(?! (?:dat )?coc)"),
    "phieu_thu": ("Phiếu thu / biên nhận tiền cọc", r"phieu thu(?! nhan)|bien nhan (?:tien )?(?:dat )?coc"),
    "dat_coc": ("Hợp đồng đặt cọc", r"(?:hop dong|thoa thuan|giay) dat coc"),
    "giu_cho": ("Giấy giữ chỗ", r"giu cho"),
    "moi_gioi": ("Giấy tờ môi giới", r"moi gioi|xac nhan giao dich thanh cong|xac nhan nguon khach"),
    "hdmb": ("Hợp đồng mua bán", r"hop dong (?:mua ban|chuyen nhuong)"),
    "vay": ("Hồ sơ vay ngân hàng", r"hop dong (?:tin dung|the chap|vay)|vay von|cam ket cho vay|khe uoc|giai ngan|chap thuan tin dung"),
    "phieu_thong_tin": ("Phiếu thông tin khách hàng", r"thong tin khach hang$|phieu (?:dang ky )?thong tin khach"),
    "cccd": ("Căn cước công dân", r"thong tin can cuoc|can cuoc cong dan|^can cuoc|identity card|chung minh nhan dan"),
    "hon_nhan": ("Giấy tờ hôn nhân", r"tinh trang hon nhan|(?:dang ky|chung nhan) ket hon"),
    "dang_ky_bien_dong": ("Đơn đăng ký biến động", r"dang ky bien dong"),
    "giao_nhan_gcn": ("Biên bản giao nhận Giấy chứng nhận", r"(?:ban giao|giao nhan|tiep nhan)[^.]{0,30}giay chung nhan"),
    "kiem_tra_hien_trang": ("Biên bản kiểm tra hiện trạng", r"kiem tra hien trang"),
    "ban_giao": ("Biên bản bàn giao", r"bien ban (?:\w+ ){0,5}ban giao"),
    "uy_quyen": ("Giấy ủy quyền", r"uy quyen"),
    "gcn": ("Giấy chứng nhận quyền sử dụng đất", r"^giay chung nhan|quyen su dung dat.{0,40}quyen so huu"),
    "phe_duyet": ("Giấy phê duyệt nội bộ", r"phe duyet"),
    "khac": ("Giấy tờ khác", r"(?!)"),
}
RONG = re.compile(r"chưa có|không có|không áp dụng|chờ |^\W*$|\.{4,}$|^[_.…\s]+$", re.I)
NGAY = r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{4})(?!\d)"
SO_LAN = r"([\dil|!\]o](?:\s?[\dil|!\]o])?)"
NGAY_CHU = r"ngay\s*" + SO_LAN + r"\s*thang\s*" + SO_LAN + r"\s*nam\s*(\d{4})(?!\d)"
SO_TIEN = r"(?<![\d.,])\d{1,3}(?:\s?[.,]\s?\d{3}){2,4}(?![\d]|[.,]\d)"
LOT = r"[^:\n\t]{0,45}?"
CHAM = r"\s*[:：;]\s*"
HO = set("nguyen tran le pham hoang huynh phan vu vo dang bui do ho ngo duong ly dinh trinh mai dao ta luong luu truong lam doan ha cao thai chu ton quach kieu tang vuong la nghiem tong trieu dam lai ninh khuc mac au phung hua chau tu thach giang bach nong lo ma dong phi".split())

TEN_NHAN = re.compile(
    r"(?<![a-z])(?:ho,? (?:va |chu dem,? (?:va )?)?ten(?: khai sinh)?(?:\s*/\s*(?:ten [a-z ]+|full name))?|co nhan cua ong ba|ong\s*(?:/\s*ba|\(\s*ba\s*\))|ten to chuc/ca nhan|"
    r"(?:quy |ten )?khach hang(?:/ben mua)?|ten nguoi chuyen tien|kinh gui|\ba\) ten|ten toi la|nguoi dai dien|dai dien ben (?:giao|nhan)|ong\b|ba\b)" + r"[^:\n\t]{0,40}?" + CHAM)
VAI = [("vc", r"dong so huu|vo/chong|(?:^|\W)(?:vo|chong)(?: cua)? (?:ben mua|nguoi mua)|thong tin (?:vo|chong)"), ("uq", r"ben duoc uy quyen|nguoi duoc uy quyen"),
       ("khac", r"ben ban|ben nhan dat coc|ben nhan coc|ben giu cho|chu dau tu|dai ly|don vi phan phoi|lam chung|ben cho vay|ben cho thue|tai khoan nhan tien|lien he|don vi (?:nhan|tra) tien|chung kien"),
       ("mua", r"ben mua|ben dat coc|ben nhan chuyen nhuong|khach hang|dung ten|ben uy quyen|nguoi su dung dat|nguoi duoc cap|ben vay|ben giu coc")]
DAU_MUC = re.compile(r"^\s*(?:(?:[ivx]{1,4}|\d{1,2}|[a-h])\s*[.):]\s*)?(?:cung )?(?:thong tin |dai dien )?(?:cua )?(?:nguoi |ben |khach hang|chu dau tu|dai ly|vo/chong|tai khoan nhan)")


def _so_ro(s):
    return re.sub(r"\s", "", s.translate(str.maketrans({c: "1" for c in "IÏlil|!]"} | {"O": "0", "o": "0"})))


def _ngay(d, m, y):
    try:
        n = dt.date(int(y), int(_so_ro(m)), int(_so_ro(d)))
    except ValueError:
        return None
    return n if 1900 <= n.year <= 2100 else None


class Van:
    def __init__(self, dong):
        self.dong = [[t, n, unicodedata.normalize("NFC", s).replace("\u2044", "/"), w] for t, n, s, w in dong]
        self.dau, p = [], 0
        for x in self.dong:
            self.dau.append(p)
            p += len(x[2]) + 1
        self.chu = "\n".join(x[2] for x in self.dong)
        self.k = "".join(kd(c) if len(kd(c)) == 1 else c for c in self.chu)

    def o(self, vt):
        return self.dong[max(0, bisect.bisect_right(self.dau, vt) - 1)]

    def i(self, vt):
        return max(0, bisect.bisect_right(self.dau, vt) - 1)

    def tin(self, a, b):
        ds = []
        for i in range(self.i(a), self.i(max(a, b - 1)) + 1):
            _, _, s, w = self.dong[i]
            if w is None:
                ds.append(99)
                continue
            p = self.dau[i]
            for t, c in w:
                if p < b and p + len(t) > a and re.search(r"\w", t):
                    ds.append(c)
                p += len(t) + 1
        ds.sort()
        return round(sum(ds[:2]) / len(ds[:2])) if ds else 50


def loai_giay(v, ten_file):
    dau = [(i, s) for i, (t, n, s, _) in enumerate(v.dong[:45]) if t == v.dong[0][0]]
    hoa = lambda s: sum(c.isupper() for c in s) > 0.55 * max(1, sum(c.isalpha() for c in s)) and sum(c.isalpha() for c in s) >= 5
    for i, s in dau:
        if not hoa(s) or re.search(r"cong hoa xa hoi|doc lap|mo phong|^(?:[ivx]+|\d+)[.)]\s", kd(s).strip()):
            continue
        for ghep in (s, " ".join(x for _, x in dau[dau.index((i, s)):][:3])):
            k = re.sub(r"\s+", " ", kd(ghep)).strip()
            for ma, (_, mau) in LOAI.items():
                if re.search(mau, k):
                    if ma == "da_nhan_coc" and "coc" not in v.k:
                        ma = "phieu_thu"
                    return ma, 99 if v.dong[i][3] is None else max(80, v.tin(v.dau[i], v.dau[i] + len(s))), i
    f = kd(ten_file).replace("_", " ").replace("-", " ")
    for ma, (_, mau) in LOAI.items():
        if re.search(mau, f):
            return ma, 70, None
    k = re.sub(r"\s+", " ", " ".join(kd(s) for _, s in dau[:25]))
    ds = [(m.start(), ma) for ma, (_, mau) in LOAI.items() for m in [re.search(mau, k)] if m]
    return (min(ds)[1], 50, None) if ds else ("khac", 40, None)


@functools.lru_cache(maxsize=1)
def _khach():
    kh = q._q("SELECT ma_kh, ho_ten, cccd_che, ma_can, ho_ten_vo_chong FROM khach_hang")
    hd = {kd(x["so_hieu"]): x["ma_kh"] for x in q._q("SELECT ma_kh, so_hieu FROM hop_dong")}
    return kh, hd


def doan_khach(v, ten_file, so_hd):
    kh, hd = _khach()
    phieu, vt = collections.Counter(), {}
    for m in re.finditer(r"(?<![A-Za-z0-9])KH([0-9O]{3})(?![\dA-Za-z])", v.chu):
        ma = "KH" + m[1].replace("O", "0")
        if any(x["ma_kh"] == ma for x in kh):
            phieu[ma] += 1
            vt.setdefault(ma, (m.start(), m.end()))
    dau = collections.defaultdict(set)
    if phieu:
        dau[phieu.most_common(1)[0][0]].add("mã khách ghi trong giấy")
    m = re.search(r"(?<![a-z0-9])kh[ _-]?(\d{3})(?!\d)", ten_file, re.I)
    if m and any(x["ma_kh"] == "KH" + m[1] for x in kh):
        dau["KH" + m[1]].add("mã khách trong tên file")
    for s, a, b in so_hd:
        if kd(s) in hd:
            dau[hd[kd(s)]].add("số hợp đồng")
            vt.setdefault(hd[kd(s)], (a, b))
    phang = re.sub(r"\s", " ", v.k)
    theo_ten = [(x["ma_kh"], p) for x in kh for p in [phang.find(kd(x["ho_ten"]))] if p >= 0]
    for ma, p in theo_ten:
        dau[ma].add("họ tên")
        vt.setdefault(ma, (p, p + 5))
    for x in kh:
        if x["cccd_che"]:
            a, b = x["cccd_che"].split("*")[0], x["cccd_che"].split("*")[-1]
            m = re.search(rf"(?<!\d){a}\d{{{12 - len(a) - len(b)}}}{b}(?!\d)", v.chu)
            if m:
                dau[x["ma_kh"]].add("CCCD khớp phần CSDL đang giữ")
    if not dau:
        return None, 0, None, "không thấy mã khách, số hợp đồng hay tên khách có trong CSDL"
    xep = sorted(dau, key=lambda m: (-len(dau[m]), -phieu[m]))
    ma, ly = xep[0], "; ".join(sorted(dau[xep[0]]))
    if len(xep) > 1 and len(dau[xep[1]]) == len(dau[ma]):
        return ma, 40, vt.get(ma), f"giấy có dấu hiệu của nhiều khách: {', '.join(xep[:3])}"
    return ma, 97 if len(dau[ma]) >= 2 else 55, vt.get(ma), ly if len(dau[ma]) >= 2 else f"mới có một dấu hiệu: {ly}"


def _cat(v, a, dai=170):
    het = v.chu.find("\n", a)
    het = len(v.chu) if het < 0 else het
    if not v.chu[a:het].strip(" .…_-:"):
        a = het + 1
        if a >= len(v.chu):
            return a, a
        het = v.chu.find("\n", a)
        het = len(v.chu) if het < 0 else het
        if re.match(r"[^\n]{0,60}:", v.k[a:het]) and not re.match(r"[^\n:]{12,}:\s*\d", v.k[a:het]):
            return a, a
    while a < het and v.chu[a] in " .…_:-\t":
        a += 1
    m = re.search(r"\t| {2,}|;|\s*[.…]{3,}|…|\s+(?:\d{1,2}\. ?)?(?:ngay cap|noi cap|gioi tinh|e-?mail|hop thu|chuc vu|nam sinh|sinh nam|sinh ngay|ngay sinh|(?:so )?dien thoai|dia chi|dan toc|quoc tich|quoc gia|cccd|cmnd|chuc danh|"
                  r"so (?:thue bao|cccd|cmnd|dinh danh)|nguoi dai dien|tinh trang)[^:\n]{0,40}:|\s+\d{1,2}\. ?[a-z][^:\n]{2,30}:", v.k[a:min(het, a + dai)])
    b = a + m.start() if m else min(het, a + dai)
    while b > a and v.chu[b - 1] in " .,…-–_|":
        b -= 1
    return a, b


def _ten_nguoi(s):
    if RONG.search(s[:25]):
        return None
    if re.match(r"(?:công ty|tập đoàn|ngân hàng|tổng công ty)\b", s, re.I):
        return s.strip(" .,")
    m = re.match(r"(?:[A-ZÀ-ỸĐ][a-zà-ỹđA-ZÀ-ỸĐ]*'?(?: |$)){2,6}", s.strip() + " ")
    if not m:
        return None
    w = m[0].split()
    if kd(w[0]) not in HO:
        return None
    if all(x.isupper() for x in w):
        w = [x.capitalize() for x in w]
    else:
        while len(w) > 2 and w[-1].isupper() and len(w[-1]) > 1:
            w.pop()
    return " ".join(w)


THUOC = [
    ("ngay_sinh", r"(?:ngay[,:.]? ?(?:thang[,.]? ?)?(?:nam )?sinh|sinh ngay|date of birth)" + r"[^:\n\d]{0,40}?" + CHAM, "ngay"),
    ("gioi_tinh", r"gioi tinh(?:\s*/\s*sex)?" + CHAM, "gioi"),
    ("cccd", r"(?:cccd|cmnd|can cuoc|so ?dinh ?danh|dinh danh ca nhan|giay to (?:tuy|nhan) than|ho chieu)(?! 09)[^:\n\d]{0,40}?[:\s]\s*", "cccd"),
    ("cccd", r"(?:^|\n|\t)\s*so\s*/\s*no\.?" + CHAM, "cccd"),
    ("ngay_cap", r"(?:ngay ?cap|cap ngay|date of issue)[^:\n\d]{0,20}?[:\s]\s*|(?<=[;,.\d]) ?cap (?=\d)", "ngay"),
    ("noi_cap", r"noi ?cap[^:\n]{0,12}?[:\s]\s*|(?<=\d); (?=cuc )", "chu"),
    ("dia_chi", r"(?:dia chi (?:tru so/)?thuong tru|ho khau thuong tru|noi (?:dang ky )?thuong tru|noi cu tru|thuong tru tai|place of residence)" + LOT + CHAM, "dia_chi"),
    ("dia_chi_lh", r"(?:dia chi lien he|noi o hien (?:tai|nay)|cho o hien (?:tai|nay))" + LOT + CHAM, "dia_chi"),
    ("dia_chi", r"(?<![a-z])(?<!tai )dia chi?(?:\s*\(?\d?\))?" + CHAM, "dia_chi"),
    ("sdt", r"(?:dien thoai|so thue bao di dong|sdt|so dt)" + r"[^:\n]{0,35}?" + CHAM, "sdt"),
    ("email", r"(?:e-?mail|hop thu dien tu|dia chi thu dien tu|thu dien tu)" + r"[^:\n]{0,20}?" + CHAM, "email"),
    ("hon_nhan", r"tinh trang hon nhan[^:\n]{0,30}?" + CHAM, "hon_nhan"),
]


def _doc_gia_tri(v, cach, a):
    if cach == "ngay":
        m = re.compile(r"[\s:.]*" + NGAY).match(v.k, a)
        n = m and _ngay(m[1], m[2], m[3])
        return (f"{n:%d/%m/%Y}", m.start(1), m.end()) if n else None
    if cach == "gioi":
        m = re.compile(r"\s*(nam|nu)\b").match(v.k, a)
        return ({"nam": "Nam", "nu": "Nữ"}[m[1]], m.start(1), m.end()) if m else None
    if cach == "cccd":
        m = re.compile(r"[^\d\n]{0,45}\n?[^\d\n]{0,5}((?:\d[ .]?){11}\d)(?![\d.]|\s?\d)").match(v.k, a)
        return (re.sub(r"\D", "", m[1]), m.start(1), m.end(1)) if m else None
    if cach == "sdt":
        m = re.compile(r"\s*((?:\+?84|0)(?:[ .]?\d){9})(?!\d)").match(v.k, a)
        return ("0" + re.sub(r"\D", "", m[1])[-9:], m.start(1), m.end(1)) if m else None
    if cach == "email":
        m = re.compile(r"\s*([\w.+-]+@[\w-]+(?:\.[\w-]+)+)").match(v.chu, a)
        if m:
            return m[1], m.start(1), m.end(1)
        m = re.compile(r"\s*([a-z0-9._+-]+(?: ?[a-z0-9._+-]+){0,3}?)\s?\(?[@2]?\)?\s?(gmail|email|omail|[øo]mail|yahoo|outlook|hotmail|icloud)\.com\b").match(v.k, a)
        return (m[1].replace(" ", "") + "@" + {"email": "gmail", "omail": "gmail", "ømail": "gmail"}.get(m[2], m[2]) + ".com", m.start(1), m.end(), "dấu @ hoặc tên miền bị nhòe, app đoán lại") if m else None
    x, y = _cat(v, a)
    s = v.chu[x:y]
    if RONG.search(s[:20]) or not s:
        return None
    if cach == "hon_nhan":
        k = kd(s)
        g = "Độc thân" if re.search(r"doc than|chua ket hon", k) else "Đã kết hôn" if "ket hon" in k else "Đã ly hôn" if "ly hon" in k else None
        return (g, x, y) if g else None
    if cach == "dia_chi":
        if len(s) < 8 or not re.search(r"\d|,", s):
            return None
        i = v.i(x)
        if y >= v.dau[i] + len(v.dong[i][2].rstrip()) - 2 and i + 1 < len(v.dong):
            t = v.dong[i + 1][2]
            if ":" not in t[:40] and (v.chu[y:y + 1] == "," or re.match(r"(?:thanh pho|quan|huyen|phuong|xa|tinh|tp|ha noi|ho chi minh|da nang|hai phong)\b", kd(t.strip()))
                                      or len(s) > 60 and "," in t[:40]) and not re.match(r"\s*(?:-|\d+[.)]|[ivx]+[.)])", kd(t)) and len(t) < 110:
                p = v.dau[i + 1]
                x2, y2 = _cat(v, p)
                return (s + (", " if v.chu[y:y + 1] == "," else " ") + v.chu[x2:y2], x, y2)
        return (s, x, y)
    if cach == "chu":
        return (s, x, y) if 6 <= len(s) <= 90 else None


def _hong(v, cach, a):
    """Nhãn có nhưng giá trị sai định dạng (chỉ xét chữ đọc từ ảnh) → mục trống kèm lý do để app hỏi, thay vì bỏ qua."""
    kieu = {"ngay": "ngay", "cccd": "cccd", "sdt": "sdt"}.get(cach)
    i = v.i(a)
    if not kieu or v.dong[i][3] is None:
        return None
    s = v.dong[i][2]
    for k, x, y, ly in dinh_dang.soat(s):
        x, y = x + v.dau[i], y + v.dau[i]
        if k == kieu and a <= y and x - a <= 12 and not re.search(r"\d", v.chu[a:x]):
            return None, x, y, f"{ly}: “{v.chu[x:y].strip()}”. Hãy nhìn bản gốc rồi gõ vào"
    return None


def nguoi(v):
    su_kien = []
    for i, (_, _, s, _) in enumerate(v.dong):
        k = v.k[v.dau[i]:v.dau[i] + len(s)]
        dai_dien = bool(re.match(r"\s*(?:nguoi dai dien|dai dien ben)", k))
        if DAU_MUC.match(k) and not dai_dien and (len(k) < 95 or s.strip()[:12].isupper()) and not re.match(r"\s*(?:ben|nguoi) [ab]?\b ?(?:cam ket|co |tu choi|dong y|ky|lap)", k):
            vai = next((a for a, m in VAI if re.search(m, k.split(":")[0])), None)
            if vai:
                su_kien.append((v.dau[i], 0, "vai", vai, None))
    for m in TEN_NHAN.finditer(v.k):
        if m.start() and v.k[m.start() - 1].isalnum():
            continue
        a, b = _cat(v, m.end())
        s = v.chu[a:b]
        ten = _ten_nguoi(s)
        nhan = m[0]
        vai = "khac" if re.search(r"nguoi dai dien|ten toi la|dai dien ben", nhan) else "mua" if re.search(r"khach hang|co nhan cua|nguoi chuyen tien", nhan) else None
        if ten:
            su_kien.append((m.start(), 1, "ten", (ten, a, a + len(ten)), vai))
            r = re.match(r"[^\n]{0,40}?\s+v(?:a|à) ", s[len(ten):] + " ") if " và " in s else None
            t2 = _ten_nguoi(s.split(" và ", 1)[1]) if r else None
            if t2:
                p = a + s.index(" và ") + 4
                su_kien.append((m.start() + 1, 1, "ten2", (t2, p, p + len(t2)), "vc"))
        elif re.search(r"ho,? |ong|to chuc", nhan) and s:
            su_kien.append((m.start(), 1, "trong", None, None))
    for k, mau, cach in THUOC:
        for m in re.finditer(mau, v.k):
            g = _doc_gia_tri(v, cach, m.end()) or _hong(v, cach, m.end())
            if g and k in ("ngay_cap", "noi_cap"):
                truoc = [x[0] for x in re.finditer(r"\d{12}|cccd|cmnd|can cuoc|dinh danh|(?:so so|so vao so|chung nhan(?: quyen)?|doanh nghiep|mst)", v.k[max(0, m.start() - 260):m.start()])]
                if not truoc or not re.match(r"\d|cccd|cmnd|can|dinh", truoc[-1]):
                    continue
            if g:
                su_kien.append((m.start(), 2, k, g, None))
    ds, vai = [], None
    cu = {"vai": None, "ten": None}
    ds.append(cu)
    thay = set()
    for vt, _, loai, g, them in sorted(su_kien, key=lambda x: (x[0], x[1])):
        if loai == "vai":
            vai = g
            cu = {"vai": vai, "ten": None}
            ds.append(cu)
        elif loai in ("ten", "trong"):
            if loai == "ten" and cu["ten"] and kd(cu["ten"][0]) == kd(g[0]):
                continue
            if cu["ten"] or len(cu) > 2 or loai == "trong" or them and them != cu["vai"]:
                cu = {"vai": them or vai, "ten": None}
                ds.append(cu)
            if loai == "ten":
                cu["ten"] = g
            else:
                cu["vai"] = "trong"
        elif loai == "ten2":
            ds[-1].setdefault("doi", g)
        elif (loai, g[1]) not in thay:
            thay.add((loai, g[1]))
            cu.setdefault(loai, []).append(g)
    return ds


def _giong(a, b):
    return difflib.SequenceMatcher(None, kd(a), kd(b)).ratio()


def ben_mua(ds, ten_csdl):
    theo = [x for x in ds if x["ten"] and ten_csdl and _giong(x["ten"][0], ten_csdl) >= 0.88]
    khop = bool(theo)
    if not theo:
        theo = [x for x in ds if x["ten"] and x["vai"] == "mua"][:1]
        if theo:
            theo = [x for x in ds if x["ten"] and kd(x["ten"][0]) == kd(theo[0]["ten"][0])]
    if not theo:
        co_ten = {kd(x["ten"][0]) for x in ds if x["ten"] and x["vai"] not in ("khac", "vc", "uq")}
        theo = [x for x in ds if x["ten"] and kd(x["ten"][0]) in co_ten] if len(co_ten) == 1 else []
    khong_ten = [x for x in ds if not x["ten"] and x["vai"] == "mua" and len(x) > 2]
    if khop or not theo:
        theo = theo + khong_ten
    g = {"ten": None}
    for x in sorted(theo, key=lambda x: (x["vai"] != "mua", -len(x))):
        for k, val in x.items():
            if k in ("vai",):
                continue
            if k in ("ten", "doi"):
                g[k] = g.get(k) or val
            else:
                g.setdefault(k, []).extend(val)
    return g, khop


DAU_HD = ("HĐMB", "HĐC", "HĐĐC", "HĐTD", "HĐTC", "HĐUQ", "GC")
_HD = re.compile(r"(?<![A-Za-zĐđ])(H[ĐDÐ][A-ZĐ]{1,5}|GC)\s?[-–]\s?(\d{2,4})\s?/\s?(\d{4})(?:\s?/\s?([A-Z]{2,5}))?")


def so_hop_dong(v):
    ra = []
    for m in _HD.finditer(v.chu.replace("\n", " ")):
        d = re.sub(r"^H[DÐ]", "HĐ", m[1])
        if d not in DAU_HD:
            d = (difflib.get_close_matches(d, DAU_HD, 1, 0.6) or [None])[0]
            if not d:
                continue
        ra.append((d + f"-{m[2]}/{m[3]}" + (f"/{m[4]}" if m[4] else ""), m.start(), m.end()))
    return ra


@functools.lru_cache(maxsize=1)
def _can():
    return {x["ma_can"] for x in q._q("SELECT ma_can FROM can_ho")}


def ma_can(v, cua_khach=None):
    ds = [(m[0], m.start(), m.end()) for m in re.finditer(r"(?<![A-Za-z0-9])[A-Z]{2,4}\d{0,2}-\d{2,4}(?![\d/])", v.chu)]
    co = [x for x in ds if x[0] in _can()]
    if co:
        dem = collections.Counter(x[0] for x in co)
        t = dem.most_common(1)[0][0]
        return (*next(x for x in co if x[0] == t), 0)
    if cua_khach:
        m = re.search("".join({"1": r"[1IÏl|\]!i]+", "0": "[0O]"}.get(c, re.escape(c)) + r"\s?" for c in cua_khach), v.chu)
        if m:
            return cua_khach, m.start(), m.end(), 2
    for m in re.finditer(r"(?:ma (?:can|lo|san pham)|ky hieu san pham)[^:\n]{0,40}:\s*", v.k):
        x = next((x for x in ds if m.end() <= x[1] <= m.end() + 60), None)
        if x:
            return (*x, 1)
    return None


def ngay_giay(v, loai):
    k = re.sub(r"[\n\t]", " ", v.k)
    for mau, tc in [(r"hom nay[^.]{0,40}?(?:ngay\s*)?" + NGAY_CHU, 0), (r"hom nay[^.]{0,30}?ngay\s*" + NGAY, 0),
                    (r"(?:ngay (?:lap|ky|giao dich|chung tu|hach toan)[^:\d]{0,25}:\s*)" + NGAY, 0)]:
        for m in re.finditer(mau, k):
            n = _ngay(*m.groups()[-3:])
            if n and not (m[0].startswith("ngay ky") and v.i(m.start()) > 40):
                return n, m.start(m.lastindex - 2), m.end(), tc
    for m in re.finditer(NGAY_CHU, k):
        i = v.i(m.start())
        truoc = k[max(0, m.start() - 45):m.start()]
        if re.search(r"(?:thong tu|nghi dinh|luat|quyet dinh|ban hanh|sinh tu dong|ke tu|den|can cu|hop dong so|hieu luc)[^,]*$", truoc):
            continue
        n = _ngay(*m.groups())
        if n and (re.search(r"(?:^|[,\])\]]|\s{2,}|\w )\s*$", truoc) or v.k[v.dau[i]:m.start()].strip() == ""):
            return n, m.start(1), m.end(), 0
    if loai in ("cccd", "thong_bao_thanh_toan"):
        return None
    return None


TIEN_NHAN = {
    "dat_coc": r"so tien (?:dat coc )?la|so tien(?: dat)? coc|voi so tien|so tien",
    "phieu_thu": r"so tien(?: dat coc)?", "da_nhan_coc": r"so tien(?: dat coc)?", "giu_cho": r"so tien(?: giu cho)?|tien giu cho",
    "xac_nhan_tien": r"so tien ghi co|so tien thuc nhan|so tien(?: giao dich)?", "uy_nhiem_chi": r"so tien(?: bang so)?|tong cong",
    "thong_bao_ban_giao": r"so tien(?: phai (?:nop|thanh toan))?", "thong_bao_thanh_toan": r"gia tri ke hoach dot \d|so tien (?:phai )?(?:nop|thanh toan)(?: dot nay)?|so tien den han",
    "hdmb": r"gia (?:ban|chuyen nhuong|mua ban)(?! truoc)|gia tri hop dong|tong gia (?:tri|ban)", "pl_tien_do": r"gia tri hop dong|gia ban/gia tri hop dong|tong gia tri phai",
    "pl_gia_ban": r"tong gia tri thanh toan|gia ban co so", "phe_duyet": r"gia sau uu dai|gia niem yet", "moi_gioi": r"gia ban/gia tri giao dich|gia tri giao dich|gia ban",
    "vay": r"so tien (?:vay|cho vay|de nghi vay|giai ngan)",
}
TIEN_CUA = {"dat_coc": "Tiền đặt cọc", "phieu_thu": "Số tiền trên phiếu", "da_nhan_coc": "Tiền cọc đã nhận", "giu_cho": "Tiền giữ chỗ", "xac_nhan_tien": "Số tiền ghi có", "hdmb": "Giá trị hợp đồng",
            "pl_tien_do": "Giá trị hợp đồng", "pl_gia_ban": "Tổng giá trị thanh toán", "thong_bao_thanh_toan": "Số tiền đợt này", "thong_bao_ban_giao": "Số tiền đợt bàn giao",
            "phe_duyet": "Giá trị giao dịch", "moi_gioi": "Giá trị giao dịch", "vay": "Số tiền vay", "uy_nhiem_chi": "Số tiền chuyển"}


def _bang_chu(v, b):
    m = re.compile(r"(?:[^\n]*\n){0,3}?[^\n]*?bang chu[^:\n]{0,40}:\s*").match(v.k, b)
    return re.sub(r"\s+", " ", v.k[m.end():m.end() + 190]) if m else None


def khop_chu(so, chu):
    c = re.sub(r"[^a-z ]", "", kd(doc_so(so)).replace("linh", "le")).split()
    t = re.sub(r"[^a-z ]", " ", chu.replace("linh", "le")).split()[:len(c) + 2]
    return difflib.SequenceMatcher(None, c, t).ratio() >= 0.9 if c else None


def so_tien(v, loai):
    mau = TIEN_NHAN.get(loai)
    if not mau:
        return None
    ung = []
    for uu, nhan in enumerate(mau.split("|")) if "(" not in mau else [(0, mau)]:
        for m in re.finditer(rf"(?<![a-z])(?:{nhan})", v.k):
            t = re.compile(r"[^\d]{0,75}?" + r"(" + SO_TIEN + r")").match(v.k, m.end()) or re.compile(r"[^\n]{0,60}\n?[^\n\d]{0,30}(" + SO_TIEN + r")").match(v.k, m.end())
            if t:
                so = int(re.sub(r"\D", "", t[1]))
                if so >= 1_000_000:
                    ung.append((uu, t.start(1), t.end(1), so))
    if not ung:
        return None
    xet = []
    for uu, a, b, so in sorted(ung):
        chu = _bang_chu(v, b)
        kh = khop_chu(so, chu) if chu else None
        xet.append((so, a, b, kh))
        if kh:
            return so, a, b, True
    return xet[0]


def _dong_hong(v, kieu):
    for i, (_, _, s, w) in enumerate(v.dong):
        if w is not None:
            for k, a, b, ly in dinh_dang.soat(s):
                if k == kieu:
                    yield v.dau[i], v.dau[i] + a, v.dau[i] + b, f"{ly}: “{s[a:b].strip()}”. Hãy nhìn bản gốc rồi gõ vào"


def _ngay_giay_hong(v):
    return next(((a, b, ly) for d, a, b, ly in _dong_hong(v, "ngay") if re.search(r"hom nay|ngay (?:lap|ky|giao dich|chung tu|hach toan)", v.k[d:b])), None)


def _tien_hong(v, loai):
    mau = TIEN_NHAN.get(loai)
    return next(((a, b, ly) for d, a, b, ly in _dong_hong(v, "tien") if re.search(rf"(?<![a-z])(?:{mau})[^\d\n]{{0,75}}$", v.k[d:a])), None) if mau else None


def trich(dong, ten_file, ma_kh=None, qr=()):
    v = Van(dong)
    muc = []

    def them(khoa, gia, a, b, tc=None, ghi=None, nhan=None):
        t, n, s, _ = v.o(a) if a is not None else (None, None, "", None)
        muc.append({"khoa": khoa, "nhan": nhan or NHAN[khoa], "gia_tri": gia, "trang": t, "dong": n, "trich": s.strip()[:200], "tin_cay": v.tin(a, b) if tc is None else tc, "ghi_chu": ghi})
    loai, tc, i = loai_giay(v, ten_file)
    hd = so_hop_dong(v)
    if ma_kh is None:
        ma, tcm, vt, ghi = doan_khach(v, ten_file, hd)
    else:
        ma, tcm, vt, ghi = (None if ma_kh == "" else ma_kh), 100, None, None
    them("ma_kh", ma, *(vt or (None, None)), tc=tcm, ghi=ghi)
    a = v.dau[i] if i is not None else None
    them("loai", loai, a, a and a + 5, tc=tc)
    x = ngay_giay(v, loai)
    if x:
        them("ngay_giay", f"{x[0]:%d/%m/%Y}", x[1], x[2])
    elif x := _ngay_giay_hong(v):
        them("ngay_giay", None, x[0], x[1], tc=0, ghi=x[2])
    if hd:
        uu = "HĐC" if loai in ("dat_coc", "phieu_thu", "da_nhan_coc") else "GC" if loai == "giu_cho" else "HĐTD" if loai == "vay" else "HĐMB"
        dem = collections.Counter(s for s, *_ in hd)
        s, a, b = max(hd, key=lambda h: (h[0].startswith(uu + "-"), dem[h[0]], -h[1]))
        them("so_hop_dong", s, a, b)
    x, tien_hong = so_tien(v, loai), _tien_hong(v, loai)
    if tien_hong and not (x and (x[3] or x[1] < tien_hong[0])):
        them("so_tien", None, tien_hong[0], tien_hong[1], tc=0, ghi=tien_hong[2], nhan=TIEN_CUA.get(loai))
    elif x:
        them("so_tien", x[0], x[1], x[2], ghi={True: "khớp số tiền viết bằng chữ", False: "KHÁC số tiền viết bằng chữ trong giấy", None: None}[x[3]], nhan=TIEN_CUA.get(loai))
    kh = next((k for k in _khach()[0] if k["ma_kh"] == ma), None)
    x = ma_can(v, kh and kh["ma_can"])
    if x:
        them("ma_can", *x[:3], tc=None if not x[3] else min(75, v.tin(x[1], x[2])), ghi=(None, "mã căn không có trong danh sách căn của dự án", "chữ bị nhòe, app đoán theo căn của khách")[x[3]])
    ds = nguoi(v)
    g, khop = ben_mua(ds, kh and kh["ho_ten"])
    if g["ten"] is None and kh:
        p = re.sub(r"\s", " ", v.k).find(kd(kh["ho_ten"]))
        if p >= 0:
            g["ten"] = (re.sub(r"\s+", " ", v.chu[p:p + len(kh["ho_ten"])]).title(), p, p + len(kh["ho_ten"]))
    vc_ten = kh and kh["ho_ten_vo_chong"]
    vc = [x for x in ds if x["ten"] and (vc_ten and _giong(x["ten"][0], vc_ten) >= 0.88 or not vc_ten and x["vai"] == "vc")]
    if g["ten"]:
        them("ho_ten", *g["ten"])
    so_doi = None
    if not g.get("cccd"):
        da = {x[0] for y in ds for x in y.get("cccd", [])}
        con = {m[1]: m for m in re.finditer(r"(?<![\d./-])(0\d{2}[0-3]\d{8})(?![\d./-])", v.chu) if m[1] not in da and "tai khoan" not in kd(v.o(m.start())[2])}
        if len(con) == 1:
            m = next(iter(con.values()))
            g["cccd"] = [(m[1], m.start(), m.end(), "số nằm rời khỏi nhãn, app đoán đây là CCCD của khách")]
    for k in ("ngay_sinh", "gioi_tinh", "cccd", "ngay_cap", "noi_cap", "dia_chi", "dia_chi_lh", "sdt", "email", "hon_nhan"):
        ds_g = [x for x in g.get(k) or [] if x[0] is not None]
        if not ds_g and g.get(k):
            _, a, b, ly = g[k][0]
            them(k, None, a, b, tc=0, ghi=ly)
            continue
        if k == "cccd" and len(ds_g) > 1 and g.get("doi"):
            so_doi, ds_g = ds_g[1], ds_g[:1]
        if not ds_g:
            continue
        khac = {re.sub(r"\W+", " ", kd(x[0])).strip() for x in ds_g}
        gia, a, b, *doan = ds_g[0]
        them(k, gia, a, b, tc=None if len(khac) == 1 and not doan else 45, ghi=(doan[0] if doan else None) if len(khac) == 1 else "trong giấy ghi khác nhau: " + "; ".join(dict.fromkeys(x[0] for x in ds_g)))
    doi = vc[0]["ten"] if vc else g.get("doi")
    if doi:
        them("vo_chong", *doi)
        so = [x for x in vc and vc[0].get("cccd") or [] if x[0] is not None] or ([so_doi] if so_doi else [])
        if not so and len(g.get("cccd") or []) == 1:
            m = re.compile(r"\s*(?:va|,|;)\s*(?:cccd|cmnd)?[^\d\n]{0,12}(\d{12})(?!\d)").match(v.k, g["cccd"][0][2])
            so = [(m[1], m.start(1), m.end(1))] if m else []
        if so:
            them("cccd_vo_chong", *so[0][:3])
    for t, s in qr:
        p = s.split("|")
        if len(p) >= 7:
            ng = lambda x: f"{x[:2]}/{x[2:4]}/{x[4:]}"
            for k, gia in (("cccd", p[0]), ("ho_ten", p[2]), ("ngay_sinh", ng(p[3])), ("gioi_tinh", p[4]), ("dia_chi", p[5]), ("ngay_cap", ng(p[6]))):
                muc = [x for x in muc if x["khoa"] != k]
                muc.append({"khoa": k, "nhan": NHAN[k], "gia_tri": gia, "trang": t, "dong": None, "trich": "Mã QR trên thẻ", "tin_cay": 99, "ghi_chu": "đọc từ mã QR trên thẻ"})
    if loai in ("cccd", "phieu_thong_tin", "dat_coc", "hdmb") and not any(x["khoa"] == "cccd" for x in muc):
        m = re.search(r"so ?dinh ?danh ?ca ?nhan[^\n]{0,6}:|(?:cccd|cmnd)[^\n:]{0,20}:", v.k)
        if m and "chưa có" not in v.chu[m.end():m.end() + 20]:
            them("cccd", None, m.start(), m.end(), tc=0, ghi="giấy có mục này nhưng không đọc được số, hãy nhìn bản gốc rồi gõ vào")
    muc.sort(key=lambda x: list(NHAN).index(x["khoa"]))
    return {"loai": loai, "muc": muc}
