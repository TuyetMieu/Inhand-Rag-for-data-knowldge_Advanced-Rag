import collections
import difflib
import re
import unicodedata

from dien_ho_so import cau_hinh
from dien_ho_so.doc_tin_nhan import kd
from dien_ho_so.gom_du_lieu import ngay_vn
from dien_ho_so.tra_ho_so import _khop_che, tra
from db import truy_van as q
from tools.sinh_ho_so import tien

NGUONG, NGUONG_SO = 85, 90
LA_SO = {"cccd", "cccd_vo_chong", "sdt", "ngay_sinh", "ngay_cap", "ngay_giay", "so_tien", "so_hop_dong", "ma_can", "email"}
NHAN_THAN = {"ngay_sinh", "gioi_tinh", "cccd", "ngay_cap", "noi_cap", "dia_chi", "dia_chi_lh", "sdt", "email", "hon_nhan"}
TIEN_HD = {"dat_coc": "dat_coc", "phieu_thu": "dat_coc", "da_nhan_coc": "dat_coc", "giu_cho": "giu_cho", "hdmb": "hdmb", "pl_tien_do": "hdmb"}
KY_HD = {"dat_coc": "dat_coc", "giu_cho": "giu_cho", "hdmb": "hdmb"}
DAU_HD = {"HĐMB": "hdmb", "HĐC": "dat_coc", "HĐĐC": "dat_coc", "GC": "giu_cho"}
HO_SO = {"ngay_sinh": "mua.ngay_sinh", "cccd": "mua.cccd", "ngay_cap": "mua.ngay_cap", "dia_chi": "mua.dia_chi", "dia_chi_lh": "mua.dia_chi_lh", "sdt": "mua.sdt", "email": "mua.email",
         "cccd_vo_chong": "vc.cccd"}


def khoa_chu(s):
    ra = []
    for w in re.findall(r"\w+", str(s).lower()):
        n = unicodedata.normalize("NFD", w)
        ra.append(kd(w) + "".join(sorted(c for c in n if unicodedata.category(c) == "Mn")) + ("đ" if "đ" in w else ""))
    return " ".join(ra)


def hien(khoa, v):
    from dien_ho_so.nhap_tai_lieu.truong import LOAI
    if khoa == "loai":
        return LOAI.get(v, LOAI["khac"])[0]
    return "" if v is None else tien(v) + " đồng" if khoa == "so_tien" else str(v)


def _so_dot(chu):
    c = collections.Counter(re.findall(r"\bdot (?:thanh toan:? ?)?(?:dot )?(?:so )?(?:dot )?([1-6])\b", kd(chu)))
    return int(c.most_common(1)[0][0]) if c else None


def csdl(ma_kh, muc, loai, chu):
    if not ma_kh:
        return {}
    m = {x["khoa"]: x["gia_tri"] for x in muc if x["gia_tri"] is not None}
    k = q._q("SELECT * FROM khach_hang WHERE ma_kh = %s", ma_kh)
    if not k:
        return {}
    k, hd = k[0], {x["loai"]: x for x in q._q("SELECT loai, so_hieu, ngay_ky, gia_tri FROM hop_dong WHERE ma_kh = %s", ma_kh)}
    ra = {}

    def so(khoa, c, khop=None):
        if khoa in m and c is not None:
            ra[khoa] = (c if isinstance(c, str) else hien(khoa, c), khop if khop is not None else khoa_chu(m[khoa]) == khoa_chu(c))
    for a, b in [("ho_ten", "ho_ten"), ("gioi_tinh", "gioi_tinh"), ("hon_nhan", "tinh_trang_hon_nhan"), ("vo_chong", "ho_ten_vo_chong"), ("ma_can", "ma_can")]:
        so(a, k[b])
    for a, b in [("cccd", "cccd_che"), ("sdt", "sdt_che"), ("cccd_vo_chong", "cccd_vo_chong_che")]:
        if a in m and k[b]:
            so(a, k[b], _khop_che(str(m[a]), k[b]))
    x = hd.get(DAU_HD.get(str(m.get("so_hop_dong", "")).split("-")[0]))
    if x:
        so("so_hop_dong", x["so_hieu"], khoa_chu(x["so_hieu"]).startswith(khoa_chu(m["so_hop_dong"])))
    if loai in TIEN_HD and TIEN_HD[loai] in hd:
        so("so_tien", int(hd[TIEN_HD[loai]]["gia_tri"]))
    elif loai in ("thong_bao_ban_giao", "thong_bao_thanh_toan", "xac_nhan_tien") and "so_tien" in m:
        dot = 4 if loai == "thong_bao_ban_giao" else _so_dot(chu)
        d = q._q("SELECT so_tien FROM thanh_toan WHERE ma_kh = %s AND dot = %s", ma_kh, dot) if dot else []
        if d:
            so("so_tien", int(d[0]["so_tien"]))
    if loai in KY_HD and KY_HD[loai] in hd and hd[KY_HD[loai]]["ngay_ky"]:
        so("ngay_giay", f"{ngay_vn(hd[KY_HD[loai]]['ngay_ky']):%d/%m/%Y}")
    return ra


def ho_so(ma_kh):
    k = q._q("SELECT * FROM khach_hang WHERE ma_kh = %s", ma_kh) if ma_kh else []
    if not k:
        return {}
    k = k[0]
    r = tra(ma_kh, k["ho_ten"], k["ho_ten_vo_chong"], {"mua.cccd": k["cccd_che"], "mua.sdt": k["sdt_che"], "vc.cccd": k["cccd_vo_chong_che"]})
    return {a: (r[b]["gia_tri"], len(r[b]["giay"])) for a, b in HO_SO.items() if b in r and r[b]["gia_tri"]}


def xet(muc, loai, chu, hom_nay=None):
    hom_nay = hom_nay or cau_hinh.hom_nay()
    ma_kh = next((x["gia_tri"] for x in muc if x["khoa"] == "ma_kh"), None)
    ma_kh = ma_kh if re.fullmatch(r"KH\d{3}", str(ma_kh)) else None
    c, h = csdl(ma_kh, muc, loai, chu), ho_so(ma_kh)
    ten = next((x["gia_tri"] for x in muc if x["khoa"] == "ho_ten" and x.get("trang_thai") != "bo"), None)
    nguoi_khac = bool(ten and "ho_ten" in c and difflib.SequenceMatcher(None, kd(ten), kd(c["ho_ten"][0])).ratio() < 0.88)
    for x in muc:
        k, v, ly = x["khoa"], x["gia_tri"], []
        x["csdl"], x["ho_so"], x["khac_csdl"] = None, None, False
        trung = False
        if v is not None and k in c:
            x["csdl"], khop = c[k]
            x["khac_csdl"] = not khop
            trung = khop and "*" not in x["csdl"]
            if not khop:
                ly.append(f"CSDL đang ghi {x['csdl']}")
        if v is not None and k in h:
            x["ho_so"] = h[k][0]
            if khoa_chu(h[k][0]) == khoa_chu(v):
                trung = trung or not x["khac_csdl"]
            else:
                ly.append(f"{h[k][1]} giấy trong hồ sơ cũ đang ghi {h[k][0]}")
        if nguoi_khac and v is not None and k in NHAN_THAN:
            trung = False
            ly.append(f"giấy ghi tên {ten}, không phải khách {c['ho_ten'][0]}")
        if v is None:
            ly.append(x.get("ghi_chu") or "không đọc được")
        elif not trung:
            if x.get("ghi_chu") and not re.match(r"khớp|đọc từ mã QR", x["ghi_chu"]) and (k != "ma_kh" or x["tin_cay"] < 90):
                ly.append(x["ghi_chu"])
            chac = k == "so_tien" and str(x.get("ghi_chu")).startswith("khớp")
            if x["tin_cay"] < (NGUONG_SO if k in LA_SO else NGUONG) and not chac:
                ly.append(f"chữ không rõ, độ chắc {x['tin_cay']}/100")
        if v is not None and k in ("ngay_giay", "ngay_sinh", "ngay_cap"):
            n = ngay_vn(v)
            if n > hom_nay:
                ly.append(f"ngày này sau hôm nay {hom_nay:%d/%m/%Y}")
            elif k == "ngay_sinh" and not 18 * 365 <= (hom_nay - n).days <= 110 * 366:
                ly.append("tuổi tính ra không hợp lý (dưới 18 hoặc trên 110)")
        x["hien"] = hien(k, v)
        if x.get("trang_thai") not in ("da_xac_nhan", "da_sua", "bo"):
            x["trang_thai"] = "can_hoi" if ly else "tin"
        x["ly_do"] = "; ".join(dict.fromkeys(ly)) or None
    return muc


def hop_le(khoa, v):
    from dien_ho_so.nhap_tai_lieu.truong import LOAI, NHAN
    if khoa not in NHAN:
        raise ValueError(f"Không có mục {khoa!r}. Các mục: {', '.join(NHAN)}")
    v = unicodedata.normalize("NFC", str(v)).strip()
    if khoa == "ma_kh":
        if re.search(r"moi|chua co", kd(v)):
            return "Khách mới"
        m = re.fullmatch(r"(?:KH)?\s*0*(\d{1,3})", v, re.I)
        if not m or not q._q("SELECT 1 AS co FROM khach_hang WHERE ma_kh = %s", f"KH{int(m[1]):03d}"):
            raise ValueError(f"Không có khách {v}. Ghi mã dạng KH001, hoặc \"Khách mới\"")
        return f"KH{int(m[1]):03d}"
    if khoa == "loai":
        ma = v if v in LOAI else next((a for a, (t, _) in LOAI.items() if kd(t) == kd(v)), None)
        if not ma:
            raise ValueError("Loại giấy chưa đúng. Chọn một trong: " + "; ".join(t for t, _ in LOAI.values()))
        return ma
    if khoa.startswith("ngay_"):
        return f"{ngay_vn(v):%d/%m/%Y}"
    if khoa == "so_tien":
        so = re.sub(r"[.,\s]|đồng|vnđ|đ$", "", v.lower())
        if not so.isdigit():
            raise ValueError("Số tiền phải ghi bằng chữ số, ví dụ 1.250.000.000")
        return int(so)
    if khoa in ("cccd", "cccd_vo_chong"):
        v = re.sub(r"[\s.]", "", v)
        if not re.fullmatch(r"\d{12}", v):
            raise ValueError("CCCD phải đủ 12 chữ số")
    elif khoa == "sdt":
        v = re.sub(r"[\s.\-]", "", v)
        if not re.fullmatch(r"0\d{9}", v):
            raise ValueError("Số điện thoại phải gồm 10 chữ số, bắt đầu bằng 0")
    elif khoa == "email" and not re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", v):
        raise ValueError("Email chưa đúng dạng ten@noi.com")
    if not v:
        raise ValueError("Chưa nhập giá trị")
    return v
