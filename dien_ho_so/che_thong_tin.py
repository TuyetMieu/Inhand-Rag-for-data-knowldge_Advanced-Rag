import re
import unicodedata

from dien_ho_so.doc_tin_nhan import kd

HO = "Nguyễn Trần Lê Phạm Hoàng Huỳnh Phan Vũ Võ Đặng Bùi Đỗ Hồ Ngô Dương Lý Đào Đoàn Vương Trịnh Trương Đinh Lâm Phùng Mai Tô Hà Cao Tạ Chu Lưu Thái Tống La Quách Kiều Lương Triệu Tăng Hứa Nghiêm Khuất Thân Từ Doãn Đàm Đồng Ninh Tôn Lại Bạch Mạc Phí Giang Khổng Âu Viên Cù Thạch Vi Nông Lục Hoa Ma Lò Quàng Cung Trà Văn Nhữ Đậu Tiêu Biện Lều Thiều Ứng".split()
_W = "[A-ZĐÀ-Ỹ][a-zà-ỹ]*"
_DUNG = "Chức|Số|Mã|Tổng|Tài|Thông|Địa|Điện|Ngày|Sinh|Giới|Email|Tầng|Quận|Phường|Trưởng|Giám|Nhân|Bên|Ông|Bà|Và|Là|Ký|Quan|Vợ|Chồng|Căn|Người"
_KHONG_TEN = {"ha noi", "ho chi minh", "hoang gia", "ha noi viet nam"}
TEN = re.compile(rf"(?<!\w)(?:{'|'.join(HO)})(?:[ \xa0]+(?!(?:{_DUNG})(?!\w)){_W}){{2,4}}(?!\w)")
TEN_NHAN = re.compile(rf"(?i:(?:họ và tên|họ tên|họ, chữ đệm[^:\n]{{0,20}}|ông ?[/(]? ?bà\)?|ông|bà|anh|chị|người đại diện|đại diện bởi|đại diện|tên khách hàng|khách hàng|tên tôi là|chủ tài khoản|người (?:chuyển|nhận|nộp|được ủy quyền)[^:\n]{{0,20}}|vợ/chồng)[^:\n]{{0,30}}:\s*|(?<!\w)(?:ông|bà|anh|chị)\s+)((?:{'|'.join(HO)})(?:[ \xa0]+(?!(?:{_DUNG})(?!\w)){_W}){{1,4}})(?!\w)")
EMAIL = re.compile(r"[\w.+%-]*\s?@(?:\s?[\w-]+(?:\s?\.\s?[\w-]+)*)?")
NGAY = r"\d{1,2}\s?[/.\-]\s?\d{1,2}\s?[/.\-]\s?\d{4}"
NGAY_SINH = re.compile(rf"(?i)(?:\bsinh\b|năm sinh)[^\n;\d]{{0,45}}({NGAY}|ngày \d{{1,2}} tháng \d{{1,2}} năm \d{{4}}|(?:19|20)\d\d(?:\s?/\s?(?:19|20)\d\d)?)")
SO_CHE = re.compile(r"\d{2,4}[*xX•]{3,}\d{0,4}")
SO_DAI = re.compile(r"(?<![\d.,/])\d{9,}(?!\d|[.,]\d)")
SO_12 = re.compile(r"(?<!\d)(?<!\d[.,])\d{12,}(?!\d|[.,]\d)")
SO_CACH = [re.compile(r"(?<![\d.,/])(?:\+?84|0)\d{0,3}(?:[ .\-]{1,3}\d{2,4}){2,4}(?![\d/]|[.,]\d)"),
           re.compile(r"(?<![\d.,/])\d{3,6}(?:[ \xa0]{1,3}\d{2,6}){2,5}(?![\d/]|[.,]\d)"),
           re.compile(r"(?<![\d.,/])\d{4}[ \xa0]\d{4}(?![\d/]|[.,]\d)"),
           re.compile(r"(?<![\d.,/])\d{9,}(?:[ \xa0]+\d{1,4})+(?![\d/]|[.,]\d)"),
           re.compile(r"(?<!\d)\d(?:[ \xa0]\d){7,}(?!\d)")]
SO_NHAN = re.compile(r"(?i)(?:cccd|cmnd|cmt|căn cước|hộ chiếu|tài khoản|\bstk\b|số tk|điện thoại|\bsđt\b|hotline|\bfax\b|mã số thuế|\bmst\b|mã số doanh nghiệp|bhyt|bhxh)[^\n\d]{0,45}((?:\+?\d[\d \xa0.\-]{5,24})\d)")
TIEN_TRUOC = re.compile(r"(?i)(?:giá|vat|kpbt|tts|tiền|vay|đ/m²|m²\)?|cột \d+|nợ|vnđ|đồng|phí|thuế|cọc)[^\d\n]{0,18}$")
_DC = r"(?:hộ khẩu|thường trú|tạm trú|cư trú|địa chỉ liên (?:hệ|lạc)|nơi ở|chỗ ở|quê quán|nguyên quán|nơi sinh|nơi đăng ký khai sinh|trụ sở|cùng địa chỉ)"
DC_NHAN = re.compile(rf"(?i){_DC}[^:\n;]{{0,40}}:\s*([^\n\t;|]{{6,170}}?)(?=\s*(?:[\n\t;|]|$|(?:điện thoại|email|sđt|số đt|cccd|cmnd|tài khoản|mã số|người đại diện|chức vụ|đại diện|nơi ở|ngày cấp|địa chỉ|fax)\b))")
_TINH = r"(?:hà nội|hồ chí minh|hải phòng|đà nẵng|cần thơ|hưng yên|bắc ninh|bắc giang|hải dương|quảng ninh|vĩnh phúc|hà nam|nam định|thái bình|ninh bình|thanh hóa|nghệ an|hà tĩnh|phú thọ|thái nguyên|hòa bình|sơn la|lào cai|yên bái|lạng sơn|tuyên quang|việt nam)"
DC_TU_DO = re.compile(rf"(?i)(?<!\w)(?:số(?: nhà)?\s*\d+\w*(?:/\d+\w*)*|nhà số \d+\w*|ngõ \d+\w*|ngách \d+\w*|thôn \w+|xóm \w+|tổ (?:dân phố )?(?:số )?\d+)(?:,|\s)[^\n;|\t:]{{0,120}}?(?:phố|đường|ngõ|phường|xã|quận|huyện|thôn)\s[^\n;|\t:]{{0,120}}?{_TINH}")
DU_AN = re.compile(r"(?i)\btòa (?!nhà)|phân khu|global ?gate|căn hộ|\blô\b")
MA_KH = re.compile(r"(?i)(?<![a-z])kh[ _-]?0*\d{1,3}(?!\d)")
SO_GIAY = re.compile(r"(?<![\w/])(?:[A-ZĐ]{2,8}[-.]?)?\d{3}/20\d\d/(?!(?:NĐ|ND|TT|QH|QĐ-(?:TTg|UBND)|NQ|VBHN|UBTVQH))[A-ZĐ][\w\-ĐÀ-Ỹ]*(?:/[\w\-Đ]+)*|(?<![\w/])[A-ZĐ]{2,8}-\d{3}(?:-\d+)?(?!\d)")
_LOAI = "NGƯỜI|SỐ_GIẤY|SỐ|EMAIL|ĐỊA_CHỈ|NGÀY_SINH|MÃ_KHÁCH"
KY = re.compile(rf"\[\s*({_LOAI})_(\d+)\s*\]|(?<!\w)({_LOAI})_(\d+)(?!\w)", re.I)


def nfc(s):
    return unicodedata.normalize("NFC", str(s or "")).replace("\u200b", "")


def ten_trong(chu):
    ra = {m[0] for m in TEN.finditer(chu)} | {m[1] for m in TEN_NHAN.finditer(chu)}
    return {re.sub(r"\s+", " ", t) for t in ra if re.sub(r"\s+", " ", kd(t)) not in _KHONG_TEN and not kd(t).startswith("ha noi")}


class Che:
    def __init__(self, ten=(), van=()):
        self.so, self.that = {}, {}
        van = [nfc(v) for v in van]
        ds = {nfc(t) for t in ten if t} | {t for v in van for t in ten_trong(v)}
        self.ten = {re.sub(r"\s+", " ", kd(t)).strip() for t in ds if len(t.split()) > 1}
        self._mau_ten = self._mau(self.ten)
        self.dc = {d for v in van for d in self._dia_chi(v) if len(d) >= 12}
        self._mau_dc = re.compile("|".join(re.escape(d) for d in sorted(map(kd, self.dc), key=len, reverse=True))) if self.dc else None

    @staticmethod
    def _mau(ten):
        return re.compile(r"(?<![a-z0-9])(?:" + "|".join(r"[\s\xa0_.\-]*".join(map(re.escape, t.split())) for t in sorted(ten, key=len, reverse=True)) + r")(?![a-z])") if ten else None

    @staticmethod
    def _dia_chi(chu):
        ds = [m[1].strip(" .,") for m in DC_NHAN.finditer(chu)] + [m[0] for m in DC_TU_DO.finditer(chu)]
        return [d for d in ds if not DU_AN.search(d) and not re.match(r"(?i)chưa|chờ|không|như trên|\.{3}|…|\[", d)]

    def _khoang(self, s):
        k, ra = kd(s), []
        them = lambda loai, ds: ra.extend((a, b, loai) for a, b in ds if b > a)
        them("EMAIL", [m.span() for m in EMAIL.finditer(s)])
        them("ĐỊA_CHỈ", [m.span(1) for m in DC_NHAN.finditer(s) if not DU_AN.search(m[1]) and not re.match(r"(?i)chưa|chờ|không|như trên|\.{3}|…|\[", m[1])])
        them("ĐỊA_CHỈ", [m.span() for m in DC_TU_DO.finditer(s) if not DU_AN.search(m[0])])
        if self._mau_dc and len(k) == len(s):
            them("ĐỊA_CHỈ", [m.span() for m in self._mau_dc.finditer(k)])
        them("NGÀY_SINH", [m.span(1) for m in NGAY_SINH.finditer(s)])
        if self._mau_ten and len(k) == len(s):
            them("NGƯỜI", [m.span() for m in self._mau_ten.finditer(k)])
        them("NGƯỜI", [m.span() for m in TEN.finditer(s) if not kd(m[0]).startswith(("ha noi", "ho chi minh"))])
        them("NGƯỜI", [m.span(1) for m in TEN_NHAN.finditer(s) if not kd(m[1]).startswith(("ha noi", "ho chi minh", "hoang gia"))])
        them("SỐ_GIẤY", [m.span() for m in SO_GIAY.finditer(s)])
        them("MÃ_KHÁCH", [m.span() for m in MA_KH.finditer(s)])
        them("SỐ", [m.span(1) for m in SO_NHAN.finditer(s) if len(re.sub(r"\D", "", m[1])) >= 8 and not re.fullmatch(r"\d{1,3}(?:\.\d{3})+", m[1])])
        them("SỐ", [m.span() for m in SO_CHE.finditer(s)])
        them("SỐ", [m.span() for m in SO_12.finditer(s)])
        for mau in SO_CACH:
            them("SỐ", [m.span() for m in mau.finditer(s) if len(re.sub(r"\D", "", m[0])) >= 8])
        them("SỐ", [m.span() for m in SO_DAI.finditer(s) if len(m[0]) >= 12 or m[0][0] == "0" or not TIEN_TRUOC.search(s[max(0, m.start() - 40):m.start()])])
        return ra

    def _ky_hieu(self, loai, that):
        chuan = re.sub(r"\D", "", that) if loai == "SỐ" and "*" not in that else re.sub(r"[\W_]+", " ", kd(that)).strip()
        if (loai, chuan) not in self.so:
            n = sum(k[0] == loai for k in self.so) + 1
            self.so[loai, chuan] = f"[{loai}_{n}]"
            self.that[f"{loai}_{n}"] = that
        return self.so[loai, chuan]

    def che(self, chu):
        s = nfc(chu)
        chiem, giu = [False] * len(s), []
        for a, b, loai in self._khoang(s):
            while a < b and (chiem[a] or s[a].isspace()):
                a += 1
            while b > a and (chiem[b - 1] or s[b - 1].isspace()):
                b -= 1
            i = a
            while i < b:
                if chiem[i]:
                    i += 1
                    continue
                j = i
                while j < b and not chiem[j]:
                    j += 1
                if any(c.isalnum() for c in s[i:j]):
                    giu.append((i, j, loai))
                    chiem[i:j] = [True] * (j - i)
                i = j
        ra, cuoi = [], 0
        for a, b, loai in sorted(giu):
            ra += [s[cuoi:a], self._ky_hieu(loai, s[a:b])]
            cuoi = b
        return "".join(ra) + s[cuoi:]

    def mo(self, chu):
        return KY.sub(lambda m: self.that.get(f"{(m[1] or m[3]).upper()}_{m[2] or m[4]}", m[0]), chu)
