import datetime as dt
import importlib
import re
import threading
from concurrent.futures import ThreadPoolExecutor
import unicodedata

from tro_ly_chung import so_nho
from tro_ly_chung.goi_api import LoiModel, chat
from tro_ly_chung.hop_dong import ket_qua, kiem

THU_TU = ("dat", "luat", "ho_so")
TEN = {"dat": "Bất động sản", "luat": "Pháp luật", "ho_so": "Hồ sơ khách hàng"}
KHACH, GIAI_DOAN = "Khách hàng", "Giai đoạn và văn bản"
NOI_NAP = {"dat": "du_lieu_dat.tro_ly", "luat": "luat_rag.tro_ly", "ho_so": "dien_ho_so.tro_ly_ho_so"}

DAU_HIEU = {
    "dat": r"\b(?:hn|vsc)[- ]?\d{1,3}\b|\b(?:tim|mua|thue|xem|co) (?:\w+ ){0,3}(?:nha|dat|can ho|chung cu|biet thu|can nao|lo dat)\b|\bbat dong san\b|\btin rao\b|\bvinhomes\b|smart city|(?<!co )(?<!bi )(?<!so )\bmat tien\b"
           r"|\b(?:nha|dat|can ho|chung cu|biet thu|ccmn|toa nha) (?:\w+ ){0,6}(?:o|tai|gan|quan|khu|pho|duong) \w+"
           r"|\b(?:duoi|tren|tam|khoang) \d+(?:[.,]\d+)? ?(?:ty|ti)\b|\bdon gia\b",
    "luat": r"\bluat\b|\bdieu \d+|\bkhoan \d+|\bnghi dinh\b|\bthong tu\b|\bnghi quyet\b|phap ly|quy dinh|\bvi bang\b|dung luat|trai luat|\bduoc phep\b|\bthue (?:tncn|thu nhap|truoc ba)|\bcong chung\b",
    "ho_so": r"\bkh ?0*\d{1,3}\b|\bho so\b|\bgiay to\b|\bgiay gi\b|\bphieu\b|\bphu luc\b|\bbien ban\b|\bthoa thuan\b|\b(?:lap|dien|soan|lam) (?:\w+ ){0,3}(?:giay|hop dong|hdmb|don)\b|\bkhach moi\b|\bocr\b|\btai lieu\b|\bquet\b|\bcccd\b|\btl ?\d+\b|\bcho duyet\b|\bdinh kem\b",
}
BUOC = {"tim_nha": "Tìm nhà", "xem_nha": "Xem nhà", "chon_can": "Đặt cọc", "dat_coc": "Đặt cọc", "ky_hd": "Ký hợp đồng", "thanh_toan": "Thanh toán", "nhan_nha": "Nhận nhà, sang tên"}
_THU_TU_BUOC = list(BUOC)
MAU_BUOC = (
    ("nhan_nha", r"\b(?:nhan|ban giao|giao) nha\b|\bsang ten\b(?! (?:ngay|trong ngay|nhanh|hop dong|lien))|\bdang ky bien dong\b|\bnhan so\b"),
    ("thanh_toan", r"\b(?:thanh toan|tra|dong|nop|chuyen) (?:not |du |tien |phan |so )*(?:con lai|dot \w+|tien nha|het tien)\b"),
    ("ky_hd", r"\bky (?:\w+ ){0,2}(?:hop dong|hdmb|mua ban|cong chung)\b(?! (?:dat )?coc| thue| moi gioi| uy quyen)|\b(?:di|ra|hen|toi|den) (?:\w+ ){0,2}cong chung\b"),
    ("dat_coc", r"\b(?:dat|chuyen|giao|dua|nop|xuong) (?:tien )?coc\b|\bxuong tien\b|\bcoc (?:truoc |luon |lien )*\d|\bcoc (?:luon|lien|ngay|can|nha)\b"),
    ("chon_can", r"\b(?:ung|chot|quyet|thich) (?:\w+ ){0,3}(?:can|nha|lo|manh|(?:hn|vsc)[- ]?\d+)\b|\b(?:lay|chon|mua) (?:luon )?(?:can|nha|lo|manh) (?:so |thu |nay|do|dau|(?:hn|vsc)[- ]?\d)|\b(?:lay|chon|mua) (?:hn|vsc)[- ]?\d+|^(?:ok |oke |vay )?chot\b"),
)
MAU_VONG = (
    ("nhan_nha", r"\b(?:giao|dua|nhan|cam|lay|trao) (?:\w+ ){0,2}chia\b(?! se)|\b(?:don|chuyen) (?:do |nha )?(?:vao|den|ve|qua|sang) (?:o|nha|can|do)\b|\bvao o\b|\bve nha moi\b|\b(?:nop|gui) (?:ho so|giay to) (?:\w+ ){0,3}dang ky dat dai\b|\b(?:cam|lay|co|ra) so (?:do |hong )?(?:moi|roi)\b|\bnhan ban giao\b"),
    ("thanh_toan", r"\b(?:thanh toan|tra|dong|nop|chuyen) (?:\w+ ){0,2}(?:not|xong|het|du)\b(?: (?:so |phan |khoan )?tien)?|\bdot cuoi\b|\b(?:phan|so|khoan) (?:tien )?con lai\b|\bgiai ngan\b|\btat toan\b|\b(?:den|toi) (?:han|dot|ky) (?:\w+ ){0,2}(?:tra|dong|nop|thanh toan)\b"),
    ("ky_hd", r"\b(?:phong|van phong) cong chung\b|\bcong chung vien\b|\b(?:hen|lich|ngay|di|ra|len|chuan bi|sap|toi) (?:\w+ ){0,2}ky\b(?! (?:gui|thay|ho|nang|ten thay|tra|dong|nop))|\bhop dong chinh thuc\b|\bky chinh thuc\b"),
    ("dat_coc", r"\b(?:dua|giao|chuyen|ung|dat|gui|tra|dong)(?: \w+){0,2} truoc (?:\w+ ){0,3}\d[\d.,]* ?(?:tr|trieu|ty|ti|cu|k)\b|\b(?:dua|giao|chuyen|ung|dat|gui)(?: \w+){0,2} \d[\d.,]* ?(?:tr|trieu|ty|ti|cu)(?: \w+){0,2} truoc\b|\blam tin\b|\bgiu (?:lai )?(?:can|nha|lo|manh)\b|(?<!phieu )(?<!thuan )(?<!giay )(?<!dong )\bgiu cho\b|\bdat cho\b|\bgiu (?:khach|cho chac)\b|\bxuong tien\b"),
    ("chon_can", r"\bgat dau\b|\b(?:thay|xem)(?: \w+){0,4} (?:on|ung|hop|ung y|hop y|thich)\b|\bung (?:roi|lam|qua|bung|y)\b|\b(?:hop|dung) y (?:roi|khach|lam)\b|\bdong y (?:mua|(?:lay )?(?:can|nha|lo) (?:nay|do))\b|\b(?:muon|se|quyet dinh) mua (?:can|nha|lo|manh)? ?(?:nay|do|luon)\b|\bme (?:can|nha)\b"),
    ("xem_nha", r"\b(?:dan|dua|moi (?=khach|anh|chi|co|chu|ho|ong|ba)) ?(?:\w+ ){0,4}(?:di|den|qua|toi|sang)? ?xem\b|\bhen (?:\w+ ){0,5}xem\b|\blich xem (?:nha|can)\b|(?<!muon )(?<!can )\b(?:di|qua|den|toi|sang) xem (?:\w+ ){0,2}(?:nha|can|dat|lo|thuc te|hn|vsc)\b|\bxem nha (?:truc tiep|thuc te|tan noi)\b"),
)
PHAN_VAN = r"\b(?:phan van|can nhac|suy nghi|nghi them|chua quyet|luong lu|chua chac|tinh lai|(?<!khong )(?<!khoi )(?<!can )(?<!phai )xem them)\b"
CHE = r"\bche\b|\b(?:re|nho|to|rong|lon|gan|cao|thap|it|nhieu) (?:tien |tang )?hon\b|\b(?:can|nha) khac\b"
DA_MUA = r"\bda (?:\w+ )?mua (?:duoc |xong )?(?:\d+ |mot )?(?:can|nha|lo|manh|chung cu|dat)\b|\bvua mua (?:duoc |xong )?(?:\d+ |mot )?(?:can|nha|lo|manh|chung cu|dat)\b"
GIA_DINH = r"(?<!\w)(?:nếu(?! (?:\w+ ){0,2}muốn)|lỡ|nhỡ|giả sử|giả dụ|trong trường hợp)(?!\w)"
_CHUA = r"\b(?:khong|chua|dung|khoi|chang|ko) (?:\w+ ){0,3}$"
TIEP = r"\b(?:lam|can lam|phai lam) gi (?:tiep|nua|bay gio|tiep theo)\b|\b(?:buoc|giai doan) (?:tiep(?: theo)?|sau|ke)\b|\b(?:tiep theo|gio|bay gio)(?: thi)? (?:\w+ )?(?:lam|can|phai) (?:\w+ )?(?:gi|sao|the nao)\b|\blam gi tiep\b"
KHACH_MOI = r"\bkhach (?:hang )?(?:nay )?(?:la )?moi\b(?! (?:gui|dua|nop|chuyen|nhan|ky|coc|quet|bao|goi|xem))|\b(?:them|tao|luu|nhap|dang ky)(?: \w+){0,2} khach(?: hang)?\b(?! kh ?\d)"
HOI = r"\?|\b(?:gi|nao|sao|khong|chua|bao nhieu|may|ai|dau|duoc khong|co duoc)\s*$|\b(?:the nao|tai sao|vi sao|nhu nao|ra sao|lam sao|co duoc|co phai|co bi|co can|co nen|rui ro gi|la gi|bao nhieu|co sao)\b"
XA_GIAO = r"(?:(?:da|vang|ok|oke|okay|u|uh|cam on|cam on ban|cam on em|thanks|thank you|tks|tot|hay qua|duoc roi|the thoi|tam biet|em|ban|nhe|nha|nhieu|a|bye)[ ,.!]*)+"
XIN_CHAO = r"(?:(?:xin )?chao|hello|hi|alo)(?: (?:ban|em|anh|chi|a))*[ .!]*"
BO_CAN = r"\b(?:khong|thoi|chang|dung) (?:\w+ ){0,2}(?:mua|lay|chon|thich|ung) (?:\w+ ){0,3}(?:nua|do|nay|kia)\b|\b(?:tim|xem|doi)(?: \w+){0,2} can khac\b"
TIM = r"\b(?:tim|kiem|loc|xem|so sanh|gia|duoi|tren|tam|khoang|can mua|muon mua|can ban|thue|phong ngu|ngu|\d+(?:[.,]\d+)? ?(?:ty|tr|trieu|m2)|(?:hn|vsc)[- ]?\d+)\b"
TIM_TRONG = r"(?:nha|can ho|chung cu|dat|biet thu)(?! (?:nay|do|kia|ay|cua|dang|bi)\b) (?:(?!cua\b|bi\b|dang\b|chua\b)\w+ ){0,5}(?:o|tai|duoi|tam|khoang|quan) \w+"
CHI_CAN = r"\b(?:can|nha|lo|manh|tin) (?:so |thu )?(?:\d{1,2}|dau tien|dau|hai|ba|tu|bon|nam)\b(?! (?:ty|tr|m2|ngu|tang|phong))|\b(?:can|nha|lo|manh) (?:nay|do|kia|ay)\b"
HOI_GIAY = r"\bgiay (?:to )?(?:gi|nao)\b|\b(?:can|chuan bi|mang) (?:\w+ ){0,2}gi\b|\bthu tuc\b"
SOAN = r"(?:(?:ok|oke|uh|u|duoc|dong y|vay|the)[ ,]*)*(?:soan|lam|dien|lap)(?: (?:luon|di|giup|cho toi|cho minh|toi|ho|het|ca|tat ca|(?:cac |nhung |hai |2 |3 |ba |may |mot |1 )?(?:giay|van ban|file|mau|phieu)(?: word)?(?: (?:do|nay|tren|kia))?|nhe|nha|a))*[ .!]*|(?:ok|oke|dong y|duoc|co)(?: (?:nhe|di|em|ban))?[ .!]*"
CHI_HOI = r"\b(?:ngay (?:ky|nhan|ban|coc|dat|nop|tra)|lich|tien do|thong tin|xem|liet ke|tim|lay|gui|dua|mo|in|tai|thong bao|phieu|phu luc|bien ban|bien lai|uy nhiem|giay|file|ho so|soan|lap|dien|viet|bao nhieu|con thieu)\b"
MO_LAI = r"\b(?:mo lai|sua tiep|lam tiep|soan tiep)\b(?=.*\b(?:giay|hop dong|phieu|bien ban|ban nhap|don|phu luc|thoa thuan|thong bao|xac nhan)\b)"
DU_AN = r"\b(?:can|nha|mua|dat|lo)(?: \w+){0,2} du an\b|\b(?:mua|dat coc)(?: \w+){0,3} (?:cua|tu|voi) chu dau tu\b"


def kd(s):
    s = unicodedata.normalize("NFD", str(s).lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def theo_tu_khoa(tin):
    s = kd(tin)
    return [t for t in THU_TU if re.search(DAU_HIEU[t], s)]


def _ke(tin):
    from dien_ho_so.khach_moi import la_ke
    return la_ke(tin)


def ho_so_chinh(phan):
    ds = [r for r in phan if r["tro_ly"] == "ho_so"]
    return next((r for r in reversed(ds) if "phieu_soan" in r["them"] or r["tep"]), ds[-1] if ds else None)


def _bang_dau_hieu():
    from luat_rag.dau_hieu import TA
    return TA


def chon(tin, truoc=None, goi=chat, model=None, them=None, hoi_truoc=()):
    from tro_ly_chung.chia_cau import tach
    d = tach(tin, truoc, goi, model, hoi_truoc, ky=bool(them and them.pop("ky", False)), dang=(them or {}).pop("dang", ""))
    if them is not None:
        them.update(buoc=d["buoc"], buoc_ro=d.get("buoc_ro"), tinh_huong=d.get("tinh_huong") or {}, dau_hieu=d["dau_hieu"], can_nha={t for t, _, can in d["viec"] if can})
    return [(t, c) for t, c, _ in d["viec"]], d["cach"]


def trich_buoc(tin, buoc):
    goc = unicodedata.normalize("NFC", tin)
    s = kd(goc)
    m = next((m for bang in (MAU_BUOC, MAU_VONG) for k, mau in bang if k == buoc and (m := re.search(mau, s))), None)
    return goc[m.start():m.end()].strip() if m and len(s) == len(goc) else ""


def doc_buoc(tin, cu=None):
    s = kd(tin).strip()
    if cu and re.fullmatch(r"(?:(?:ok|vay|the|roi|em oi) ?,? ?)*(?:" + TIEP + r")(?: (?:la gi|di|em|a|nhi|the|vay))*[ ?.!]*", s):
        return _THU_TU_BUOC[min(_THU_TU_BUOC.index(cu) + 1, len(_THU_TU_BUOC) - 1)]
    if re.search(PHAN_VAN, s) and not re.search(TIEP, s):
        return None
    if re.search(r"\b(?:khong|chua|(?<!vua )(?<!that )dung(?! y)|khoi|chang) (?:\w+ ){0,2}(?:mua|coc|ky|chot|ung|thich)\b|\bla gi\b|\bquy dinh\b|\bdieu \d", s):
        return None
    b = next((k for k, m in MAU_BUOC if re.search(m, s)), None)
    if not b and not re.search(r"(?<!khong phai )(?<!khong can )(?<!khoi )\b(?:tim|loc|thue nha|cho thue)\b", s):
        b = next((k for k, m in MAU_VONG if (x := re.search(m, s)) and not re.search(_CHUA, s[:x.start()]) and not (k == "chon_can" and re.search(HOI, s)) and not (k == "xem_nha" and re.search(r"\d ?(?:ty|ti|tr|trieu)\b", s))), None)
    if re.search(TIEP, s) and (cu or b):
        i = _THU_TU_BUOC.index(b or cu)
        return b if b and b != "chon_can" else _THU_TU_BUOC[min(i + 1, len(_THU_TU_BUOC) - 1)]
    return b


def ghep(phan):
    return phan[0]["tra_loi"] if len(phan) == 1 else "\n\n".join("\n".join(x for x in (r["them"].get("tieu_de") or TEN[r["tro_ly"]], r["them"].get("noi"), r["tra_loi"]) if x) for r in phan)


def noi_tiep(phan, p, cho_dat=()):
    ds = [b["ma_bds"] for b in p["phieu"].get("bds") or [] if b.get("ma_bds")]
    can = f"căn {p['can']['ma_bds']}" if p["can"] else f"căn {ds[0]}" if len(ds) == 1 else "các căn vừa tìm" if ds else None
    co = []
    for i, r in enumerate(phan):
        t, chu = r["tro_ly"], None
        if r["them"].get("tieu_de") in (KHACH, GIAI_DOAN) or t == "dat" and set(co) == {"ho_so"}:
            co.append(t)
            continue
        if i and r["trang_thai"] in ("ok", "thieu_thong_tin"):
            dau_hieu = r["them"].get("cach") == "dấu hiệu"
            if t == "luat" and dau_hieu:
                chu = f"Với {can} ở trên, có điểm pháp lý cần để ý:" if "dat" in co and can else "Kèm theo đó, có điểm pháp lý cần để ý:"
            elif t == "luat":
                chu = f"Từ thông tin {can} ở trên, về mặt pháp luật:" if "dat" in co and can and "luat" in cho_dat else "Còn về câu hỏi pháp luật:"
            elif t == "dat":
                chu = "Lưu ý điểm pháp lý ở trên, còn đây là thông tin nhà đất:" if "luat" in co else "Tiếp theo là phần nhà đất:"
            elif p["buoc"] not in (None, "tim_nha") and r["them"].get("viec") in (None, "soan"):
                chu = ("Khi đã nắm các điểm pháp lý trên, " if "luat" in co else "Từ thông tin trên, ") + f"giấy tờ cho bước {BUOC[p['buoc']].lower()}" + (f" của {can}" if p["can"] else "") + ":"
            else:
                chu = "Cuối cùng là phần hồ sơ:" if i == len(phan) - 1 else "Về phần hồ sơ:"
        if chu:
            r["them"]["noi"] = chu
        co.append(t)
    return phan


def gop_dat(ds):
    if len(ds) == 1:
        return ds[0]
    chu, nguon, bds, cb, n = [], [], [], [], 0
    for i, r in enumerate(ds, 1):
        doi = lambda c, n=n: re.sub(r"\[B(\d+)\]", lambda x: f"[B{int(x[1]) + n}]", c)
        tl = re.sub(r"(?m)^(\d+)\. (?=\[B)", lambda x, n=n: f"{int(x[1]) + n}. ", r["tra_loi"]) if n else r["tra_loi"]
        chu.append(f"Yêu cầu {i}: {r['them'].get('cau', '')}\n{doi(tl)}".strip())
        nguon += [{**x, "ma": doi(x["ma"])} for x in r["nguon"]]
        bds += [b for b in r["phieu"].get("bds") or [] if b.get("ma_bds") not in [y.get("ma_bds") for y in bds]]
        cb += r["canh_bao"]
        n = max([n, *(int(x[1]) for y in r["nguon"] if (x := re.match(r"\[B(\d+)\]", doi(y["ma"]))))])
    tt = next((t for t in ("ok", "thieu_thong_tin", "khong_co") if any(r["trang_thai"] == t for r in ds)), "loi")
    return ket_qua("dat", "\n\n".join(chu), tt, nguon, dict.fromkeys(cb), {"bds": bds} if bds else {}, [x for r in ds for x in r["tep"]],
                   {"model_dung": list(dict.fromkeys(m for r in ds for m in r["them"].get("model_dung") or []))})


def phien_moi():
    return {"phieu": {}, "truoc": None, "cho_duyet": False, "cho_khach": False, "buoc": None, "can": None, "da_nhac": set(), "da_de_cu": set(), "ton": {}, "du_an": False, "nhap": None, "da_luu": set(), "hoi": [], "so_nhap": {}, "ghi_buoc": False, "tinh_huong": {}, "hoi_buoc": None,
            "mau_cho": None, "tin_buoc": [], "cau": [], "da_xem": {}, "hoi_can": None, "thue": {}, "gia_moi": False}


class DieuPhoi:
    def __init__(self, tro_ly=None, goi=chat, soi=None, luu=False):
        self.luu = luu
        self._tl, self.goi, self.phien, self._khoa = dict(tro_ly or {}), goi, {}, threading.Lock()
        self._that, self.soi = not tro_ly, soi is not False

    def _ham(self, t):
        with self._khoa:
            if t not in self._tl:
                self._tl[t] = getattr(importlib.import_module(NOI_NAP["ho_so" if t == "de_cu" else t]), "de_cu_buoc" if t == "de_cu" else "tra_loi")
            return self._tl[t]

    def moi(self, phien):
        self.phien.pop(phien, None)

    def xuat_phien(self, phien):
        p = self.phien.get(phien) or phien_moi()
        return {**self._xuat_nhap(p, phien), **{k: p[k] for k in ("phieu", "truoc", "buoc", "can", "ton", "du_an", "hoi", "tinh_huong", "mau_cho", "tin_buoc", "cau", "da_xem", "hoi_can", "thue", "gia_moi")}, **{k: [list(x) for x in p[k]] for k in ("da_nhac", "da_de_cu", "da_luu")}}

    def _xuat_nhap(self, p, phien):
        if not self._that:
            return {}
        from dien_ho_so import tro_ly_ho_so
        giay = tro_ly_ho_so.xuat_phien(phien) if p["cho_duyet"] else None
        return {"nhap_giay": giay and {**giay, "khoa_buoc": list(p["nhap"]) if isinstance(p["nhap"], tuple) else p["nhap"], "so_nhap": next(([list(p["so_nhap"]), c] for _, c in p["so_nhap"].values()), None), "vua_sua": bool(p.get("vua_sua")), "hoi_sua": bool(p.get("hoi_sua"))}}

    def _nap_nhap(self, phien, n):
        from dien_ho_so import tro_ly_ho_so
        giay, _ = tro_ly_ho_so.nap_phien(phien, n)
        p = self.phien[phien]
        p["cho_duyet"] = bool(giay)
        if giay:
            ma, can = n.get("so_nhap") or ((), None)
            p.update(nhap=tuple(n["khoa_buoc"]) if isinstance(n.get("khoa_buoc"), list) else n.get("khoa_buoc"), so_nhap={x["id"]: (x, can) for x in giay if x["id"] in ma}, vua_sua=n.get("vua_sua"), hoi_sua=n.get("hoi_sua"))

    def ban_nhap(self, phien):
        if not self._that or not (self.phien.get(phien) or {}).get("cho_duyet"):
            return [], None
        from dien_ho_so import tro_ly_ho_so
        return tro_ly_ho_so.ban_nhap(phien)

    def nap_phien(self, phien, d, cau=(), ngay=None):
        self.phien[phien] = {**phien_moi(), **{k: d[k] for k in ("phieu", "truoc", "buoc", "can", "ton", "du_an", "hoi", "tinh_huong", "mau_cho", "tin_buoc", "cau", "da_xem", "hoi_can", "thue", "gia_moi") if k in d}, **{k: {tuple(x) for x in d.get(k) or []} for k in ("da_nhac", "da_de_cu", "da_luu")}}
        if self._that and "nhap_giay" in d:
            self._nap_nhap(phien, d["nhap_giay"])
        if "cau" not in d and cau:
            p = self.phien[phien]
            so_nho.dung_lai(p, cau, str(ngay or dt.date.today())[:10])
            if self._that and p["buoc"] in _THU_TU_BUOC[2:] and not p["du_an"] and p["da_xem"] and len(ma := so_nho.can_dang_noi(p)) == 1:
                p["can"] = so_nho.lay_can(p, ma[0])

    def _hoi_tl(self, t, yc):
        dung = []

        def goi(*a, **k):
            r = self.goi(*a, **k)
            if isinstance(r, dict) and r.get("model"):
                dung.append((r["model"], r.get("thay")))
            return r
        try:
            r = kiem(self._ham(t)(yc, goi))
        except LoiModel as e:
            r = ket_qua(t, f"Chưa làm được phần này: {e}", "loi")
        except Exception as e:
            r = ket_qua(t, f"Phần {TEN[t]} gặp lỗi: {type(e).__name__}: {e}", "loi")
        r["them"]["model_dung"] = list(dict.fromkeys(dung))
        return r

    @staticmethod
    def _cho_dat(t, cau):
        s = kd(cau)
        if t == "ho_so" and re.search(r"\b(?:hn|vsc)[- ]?\d", s):
            return True
        if t == "ho_so":
            return not re.search(r"\bkh ?0*\d{1,3}\b|" + KHACH_MOI, s) and not _ke(cau)
        return bool(re.search(r"\b(?:hn|vsc)[- ]?\d|\bphap ly\b|\b(?:can|nha|dat|lo|manh|tin|cho|cai|nhung can|cac can) (?:nay|do|kia|tren|vua|tim)\b", s))

    def _hoi_dat(self, yc, cau):
        if len(cau) < 2:
            return self._hoi_tl("dat", yc)
        def mot(x):
            i, c = x
            r = self._hoi_tl("dat", {**yc, "tin": c, "phien": f"{yc['phien']}#{i}"})
            r["them"]["cau"] = c
            return r
        with ThreadPoolExecutor(len(cau)) as nhom:
            r = gop_dat(list(nhom.map(mot, enumerate(cau))))
        if self._that and r["phieu"].get("bds"):
            from du_lieu_dat.tro_ly import nho_ds
            nho_ds(yc["phien"], [b["ma_bds"] for b in r["phieu"]["bds"]])
        return r

    def gui(self, tin, phien="mac_dinh", hom_nay=None, model=None, bao=None, ep=None, xong=None, giay_xem=None, **ho_so):
        p = self.phien.setdefault(phien, phien_moi())
        p["ghi_buoc"] = False
        if self.luu and (m := re.search(r"\bkh ?0*(\d{1,3})\b", kd(tin))):
            self._tiep_khach(p, f"KH{int(m[1]):03d}")
        hoi_truoc, p["hoi"], p["chia"] = p["hoi"], [*p["hoi"], tin][-2:], []
        ngay, ho_so, s = str(hom_nay or dt.date.today())[:10], {k: v for k, v in ho_so.items() if v}, kd(tin).strip()
        doc, tu_do, buoc, lam_lai, vong = {}, False, None, False, False
        lenh_sua = self._that and not ho_so and not ep and self._lenh_sua(p, tin, s)
        vua_sua = bool(p.get("vua_sua"))
        p["hoi_sua"] = p["vua_sua"] = False
        if not lenh_sua:
            so_nho.ghi(p, tin, ngay)
        thue_tiep = self._that and not lenh_sua and not ho_so and not ep and self._thue_tiep(p, tin)
        if self._that:
            self._nhin_gia(p, tin, lenh_sua or ho_so)
        if self._that and not lenh_sua and not ho_so and not ep and not thue_tiep:
            ma = self._chon_ten(p, s)
            if len(ma) == 1:
                tin, s = f"{tin} (chọn căn {ma[0]})", f"{s} (chon can {ma[0].lower()})"
                p["cau"][-1]["can"] = ma
            elif ma:
                ds = [so_nho.lay_can(p, m) for m in ma[:8]]
                p["phieu"]["bds"] = ds
                return self._ra(p, f"Có {len(ma)} căn khớp với tên bạn nói:\n" + "\n".join(f"{i}. {b['ma_bds']} – {b.get('tieu_de') or ''}" for i, b in enumerate(ds, 1)) + "\nBạn chọn căn nào? Nhắn “chọn căn” kèm mã hoặc số thứ tự.", [], "hỏi rõ căn", [])
            elif p["cho_duyet"] and p["can"] and re.fullmatch(r"gia (?:ban |mua |nha )?(?:la )?\d[\d.,]* ?(?:ty|ti|trieu|tr)(?: \d+)?(?: (?:nhe|nha|a))?[ .]*", s):
                tin = re.sub(r"(?i)^\s*giá(?: bán| mua| nhà)?(?: là)?", "giá chốt", tin)
                s = kd(tin).strip()
                p["cau"][-1]["tin"] = tin
            elif ten := self._ten_du(p, tin):
                tin = f"khách mới tên {ten}, " + re.sub(r"(?i)(?:khách\s+)?(?:họ\s+)?(?:và\s+)?(?:tên\s+)?(?:đầy đủ\s+)?(?:của khách\s+)?(?:là\s+|:\s*)?" + r"\s+".join(map(re.escape, ten.split())), "", tin, count=1).strip(" ,.;")
                s = kd(tin).strip()
        bao_soan = bool(re.fullmatch(SOAN, s)) and bool(re.search(r"\b(?:soan|lam|dien|lap)\b", s))
        kh_truoc, hoi_khach = p["phieu"].get("ma_kh"), p["cho_khach"]
        hoi_buoc, p["hoi_buoc"] = p["hoi_buoc"], None
        chon_buoc = self._tra_loi_buoc(hoi_buoc, s) if hoi_buoc and not ho_so and not ep else None
        moi = self._giay_moi(tin) if self._that and not ho_so and not ep else []
        khach_ke = self._that and not ho_so and not ep and _ke(tin)
        if khach_ke and self._dang_noi(p, tin):
            khach_ke = False
        if bao_soan and p["mau_cho"] and not ho_so and not ep:
            ho_so = {"soan_buoc": {"giay": p["mau_cho"]["giay"]}}
        if lenh_sua or thue_tiep:
            moi, khach_ke, chon_buoc = [], False, None
        elif self._that and not ep:
            ho_so = ho_so or self._tra_loi_can(p, tin, s) or self._lenh_soan(p, tin, s, moi)
            hoi_lai = self._nho_can(p, ho_so["soan_buoc"]["giay"] if ho_so.get("soan_buoc") else moi or [])
            if hoi_lai:
                return self._ra(p, hoi_lai, [], "hỏi rõ căn", [])
            if not ho_so and not p["can"] and not p["du_an"] and p["phieu"].get("bds") and self._chi_ben_ban(tin, ngay, s):
                ma = so_nho.can_dang_noi(p)
                if len(ma) != 1:
                    return self._ra(p, "Tôi đã ghi nhớ thông tin bên bán. Bạn cho biết đây là chủ của căn nào (mã, số thứ tự hoặc tên căn), để tôi điền đúng giấy của căn đó.", [], "sổ nhớ", [])
                p["can"] = so_nho.lay_can(p, ma[0])
        if ho_so.get("soan_buoc"):
            ho_so["soan_buoc"] = {"buoc": "dat_coc" if p["buoc"] == "chon_can" else p["buoc"], "du_an": p["du_an"], **ho_so["soan_buoc"]}
            tin = "\n".join([tin, *reversed(p["tin_buoc"])])
        if ho_so:
            viec, cach = [("ho_so", tin)], "thao tác hồ sơ"
        elif ep:
            viec, cach = [(t, tin) for t in THU_TU if t in ep], "người dùng chọn"
        elif lenh_sua:
            viec, cach = [("ho_so", tin)], "sửa bản nháp"
        elif thue_tiep:
            viec, cach = [("luat", tin)], "tính thuế"
        elif self._that and re.search(MO_LAI, s) and not re.search(KHACH_MOI, s):
            viec, cach = [("ho_so", tin)], "mở lại giấy"
        elif p["cho_duyet"] and self._lenh_duyet(tin, p["buoc"]):
            viec, cach = [("ho_so", tin)], "đang chờ duyệt giấy"
        elif chon_buoc:
            viec, cach, buoc, tu_do = [], "tình huống", chon_buoc, True
            p["da_de_cu"] = {x for x in p["da_de_cu"] if x[0] != chon_buoc}
        elif moi or moi is None:
            viec, cach, tu_do = [("ho_so", tin)], "bảo soạn giấy", True
        elif bao_soan and p["cho_duyet"]:
            return self._ra(p, "Bản nháp đã soạn, đang mở ở bên phải. Bạn xem, sửa nếu cần rồi nhắn “đồng ý” để lưu file Word.", [], "đã soạn sẵn", [])
        elif bao_soan and p["buoc"]:
            viec, cach, buoc, lam_lai = [], "tình huống", p["buoc"], True
        elif (khach_ke or re.search(KHACH_MOI, s)) and not re.search(HOI_GIAY, s):
            viec, cach, tu_do = [("ho_so", tin)], "khách mới", True
            nhu_cau = re.search(r"(?:muốn|cần|tìm|hỏi|kiếm)\s+(?:mua|tìm|thuê|xem|kiếm|nhà|đất|căn|chung cư|biệt thự).*", tin, re.I | re.S)
            if self._that:
                from dien_ho_so.khach_moi import nhu_cau as phan_nha
                nhu_cau = [c] if (c := phan_nha(tin)) else None
            buoc = doc_buoc(tin, None) if not re.search(HOI, s) else None
            con = nhu_cau[0] if nhu_cau and ("luat" in theo_tu_khoa(nhu_cau[0]) or "luat" not in theo_tu_khoa(tin)) else tin
            if "luat" in theo_tu_khoa(con):
                viec += [x for x in chon(con, None, self.goi, them=doc)[0] if x[0] != "ho_so"]
            elif nhu_cau and (self._that or "dat" in theo_tu_khoa(con)):
                viec.append(("dat", con))
        elif not p["cho_duyet"] and re.fullmatch(XA_GIAO, s):
            con = f" Đang ở bước {BUOC[p['buoc']].lower()}" + (f", căn {p['can']['ma_bds']}" if p["can"] else "") + "." if p["buoc"] else ""
            return self._ra(p, f"Vâng, cần gì bạn cứ nhắn tiếp nhé.{con}", [], "xã giao", [])
        elif re.fullmatch(XIN_CHAO, s):
            viec, cach = [], "xã giao"
        elif p["cho_khach"] and self._viec_khac(p, s) is False and len(theo_tu_khoa(tin)) != 1 and self._tra_loi_khach(tin, ngay) or p["cho_khach"] and re.search(r"\b(?:dung|la) kh ?0*\d+|cccd", s):
            viec, cach, tu_do = [("ho_so", tin)], "đang hỏi thông tin khách mới", True
        elif self._that and self._la_mua_lai(p) and not doc_buoc(tin, p["buoc"]) and not re.search(HOI + "|" + KHACH_MOI, s) and self._ve_ben_ban(tin, ngay):
            viec, cach, tu_do = [("ho_so", tin)], "thông tin bên bán, giá, sổ", True
        elif self._that and self._chi_hoi_thue(tin, s):
            viec, cach, tu_do = [("luat", tin)], "từ khóa", True
        else:
            tu_do, buoc = True, doc_buoc(tin, p["buoc"])
            ro = self._dau_hieu(tin)
            co_nen = bool(p["can"] or p["buoc"] or p["phieu"].get("bds"))
            if buoc and re.search(HOI, s) and not re.search(HOI_GIAY + "|" + TIEP, s) and not co_nen and "khach" not in s.split():
                buoc = None
            if re.search(GIA_DINH, unicodedata.normalize("NFC", tin).lower()) and not re.search(HOI_GIAY + "|" + TIEP, s):
                buoc = None
            if buoc == "nhan_nha" and "cham_giao" in ro:
                buoc = None
            khop = theo_tu_khoa(tin)
            manh = set(ro) - {"dat_coc", "ky_hd", "sang_ten"}
            if (manh or (buoc or ro) and len(tin.split()) < 10) and khop in ([], ["luat"]) and not re.search(HOI, s):
                viec, cach = [], "tình huống"
            elif manh and khop == [] and re.search(HOI, s) and self._that:
                viec, cach = [("luat", tin)], "từ khóa"
            elif self._that and co_nen and not buoc and khop in ([], ["dat"]) and re.search(PHAN_VAN, s) and not re.search(HOI + "|" + TIEP + r"|\b(?:hn|vsc)[- ]?\d|\d ?(?:ty|ti)\b", s):
                viec, cach, vong = [], "tình huống", True
            elif not buoc and self._that and re.search(CHE, s) and (p["can"] or p["phieu"].get("bds")) and not re.search(HOI + r"|\bkh ?0*\d", s) and "luat" not in khop:
                viec, cach = [("dat", tin)], "khách muốn căn khác"
            elif not buoc and not khop and p["phieu"].get("bds") and re.search(CHI_CAN, s) and (len(tin.split()) < 8 or re.search(HOI, s)):
                viec, cach = [("dat", tin)], "căn đang nói tới"
            elif buoc == "chon_can" and khop in ([], ["dat"]) or buoc and re.search(TIEP, s) and khop in ([], ["ho_so"]):
                viec, cach = [], "tình huống"
            else:
                ke = khop == ["dat"] and len(tin.split()) >= 6 and not re.search(HOI + "|" + TIM, s)
                vong = not buoc and not manh and not re.match(TIM_TRONG, s) and len(tin.split()) >= 5 and bool(p["can"] or p["buoc"] or p["phieu"].get("bds")) and not re.search(HOI + r"|\bkh ?0*\d|\b(?:tim|kiem|loc|so sanh|can mua|muon mua|xem can khac)\b(?<!phai tim)(?<!can tim)", s)
                doc["dang"] = ("bước " + BUOC[p["buoc"]] if p["buoc"] else "chưa rõ bước") + (f", căn {p['can']['ma_bds']}" if p["can"] else "")
                doc["ky"] = vong or not manh and (ke or len(tin.split()) >= (10 if buoc or ro else 12) and khop in ([], ["ho_so"], ["luat"])) and not re.search(r"\bkh ?0*\d", s)
                viec, cach = chon(tin, p["truoc"], self.goi, them=doc, hoi_truoc=hoi_truoc)
                if vong:
                    viec = [(t, c) for t, c in viec if t in khop and t != "dat"]
                if cach == "model" and re.search(r"\bgiay (?:to )?(?:gi|nao)\b", s) and not any(t == "ho_so" for t, _ in viec):
                    viec.append(("ho_so", tin))
                ro_buoc = doc.get("buoc_ro") or {}
                if not buoc and doc.get("buoc") not in (None, "tim_nha", p["buoc"]) and not re.search(PHAN_VAN, s) and not re.search(GIA_DINH, tin.lower()) and not (doc["buoc"] == "xem_nha" and p["buoc"] not in (None, "tim_nha", "chon_can")):
                    if ro_buoc.get("chac", True) or BUOC.get(ro_buoc.get("khac")) == BUOC[doc["buoc"]]:
                        buoc = doc["buoc"]
                    elif not re.search(HOI, s):
                        khac = ro_buoc.get("khac") or p["buoc"]
                        khac = khac if khac not in (None, "tim_nha", doc["buoc"]) else _THU_TU_BUOC[min(_THU_TU_BUOC.index(doc["buoc"]) + 1, len(_THU_TU_BUOC) - 1)]
                        khac = "ky_hd" if khac != doc["buoc"] and BUOC[khac] == BUOC[doc["buoc"]] else khac
                        p["hoi_buoc"] = [doc["buoc"], khac] if khac != doc["buoc"] else None
        kh = re.search(r"\bkh ?0*(\d{1,3})\b", s)
        kh = f"KH{int(kh[1]):03d}" if kh else None
        if tu_do and re.search(DU_AN, s) and not re.search(r"\b(?:hn|vsc)[- ]?\d", s):
            self._doi_can(p, None)
            p["du_an"] = True
        if tu_do and p["can"] and re.search(BO_CAN, s) and p["buoc"] in ("tim_nha", "xem_nha", "chon_can"):
            self._doi_can(p, None)
            p["buoc"], buoc = "tim_nha", None
        if kh and (re.search(CHI_HOI + "|" + HOI, s) or not tu_do) or cach not in ("tình huống", "từ khóa", "model", "câu hỏi tiếp", "từ khóa (model không trả lời được)", "khách mới"):
            buoc = None
        dau = list(dict.fromkeys(self._dau_hieu(tin) + (doc.get("dau_hieu") or []))) if tu_do and self.soi else []
        if "uy_quyen" in dau and self._ben_mua_uy_quyen(tin):
            dau.remove("uy_quyen")
        if "coc" not in s.split() and p["buoc"] in (None, "tim_nha", "xem_nha", "chon_can"):
            dau = [m for m in dau if m != "mat_coc"]
        hoi = bool(re.search(HOI, s))
        if dau and not hoi:
            viec = [(t, c) for t, c in viec if t != "luat"]
        if buoc and cach != "khách mới" and not hoi and not kh and (p["can"] or p["phieu"].get("bds")) and not re.search(r"\b(?:tim|kiem|loc|so sanh)\b(?<!phai tim)(?<!can tim)|\b(?:hn|vsc)[- ]?\d", s):
            viec = [(t, c) for t, c in viec if t == "ho_so" and t in theo_tu_khoa(tin)]
        if tu_do and self._that and not buoc and not hoi and not kh and re.search(DA_MUA, s):
            viec, p["hoi_buoc"] = [x for x in viec if x[0] == "ho_so" and cach == "khách mới"], ["dat_coc", "ky_hd", "thanh_toan", "nhan_nha"]
        if buoc == "xem_nha":
            viec = [x for x in viec if x[0] != "dat"]
        ngoai = bool(kh and self._that and self._co_hop_dong(kh)) and not re.search(r"\b(?:hn|vsc)[- ]?\d", s)
        can = self._can(tin, p) if buoc and not ngoai and not p["du_an"] or buoc and re.search(r"\b(?:hn|vsc)[- ]?\d", s) else None
        if not can and self._that and buoc in _THU_TU_BUOC[2:] and not ngoai and not p["du_an"] and not kh and len(ma := so_nho.can_dang_noi(p)) == 1:
            can = so_nho.lay_can(p, ma[0])
        if buoc and ngoai:
            self._doi_can(p, None)
        if buoc and can and not any(t == "dat" for t, _ in viec) and (can["ma_bds"] != (p["can"] or {}).get("ma_bds")):
            viec = [("dat", can["ma_bds"]), *viec]
        gioi_thieu = bool(buoc and can and can["ma_bds"] != (p["can"] or {}).get("ma_bds"))
        de_cu, buoc_cu = None, p["buoc"]
        th = self._tinh_huong(p, tin, doc.get("tinh_huong") if not re.search(HOI, s) else None) if tu_do and (self._that or "de_cu" in self._tl) else {}
        if th and (re.search(PHAN_VAN, s) or hoi and not re.search(HOI_GIAY, s) and ("huy_coc" in th or re.search(GIA_DINH, unicodedata.normalize("NFC", tin).lower()))):
            p["tinh_huong"] = {k: v for k, v in p["tinh_huong"].items() if k not in th}
            buoc, th = None if "huy_coc" in th else buoc, {}
        if th and not hoi and not kh and not p["cho_duyet"] and cach in ("từ khóa", "model") and not re.search(r"\b(?:soan|dien|lap|viet|nhap|xem|tim|gui|in|mo)\b", s):
            viec = [x for x in viec if x[0] != "ho_so"]
        if {"sua_hd", "huy_coc"} & set(th) or "tra_cham" in th and self._tra_cham(tin):
            buoc = p["hoi_buoc"] = None
        ds = [b["ma_bds"] for b in p["phieu"].get("bds") or [] if b.get("ma_bds")]
        if buoc == "chon_can" and not can and ds and not viec and not ngoai:
            return self._ra(p, f"Bạn chọn căn nào trong {len(ds)} căn vừa xem: {', '.join(ds[:10])}? Nhắn mã căn hoặc số thứ tự.", [], "hỏi rõ căn", [])
        if buoc:
            if can and p["can"] and can["ma_bds"] != p["can"]["ma_bds"]:
                self._doi_can(p, can)
            p["ghi_buoc"] = True
            if BUOC[buoc] != BUOC.get(p["buoc"]):
                p["tin_buoc"], p["mau_cho"] = [], None
            p["buoc"], p["can"], p["du_an"] = buoc, can or p["can"], p["du_an"] and not can
        if tu_do and (buoc or th) and not bao_soan:
            p["tin_buoc"] = [*p["tin_buoc"], tin][-4:]
        if buoc and cach != "khách mới":
            de_cu = self._de_cu(p, buoc, ngay, lam_lai or bool(re.search(HOI_GIAY + "|" + TIEP, s)), tin, kh, ngoai)
            if de_cu:
                if kh:
                    p["phieu"]["ma_kh"] = kh
                viec = [(t, c) for t, c in viec if t != "ho_so"]
        phan, bds_moi, con = [], [], {}
        for t, c in viec:
            con.setdefault(t, []).append(c)
        viec = [(t, " ".join(c)) for t, c in con.items()]
        ma_can = re.search(r"\b(?:hn|vsc)[- ]?\d{1,3}\b", s)
        if tu_do and ma_can and viec and not any(t == "dat" for t, _ in viec) and self._can(tin, p).keys() == {"ma_bds"}:
            viec, con["dat"] = [("dat", ma_can[0]), *viec], [ma_can[0]]
        co_dat = any(t == "dat" for t, _ in viec)
        sau = [x for x in viec if co_dat and x[0] != "dat" and (x[0] in (doc.get("can_nha") or ()) or self._cho_dat(*x))]
        p["chia"], stt = [], 0
        for t, _ in viec:
            for c in con[t]:
                stt += 1
                cho = [x["stt"] for x in p["chia"] if x["tro_ly"] == "dat"] if any(t == x[0] for x in sau) else []
                p["chia"].append({"stt": stt, "tro_ly": t, "ten": TEN[t], "cau": c, "cho": cho, "dot": 2 if cho else 1})
        noi_cau = p["truoc"] == "luat" and hoi_truoc and (cach == "câu hỏi tiếp" or len(s.split()) <= 14 and re.match(r"(?:the|vay|con|neu|nhung|thi)\b", s))
        ra = {}

        def lam(x):
            r = self._hoi_dat(x[1], con["dat"]) if x[0] == "dat" else self._hoi_tl(*x)
            if xong:
                xong(r)
            return r
        for dot in ([x for x in viec if x not in sau], sau):
            if not dot:
                continue
            if bao:
                bao(", ".join(TEN[t] for t, _ in dot) + "…")
            yc = []
            for t, cau in dot:
                ph = dict(p["phieu"])
                if t != "dat" and p["can"] and not bds_moi:
                    ph["bds"] = [p["can"]]
                elif t == "ho_so" and p["du_an"]:
                    ph["bds"] = []
                if t == "luat" and (gd := self._giao_dich(p, cau, s, kh, ngay)):
                    ph["giao_dich"] = gd
                tt = self._tinh_thue(p, cau, s, kh, phien, giay_xem, thue_tiep) if t == "luat" and self._that and "giao_dich" not in ph else None
                yc.append((t, {"tin": cau, "hom_nay": ngay, "phien": phien, "phieu": ph, "model": model, **({**ho_so, "tin_buoc": list(p["tin_buoc"]), **self._so_nho(p), "giay_xem": giay_xem, "sua_doc": lenh_sua, "vua_sua": vua_sua} if t == "ho_so" else {"gioi_thieu": True} if t == "dat" and gioi_thieu else {}),
                               **({"tinh_thue": tt} if tt else {}), **({"van_de": con[t]} if t == "luat" and len(con[t]) > 1 else {}), **({"hoi_truoc": hoi_truoc[-1]} if t == "luat" and noi_cau else {}), **({"cac_tin": hoi_truoc, "dau_hieu": list(p["ton"])} if t == "ho_so" and moi else {})}))
            if len(yc) == 1:
                kq = [lam(yc[0])]
            else:
                with ThreadPoolExecutor(len(yc)) as nhom:
                    kq = list(nhom.map(lam, yc))
            for (t, _), r in zip(dot, kq):
                ra[t] = r
                p["phieu"].update({k: v for k, v in r["phieu"].items() if v is not None})
                if t == "dat":
                    bds_moi = r["phieu"].get("bds") or []
                if t == "ho_so" and (r["trang_thai"] != "loi" or set(r["them"]) - {"model_dung"}):
                    p["cho_duyet"], p["cho_khach"] = bool(r["them"].get("cho_duyet")), bool(r["them"].get("cho_khach")) or p["cho_khach"] and bool(ho_so.get("soan_buoc"))
                    p["hoi_sua"], p["vua_sua"] = bool(r["them"].get("hoi_cho")), bool(r["them"].get("vua_sua"))
                if t == "ho_so" and p["nhap"] and not p["cho_duyet"] and r["them"].get("viec") == "soan":
                    if r["tep"]:
                        p["da_luu"].add(p["nhap"])
                    p["nhap"] = None
        phan, hien, ly = [ra[t] for t, _ in viec], None, ""
        tt = next((r["them"]["tinh_thue"] for r in phan if r["them"].get("tinh_thue")), None)
        p["thue"].update(vua=bool(tt), hoi_bang=bool(tt and tt["hoi_bang"]))
        ma_moi = ra["ho_so"]["them"].get("khach_vua_tao") if "ho_so" in ra else None
        for r in phan:
            if r["tro_ly"] == "ho_so" and r["them"].get("goi_y") and not r["them"].get("phieu_soan"):
                self._cho_soan(p, r)
            if r["them"].get("viec") == "khach_moi":
                r["them"]["tieu_de"] = KHACH
        if ma_moi and kh_truoc not in (None, ma_moi) and not buoc:
            p.update(buoc=None, can=None, du_an=False, tinh_huong=th, tin_buoc=[], mau_cho=None)
            buoc_cu = None
        if cach == "khách mới" and buoc:
            de_cu = self._de_cu(p, buoc, ngay, False, tin, None, False)
        elif not buoc and tu_do:
            hien, ly = self._ve_tim_nha(p, ra.get("dat"), con.get("dat") or [], s, buoc_cu, ma_moi)
            if hien and ly.startswith("vì khách"):
                de_cu = self._de_cu(p, "tim_nha", ngay, False, tin)
        if th and not de_cu and not buoc and not any(r["tro_ly"] == "ho_so" and r["them"].get("viec") != "khach_moi" for r in phan) and not p["cho_khach"]:
            from dien_ho_so.tro_ly_ho_so import _da_lam, de_cu_tinh_huong
            r = de_cu_tinh_huong(th, bool(p["can"]), _da_lam(p["phieu"].get("ma_kh"), (p["can"] or {}).get("ma_bds")))
            r["them"]["tieu_de"] = GIAI_DOAN
            phan.append(self._cho_soan(p, r))
        moi_ro = kh_truoc is None and p["phieu"].get("ma_kh") and not ngoai and not p["cho_khach"] and not ho_so
        if p["cho_duyet"] and not any(r["tro_ly"] == "ho_so" and r["them"].get("viec") == "soan" for r in phan) and (moi_ro or tu_do and buoc and self._that and self._la_mua_lai(p) and self._ve_ben_ban(tin, ngay)):
            r = self._dien_lai(p, ngay, phien, model, tin)
            if r:
                phan.append(r)
        if p["cho_duyet"] and self._that and re.search(r"\bkhong (?:mua|lay|ung)\b.*\b(?:nua|can (?:do|nay))\b", s):
            r = self._hoi_tl("ho_so", {"tin": "hủy", "hom_nay": ngay, "phien": phien, "phieu": dict(p["phieu"]), "model": model})
            if r["trang_thai"] != "loi":
                p["cho_duyet"], p["nhap"] = bool(r["them"].get("cho_duyet")), None
                r["tra_loi"] = "Đã bỏ bản nháp của căn không mua nữa."
                phan.append(r)
        phan = self._soi_luat(p, tin, dau, bds_moi, buoc, ngay, phan) if tu_do and self.soi else phan
        dong = ""
        if buoc and (BUOC[buoc] != BUOC.get(buoc_cu) or re.search(TIEP, s)):
            t = (doc.get("buoc_ro") or {}).get("trich") if buoc == doc.get("buoc") else ""
            t = t or trich_buoc(tin, buoc)
            dong = f"Giai đoạn: {BUOC[buoc]}" + (f", vì bạn nhắn “{t}”. Chưa đúng thì nhắn lại tên bước." if t else ".")
        elif hien:
            dong = f"Giai đoạn: {BUOC[hien]}, {ly}"
        if dong and (self._that or de_cu):
            if de_cu:
                de_cu["tra_loi"] = dong + "\n" + de_cu["tra_loi"]
            else:
                de_cu = ket_qua("ho_so", dong, them={"viec": "giai_doan"})
        if de_cu:
            if hoi_khach and p["cho_khach"]:
                de_cu["tra_loi"] += "\nKhách mới vẫn chưa được tạo, vì tôi còn chờ bạn trả lời câu hỏi ở trên."
            de_cu["them"]["tieu_de"] = GIAI_DOAN
            phan.append(self._cho_soan(p, de_cu))
        if ho_so.get("soan_buoc") and p["cho_duyet"]:
            p["mau_cho"] = None
            p["nhap"] = self._khoa_buoc(p, p["buoc"])
        cau_hoi = ("Tôi chưa chắc khách đang ở bước nào: " if len(p["hoi_buoc"]) == 2 else "Khách đang ở bước nào: ") + (" hay " if len(p["hoi_buoc"]) == 2 else ", ").join(f"{i}. {BUOC[b]}" for i, b in enumerate(p["hoi_buoc"], 1)) + "? Bạn nhắn số hoặc tên bước, tôi nêu giấy tờ của bước đó." if p["hoi_buoc"] else ""
        if not phan and cau_hoi:
            return self._ra(p, cau_hoi, [], "hỏi rõ bước", [])
        if not phan and buoc:
            return self._ra(p, f"Đã nắm, vẫn ở bước {BUOC[buoc].lower()}. " + ("Bản nháp đang mở ở bên phải, nhắn “đồng ý” để lưu." if p["cho_duyet"] else "Nhắn “soạn đi” thì tôi làm giấy của bước này."), [], cach, [])
        if not phan and vong and p["buoc"]:
            return self._ra(p, f"Tôi đã nắm. Vẫn đang ở bước {BUOC[p['buoc']].lower()}" + (f", căn {p['can']['ma_bds']}" if p["can"] else "") + ". Khi khách quyết hoặc cần giấy tờ gì, bạn nhắn tiếp nhé.", [], cach, [])
        if not phan:
            return self._ra(p, "Tôi giúp được ba việc: tìm nhà đất, tra quy định pháp luật, và làm hồ sơ cho khách. Bạn cần việc nào?", [], cach, [])
        if viec:
            p["truoc"] = viec[-1][0] if len(viec) == 1 else viec[0][0]
        noi_tiep(phan, p, {t for t, _ in sau})
        return self._ra(p, ghep(phan) + ("\n\n" + cau_hoi if cau_hoi else ""), phan, cach, [t for t, _ in viec])

    @staticmethod
    def _tra_loi_can(p, tin, s):
        cho, p["hoi_can"] = p["hoi_can"], None
        if not cho or re.search(HOI, s):
            return {}
        ds = [b for b in p["phieu"].get("bds") or [] if b["ma_bds"] in cho["can"]] if cho["can"] else p["phieu"].get("bds") or []
        ma = so_nho.tim_can(tin, ds, True) or so_nho.tim_can(tin, list(p["da_xem"].values()), len(s.split()) <= 6)
        if not ma:
            return {}
        p["cau"][-1]["can"] = ma
        if len(ma) == 1:
            p["can"] = so_nho.lay_can(p, ma[0])
        return {"soan_buoc": {"giay": cho["giay"]}}

    @staticmethod
    def _lenh_soan(p, tin, s, moi):
        if moi or moi is None or p["cho_duyet"] or p["du_an"] or not (p["can"] or p["phieu"].get("bds") or p["da_xem"]) or len(s.split()) > 14:
            return {}
        if not re.match(r"(?:(?:ban|em|hay|giup|toi|minh|cho|nho|ok|oke|vay|gio|luon) )*(?:soan|lap|lam|tao|viet|dien)\b", s) or re.search(HOI + r"|\bkh ?0*\d", s):
            return {}
        from dien_ho_so import khach_moi, mua_lai, tro_ly
        if p["phieu"].get("ma_kh") and not khach_moi.la_moi(p["phieu"]["ma_kh"]):
            return {}
        giay = tro_ly.tim_giay(tin)
        buoc = next((b for b, ds in mua_lai.GIAY.items() if giay and giay[0] in ds), None)
        if not buoc or any(g not in mua_lai.DUNG_DUOC for g in giay):
            return {}
        if p["buoc"] is None or _THU_TU_BUOC.index(buoc) > _THU_TU_BUOC.index(p["buoc"]):
            p.update(buoc=buoc, ghi_buoc=True)
        return {"soan_buoc": {"giay": giay}}

    @staticmethod
    def _chi_ben_ban(tin, ngay, s):
        from dien_ho_so.mua_lai import CHU_NHA, doc
        return not re.search(HOI, s) and bool(re.match(rf"\W*(?:\w+\s+){{0,2}}{CHU_NHA}(?!\w)", tin, re.I)) and any(k.startswith(("ban.", "ban2.")) for k in doc(tin, dt.date.fromisoformat(ngay))[0])

    @staticmethod
    def _nho_can(p, giay):
        if not giay or p["can"] or p["du_an"]:
            return None
        from dien_ho_so import khach_moi, mau_kho, tu_soan
        ma_kh = p["phieu"].get("ma_kh")
        if ma_kh and not khach_moi.la_moi(ma_kh):
            return None
        ma = so_nho.can_dang_noi(p)
        if len(ma) == 1:
            p["can"] = so_nho.lay_can(p, ma[0])
            return None
        can_can = [g for g in giay if g not in mau_kho.KHONG_CAN_CAN and g not in tu_soan.KHUNG and g not in mau_kho.CHUA_NOI and not re.fullmatch(r"G\d-\d+", g)]
        ds = p["phieu"].get("bds") or []
        if not can_can or len(ds) == 1:
            return None
        p["hoi_can"] = {"giay": list(giay), "can": ma}
        chon = [so_nho.lay_can(p, m) for m in ma] or ds[:10]
        if not chon:
            return None
        dong = [f"{i}. {b['ma_bds']}" + (f" – {b['tieu_de']}" if b.get("tieu_de") else "") for i, b in enumerate(chon, 1)]
        return ("Trong cuộc trò chuyện có nhắc tới nhiều căn. " if ma else "Tôi đã đọc lại cuộc trò chuyện nhưng chưa thấy bạn chọn căn. ") + "Bạn muốn soạn giấy cho căn nào?\n" + "\n".join(dong) + "\nNhắn số, mã hoặc tên căn, tôi soạn tiếp luôn."

    @staticmethod
    def _tra_loi_buoc(ds, s):
        if m := re.fullmatch(r"(?:so |buoc |cai |la )*(\d|dau(?: tien)?|sau|cuoi|thu hai|hai|mot|ba|bon)(?: (?:nhe|a|di|em))*[ .!]*", s):
            i = {"mot": 1, "dau": 1, "dau tien": 1, "hai": 2, "thu hai": 2, "ba": 3, "bon": 4, "sau": len(ds), "cuoi": len(ds)}.get(m[1]) or int(m[1])
            return ds[i - 1] if 0 < i <= len(ds) else None
        khop = [b for b in ds if re.search(rf"\b{re.escape(kd(BUOC[b]).split(',')[0])}\b", s)]
        return khop[0] if len(khop) == 1 and len(s.split()) <= 8 else None

    @staticmethod
    def _ben_mua_uy_quyen(tin):
        from dien_ho_so.tinh_huong import xet
        from dien_ho_so.tro_ly_ho_so import giay_moi
        th = xet(tin)
        return "ky_thay_ban" not in th and ("ky_thay_mua" in th or giay_moi(tin) == ["uy_quyen"]) and not re.search(r"\bchu (?:nha|dat|so)\b|\b(?:ben|nguoi) ban\b|\bban (?:thay|ho|giup)\b", kd(tin))

    @staticmethod
    def _tra_cham(tin):
        from dien_ho_so.tinh_huong import xet
        return "tra_cham" in xet(tin)

    @staticmethod
    def _giay_moi(tin):
        from dien_ho_so.tro_ly_ho_so import giay_moi
        return giay_moi(tin)

    def _tra_loi_khach(self, tin, ngay):
        if not self._that or len(tin.split()) <= 5:
            return True
        from dien_ho_so.khach_moi import doc_nhanh
        d = doc_nhanh(tin, dt.date.fromisoformat(ngay), ca_cau=True)
        return bool(d["truong"] or d["can_xac_nhan"])

    @staticmethod
    def _tinh_huong(p, tin, doc=None):
        if re.search(r"\bkh ?0*\d", kd(tin)) and re.search(CHI_HOI, kd(tin)):
            return {}
        from dien_ho_so.tinh_huong import xet
        ro = xet(tin)
        doi = {"ky_thay_mua": "ky_thay_ban", "ky_thay_ban": "ky_thay_mua"}
        doc = {k: v for k, v in (doc or {}).items() if doi.get(k) not in ro}
        th = {k: v for k, v in {**doc, **ro}.items() if k not in p["tinh_huong"]}
        p["tinh_huong"].update(th)
        return th

    @staticmethod
    def _tiep_khach(p, ma):
        if p["phieu"].get("ma_kh") == ma:
            return
        try:
            from dien_ho_so import so_giay
            b = so_giay.buoc(ma)
            if b and b["buoc"] in BUOC:
                can = None
                for x in so_giay.ds_giay(ma) if b["ma_can"] else []:
                    if x["ma_can"] == b["ma_can"]:
                        can = so_giay.lay(x["id"])["can"]
                        break
                p["buoc"], p["can"], p["cu"] = b["buoc"], can, True
        except Exception as e:
            print("Không đọc được sổ giấy:", type(e).__name__, e)

    def _ghi_so(self, p, phan):
        from dien_ho_so import so_giay
        hs = ho_so_chinh([r for r in phan if r["trang_thai"] != "loi"])
        t, ma, chu, ids = hs["them"] if hs else {}, p["phieu"].get("ma_kh"), [], []
        ds = [x for x in t.get("phieu_soan") or [] if x.get("ma_kh")] if p["cho_duyet"] else []
        cu, can = p["so_nhap"], t.get("can_soan")
        buoc = p["buoc"]
        if hs and t.get("viec") == "soan":
            xong = [x for x, _ in cu.values() if any(x["id"] in f for f in hs["tep"])]
            if xong:
                so_giay.luu(xong, buoc, next(iter(cu.values()))[1], "da_luu", hs["tep"])
                chu += [x["ten"] for x in xong]
            bo = [(x, c) for x, c in cu.values() if x not in xong and (not p["cho_duyet"] and not xong or ds and x["ma_kh"] == ds[0]["ma_kh"] and (c or {}).get("ma_bds") == (can or {}).get("ma_bds") and x["giay"] not in [y["giay"] for y in ds])]
            for x, c in bo:
                so_giay.luu([x], buoc, c, "da_bo")
            if not p["cho_duyet"]:
                p["so_nhap"] = {}
        if ds and "can_soan" in t:
            r = so_giay.luu(ds, buoc, can)
            moi = [f"{x['ten']} (bản {b})" for x, (_, b) in zip(ds, r) if x["id"] not in cu]
            ids = [[i, x["ten"], b] for x, (i, b) in zip(ds, r) if x["id"] not in cu]
            p["so_nhap"] = {x["id"]: (x, can) for x in ds}
            chu += moi
        if ma and buoc and p["ghi_buoc"]:
            so_giay.dat_buoc(ma, buoc, (p["can"] or {}).get("ma_bds"))
        return {"chu": f"Đã lưu vào hồ sơ {ma or ds[0]['ma_kh']}: " + "; ".join(chu) + "." if chu else "", "loi": "", "ids": ids}

    def _ra(self, p, chu, phan, cach, chon_):
        so = {"chu": "", "loi": ""}
        so_nho.khep(p)
        for r in phan:
            if r["them"].get("mo_lai"):
                x = r["them"]["mo_lai"]
                p["buoc"], p["can"], p["du_an"] = x["buoc"] or p["buoc"], x["can"], not x["can"]
        if self.luu:
            p["ghi_buoc"] = p["ghi_buoc"] or any(r["them"].get("khach_vua_tao") or r["them"].get("mo_lai") for r in phan)
            try:
                so = self._ghi_so(p, phan)
            except Exception as e:
                so = {"chu": "", "loi": f"Chưa ghi được giấy tờ vào cơ sở dữ liệu ({type(e).__name__}: {e}). Kiểm tra PostgreSQL đang chạy rồi nhắn lại."}
        return {"luu_db": so, "tra_loi": chu, "phan": phan, "chon": (cach, chon_), "phieu": p["phieu"], "cho_duyet": p["cho_duyet"], "buoc": p["buoc"], "can": (p["can"] or {}).get("ma_bds"), "chia": p.get("chia") or []}

    @staticmethod
    def _doi_can(p, can):
        if can is None and p["can"]:
            so_nho.ngat(p)
        p["tinh_huong"] = {k: v for k, v in p["tinh_huong"].items() if k in ("vay", "ky_thay_mua")}
        p["can"], p["ton"], p["da_nhac"] = can, {}, {x for x in p["da_nhac"] if x[1]}

    @staticmethod
    def _can(tin, p):
        ds, s = p["phieu"].get("bds") or [], kd(tin)
        m = re.search(r"\b(hn|vsc)[- ]?0*(\d{1,3})\b", s)
        if m:
            ma = f"{m[1].upper()}-{int(m[2]):0{3 if m[1] == 'hn' else 2}d}"
            return next((b for b in [*ds, *([p["can"]] if p["can"] else [])] if b["ma_bds"] == ma), {"ma_bds": ma})
        so = re.search(r"\b(?:can|nha|lo|manh|tin) (?:so |thu )?(\d{1,2}|dau tien|dau|nhat|hai|ba|tu|bon|nam)\b(?! (?:ty|tr|m2|ngu|tang|phong))", s)
        if so and len(ds) > 1:
            i = {"dau tien": 1, "dau": 1, "nhat": 1, "hai": 2, "ba": 3, "tu": 4, "bon": 4, "nam": 5}.get(so[1]) or int(so[1])
            return ds[i - 1] if 0 < i <= len(ds) else None
        return p["can"] or (ds[0] if len(ds) == 1 else None)

    @staticmethod
    def _la_mua_lai(p):
        return bool(p["can"]) and bool(re.match(r"(?:HN|VSC)-", p["can"]["ma_bds"]))

    @staticmethod
    def _ve_ben_ban(tin, ngay):
        from dien_ho_so.mua_lai import doc
        return bool(re.search(r"\btl ?\d+\b.*\b(?:chu nha|chu dat|ben ban|nguoi ban)\b", kd(tin))) or any(doc(tin, dt.date.fromisoformat(ngay)))

    @staticmethod
    def _co_hop_dong(ma_kh):
        from dien_ho_so.khach_moi import la_moi
        return not la_moi(ma_kh)

    @staticmethod
    def _viec_khac(p, s):
        return bool(doc_buoc(s, p["buoc"]) or p["phieu"].get("bds") and re.search(CHI_CAN, s) or re.search(r"\b(?:soan|lap|dien)\b.*\b(?:giay|hop dong|phieu|bien ban|don)\b", s))

    @staticmethod
    def _dang_noi(p, tin):
        ma = p["phieu"].get("ma_kh")
        if not ma:
            return False
        from db import truy_van as q
        from dien_ho_so.khach_moi import _ten
        ten, k = _ten(tin), q._q("SELECT ho_ten FROM khach_hang WHERE ma_kh = %s", ma)
        return bool(ten and k and kd(ten) == kd(k[0]["ho_ten"]))

    @staticmethod
    def _ve_tim_nha(p, dat, cau, s, buoc_cu, ma_moi):
        d = (dat or {}).get("them", {}).get("doc_cau") or {}
        tim = bool(dat) and dat["trang_thai"] != "loi" and not re.search(r"\b(?:hn|vsc)[- ]?\d", kd(" ".join(cau))) and (len(cau) > 1 or d.get("y_dinh") == "tim" or dat["trang_thai"] == "thieu_thong_tin" and bool(ma_moi))
        if re.search(HOI_GIAY, s) and not ma_moi and not (dat or {}).get("phieu", {}).get("bds"):
            tim = False
        if buoc_cu in (None, "tim_nha"):
            if not tim and not ma_moi or p["hoi_buoc"]:
                if dat and dat["phieu"].get("bds"):
                    p["buoc"] = p["buoc"] or "tim_nha"
                return None, ""
            p["buoc"], p["ghi_buoc"] = "tim_nha", True
            if any(x[0] == "tim_nha" and x[2] in (None, p["phieu"].get("ma_kh")) for x in p["da_de_cu"]):
                return None, ""
            return "tim_nha", "vì khách có nhu cầu nhưng chưa chọn căn." if tim else "vì khách mới bắt đầu, chưa chọn căn."
        if tim and (buoc_cu in ("xem_nha", "chon_can") or re.search(BO_CAN + "|" + CHE, s)):
            DieuPhoi._doi_can(p, None)
            p.update(buoc="tim_nha", ghi_buoc=True, mau_cho=None, tin_buoc=[])
            return "tim_nha", "quay lại tìm vì khách muốn xem căn khác. Giấy của bước trước chưa cần làm."
        return None, ""

    @staticmethod
    def _ten_du(p, tin):
        if p["phieu"].get("ma_kh") or re.search(HOI, kd(tin)):
            return None
        from dien_ho_so import khach_moi
        goi = next((t for c in reversed(so_nho._tu_ngat(p)) if (t := khach_moi.ten_goi(c["tin"]))), None)
        ten = goi and khach_moi._ten(re.sub(r"(?i)\s*đầy đủ(?: của khách)?", "", tin), True)
        return ten if ten and len(ten.split()) >= 2 and kd(ten.split()[-1]) == kd(goi) else None

    @staticmethod
    def _chon_ten(p, s):
        if re.search(HOI, s) or not re.search(r"\b(?:chon|chot|ung|quyet|lay)\b(?: \w+){0,3} (?:can|nha|lo|manh|dat|chung cu|biet thu)\b(?! (?:so|thu) )", s) or re.search(r"\b(?:hn|vsc)[- ]?\d|\b(?:khong|chua|dung|thoi) (?:\w+ ){0,2}(?:chon|chot|ung|lay)\b|\b(?:can|nha|lo|manh|tin) (?:so |thu )?(?:\d{1,2}|dau|nhat|hai|ba)\b(?! ?(?:ty|ti|tr|m2|met|tang|phong))", s):
            return []
        from du_lieu_dat import kho, tro_ly as dat
        for ds in (p["phieu"].get("bds") or [], list(p["da_xem"].values()), None):
            if ds is None:
                ds = [dat.ban_phieu(b) for b in kho.hoi("SELECT * FROM bds")]
            ma = [m for m in so_nho.tim_can(s, ds) if so_nho.khop_ten(s, next(b for b in ds if b["ma_bds"] == m))]
            if len(ma) > 1:
                quan = {b["ma_bds"]: kd(b["quan"] or "") for b in kho.lay(ma)}
                ma = [m for m in ma if quan.get(m) and re.search(rf"\b{quan[m]}\b", s)] or ma
            if ma:
                p["da_xem"].update({b["ma_bds"]: b for b in ds if b["ma_bds"] in ma})
                return ma
        return []

    def _so_nho(self, p):
        if not self._that:
            return {}
        goi = {}
        if not p["phieu"].get("ma_kh"):
            from dien_ho_so.khach_moi import ten_goi
            goi = next(({"ten_goi": t} for c in reversed(so_nho._tu_ngat(p)) if (t := ten_goi(c["tin"]))), {})
        if not p["can"]:
            return goi
        d, hoi = so_nho.thong_tin(p, p["can"]["ma_bds"])
        return {**goi, "so_nho": {"muc": d, "hoi": hoi, "tin": p["cau"][-1]["tin"] if p["cau"] else ""}}

    def _cho_soan(self, p, r):
        goi_y = r["them"].get("goi_y") or []
        giay = [x["giay"] for x in r["them"].get("mau") or [x for x in goi_y if x.get("bat_buoc")] or goi_y] or r["them"].get("soan_rieng") or []
        if giay:
            p["mau_cho"] = {"giay": giay}
        return r

    def _dien_lai(self, p, ngay, phien, model, tin=""):
        ph = {**p["phieu"], "bds": [p["can"]] if p["can"] else [] if p["du_an"] else p["phieu"].get("bds") or []}
        r = self._hoi_tl("ho_so", {"tin": tin or "điền lại", "hom_nay": ngay, "phien": phien, "phieu": ph, "model": model, "dien_lai": True})
        if r["trang_thai"] == "loi" or not r["them"].get("phieu_soan"):
            return None
        p["cho_duyet"] = bool(r["them"].get("cho_duyet"))
        return r

    def _de_cu(self, p, buoc, ngay, hoi_ro, tin, kh=None, ngoai=False):
        if not self._that and "de_cu" not in self._tl:
            return None
        ma_kh, ds = kh or p["phieu"].get("ma_kh"), [] if p["du_an"] or ngoai else p["phieu"].get("bds") or []
        dot = re.search(r"\bdot (?:so |thu )?(\w+)", kd(tin))
        khoa = self._khoa_buoc(p, buoc, ma_kh, dot[1] if dot and buoc == "thanh_toan" else None)
        if not hoi_ro and any(x[:2] == khoa[:2] and x[2] in (None, ma_kh) and x[3] == khoa[3] for x in p["da_de_cu"]):
            return None
        try:
            r = self._ham("de_cu")(khoa[0], p["can"] or next(iter(ds), None), ma_kh, ngay, bool(p["can"]) or len(ds) == 1, *([list(p["tinh_huong"])] if p["tinh_huong"] else []), **({"du_an": True} if p["du_an"] else {}))
        except Exception as e:
            return ket_qua("ho_so", f"Phần đề cử giấy tờ gặp lỗi: {type(e).__name__}: {e}", "loi")
        if r:
            p["da_de_cu"].add(khoa)
        return r

    @staticmethod
    def _khoa_buoc(p, buoc, ma_kh=None, dot=None):
        return ("dat_coc" if buoc == "chon_can" else buoc, (p["can"] or {}).get("ma_bds") if buoc not in ("tim_nha", "xem_nha") else None, ma_kh or p["phieu"].get("ma_kh"), dot)

    def _giao_dich(self, p, cau, s, kh, ngay):
        ma = kh or (p["phieu"].get("ma_kh") if re.search(r"\bkhach (?:hang )?(?:nay|do|ay|tren|vua roi)\b|\bcua khach\b", s) else None)
        if not self._that or not ma:
            return None
        from luat_rag.soi_khach import lien_quan
        if not lien_quan(cau):
            return None
        from dien_ho_so.hoi_ho_so import giao_dich
        try:
            return giao_dich(ma, dt.date.fromisoformat(ngay))
        except Exception:
            return None

    def _dau_hieu(self, tin):
        if not self.soi:
            return []
        from luat_rag.dau_hieu import xet
        return xet(tin)

    def _soi_luat(self, p, tin, dau, bds_moi, buoc, ngay, phan):
        from luat_rag import dau_hieu as D
        can, ds = {}, []
        if bds_moi:
            tim = D.xet_can(bds_moi)
            for m, ma in tim.items():
                if len(bds_moi) > 1 and m in ("khong_so", "quy_hoach"):
                    continue
                moi = [x for x in ma if (m, x) not in p["da_nhac"]]
                if moi:
                    can[m] = moi
        loi = [m for m in dau if (m, "") not in p["da_nhac"]]
        if buoc in D.THEO_BUOC and D.THEO_BUOC[buoc] not in dau and (D.THEO_BUOC[buoc], "") not in p["da_nhac"] and not {"mat_coc"} & set(dau):
            loi.append(D.THEO_BUOC[buoc])
        luat = next((r for r in phan if r["tro_ly"] == "luat" and r["trang_thai"] == "ok"), None)
        if luat:
            da = {(x.get("so_hieu"), str(x.get("dieu"))) for x in luat["phieu"].get("luat") or []}
            loi = [m for m in loi if m == "vi_bang" or not self._cung_dieu(D, m, da)]
        ds = sorted(dict.fromkeys([*loi, *can]), key=lambda m: D.BANG[m][0] != "canh_bao")
        them = self._tien_coc(p, tin)
        ton = [x for m, x in p["ton"].items() if m not in ds] if buoc in ("dat_coc", "ky_hd") else []
        if ton:
            them.append("Các điểm đã cảnh báo, cần xử lý xong trước khi đi tiếp: " + "; ".join(ton) + ".")
        try:
            r = D.viet(ds, ngay, can=can, them=them) if ds else ket_qua("luat", "\n".join(them), them={"cach": "dấu hiệu", "dau_hieu": [], "muc": "canh_bao"}) if them else None
        except Exception as e:
            r = ket_qua("luat", f"Phần cảnh báo pháp lý gặp lỗi: {type(e).__name__}: {e}", "loi")
        if not r:
            return phan
        for m in ds:
            p["da_nhac"] |= {(m, x) for x in can.get(m, [])} | ({(m, "")} if m in loi else set())
            if D.BANG[m][0] == "canh_bao" and (m in loi or len(bds_moi) == 1):
                p["ton"][m] = (D.TEN_CAN.get(m) if m in can else None) or D.BANG[m][1]
        if luat and luat["nguon"]:
            n = len(luat["nguon"])
            doi = lambda c: re.sub(r"\[L(\d+)\]", lambda x: f"[L{int(x[1]) + n}]", c)
            r["tra_loi"], r["nguon"] = doi(r["tra_loi"]), [{**x, "ma": doi(x["ma"])} for x in r["nguon"]]
            r["them"]["doc_dieu"] = {doi(m): js for m, js in (r["them"].get("doc_dieu") or {}).items()}
        r["them"]["tieu_de"] = "Cảnh báo pháp lý" if r["them"].get("muc") == "canh_bao" else "Lưu ý pháp lý"
        if any(D.BANG[m][0] == "canh_bao" for m in loi):
            return [r, *phan]
        i = max((i for i, x in enumerate(phan) if x["tro_ly"] in ("dat", "luat")), default=-1) + 1
        return [*phan[:i], r, *phan[i:]]

    @staticmethod
    def _cung_dieu(D, m, da):
        from luat_rag.tro_ly import kho
        return any((kho().vb[vb]["so_hieu"], d) in da for vb, d, _ in D.BANG[m][6])

    @staticmethod
    def _thue_tiep(p, tin):
        from luat_rag.tinh_thue import chi_gia, la_tiep
        return bool(p["thue"].get("vua") and la_tiep(tin, p["thue"].get("hoi_bang")) and not (p["cho_duyet"] and p["can"] and chi_gia(tin)))

    @staticmethod
    def _chi_hoi_thue(tin, s):
        from luat_rag.tinh_thue import hoi_thue
        return bool(len(s.split()) <= 25 and hoi_thue(tin) and re.search(HOI + r"|\btinh\b", s) and not re.search(r"\b(?:tim|kiem|loc|so sanh|soan|lap|dien|giay|ho so|thu tuc|kh ?\d+)\b(?! tich)", s))

    @staticmethod
    def _nhin_gia(p, tin, tu_giay):
        from luat_rag.tinh_thue import doc_gia
        if tu_giay:
            p["gia_moi"] = False
        elif so_nho.la_chot(tin) and doc_gia(tin):
            p["gia_moi"] = True

    @staticmethod
    def _gia_nhap(ds, giay_xem):
        from dien_ho_so import dien
        from luat_rag.tinh_thue import doc_gia
        for x in sorted(ds, key=lambda x: giay_xem not in (x.get("id"), x.get("giay"))):
            ten = doc_gia(x["ten"])
            for lo in reversed(x.get("sua") or []):
                for op in reversed(lo.get("op") or []):
                    if g := doc_gia(str(op.get("chu") or "")):
                        return g, "dòng bạn sửa trong bản nháp", ten
            try:
                dong = dien.dung(x)[1].dong()
            except Exception:
                continue
            if g := next((g for y in dong if kd(y["chu"]) != kd(x["ten"]) and (g := doc_gia(y["chu"]))), None):
                return g, "ghi trong bản nháp", ten
            if ten:
                return ten, "ghi trong tên bản nháp", None
        return None, "", None

    def _tinh_thue(self, p, cau, s, kh, phien, giay_xem, tiep):
        from luat_rag import tinh_thue as T
        if not tiep and not T.hoi_thue(cau):
            return None
        can = self._can(cau, p) or {}
        can = so_nho.lay_can(p, can["ma_bds"]) if can.get("ma_bds") else {}
        ma, nho = can.get("ma_bds"), p["thue"]
        if ma and nho.get("ma") not in (None, ma) or re.search(r"\b(?:can|nha|manh|lo|dat) khac\b", s) and not tiep:
            nho["du_kien"] = {}
        nho["ma"] = ma or nho.get("ma")
        moi = T.doc_du_kien(cau, nho.get("hoi_bang"))
        if tiep and "duy_nhat" in moi:
            moi.pop("loai", None)
        gia_dinh = re.search(GIA_DINH, unicodedata.normalize("NFC", cau).lower())
        so_lieu = {k: v for k, v in moi.items() if k in ("bang_m2", "bang_tong", "dt")}
        cu = {k: v for k, v in (nho.get("du_kien") or {}).items() if not (k == "bang_tong" and "bang_m2" in moi or k in ("bang_m2", "dt") and "bang_tong" in moi or k == "kieu" and moi.get("than") is False)}
        nho["du_kien"] = {**cu, **({} if gia_dinh else so_lieu if re.search(HOI, s) else moi)}
        d = {**cu, **moi}
        cac = []
        if g := T.doc_gia(cau, True):
            cac.append((g, "bạn vừa nêu"))
        khac_can = bool(ma and p["can"] and ma != p["can"]["ma_bds"])
        nhap, tu_nhap, ten = (None, "", None) if khac_can or kh else self._gia_nhap(self.ban_nhap(phien)[0], giay_xem)
        nhan = None if kh else so_nho.gia_chot(p, ma)
        hai = [(nhap, tu_nhap), (nhan, "bạn nêu trong cuộc trò chuyện")]
        cac += [x for x in (hai[::-1] if p["gia_moi"] else hai) if x[0]]
        if not kh and can.get("gia_vnd"):
            cac.append(((int(can["gia_vnd"]), False), f"giá rao của {ma}, chưa phải giá chốt"))
        elif not kh and (can.get("gia_tu_vnd") or can.get("gia_den_vnd")):
            cac.append(((int(can.get("gia_tu_vnd") or can["gia_den_vnd"]), "tu" if can.get("gia_tu_vnd") and not can.get("gia_den_vnd") else "khoang"), f"giá ước chừng trong tin rao của {ma}, chưa phải giá chốt"))
        if cac:
            (so, uoc), tu = cac[0]
            d.update(gia=so, uoc="khoang" if uoc is True else uoc or None, nguon_gia=tu)
            if tu != "bạn vừa nêu" or so_nho.la_chot(cau):
                if ten and ten[0] != so:
                    d["lech"] = f"Tên giấy vẫn ghi {T.tien(ten[0])}, bạn kiểm lại."
                elif nhap and nhap[0] != so:
                    d["lech"] = f"Bản nháp vẫn ghi {T.tien(nhap[0])}, bạn kiểm lại."
        if "loai" not in d:
            chu = [can.get("loai") or "", *(x["ten"] for x in ([] if khac_can or kh else self.ban_nhap(phien)[0])), *(c["tin"] for c in reversed(so_nho._tu_ngat(p)) if not khac_can and not kh)]
            d["loai"] = next((x["loai"] for c in chu if (x := T.doc_du_kien(c)).get("loai") and "duy_nhat" not in x), None)
        if "dt" not in d and can.get("dien_tich_m2") and (p["can"] or "tin rao" in d.get("nguon_gia", "") or "giá rao" in d.get("nguon_gia", "")):
            d.update(dt=float(can["dien_tich_m2"]), dt_tin=True)
        if p["du_an"]:
            d["chu_dau_tu"] = True
        if kh and "gia" not in d:
            return None
        return {**d, "tiep": bool(tiep), "giai_thich": not tiep and T.can_giai_thich(cau)}

    @staticmethod
    def _tien_coc(p, tin):
        from dien_ho_so.doc_tin_nhan import cac_so_tien
        s, b = kd(tin), p["can"] or next(iter(p["phieu"].get("bds") or []), {}) if len(p["phieu"].get("bds") or []) == 1 or p["can"] else {}
        gia = (b or {}).get("gia_vnd")
        m = re.search(r"\bcoc\b.*|\b\d[\d.,]* ?(?:tr|trieu|ty|ti)\w*(?: \w+){0,2} (?:tien )?coc\b", s)
        so = sorted(cac_so_tien(tin)) if m else []
        if not gia or len(so) != 1 or not 0 < so[0] < gia:
            return []
        t = round(so[0] / gia * 100, 1)
        chu = f"Tiền cọc {so[0]:,} đồng bằng {f'{t:g}'.replace('.', ',')}% giá rao của {b['ma_bds']} ({gia:,} đồng).".replace(",000", ".000")
        chu = re.sub(r"(?<=\d),(?=\d{3}\b)", ".", chu)
        if "chu dau tu" in s and t > 5:
            chu += " Mức này vượt giới hạn 5% áp dụng khi chủ đầu tư thu cọc."
        return [chu]

    @staticmethod
    def _lenh_sua(p, tin, s):
        from dien_ho_so import sua_giay
        if p["cho_duyet"]:
            if p.get("hoi_sua") and sua_giay.tra_loi(tin):
                return True
            return not re.search(MO_LAI, s) and (sua_giay.la_lenh(tin) or bool(p.get("vua_sua") and (sua_giay.la_thoi(tin) or sua_giay.doc_dinh_chinh(tin) or sua_giay.nhac_lai(tin))))
        return bool(p["da_luu"] and sua_giay.la_lenh(tin) and re.search(r"\b(?:dong|y|khoan|doan) \d+ (?:trong |cua )?(?:dieu|muc)\b|\b(?:sua|xoa|them vao|in dam) (?:dong |tieu de )?(?:dieu|muc) \d", s))

    @staticmethod
    def _lenh_duyet(tin, buoc=None):
        s = kd(tin).strip()
        from dien_ho_so.tu_soan import la_sua_noi_dung
        if la_sua_noi_dung(tin) and not re.search(HOI, s):
            return True
        if re.match(r"(?:toi )?(?:dong y|xac nhan|duyet|ok|oke|thoi)\b", s) and (re.search(TIEP + "|" + HOI, s) or "dat" in theo_tu_khoa(tin) or re.search(r"\bkhong (?:mua|lay|ung)\b", s) or len(s.split()) > 4 and doc_buoc(tin, buoc) not in (None, buoc)):
            return False
        return bool(re.match(r"(?:toi )?(?:dong y|xac nhan|duyet|ok|oke|xuat|huy|thoi|bo |xoa |sua |doi |them |can them |khong can )", s + " ") or re.match(r"[a-z]\w*(?:\.\w+)?\s*=", s))
