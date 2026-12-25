import datetime as dt
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from pathlib import Path

from dien_ho_so import cau_hinh, dien
from dien_ho_so.de_cu import _chia, _gan_da_co, _loc, ho_so_khach
from dien_ho_so.doc_tin_nhan import kd
from dien_ho_so.nhap_tai_lieu import kho
from dien_ho_so.nhap_tai_lieu.truong import LOAI

from rapidfuzz import fuzz

from config import DATASET_DIR, long_path
from db import truy_van as q

XUAT_APP = cau_hinh.GOC.parent / "so_sanh_model" / "ket_qua"
GIAI_DOAN = {0: "Tóm tắt, quản lý hồ sơ", 1: "Giai đoạn 1 – Giữ chỗ và đặt cọc", 2: "Giai đoạn 2 – Ký hợp đồng mua bán", 3: "Giai đoạn 3 – Thanh toán theo tiến độ",
             4: "Giai đoạn 4 – Bàn giao nhà", 5: "Giai đoạn 5 – Sang tên, nhận Giấy chứng nhận"}
NGUON = {"dua_vao": "Bạn đưa vào", "da_xuat": "Đã xuất từ app", "nhap": "Bản nháp", "goc": "Hồ sơ gốc"}
BI_DANH = [
    ("Phụ lục tiến độ thanh toán", r"phu luc (?:\w+ ){0,2}(?:tien do|thanh toan)", r"phu luc tien do", "pl_tien_do", "pl_tien_do", 2),
    ("Phụ lục giá bán", r"phu luc (?:\w+ )?gia", r"phu luc gia ban", "pl_gia_ban", "pl_gia_ban", 2),
    ("Phụ lục thông tin sản phẩm", r"phu luc (?:\w+ ){0,2}(?:san pham|can)", r"phu luc thong tin san pham", "pl_san_pham", None, 2),
    ("Phụ lục hợp đồng", r"phu luc", r"phu luc", None, "phu_luc", 2),
    ("Xác nhận đã nhận đủ tiền đặt cọc", r"(?:xac nhan|phieu|giay) (?:\w+ )?(?:da )?nhan (?:du )?(?:tien )?(?:dat )?coc", r"xac nhan da nhan du tien dat coc", "da_nhan_coc", "da_nhan_coc", 1),
    ("Phiếu thu, biên nhận tiền cọc", r"phieu thu(?! nhap)|bien nhan|bien lai", r"phieu thu(?! nhap)|bien nhan", "phieu_thu", "phieu_thu", 1),
    ("Hợp đồng đặt cọc", r"(?:hop dong|hd|thoa thuan|giay|ho so|to) (?:dat )?coc|\bhdc\b", r"(?:hop dong|thoa thuan) dat coc", "dat_coc", "dat_coc", 1),
    ("Giấy giữ chỗ", r"giu cho", r"giu cho", "giu_cho", "giu_cho", 1),
    ("Hợp đồng tín dụng, thế chấp", r"hop dong (?:tin dung|the chap|vay)|(?:giay to|ho so|giay) (?:\w+ )?vay|cam ket cho vay", r"tin dung|the chap|vay|ba ben", None, "vay", 2),
    ("Hợp đồng phân phối, môi giới", r"moi gioi|phan phoi|dai ly", r"moi gioi|moi gioi|mo gioi|phan phoi|nguon khach|dan khach", None, "moi_gioi", 2),
    ("Hợp đồng mua bán", r"hop dong mua ban|\bhdmb\b|hop dong mua nha", r"hop dong mua ban", "hdmb", "hdmb", 2),
    ("CCCD", r"\bcccd\b|can cuoc|chung minh (?:thu|nhan dan)|\bcmnd\b", r"cccd|can cuoc", None, "cccd", 1),
    ("Phiếu thông tin khách hàng", r"phieu thong tin(?! (?:bat dong san|can))", r"phieu thong tin khac?h? hang", "phieu_thong_tin", "phieu_thong_tin", 1),
    ("Giấy tờ hôn nhân", r"hon nhan|ket hon|doc than", r"hon nhan|ket hon|tai san rieng", None, "hon_nhan", 1),
    ("Giấy ủy quyền", r"uy quyen", r"uy quyen", "uy_quyen", "uy_quyen", 2),
    ("Thông báo bàn giao", r"thong bao (?:\w+ )?ban giao", r"thong bao ban giao", None, "thong_bao_ban_giao", 4),
    ("Thông báo thanh toán", r"thong bao (?:\w+ )?(?:thanh toan|nop tien|dong tien)", r"thong bao thanh toan", "thong_bao_thanh_toan", "thong_bao_thanh_toan", 3),
    ("Ủy nhiệm chi", r"uy nhiem chi|lenh chuyen tien", r"uynhiemchi|uy nhiem chi", None, "uy_nhiem_chi", 3),
    ("Giấy xác nhận tiền, hóa đơn", r"xac nhan (?:tien|thanh toan)|hoa don|chung tu (?:\w+ )?tien|sao ke", r"xac nhan tien|xac nhan thanh toan|hoa don", None, "xac_nhan_tien", 3),
    ("Biên bản giao nhận Giấy chứng nhận", r"(?:giao nhan|ban giao) (?:giay chung nhan|gcn|so)", r"giao nhan giay chung nhan", "giao_nhan_gcn", "giao_nhan_gcn", 5),
    ("Biên bản bàn giao nhà", r"ban giao", r"ban giao(?!.*giay chung nhan)", "ban_giao", "ban_giao", 4),
    ("Đơn đăng ký biến động (sang tên)", r"bien dong|sang ten", r"bien dong|sang ten", "dang_ky_bien_dong", "dang_ky_bien_dong", 5),
    ("Giấy chứng nhận (sổ hồng)", r"so (?:hong|do)\b(?! (?:vi tri|mat bang|can|to chuc))|giay chung nhan|\bgcn\b", r"^(?!.*doanh nghiep).*(?:giay chung nhan|so hong)", None, "gcn", 5),
    ("Bản vẽ, sơ đồ căn", r"ban ve|so do (?:vi tri|mat bang|can)|mat bang", r"ban ve|so do", None, None, 1),
    ("Chứng từ thuế, phí", r"\bthue\b|le phi", r"\bthue\b|le phi", None, None, 5),
]
_BO = set("cho toi minh em anh chi xin lay gui dua mo xem tim kiem can muon file tep giay to tai lieu ban cua khach hang voi nhe a di giup dum ho hay nhung cac cai nao gi co khong la o dau trong ve moi nhat "
          "ho so duoc va hien nay dang con thieu de in ra lai goc nhap xuat da duyet dau roi may bao nhieu tat ca het vua vao len moi quet tao soan lap dien dinh kem chua voi thay toan bo danh sach nam luc truoc cu".split())
TOI_DA, MOI_LOAI = 12, 3


def dep(s):
    for a, b in (("khác hàng", "khách hàng"), ("mô giới", "môi giới"), (r"đặt cọ\b", "đặt cọc"), ("MauUyNhiemChi", "ủy nhiệm chi"), ("mauuynhiemchi", "ủy nhiệm chi")):
        s = re.sub(a, b, s)
    return s


def _ngay(s):
    return dt.date.fromisoformat(s[:10]) if s else None


def _vn(n):
    return f"{n:%d/%m/%Y}" if n else None


def _ten_giay():
    return {k: v["ten"] for k, v in json.loads((cau_hinh.DU_LIEU / "ban_do_o.json").read_text(encoding="utf-8")).items()}


def _the(ten, loai, gd, nguon, ngay, duong_dan, hom_nay, **k):
    du = bool(ngay and ngay > hom_nay)
    return {"ten": ten, "loai": loai, "giai_doan": gd, "nguon": nguon, "nhan_nguon": NGUON[nguon], "ngay": _vn(ngay), "du_kien": du,
            "ghi_ngay": "chưa rõ ngày" if not ngay else f"dự kiến {_vn(ngay)}" if du else _vn(ngay), "duong_dan": str(duong_dan), "duoi": os.path.splitext(str(duong_dan))[1].lower().lstrip("."), **k}


def _goc(ma_kh, hom_nay):
    ra = []
    for r in q._q("SELECT giai_doan, dot, loai_giay, ngay_giay, duong_dan FROM tai_lieu WHERE ma_kh = %s", ma_kh):
        p = r["duong_dan"].split("/")
        ten = re.sub(r"^\d+[-_. ]+", "", os.path.splitext(p[-1])[0]).strip(" ._")
        t = _the(dep(ten), dep(r["loai_giay"] or p[-2]), r["giai_doan"], "goc", _ngay(r["ngay_giay"]), Path(DATASET_DIR) / r["duong_dan"], hom_nay, dot=r["dot"])
        t["tim"] = kd(f"{r['loai_giay'] or ''} | {ten}").replace("_", " ")
        ra.append(t)
    return ra


def _cua_app(ma_kh, hom_nay):
    ten, gd, ra, thay = _ten_giay(), {b[3]: b[5] for b in BI_DANH if b[3]}, [], set()
    for g in dict.fromkeys([Path(dien.RA), cau_hinh.GOC / "ket_qua", XUAT_APP / "giay", XUAT_APP / "nhap"]):
        for f in (g / ma_kh).glob("*.docx") if (g / ma_kh).is_dir() else []:
            m = re.fullmatch(rf"{ma_kh}_(\w+?)_([0-9A-F]{{6}})(_NHAP)?\.docx", f.name)
            if m and f.resolve() not in thay:
                thay.add(f.resolve())
                t = _the(ten.get(m[1], m[1]), ten.get(m[1], m[1]), gd.get(m[1], 1), "nhap" if m[3] else "da_xuat", dt.datetime.fromtimestamp(f.stat().st_mtime).date(), f, hom_nay, ma=m[2], giay=m[1])
                t["du_kien"], t["ghi_ngay"] = False, "tạo " + t["ngay"]
                t["tim"], t["luc"] = kd(t["ten"]), f.stat().st_mtime
                ra.append(t)
    return ra


def _dua_vao(ma_kh, hom_nay):
    from dien_ho_so.gom_du_lieu import ngay_vn
    gd, ra = {b[4]: b[5] for b in BI_DANH if b[4]}, []
    for r in kho.ds("da_duyet", ma_kh):
        t = _the(LOAI.get(r["loai"], LOAI["khac"])[0], r["loai"], gd.get(r["loai"], 0), "dua_vao", ngay_vn(r["ngay_giay"]) if r["ngay_giay"] else None, r["duong_dan"], hom_nay, ma=r["ma"], ten_goc=r["ten"])
        t["tim"] = kd(t["ten"] + " | " + r["ten"])
        ra.append(t)
    return ra


def _moi_truoc(t):
    n = dt.datetime.strptime(t["ngay"], "%d/%m/%Y").toordinal() if t["ngay"] else None
    return (2, 0, 0) if n is None else (1, n, 0) if t["du_kien"] else (0, -n, -t.get("luc", 0))


def hieu_cau(cau):
    cau = unicodedata.normalize("NFC", cau)
    s, loai = re.sub(r"\bkh ?0*\d{1,3}\b", " ", kd(re.sub("thuê", "thuemuon", cau, flags=re.I))), []
    gd = re.search(r"giai doan (?:so )?([1-5])", s)
    dot = re.search(r"\bdot (?:so )?([1-6])\b", s)
    s = re.sub(r"giai doan (?:so )?[1-5]|\bdot (?:so )?[1-6]\b", " ", s)
    nguon = ["nhap"] if re.search(r"ban nhap|\bnhap\b(?! hoc)", s) and not re.search(r"nhap (?:tai lieu|giay|file|vao)|(?:vua|da|moi) nhap", s) else \
        ["da_xuat"] if re.search(r"(?:da|vua|moi) (?:xuat|lap|tao|dien|soan)", s) else ["dua_vao"] if re.search(r"(?:vua|da|moi) (?:nhap|dua|quet|tai len|gui)|dua vao", s) else ["goc"] if re.search(r"ban goc|ho so goc", s) else None
    for i, b in enumerate(BI_DANH):
        if re.search(b[1], s):
            loai.append(i)
            s = re.sub(b[1], " ", s)
    tu = [w for w in re.findall(r"[a-z0-9]+", s) if w not in _BO and len(w) > 1]
    goc = [w for w in re.findall(r"\w+", cau) if kd(w) in tu or kd(w) + "muon" in tu]
    return {"loai": loai, "tu": tu, "giai_doan": int(gd[1]) if gd else None, "dot": dot[1] if dot else None, "nguon": nguon, "goc": goc}


def tat_ca(ma_kh, hom_nay=None):
    hom_nay = hom_nay or cau_hinh.hom_nay()
    return sorted(_dua_vao(ma_kh, hom_nay) + _cua_app(ma_kh, hom_nay) + _goc(ma_kh, hom_nay), key=_moi_truoc)


def tim(ma_kh, cau="", hom_nay=None, bo_ten="", giay=None):
    hom_nay = hom_nay or cau_hinh.hom_nay()
    kh = q._khach(ma_kh)
    h = hieu_cau(cau)
    ten_kh = set(kd(kh["ho_ten"] + " " + bo_ten).split())
    h["tu"] = [w for w in h["tu"] if w not in ten_kh]
    if giay is not None and not h["loai"]:
        h["loai"] = [giay]
    ds = tat_ca(ma_kh, hom_nay)
    if h["giai_doan"]:
        ds = [t for t in ds if t["giai_doan"] == h["giai_doan"]]
    if h["dot"]:
        ds = [t for t in ds if t.get("dot") == h["dot"]]
    if h["nguon"]:
        ds = [t for t in ds if t["nguon"] in h["nguon"]]
    kq = {"ma_kh": ma_kh, "ho_ten": kh["ho_ten"], "tong_quan": False, "khong_thay": [], "nhom": []}

    def gom(ten, gd, x):
        if x:
            kq["nhom"].append({"ten": ten, "giai_doan": gd, "ds": x[:MOI_LOAI], "con": max(0, len(x) - MOI_LOAI)})
    if h["loai"]:
        for i in h["loai"]:
            b = BI_DANH[i]
            x = [t for t in ds if (t.get("giay") == b[3] and b[3] or t["nguon"] == "dua_vao" and t["loai"] == b[4] if t["nguon"] != "goc" else re.search(b[2], t["tim"]))]
            gom(b[0], b[5], x)
            if not x:
                kq["khong_thay"].append(b[0])
    elif h["tu"]:
        x = [t for t in ds if all(re.search(rf"\b{re.escape(w)}", t["tim"]) for w in h["tu"])]
        goi = " ".join(w for w in h["goc"] if {kd(w), kd(w) + "muon"} & set(h["tu"]))
        gom(f"Giấy có chữ “{goi}”", None, x)
        if not x:
            kq["khong_thay"].append(f"Giấy có chữ “{goi}”")
    elif h["nguon"] and h["nguon"] != ["goc"]:
        ten = {"dua_vao": "Tài liệu bạn đưa vào", "da_xuat": "Giấy đã xuất từ app", "nhap": "Bản nháp"}[h["nguon"][0]]
        gom(ten, None, ds)
        if not ds:
            kq["khong_thay"].append(ten)
    else:
        kq["tong_quan"] = True
        for gd in sorted({t["giai_doan"] for t in ds}, key=lambda g: (g == 0, g)):
            x = [t for t in ds if t["giai_doan"] == gd]
            kq["nhom"].append({"ten": GIAI_DOAN[gd], "giai_doan": gd, "ds": x[:MOI_LOAI], "con": max(0, len(x) - MOI_LOAI), "tong": len(x), "da_co": sum(bool(t["ngay"]) and not t["du_kien"] for t in x),
                               "du_kien": sum(t["du_kien"] for t in x), "chua_ro": sum(not t["ngay"] for t in x), "loai": list(dict.fromkeys(t["loai"] if t["nguon"] == "goc" else t["ten"] for t in x if not t["du_kien"]))})
    kq["tong"] = sum(len(n["ds"]) + n["con"] for n in kq["nhom"])
    return kq


def thieu(ma_kh, hom_nay=None):
    from dien_ho_so.de_cu import GIAI_DOAN as GD, TEN_MOC
    hom_nay = hom_nay or cau_hinh.hom_nay()
    td, dk = ho_so_khach(ma_kh, hom_nay)
    tiep = next((m["buoc"] for m in td["moc"] if m["trang_thai"] != "đã xong"), None)
    co = {t.get("giay") or t["loai"] for t in _cua_app(ma_kh, hom_nay) + _dua_vao(ma_kh, hom_nay) if t["nguon"] != "nhap"}
    goc = [t for t in _goc(ma_kh, hom_nay) if t["ngay"] and not t["du_kien"]]
    trong_ho_so = lambda ten, g: any(t["giai_doan"] == g and fuzz.partial_ratio(kd(ten).strip(), t["tim"]) >= 92 for t in goc)
    ra = []
    for m in td["moc"]:
        b = m["buoc"]
        if b in GD:
            ds = _chia(_gan_da_co(_loc([b], dk), ma_kh, hom_nay))["bat_buoc"]
            con = [{"ten": dep(x["ten"]), "giay": x["ma_ban_do"], "dien_duoc": bool(x["ma_ban_do"] and not x["khoa_dien"])} for x in ds if not x["da_co"] and x["ma_ban_do"] not in co and not trong_ho_so(x["ten"], GD[b])]
            if con:
                ra.append({"giai_doan": GD[b], "ten_moc": TEN_MOC[b], "dang_lam": b == tiep, "ds": list({x["ten"]: x for x in con}.values())})
        if b == tiep:
            break
    return ra


def viet(kq, ds_thieu=(), hom_nay=None):
    hom_nay = hom_nay or cau_hinh.hom_nay()
    d = [f"{kq['ma_kh']} – {kq['ho_ten']}"]
    if kq["tong_quan"]:
        d[0] += f": {kq['tong']} giấy, tính tới hôm nay {_vn(hom_nay)}." if kq["tong"] else ": chưa có giấy nào khớp."
        for n in kq["nhom"]:
            so = ", ".join(x for x in (f"đã có {n['da_co']}" if n["da_co"] else "", f"dự kiến {n['du_kien']}" if n["du_kien"] else "", f"chưa rõ ngày {n['chua_ro']}" if n["chua_ro"] else "") if x)
            d.append(f"{n['ten']}: {so}")
            if n["da_co"]:
                d.append("  Gồm: " + "; ".join(n["loai"][:6]) + (f"; và {len(n['loai']) - 6} loại khác" if len(n["loai"]) > 6 else ""))
        if any(n["du_kien"] for n in kq["nhom"]):
            d.append("“Dự kiến” là giấy ghi ngày sau hôm nay nên chưa coi là đã có.")
        if kq["tong"]:
            d.append("Bạn nói tên giấy, tôi đưa đúng file (ví dụ: “phiếu thông tin của " + kq["ma_kh"] + "”).")
    else:
        for n in kq["nhom"]:
            tong = len(n["ds"]) + n["con"]
            d.append(f"{n['ten']}: {tong} bản" + (f", đưa {len(n['ds'])} bản đầu" if n["con"] else ""))
            d += [f"  - {t['ten']} ({t['nhan_nguon'].lower()}, {t['ghi_ngay']})" for t in n["ds"]]
        if any(t["du_kien"] for n in kq["nhom"] for t in n["ds"]):
            d.append("Bản “dự kiến” ghi ngày sau hôm nay, chưa phải giấy đã ký.")
        for x in kq["khong_thay"]:
            d.append(f"{x}: chưa có dữ liệu trong hồ sơ của khách này.")
    for x in ds_thieu:
        d.append(f"Còn thiếu ở mốc {x['ten_moc']}{' (đang làm)' if x['dang_lam'] else ''}: " + "; ".join(y["ten"] + (" (tôi điền được)" if y["dien_duoc"] else "") for y in x["ds"]))
    return "\n".join(d)


def the(kq):
    ds = [t for n in kq["nhom"] for t in n["ds"]] if not kq["tong_quan"] else []
    return [{k: v for k, v in t.items() if k not in ("tim", "luc")} for t in ds[:TOI_DA]]


def _hop_le(duong_dan):
    p = Path(os.path.abspath(str(duong_dan).removeprefix("\\\\?\\")))
    if not any(p.is_relative_to(Path(os.path.abspath(g))) for g in (Path(DATASET_DIR) / "Mock Data", cau_hinh.KHO_TAI_LIEU, dien.RA, cau_hinh.GOC / "ket_qua", XUAT_APP)):
        raise ValueError("File này không nằm trong hồ sơ của dự án")
    if not os.path.isfile(long_path(p)):
        raise FileNotFoundError("Không còn thấy file này trên máy")
    return p


def de_mo(duong_dan):
    p = _hop_le(duong_dan)
    if len(str(p)) < 240 and not p.is_relative_to(Path(os.path.abspath(DATASET_DIR))):
        return str(p)
    g = Path(tempfile.gettempdir()) / "ho_so_bds" / format(abs(hash(str(p))) % 16 ** 8, "08x")
    g.mkdir(parents=True, exist_ok=True)
    f = g / (p.stem[:60].strip(" .") + p.suffix)
    try:
        shutil.copyfile(long_path(p), f)
    except PermissionError:
        pass
    return str(f)


def luu_ban_sao(duong_dan, dich):
    p, dich = _hop_le(duong_dan), Path(dich)
    f = dich / p.name if dich.is_dir() else dich
    goc, i = f, 1
    while os.path.exists(long_path(f)):
        i += 1
        f = goc.with_name(f"{goc.stem} ({i}){goc.suffix}")
    shutil.copyfile(long_path(p), long_path(f))
    return str(f)


if __name__ == "__main__":
    from dien_ho_so.doc_tin_nhan import ma_kh_trong
    c = " ".join(sys.argv[1:])
    for m in sorted(ma_kh_trong(c)):
        k = tim(m, c)
        print(viet(k, thieu(m) if k["tong_quan"] else ()))
