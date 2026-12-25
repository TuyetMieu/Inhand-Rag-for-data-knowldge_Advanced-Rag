import datetime as dt
import re
import unicodedata

from dien_ho_so.doc_tin_nhan import kd
from dien_ho_so.nhap_tai_lieu import doi_chieu
from dien_ho_so.nhap_tai_lieu.api import cho_dien
from tools.sinh_ho_so import tien

from db import truy_van as q

TEN_HD = {"giu_cho": "Phiếu giữ chỗ", "dat_coc": "Hợp đồng đặt cọc", "hdmb": "Hợp đồng mua bán"}
MUC = {
    "vay": r"\bvay\b|ngan hang|khoan no|the chap|giai chap|tin dung",
    "tien": r"(?:da|con|phai|can|chua|se) (?:\w+ ){0,2}(?:nop|tra|no|(?<!hop )dong)\b|con no|cong no|bao nhieu tien|thanh toan|\bdot (?:\d|may|nao)|so tien|(?:nop|tra|dong) tien|(?:coc|giu cho|mua|gia) (?:\w+ ){0,2}bao nhieu|tien (?:coc|giu cho)|nop (?:den|toi) dot|gia tri|\bgia (?:ban|can|mua|bao)|bao nhieu (?:ty|tien)",
    "hop_dong": r"\b(?:da |dat |nop )coc\b|(?:so|ngay ky|ky|gia tri|ma) (?:\w+ ){0,2}(?:hop dong|hdmb|hdc)|hop dong (?:\w+ ){0,3}(?:so|ky|ngay|gia tri|chua|may)|(?:da|chua|khi nao|bao gio) ky|ky (?:\w+ ){0,3}(?:chua|khi nao|ngay nao|hom nao)",
    "tien_do": r"tien do|giai doan|dang (?:o|lam|den|toi)|(?:den|toi) (?:dau|buoc|moc)|\bmoc\b|\bbuoc\b|tinh trang (?:ho so)?|khi nao|bao gio|ban giao|sang ten|nhan (?:nha|so|giay chung nhan|gcn)|vuong|xong chua",
    "can": r"(?:mua|o) can (?:nao|gi)|can (?:nao|gi|ho nao|bao nhieu)|ma can|dien tich|loai can|\btang\b",
    "nhan_than": r"\bcccd\b|can cuoc|so dien thoai|\bsdt\b|dien thoai|dia chi|email|ngay sinh|sinh ngay|nam sinh|\bsinh (?:nam|ngay)|hon nhan|(?:ten )?(?:vo|chong) (?:la|cua|(?:\w+ ){0,3}ten)|uy quyen (?:\w+ ){0,2}ai|ai (?:\w+ ){0,3}uy quyen|doc than|ket hon",
}
NHAN_THAN = [("ngay_sinh", "Ngày sinh", r"sinh"), ("cccd", "Số CCCD", r"cccd|can cuoc"), ("ngay_cap", "Ngày cấp CCCD", r"ngay cap"), ("sdt", "Số điện thoại", r"dien thoai|\bsdt\b"), ("email", "Email", r"email"),
             ("dia_chi", "Địa chỉ thường trú", r"dia chi"), ("dia_chi_lh", "Địa chỉ liên hệ", r"dia chi"), ("cccd_vo_chong", "CCCD vợ/chồng", r"(?:cccd|can cuoc)[^.]*(?:vo|chong)")]


def _n(s):
    return dt.date.fromisoformat(s[:10]) if s and s != q.NA else None


def _vn(s):
    n = _n(s) if isinstance(s, str) else s
    return f"{n:%d/%m/%Y}" if n else "chưa có dữ liệu"


def muc_hoi(cau):
    s = kd(re.sub(r"(?i)\bvậy\b", " ", unicodedata.normalize("NFC", cau)))
    return [m for m, mau in MUC.items() if re.search(mau, s)]


class _Nguon:
    def __init__(self):
        self.ds = []

    def __call__(self, tieu_de, trich, vi_tri):
        n = {"tieu_de": tieu_de, "trich": trich, "vi_tri": str(vi_tri)}
        for x in self.ds:
            if all(x[k] == v for k, v in n.items()):
                return x["ma"]
        self.ds.append({"ma": f"[H{len(self.ds) + 1}]", **n})
        return self.ds[-1]["ma"]


def _tien_do(ma, nay, ng):
    td = q.get_tien_do(ma, nay)
    d, tiep = [], next((m for m in td["moc"] if m["trang_thai"] != "đã xong"), None)
    d.append(f"Đang ở mốc: {tiep['ten_buoc'] if tiep else 'đã hoàn tất mọi mốc'}.")
    for m in td["moc"]:
        tt, dk = _n(m["ngay_thuc_te"]), _n(m["ngay_du_kien"])
        if tt and tt <= nay:
            chu = f"đã xong ngày {_vn(tt)}"
        elif tt or dk:
            n = tt or dk
            chu = f"dự kiến {_vn(n)}" if n > nay else f"đã quá ngày dự kiến {_vn(n)}, chưa có dữ liệu là đã làm"
        else:
            chu = "chưa có dữ liệu ngày"
        d.append(f"  - {m['ten_buoc']}: {chu} {ng('Tiến độ hồ sơ', m['ten_buoc'] + ': ' + chu, m['nguon'])}")
        if m.get("han_nop") and (not tt or tt > nay):
            d.append(f"    Hạn nộp hồ sơ sang tên theo quy tắc của dự án (bàn giao + {q.HAN_NOP_HO_SO_NGAY} ngày): {_vn(m['han_nop'])}, " + (f"còn {m['so_ngay_con_lai']} ngày" if m["so_ngay_con_lai"] >= 0 else f"đã quá {-m['so_ngay_con_lai']} ngày"))
    chot = _n(td["ngay_chot_du_lieu"])
    t = td["tinh_trang_tai_ngay_chot"]
    if nay >= chot and t["ly_do_vuong"]:
        d.append(f"Đang vướng: {t['ly_do_vuong']}. Việc cần làm: {t['viec_can_lam'] or 'chưa có dữ liệu'} {ng('Tình trạng hồ sơ', t['ly_do_vuong'], t['nguon'])}")
    if nay > chot:
        d.append(f"Dữ liệu chỉ ghi tới {_vn(chot)}.")
    return d


def _hop_dong(ma, nay, ng, chi=None):
    d = []
    for h in q.get_hop_dong(ma)["hop_dong"]:
        if chi and h["loai"] not in chi:
            continue
        n = _n(h["ngay_ky"])
        ky = n and n <= nay
        chu = f"{h['so_hieu']}, ký ngày {_vn(n)}, {tien(h['gia_tri'])} đồng" if ky else f"chưa ký; dự kiến ký {_vn(n)}, giá trị dự kiến {tien(h['gia_tri'])} đồng"
        d.append(f"  - {TEN_HD[h['loai']]}: {chu} {ng(TEN_HD[h['loai']], chu, h['nguon'])}")
    return ["Hợp đồng:"] + d


def _tien(ma, nay, ng, cau):
    r = q.get_thanh_toan(ma)
    chot, s = _n(r["ngay_chot_du_lieu"]), kd(cau)
    hd = {h["loai"]: h for h in q.get_hop_dong(ma)["hop_dong"]}
    ky = _n(hd["hdmb"]["ngay_ky"]) if "hdmb" in hd else None
    d = []
    chi = [k for k, mau in (("dat_coc", r"tien (?:dat )?coc|\bcoc\b"), ("giu_cho", r"giu cho")) if re.search(mau, s) and k in hd]
    if chi:
        d += _hop_dong(ma, nay, ng, chi)[1:]
        if not re.search(r"da nop|con (?:phai|no)|\bdot\b", s):
            return ["Tiền theo hợp đồng:"] + d
    m = re.search(r"\bdot (?:so )?(\d)\b", s)
    dots = [x for x in r["dot"] if not m or x["dot"] == int(m[1])]
    if m and not dots:
        return d + [f"Đợt {m[1]}: chưa có dữ liệu."]
    if not m:
        d.append(f"Giá trị hợp đồng mua bán{'' if ky and ky <= nay else ' (dự kiến, chưa ký)'}: {tien(r['gia_tri_hdmb'])} đồng {ng('Hợp đồng mua bán', tien(r['gia_tri_hdmb']) + ' đồng', hd['hdmb']['nguon'] if 'hdmb' in hd else 'hop_dong')}")
    d.append("Các đợt theo lịch thanh toán:" if not m else "Theo lịch thanh toán:")
    for x in dots:
        co = f", {'đã nộp' if x['da_nop'] else 'chưa nộp'} (tính tới {_vn(chot)})" if nay >= chot else ""
        chu = f"{x['ten_dot'] or 'Đợt ' + str(x['dot'])}: {tien(x['so_tien'])} đồng{co}"
        d.append(f"  - {chu} {ng('Lịch thanh toán', chu, x['nguon'])}")
    if nay >= chot:
        d.append(f"Đã nộp {tien(r['tong_da_nop'])} đồng, còn phải nộp {tien(r['con_phai_nop'])} đồng (tính tới {_vn(chot)}).")
    else:
        d.append(f"Đã nộp bao nhiêu tính tới hôm nay {_vn(nay)}: chưa có dữ liệu.")
    d.append("Hạn nộp và ngày trả của từng đợt: chưa có dữ liệu.")
    return d


def _vay(ma, nay, ng):
    r = q.get_khoan_vay(ma)
    if not r["co_vay"]:
        return ["Khoản vay: hồ sơ ghi khách này không vay ngân hàng. " + ng("Khoản vay", "không có khoản vay nào", "danh sách khoản vay trong dữ liệu khách")]
    v = r["khoan_vay"]
    ky = next((_n(h["ngay_ky"]) for h in q.get_hop_dong(ma)["hop_dong"] if h["loai"] == "hdmb"), None)
    tl = v["ty_le_vay"]
    tl = tl * 100 if isinstance(tl, float) and tl <= 1 else tl
    chu = f"{v['ngan_hang']}, {tien(v['so_tien_vay'])} đồng, bằng {tl:g}% giá trị hợp đồng"
    return [f"Khoản vay{'' if ky and ky <= nay else ' (dự kiến, vì hợp đồng mua bán chưa ký)'}: {chu} {ng('Khoản vay', chu, v['nguon'])}", "Ngày giải ngân, dư nợ hiện tại: chưa có dữ liệu."]


def _can(ma, nay, ng):
    c = q.get_hop_dong(ma)["can_ho"]
    if not isinstance(c, dict):
        return ["Căn: chưa có dữ liệu."]
    ten = [("loai_can", ""), ("loai_hinh", ""), ("du_an", "dự án "), ("phan_khu", "phân khu "), ("truc_duong", ""), ("dt_dat_m2", "diện tích đất "), ("dtxd_m2", "diện tích xây dựng "), ("tcbg", "bàn giao ")]
    so = lambda x: f"{x:g}".replace(".", ",")
    chu = ", ".join([c["ma_can"]] + [f"{t}{so(c[k])} m²" if k.endswith("_m2") else f"{t}{c[k]}" for k, t in ten if c.get(k) is not None])
    if c.get("dt_dat_m2") is None and c.get("dtxd_m2") is None:
        chu += ", diện tích chưa có dữ liệu"
    return [f"Căn: {chu} {ng('Căn của khách', chu, c.get('nguon') or 'can_ho')}"]


def _nhan_than(ma, nay, ng, cau):
    k, s, d = q._q("SELECT * FROM khach_hang WHERE ma_kh = %s", ma)[0], kd(cau), []
    hs, dua = doi_chieu.ho_so(ma), cho_dien(ma, None, nay)
    from dien_ho_so.nhap_tai_lieu.api import KHOA_DIEN
    if re.search(r"hon nhan|ket hon|doc than|\b(?:vo|chong)\b", s):
        chu = (k["tinh_trang_hon_nhan"] or "chưa có dữ liệu") + (f", vợ/chồng: {k['ho_ten_vo_chong']}" if k["ho_ten_vo_chong"] else "")
        d.append(f"  - Tình trạng hôn nhân: {chu} {ng('Thông tin khách hàng', chu, k['nguon'])}")
    if "uy quyen" in s:
        chu = k["nguoi_duoc_uy_quyen"] or ("có ủy quyền, chưa có dữ liệu tên người" if k["co_uy_quyen"] else "không ủy quyền cho ai")
        d.append(f"  - Người được ủy quyền: {chu} {ng('Thông tin khách hàng', chu, k['nguon'])}")
    for khoa, nhan, mau in NHAN_THAN:
        if not re.search(mau, s) or khoa == "cccd" and re.search(NHAN_THAN[-1][2], s):
            continue
        x = (dua.get(KHOA_DIEN[khoa]) or [None])[0]
        if x:
            d.append(f"  - {nhan}: {x['gia_tri']} {ng(x['nguon'].split(': ')[0], str(x['gia_tri']), x['nguon'].split(': ', 1)[1])}")
        if khoa in hs and (not x or doi_chieu.khoa_chu(hs[khoa][0]) != doi_chieu.khoa_chu(x["gia_tri"])):
            d.append(f"  - {nhan}{' (hồ sơ cũ ghi khác)' if x else ''}: {hs[khoa][0]} {ng('Giấy tờ trong hồ sơ', hs[khoa][0], f'{hs[khoa][1]} giấy cùng ghi')}")
        elif not x:
            d.append(f"  - {nhan}: chưa có dữ liệu.")
    return ["Thông tin khách:"] + d if d else []


def giao_dich(ma, nay):
    from dien_ho_so import khach_moi
    if khach_moi.la_moi(ma):
        return None
    d = q.get_hop_dong(ma)
    hd = {x["loai"]: x for x in d["hop_dong"]}
    dc, mb = hd.get("dat_coc"), hd.get("hdmb")
    if not mb or not mb["gia_tri"] or not dc or _n(dc["ngay_ky"]) > nay:
        return None
    da_ky = _n(mb["ngay_ky"]) <= nay
    b = d["ben_mua"]
    return {"ma_kh": ma, "ten": [x for x in (d["ho_ten"], b["ho_ten_vo_chong"], b["nguoi_duoc_uy_quyen"]) if x], "gia": mb["gia_tri"], "coc": dc["gia_tri"], "ngay_coc": dc["ngay_ky"][:10],
            "ngay_ky": mb["ngay_ky"][:10] if da_ky else None, "dot": [{"ten": x["ten_dot"], "so_tien": x["so_tien"]} for x in q.get_thanh_toan(ma)["dot"]] if da_ky else []}


def hoi(ma, cau, nay, muc=None):
    ng, muc = _Nguon(), list(muc or muc_hoi(cau))
    kh = q._khach(ma)
    from dien_ho_so import khach_moi
    if khach_moi.la_moi(ma):
        nguon = q._q("SELECT nguon FROM khach_hang WHERE ma_kh = %s", ma)[0]["nguon"]
        co, thieu = khach_moi.tom_tat(ma)
        d = [f"{ma} – {kh['ho_ten']}, khách mới {ng('Thông tin khách hàng', kh['ho_ten'], nguon)}"]
        if set(muc) - {"nhan_than"}:
            d.append("Khách này chưa có căn, hợp đồng, khoản vay hay đợt thanh toán nào trong dữ liệu.")
        d += _nhan_than(ma, nay, ng, cau) if "nhan_than" in muc else ["  - " + x for x in co]
        return "\n".join(d + ([f"Còn thiếu: {', '.join(thieu)}."] if thieu and co is not None else [])), ng.ds
    if "hop_dong" in muc and "tien_do" in muc and re.search(r"\bky\b", kd(cau)):
        muc.remove("tien_do")
    if "nhan_than" in muc and len(muc) > 1 and not re.search(r"tien|dot|vay", kd(cau)):
        muc = ["nhan_than"]
    d = [f"{ma} – {kh['ho_ten']}, tính tới hôm nay {_vn(nay)}"]
    for m in muc or ["can", "tien_do", "hop_dong"]:
        d += {"tien_do": lambda: _tien_do(ma, nay, ng), "hop_dong": lambda: _hop_dong(ma, nay, ng), "tien": lambda: _tien(ma, nay, ng, cau), "vay": lambda: _vay(ma, nay, ng), "can": lambda: _can(ma, nay, ng),
              "nhan_than": lambda: _nhan_than(ma, nay, ng, cau)}[m]()
    return "\n".join(d), ng.ds


def sap_den_han(cau, nay):
    m = re.search(r"(\d{1,3}) (ngay|tuan|thang)", kd(cau))
    so = int(m[1]) * {"ngay": 1, "tuan": 7, "thang": 30}[m[2]] if m else 7 if re.search(r"tuan (?:nay|toi|sau)", kd(cau)) else 30
    r, ng = q.ds_sap_den_han(so, nay), _Nguon()
    d = [f"Từ hôm nay {_vn(nay)} tới {_vn(r['den_ngay'])}:"]
    for x in r["moc_sap_toi"][:15]:
        chu = f"{x['ma_kh']} – {x['ho_ten']}: {x['ten_buoc']}, dự kiến {_vn(x['ngay'])}"
        d.append(f"  - {chu} {ng('Mốc sắp tới', chu, x['nguon'])}")
    if len(r["moc_sap_toi"]) > 15:
        d.append(f"  và {len(r['moc_sap_toi']) - 15} mốc khác")
    if not r["moc_sap_toi"]:
        d.append("  Không có mốc nào.")
    if r["han_nop_ho_so_sang_ten"]:
        d.append("Hạn nộp hồ sơ sang tên:")
        for x in r["han_nop_ho_so_sang_ten"][:10]:
            chu = f"{x['ma_kh']} – {x['ho_ten']}: hạn {_vn(x['han_nop'])}" + (f", đã quá {-x['so_ngay_con_lai']} ngày" if x["qua_han"] else f", còn {x['so_ngay_con_lai']} ngày")
            d.append(f"  - {chu} {ng('Hạn nộp hồ sơ', chu, x['nguon'])}")
    d.append("Hạn thanh toán từng đợt: chưa có dữ liệu.")
    return "\n".join(d), ng.ds
