import datetime as dt
import re
import unicodedata

TOI_DA_CAU, TOI_DA_CAN = 300, 60
NGAT = "-"
_HOI = r"\?|\b(?:gi|nao|sao|khong|chua|bao nhieu|duoc khong|co duoc)\s*$|\b(?:the nao|tai sao|vi sao|co phai|co bi|co can|co nen|bao nhieu)\b"
_GIA_DINH = r"(?<!\w)(?:nếu|lỡ|nhỡ|giả sử|giả dụ|trong trường hợp)(?!\w)"
_CHE = r"\b(?:khong|chang|dung|thoi|chua) (?:\w+ ){0,2}(?:thich|ung|mua|lay|chon|hop)\b|\bche\b|\bbo (?:can|nha)\b"
_TIM = r"\b(?:tim|kiem|loc|so sanh)\b"
_BO_CHU = set("nha can ho khu vuc quan huyen gan o tai so m2 tang ban gia cho thue va cua mot cac tin rao lo manh dat ha noi".split())
_CHUNG = {"mat pho", "phan lo", "chung cu", "biet thu", "toa nha", "mat ngo", "lien ke", "mat tien", "mat duong"}
_CHOT = r"\bchot\b|\bthong nhat\b|\bthoa thuan\b"


def kd(s):
    s = unicodedata.normalize("NFD", str(s).lower().replace("đ", "d").replace("²", "2"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _cap(chu):
    from du_lieu_dat.nap_du_lieu import QUAN
    quan, ra = {kd(q) for q in QUAN}, set()
    for doan in re.split(r"[–—,;:()/|.]|\s-\s", kd(chu)):
        for q in quan:
            doan = re.sub(rf"\b{q}\b", " | ", doan)
        for khuc in doan.split("|"):
            tu = re.findall(r"[a-z0-9]+", khuc)
            ra |= {f"{a} {b}" for a, b in zip(tu, tu[1:]) if f"{a} {b}" in _CHUNG or a not in _BO_CHU and b not in _BO_CHU}
    return ra


def gia_chot(p, ma=None):
    from luat_rag.tinh_thue import doc_gia
    ra, dang = None, None
    for c in _tu_ngat(p):
        if len(c["can"]) > 1:
            dang = None
            continue
        dang = c["can"][0] if c["can"] else dang
        if c.get("mo") or dang not in (None, ma) or not la_chot(c["tin"]):
            continue
        ra = doc_gia(c["tin"]) or ra
    return ra


def la_chot(tin):
    s = kd(tin)
    return not (re.search(_HOI, s) or re.search(_TIM, s) or re.search(_GIA_DINH, unicodedata.normalize("NFC", tin).lower()))


def _so(b, k):
    try:
        return float(b.get(k) or 0)
    except (TypeError, ValueError):
        return 0.0


def tim_can(tin, ds, tra_loi=False):
    s, ds = kd(tin), [b for b in ds if b.get("ma_bds")]
    ma = [f"{a.upper()}-{int(n):0{3 if a == 'hn' else 2}d}" for a, n in re.findall(r"\b(hn|vsc)[- ]?0*(\d{1,3})\b", s)]
    if ma:
        return list(dict.fromkeys(ma))
    thu = {"dau tien": 1, "dau": 1, "nhat": 1, "mot": 1, "hai": 2, "ba": 3, "tu": 4, "bon": 4, "nam": 5}
    x = re.search(r"\b(?:can|nha|lo|manh|tin) (?:so |thu )?(\d{1,2}|dau tien|dau|nhat|hai|ba|tu|bon|nam)\b(?! ?(?:ty|ti|tr|m2|met|ngu|tang|phong|[.,]\d))", s)
    if not x and tra_loi:
        x = re.fullmatch(r"\W*(?:so |thu |cai |la )*(\d{1,2}|dau tien|dau|nhat|mot|hai|ba|tu|bon|nam)(?: (?:nhe|a|di|em))*\W*", s)
    if x:
        i = thu.get(x[1]) or int(x[1])
        return [ds[i - 1]["ma_bds"]] if 0 < i <= len(ds) else []
    co, ngan = " ".join(re.findall(r"[a-z0-9]+", s)), tra_loi or len(s.split()) <= 6
    m2 = [float(v.replace(",", ".")) for v in re.findall(r"(\d+(?:[.,]\d+)?) ?(?:m2|met vuong|met)\b", s)]
    ty = [float(v.replace(",", ".")) * 1e9 for v in re.findall(r"(\d+(?:[.,]\d+)?) ?(?:ty|ti)\b", s)]
    diem = {}
    for b in ds:
        cap = _cap(f"{b.get('tieu_de') or ''} | {b.get('dia_chi') or ''}")
        d = sum(0.5 if c in _CHUNG else 1 for c in cap if re.search(rf"\b{c}\b", co))
        phu = any(abs(v - _so(b, "dien_tich_m2")) < 0.6 for v in m2) + any(abs(v - _so(b, "gia_vnd")) < 5e7 for v in ty)
        if d >= 1 or ngan and (d or phu and (tra_loi or re.search(r"\b(?:can|nha|lo|manh)\b", s))):
            diem[b["ma_bds"]] = d + phu
    cao = max(diem.values(), default=0)
    return [m for m, d in diem.items() if d == cao]


def khop_ten(s, b):
    co = " ".join(re.findall(r"[a-z0-9]+", kd(s)))
    return any(c not in _CHUNG and re.search(rf"\b{c}\b", co) for c in _cap(f"{b.get('tieu_de') or ''} | {b.get('dia_chi') or ''}"))


def _xem(p):
    for b in [*(p["phieu"].get("bds") or []), *([p["can"]] if p["can"] else [])]:
        if b.get("ma_bds"):
            p["da_xem"].pop(b["ma_bds"], None)
            p["da_xem"][b["ma_bds"]] = b
    while len(p["da_xem"]) > TOI_DA_CAN:
        p["da_xem"].pop(next(iter(p["da_xem"])))


def _nhac(p, tin):
    if re.search(_TIM, kd(tin)) and not re.search(r"\b(?:hn|vsc)[- ]?\d", kd(tin)):
        return []
    return tim_can(tin, p["phieu"].get("bds") or []) or tim_can(tin, list(p["da_xem"].values()))


def ghi(p, tin, ngay):
    _xem(p)
    p["cau"] = [*p["cau"], {"tin": str(tin), "ngay": ngay, "can": _nhac(p, tin), "kh": p["phieu"].get("ma_kh"), "mo": True}][-TOI_DA_CAU:]


def ngat(p):
    if p["cau"]:
        p["cau"][-1]["can"] = [NGAT]


def khep(p):
    _xem(p)
    for c in p["cau"]:
        if c.pop("mo", None):
            c["kh"] = p["phieu"].get("ma_kh") or c["kh"]
            c["can"] = c["can"] or ([p["can"]["ma_bds"]] if p["can"] else [])


def dung_lai(p, cau, ngay):
    for tin in cau:
        ghi(p, tin, ngay)
        p["cau"][-1].pop("mo")
        if re.search(_CHE, kd(tin)) and re.search(r"\b(?:tim|xem|doi)\b", kd(tin)):
            ngat(p)
    if p["can"] and p["cau"] and not any(p["can"]["ma_bds"] in c["can"] for c in p["cau"]):
        p["cau"][-1]["can"] = [p["can"]["ma_bds"]]


def _tu_ngat(p):
    i = max((i for i, c in enumerate(p["cau"]) if c["can"] == [NGAT]), default=-1)
    kh = p["phieu"].get("ma_kh")
    return [c for c in p["cau"][i + 1:] if not c["kh"] or not kh or c["kh"] == kh]


def can_dang_noi(p):
    if p["can"]:
        return [p["can"]["ma_bds"]]
    ra, bo = [], set()
    for c in reversed(_tu_ngat(p)):
        s = kd(c["tin"])
        if re.search(_CHE, s) and not re.search(_HOI, s):
            bo |= set(c["can"])
            continue
        moi = [m for m in c["can"] if m not in bo]
        if len(moi) == 1 and not re.search(_HOI, s) and re.search(r"\b(?:ung|chot|chon|lay|mua|coc|thich)\b", s):
            return moi if not ra or ra == moi else list(dict.fromkeys([*ra, *moi]))
        ra += [m for m in moi if m not in ra]
    return ra


def lay_can(p, ma):
    return p["da_xem"].get(ma) or next((b for b in p["phieu"].get("bds") or [] if b.get("ma_bds") == ma), None) or {"ma_bds": ma}


def thong_tin(p, ma_can):
    from dien_ho_so.mua_lai import doc
    ra, hoi, dang = {}, [], None
    for c in _tu_ngat(p):
        if len(c["can"]) > 1:
            dang = None
            continue
        dang = c["can"][0] if c["can"] else dang
        if c.get("mo") or dang not in (None, ma_can):
            continue
        s = kd(c["tin"])
        chua_chot = bool(re.search(_HOI, s) or re.search(_GIA_DINH, unicodedata.normalize("NFC", c["tin"]).lower()))
        try:
            d, h = doc(c["tin"], dt.date.fromisoformat(c["ngay"]))
        except ValueError:
            continue
        if chua_chot:
            d = {k: v for k, v in d.items() if k.startswith(("ban.", "ban2.", "gcn."))}
        if not dang and not re.search(_CHOT, s):
            d.pop("hd.gia", None)
        hoi = [x for x in hoi if x not in h] + h
        ra.update({k: (v, c["tin"]) for k, v in d.items()})
    return ra, hoi
