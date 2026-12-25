import datetime as dt
import re

NAM_DOI = r"(?:202[6-9]|20[3-4]\d)"
NGAY = re.compile(
    rf"(?<![\d/])(?P<d1>\d{{1,2}})(?P<s1>\s*/\s*)(?P<m1>\d{{1,2}})(?P<s2>\s*/\s*)(?P<y1>{NAM_DOI})(?!\d)"
    rf"|(?P<p2>ngày\s+)(?P<d2>\d{{1,2}})(?P<q2>\s+tháng\s+)(?P<m2>\d{{1,2}})(?P<r2>\s+năm\s+)(?P<y2>{NAM_DOI})(?!\d)"
    rf"|(?P<p3>tháng\s+)(?P<m3>\d{{1,2}})(?P<s3>\s*/\s*|\s+năm\s+)(?P<y3>{NAM_DOI})(?!\d)", re.I)
MA = re.compile(rf"(?<![\w/])(?P<dau>[A-ZĐ][A-ZĐa-z0-9]*(?:-[A-ZĐa-z0-9]+)*[-/]\d{{1,5}}/|\d{{1,4}}/)(?P<y>{NAM_DOI})"
                rf"(?P<duoi>/[A-ZĐ][A-ZĐa-z0-9-]*|-[A-ZĐ]{{2,}}\b)?")
DINH_DANH = re.compile(r"(CCCD|CMND|căn cước|Căn cước|hộ chiếu|Hộ chiếu|định danh|TTXH|QLHC|Cục Cảnh sát|"
                       r"mã số thuế|MST|đăng ký doanh nghiệp|ĐKDN|giấy phép xây dựng|GPXD|Giấy phép)", re.I)
CAP = re.compile(r"(cấp ngày|ngày cấp|Cấp ngày|Ngày cấp|có giá trị đến|hết hạn|Ngày hết hạn)\s*:?\s*$", re.I)
SO_DO = re.compile(r"(Giấy chứng nhận|GCN|sổ|Số vào sổ|Số sổ|CS\d)", re.I)
SINH = re.compile(r"(Ngày sinh|ngày sinh|(?<!phát )sinh ngày|Sinh ngày|Năm sinh)\s*:?\s*$")
KET_HON = re.compile(r"(ĐKKH-\d{4}-\d+|kết hôn|Kết hôn)[^\n]{0,25}$")
LUAT = re.compile(r"\b(Luật|Bộ luật|Nghị định|Nghị quyết|Thông tư|Pháp lệnh)\s+(?:số\s+)?\d+/\d{4}/[A-ZĐ0-9-]+\s*,?\s*(?:ngày\s*)?$")
META = re.compile(r"(SINH TỰ ĐỘNG|MÔ PHỎNG ·|Ngày rà soát|rà soát:?|ngay_ra_soat\W+|ZIP nguồn|-UD-\d+ ·|Người dùng chọn|Áp dụng quy tắc)"
                  r"[^\n]{0,60}$")


def lay_ngay(m):
    g = m.groupdict()
    if g["d1"]:
        return int(g["d1"]), int(g["m1"]), int(g["y1"]), "dmy"
    if g["d2"]:
        return int(g["d2"]), int(g["m2"]), int(g["y2"]), "chu"
    return 15, int(g["m3"]), int(g["y3"]), "thang"


def loai_ngay(text, m):
    pre = text[max(0, m.start() - 90):m.start()]
    gan = pre[-35:]
    if SINH.search(gan):
        return "ngay_sinh"
    if CAP.search(gan) and DINH_DANH.search(pre) and not SO_DO.search(pre[-60:]):
        return "giay_to_tuy_than"
    if KET_HON.search(pre[-45:]):
        return "dang_ky_ket_hon"
    if LUAT.search(pre[-70:]):
        return "van_ban_phap_luat"
    if META.search(pre):
        return "dau_mo_phong"
    return "doi"


def ngay_hop_le(d, mo, y):
    try:
        return dt.date(y, mo, d)
    except ValueError:
        return None


def viet_ngay(m, moi):
    g = m.groupdict()
    if g["d1"]:
        d = f"{moi.day:02d}" if len(g["d1"]) == 2 else str(moi.day)
        mo = f"{moi.month:02d}" if len(g["m1"]) == 2 else str(moi.month)
        return f"{d}{g['s1']}{mo}{g['s2']}{moi.year}"
    if g["d2"]:
        d = f"{moi.day:02d}" if len(g["d2"]) == 2 else str(moi.day)
        mo = f"{moi.month:02d}" if len(g["m2"]) == 2 else str(moi.month)
        return f"{g['p2']}{d}{g['q2']}{mo}{g['r2']}{moi.year}"
    mo = f"{moi.month:02d}" if len(g["m3"]) == 2 else str(moi.month)
    return f"{g['p3']}{mo}{g['s3']}{moi.year}"
