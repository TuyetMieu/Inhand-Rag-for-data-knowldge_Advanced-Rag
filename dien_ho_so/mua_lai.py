import datetime as dt
import re

from dien_ho_so import khach_moi, tinh_huong, tu_soan
from dien_ho_so.doc_tin_nhan import cac_so_tien, kd
from dien_ho_so.nhap_tai_lieu import api

GIAY = {b: [g for g, _ in ds] for b, (ds, _) in tinh_huong.BUOC_ML.items()}
DUNG_DUOC = [g for ds in GIAY.values() for g in ds] + [g for g in (*tu_soan.MOI, *tu_soan.KHUNG) if g != "pl_dieu_chinh"]
BAN = {"ho_ten": "ban.dai_dien", "ngay_sinh": "ban.dd_ngay_sinh", "cccd": "ban.dd_cccd", "ngay_cap": "ban.dd_ngay_cap", "noi_cap": "ban.dd_noi_cap", "dia_chi": "ban.dia_chi", "sdt": "ban.sdt",
       "vo_chong": "ban2.ho_ten", "cccd_vo_chong": "ban2.cccd"}
CHU_NHA = r"(?:chủ nhà|chủ đất|chủ căn|chủ hộ|chủ sở hữu|bên bán|người bán|người đứng tên(?: sổ)?)"
GIU = ("ban.", "ban2.", "gcn.", "sp.", "hd.gia", "hd.so_dc", "dc.tien", "dc.den", "dc.ngay", "tra.tien", "dia_diem")

_TIEN = r"\d+(?:[.,]\d+)? ?(?:ty|ti|toi)(?: ?\d{1,3}(?: ?(?:trieu|tr))?)?(?![a-z\d])|\d+(?:[.,]\d+)? ?(?:trieu|tr|cu)\b|\d{1,3}(?:\.\d{3}){2,4}|(?<!\d)\d{8,12}(?!\d)"
_VE = (("dc.tien", r"\bcoc\b"), ("hd.gia", r"\b(?:gia (?:chot|mua|ban|cuoi|con|la)|(?:chot|ban|bot|bot con|giam con|thuong luong) (?:\w+ ){0,3}(?:gia|con|duoc)|chot)\b"),
       ("tra.tien", r"\b(?:tra(?! gia)|thanh toan|dong|nop|chuyen|giao)\b"))


def doc_tien(tin):
    s, ra, cuoi = kd(tin), {}, 0
    for m in re.finditer(_TIEN, s):
        so = cac_so_tien(m[0])
        if len(so) != 1 or re.search(r"\b(?:cccd|cmnd|sdt|dien thoai|so|lai|vay|tam|khoang|duoi|tren) ?$", s[cuoi:m.start()]):
            cuoi = m.end()
            continue
        truoc = s[max(cuoi, m.start() - 60):m.start()]
        gan = [(x.end(), k) for k, mau in _VE for x in re.finditer(mau, truoc)]
        k = "dc.tien" if re.match(r" (?:dong )?(?:tien )?(?:dat )?coc\b", s[m.end():]) else "dc.tien" if any(y == "dc.tien" for _, y in gan) and "gia" not in truoc.split() else max(gan)[1] if gan else None
        if k:
            ra.setdefault(k, str(next(iter(so))))
        cuoi = m.end()
    return ra


def _so_giay(tin):
    ra = {}
    for k, mau in (("gcn.vao_so", r"(?:số )?vào sổ(?: cấp)?(?: gcn| giấy chứng nhận)?[^:\d\n]{0,12}?[:\s]\s*((?:[A-ZĐ]{1,4}[ .-]?)?\d[\w./-]*)"),
                   ("gcn.so", r"(?:sổ(?: đỏ| hồng)?|gcn|giấy chứng nhận|số phát hành|số sổ)[^.,;\n]{0,25}?\s([A-ZĐ]{1,2} ?\d{6,12})\b"),
                   ("gcn.thua", r"thửa(?: đất)?(?: số)?\s*:?\s*(\d+)\b"), ("gcn.to", r"tờ(?: bản đồ)?(?: số)?\s*:?\s*(\d+)\b")):
        m = re.search(mau, tin, re.I)
        if m:
            ra[k] = " ".join(m[1].split()).rstrip(".,")
    return ra


def doc(tin, hom_nay):
    ra, hoi = {**doc_tien(tin), **_so_giay(tin)}, []
    m = re.search(rf"(?<!\w){CHU_NHA}(?!\w)", tin, re.I)
    if m:
        d = khach_moi.doc_nhanh("tên " + re.sub(r"^\s*(?:là|tên(?: là)?|:)\s*", "", tin[m.end():]), hom_nay)
        ra.update({BAN[k]: v for k, v in d["truong"].items() if k in BAN})
        if "ban.dia_chi" in ra:
            ra["ban.dia_chi"] = re.split(r"[,;]?\s+(?:vợ|chồng)\b", ra["ban.dia_chi"])[0]
        hoi = [f"{khach_moi.NHAN[x['khoa']]} bên bán “{x['gia_tri']}”: {x['ly_do']}" for x in d["can_xac_nhan"] if x["khoa"] in BAN]
    s = kd(tin)
    if re.search(r"\bcoc\b", s):
        if x := re.search(r"\b(?:den|toi|han)(?: het)?(?: ngay)? (\d{1,2}/\d{1,2}/\d{4})", s):
            ra["dc.den"] = x[1]
        elif x := re.search(r"\b(?:trong|thoi han|han|coc) (?:\w+ ){0,3}?(\d{1,3}) (ngay|tuan|thang)\b", s):
            n = int(x[1])
            den = hom_nay + dt.timedelta(days=n * {"ngay": 1, "tuan": 7, "thang": 30}[x[2]])
            ra["dc.den"] = f"{den:%d/%m/%Y}"
    return ra, hoi


def tu_tai_lieu(ma):
    x = api.xem(ma)
    if x["trang_thai"] != "da_duyet":
        raise ValueError(f"{ma} chưa được duyệt. Bạn xem lại rồi nhắn “duyệt {ma}”, sau đó tôi mới dùng")
    chu = "\n".join(t["chu"] for t in x["chu"])
    if x["loai"] == "cccd":
        ra = {BAN[m["khoa"]]: m["gia_tri"] for m in x["muc"] if m["khoa"] in BAN and m["trang_thai"] != "bo" and m["gia_tri"]}
    elif x["loai"] == "gcn":
        ra = _so_giay(chu)
        for k, mau in (("gcn.muc_dich", r"mục đích sử dụng(?: đất)?"), ("gcn.thoi_han", r"thời hạn sử dụng(?: đất)?"), ("gcn.nguon_goc", r"nguồn gốc sử dụng(?: đất)?"), ("gcn.hinh_thuc", r"hình thức sử dụng(?: đất)?")):
            m = re.search(mau + r"\s*:\s*([^\n;]{3,90})", chu, re.I)
            if m:
                ra[k] = m[1].strip(" .…")
    else:
        raise ValueError(f"{ma} là {x['ten_loai'].lower()}, tôi chỉ lấy được thông tin bên bán từ CCCD hoặc Giấy chứng nhận")
    if not ra:
        raise ValueError(f"Không đọc được thông tin cần dùng trong {ma}, bạn nhắn trực tiếp giúp tôi")
    return ra
