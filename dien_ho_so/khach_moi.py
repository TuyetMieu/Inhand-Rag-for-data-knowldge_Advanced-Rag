import contextlib
import ctypes
import ctypes.wintypes as W
import datetime as dt
import json
import os
import re
import sys
import threading

from dien_ho_so import cau_hinh
from dien_ho_so.doc_tin_nhan import chuan_hoa, doc_tin, goi_model, kd

from db import truy_van as q
from db.nap_excel import che, khong_dau

NGUON = "Tạo từ app"
COT = {"ho_ten": "ho_ten", "gioi_tinh": "gioi_tinh", "cccd": "cccd_che", "noi_cap": "noi_cap_cccd", "sdt": "sdt_che", "hon_nhan": "tinh_trang_hon_nhan", "vo_chong": "ho_ten_vo_chong",
       "cccd_vo_chong": "cccd_vo_chong_che", "nguoi_uy_quyen": "nguoi_duoc_uy_quyen"}
NHAN = {"ho_ten": "họ tên", "gioi_tinh": "giới tính", "ngay_sinh": "ngày sinh", "cccd": "số CCCD", "ngay_cap": "ngày cấp CCCD", "noi_cap": "nơi cấp CCCD", "dia_chi": "địa chỉ thường trú", "sdt": "số điện thoại",
        "email": "email", "hon_nhan": "tình trạng hôn nhân", "vo_chong": "họ tên vợ/chồng", "cccd_vo_chong": "CCCD vợ/chồng", "nguoi_uy_quyen": "người được ủy quyền"}
CAN = ("sdt", "cccd", "ngay_sinh", "ngay_cap", "noi_cap", "dia_chi", "hon_nhan")
_CHE = ("cccd", "sdt", "cccd_vo_chong")
_KHOA = threading.RLock()
_DUONG = [None]


class _Blob(ctypes.Structure):
    _fields_ = [("n", W.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]


def _dpapi(ham, b):
    vao, ra = _Blob(len(b), ctypes.cast(ctypes.create_string_buffer(b, len(b)), ctypes.POINTER(ctypes.c_char))), _Blob()
    if not getattr(ctypes.windll.crypt32, ham)(ctypes.byref(vao), None, None, None, None, 1, ctypes.byref(ra)):
        raise OSError("Không mở được kho khách mới: file được mã hóa bằng tài khoản Windows khác")
    try:
        return ctypes.string_at(ra.p, ra.n)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(ra.p, ctypes.c_void_p))


def _tep():
    return cau_hinh.KHO_TAI_LIEU / "khach_moi.bin"


def _doc():
    f = _tep()
    return json.loads(_dpapi("CryptUnprotectData", f.read_bytes())) if f.exists() else {}


def _ghi(d):
    f = _tep()
    f.parent.mkdir(parents=True, exist_ok=True)
    tam = f.with_suffix(".tam")
    tam.write_bytes(_dpapi("CryptProtectData", json.dumps(d, ensure_ascii=False).encode("utf-8")))
    os.replace(tam, f)


def day_du(ma_kh):
    x = _doc().get(ma_kh)
    if not x:
        return {}
    r = q._q("SELECT ho_ten, nguon FROM khach_hang WHERE ma_kh = %s", ma_kh)
    return dict(x["truong"]) if r and r[0]["nguon"].startswith(NGUON) and r[0]["ho_ten"] == x["truong"]["ho_ten"] else {}


@contextlib.contextmanager
def _ket_noi():
    import psycopg
    from psycopg.rows import dict_row
    from config import POSTGRES_URL
    with psycopg.connect(POSTGRES_URL, row_factory=dict_row, connect_timeout=8) as cn:
        if _DUONG[0]:
            cn.execute(f"SET search_path = {_DUONG[0]}, public")
        cn.execute("SET lock_timeout = '8s'")
        yield cn


@contextlib.contextmanager
def dung_thu():
    import psycopg
    from psycopg.rows import dict_row
    from config import POSTGRES_URL
    import shutil
    import tempfile
    ten, cu, kho = f"kiem_{os.getpid()}", q._CN, cau_hinh.KHO_TAI_LIEU
    tam = tempfile.mkdtemp() if kho == cau_hinh.GOC / "kho_tai_lieu" else None
    with psycopg.connect(POSTGRES_URL, autocommit=True) as c:
        c.execute(f"CREATE SCHEMA {ten}")
    try:
        with psycopg.connect(POSTGRES_URL, autocommit=True) as c:
            c.execute(f"CREATE TABLE {ten}.khach_hang (LIKE public.khach_hang INCLUDING ALL)")
            c.execute(f"INSERT INTO {ten}.khach_hang SELECT * FROM public.khach_hang")
            c.execute(f"UPDATE {ten}.khach_hang SET ho_ten = 'Khách App ' || ma_kh, ho_ten_khong_dau = 'khach app ' || lower(ma_kh), cccd_che = NULL, sdt_che = NULL WHERE nguon LIKE %s", (NGUON + "%",))
        _DUONG[0] = ten
        if tam:
            cau_hinh.KHO_TAI_LIEU = type(kho)(tam)
        q._CN = psycopg.connect(POSTGRES_URL, row_factory=dict_row, autocommit=True)
        q._CN.execute(f"SET search_path = {ten}, public")
        q._CN.execute("SET default_transaction_read_only = on")
        yield ten
    finally:
        if q._CN is not cu and q._CN is not None:
            q._CN.close()
        q._CN, _DUONG[0], cau_hinh.KHO_TAI_LIEU = cu, None, kho
        if tam:
            shutil.rmtree(tam, ignore_errors=True)
        with psycopg.connect(POSTGRES_URL, autocommit=True) as c:
            c.execute(f"DROP SCHEMA {ten} CASCADE")


def ma_ke():
    return f"KH{q._q('SELECT max(substr(ma_kh, 3)::int) AS n FROM khach_hang')[0]['n'] + 1:03d}"


def la_moi(ma_kh):
    return not q._q("SELECT 1 AS co FROM tinh_trang WHERE ma_kh = %s", ma_kh)


def _cot(t):
    r = {COT[k]: che(v) if k in _CHE else v for k, v in t.items() if k in COT and v}
    if t.get("nguoi_uy_quyen"):
        r["co_uy_quyen"] = True
    return r


def tim_trung(t, cn=None):
    hoi = (lambda s, *a: cn.execute(s, a).fetchall()) if cn else q._q
    ra = []
    for x in hoi("SELECT ma_kh, ho_ten, ho_ten_khong_dau, cccd_che, sdt_che FROM khach_hang ORDER BY ma_kh"):
        cung_ten = x["ho_ten_khong_dau"] == khong_dau(t["ho_ten"])
        cccd, sdt = (t.get(k) and x[c] and che(t[k]) == x[c] for k, c in (("cccd", "cccd_che"), ("sdt", "sdt_che")))
        khac = any(t.get(k) and x[c] and che(t[k]) != x[c] for k, c in (("cccd", "cccd_che"),))
        if cccd and cung_ten:
            ra.append((x["ma_kh"], x["ho_ten"], "cùng họ tên và số CCCD"))
        elif cccd:
            ra.append((x["ma_kh"], x["ho_ten"], "số CCCD giống phần đầu và phần cuối"))
        elif cung_ten and sdt:
            ra.append((x["ma_kh"], x["ho_ten"], "cùng họ tên và số điện thoại"))
        elif cung_ten and not khac:
            ra.append((x["ma_kh"], x["ho_ten"], "cùng họ tên"))
    return ra


def tao(t, hom_nay=None):
    hom_nay = hom_nay or cau_hinh.hom_nay()
    t = {k: v for k, v in t.items() if k in NHAN and v}
    with _KHOA, _ket_noi() as cn:
        cn.execute("LOCK TABLE khach_hang IN SHARE ROW EXCLUSIVE MODE")
        d, so = _doc(), cn.execute("SELECT COALESCE(max(substr(ma_kh, 3)::int), 0) AS n FROM khach_hang").fetchone()["n"]
        so = max([so, *(int(m[2:]) for m, x in d.items() if x.get("noi") == _DUONG[0])]) + 1
        if so > 999:
            raise ValueError("Đã hết mã khách ba chữ số (KH999)")
        ma = f"KH{so:03d}"
        c = {"ma_kh": ma, "ho_ten_khong_dau": khong_dau(t["ho_ten"]), **_cot(t), "nguon": f"{NGUON} {hom_nay:%d/%m/%Y}"}
        cn.execute(f"INSERT INTO khach_hang ({', '.join(c)}) VALUES ({', '.join(['%s'] * len(c))})", list(c.values()))
        d[ma] = {"truong": t, "ngay": hom_nay.isoformat(), "noi": _DUONG[0]}
        _ghi(d)
    return ma


def bo_sung(ma_kh, t):
    t = {k: v for k, v in t.items() if k in NHAN and v}
    with _KHOA, _ket_noi() as cn:
        d = _doc()
        if ma_kh not in d:
            raise LookupError(f"{ma_kh} không phải khách tạo từ app, tôi không sửa dữ liệu gốc")
        c = _cot(t)
        if "ho_ten" in t:
            c["ho_ten_khong_dau"] = khong_dau(t["ho_ten"])
        if c and not cn.execute(f"UPDATE khach_hang SET {', '.join(f'{k} = %s' for k in c)} WHERE ma_kh = %s AND nguon LIKE %s", [*c.values(), ma_kh, NGUON + "%"]).rowcount:
            raise LookupError(f"Không còn khách {ma_kh} tạo từ app trong CSDL")
        d[ma_kh]["truong"].update(t)
        _ghi(d)


def nap_lai():
    them, vuong = [], []
    with _KHOA, _ket_noi() as cn:
        cn.execute("LOCK TABLE khach_hang IN SHARE ROW EXCLUSIVE MODE")
        co = {x["ma_kh"]: x["ho_ten"] for x in cn.execute("SELECT ma_kh, ho_ten FROM khach_hang").fetchall()}
        for ma, x in sorted(_doc().items()):
            t = x["truong"]
            if x.get("noi") != _DUONG[0] or co.get(ma) == t["ho_ten"]:
                continue
            if ma in co:
                vuong.append(ma)
                continue
            c = {"ma_kh": ma, "ho_ten_khong_dau": khong_dau(t["ho_ten"]), **_cot(t), "nguon": f"{NGUON} {dt.date.fromisoformat(x['ngay']):%d/%m/%Y}"}
            cn.execute(f"INSERT INTO khach_hang ({', '.join(c)}) VALUES ({', '.join(['%s'] * len(c))})", list(c.values()))
            them.append(ma)
    return them, vuong


_TAO = (r"\bkhach (?:hang )?(?:nay )?(?:la )?moi\b(?! (?:gui|dua|nop|chuyen|nhan|ky|coc|quet|bao|goi|xem))|\b(?:them|tao|luu|nhap|dang ky)(?: \w+){0,2} khach(?: hang)?\b(?! kh ?\d)")
_HOI = r"\?|\bgiay (?:to )?(?:gi|nao)\b|\b(?:can|lam|nop) (?:nhung )?gi\b|\bthu tuc\b|\bquy trinh\b|\bbao nhieu\b|\bkhach nao\b|\bthe nao\b|\bnhu nao\b|\bra sao\b|\bkhach (?:hang )?moi (?:khong|chua)\b|\bphai lam\b"
_DAU = {"ten", "la", "anh", "chi", "ong", "ba", "co", "chu", "em", "bac", "moi", "hang", "khach", "tao", "them", "nguoi"}
_HET = {"so", "sinh", "dia", "cccd", "cmnd", "sdt", "email", "ngay", "que", "o", "tai", "va", "muon", "dien", "mua", "can", "nam", "nu"}


_QUAN = {"ba dinh", "hoan kiem", "tay ho", "long bien", "cau giay", "dong da", "hai ba trung", "hoang mai", "thanh xuan", "ha dong", "nam tu liem", "bac tu liem", "thanh tri", "gia lam", "dong anh", "soc son", "hoai duc", "dan phuong", "thanh oai", "thuong tin", "me linh", "son tay", "ha noi", "vinhomes smart city", "smart city"}
_HO = set("nguyen tran le pham hoang huynh phan vu vo dang bui do ho ngo duong ly trinh dinh lam doan mai luong luu dao truong ha cao thai chu ta quach phung to kieu tong la kim vuong tang trieu thach bach nghiem khuc giap ninh lu trang on au mac tu han khong diep ung than vi cu lo quan hua doi quang tieu giang nhu cam nong".split())
_DUNG_TEN = {"mua", "muon", "can", "tim", "dang", "dinh", "o", "tai", "so", "sdt", "cccd", "cmnd", "dien", "co", "thue", "xem", "da", "vua", "moi", "hoi", "quan", "sinh", "nay", "va", "kiem", "ngan", "tam", "khoang", "email", "ung", "chot", "nhe", "a", "a", "thi", "nhu", "voi", "gia", "dat", "coc", "dia", "la", "ten"}


def _ten_thuong(tin):
    m = re.search(r"(?<!\w)tên(?:\s+(?:là|:))?\s*:?\s+(.+)", tin, re.I)
    if not m:
        return None
    ten = []
    for x in m[1].split():
        w = x.strip(".,;:!?()")
        if not w.isalpha() or kd(w) in _DUNG_TEN and len(ten) >= 2 or not ten and kd(w) not in _HO:
            break
        ten.append(w.capitalize())
        if x[-1] in ".,;:!?)" or len(ten) == 5:
            break
    return " ".join(ten) if len(ten) >= 2 else None


def _ten_o(tin, i):
    ten = []
    for m in re.finditer(r"\S+", tin[i:]):
        w = m[0].strip(".,;:!?()\"“”")
        if not w or not w[0].isupper() or not w.isalpha() or len(w) > 1 and not w[1:].islower() and not w.isupper() or ten and kd(w) in _HET - {"nam", "ba", "can"}:
            break
        ten.append(w.capitalize() if w.isupper() and len(w) > 1 else w)
        if m[0][-1] in ".,;:!?)" or len(ten) == 6:
            break
    return " ".join(ten)


def _ten(tin, ca_cau=False):
    if ca_cau and len(_ten_o(tin, 0).split()) >= 2 and kd(tin.split()[0]) not in _DAU:
        return _ten_o(tin, 0)
    for m in re.finditer(r"(\w+)\s*[:,–-]?\s+(?=\S)", tin):
        if kd(m[1]) in _DAU:
            t = _ten_o(tin, m.end())
            while t and kd(t.split()[0]) in _DAU - {"ba", "chu", "la", "co"}:
                t = " ".join(t.split()[1:])
            if len(t.split()) >= 2 and not (kd(t) in _QUAN and kd(m[1]) not in ("ten", "la", "anh", "chi", "ong", "ba")):
                return t
    return _ten_thuong(tin)


def doc_nhanh(tin, hom_nay, ca_cau=False):
    t, so = {}, re.sub(r"(?<=\d)[ .\-](?=\d)", "", tin)
    s, ngay = kd(tin), r"(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4})"
    if x := _ten(tin, ca_cau):
        t["ho_ten"] = x
    for m in re.finditer(r"(?<!\d)\d{12}(?!\d)", so):
        t.setdefault("cccd_vo_chong" if re.search(r"\b(?:vo|chong)\b[^.;\n]{0,50}$", kd(so[:m.start()])) else "cccd", m[0])
    if m := re.search(r"(?<!\d)0\d{9}(?!\d)", so):
        t["sdt"] = m[0]
    elif m := re.search(r"(?:sdt|dien thoai|\bdt)\D{0,12}(\d{8,11})(?!\d)", kd(so)):
        t["sdt"] = m[1]
    if m := re.search(rf"\bsinh\b\D{{0,15}}{ngay}", s):
        t["ngay_sinh"] = m[1]
    if m := re.search(rf"\bcap\b\D{{0,15}}{ngay}", s):
        t["ngay_cap"] = m[1]
    if m := re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", tin):
        t["email"] = m[0]
    if m := re.search(r"(?:nơi cấp|cấp tại|cấp bởi|\btại|\bdo)\s*:?\s*((?:Cục|Công an|CA|Bộ)[^,.;\n]*?)(?:\s+cấp\b|(?=[,.;\n]|$))", tin, re.I):
        t["noi_cap"] = m[1].strip()
    if m := re.search(r"(?:địa chỉ|thường trú|hộ khẩu|(?<!căn )(?<!cái )(?<!ngôi )(?<!mua )(?<!tìm )(?<!thuê )(?<!xem )(?<!kiếm )(?<!cần )(?<!bán )nhà ở|sống ở|(?<!nhà )(?<!căn )ở tại)\s*(?:thường trú\s*)?(?:tại|ở|là|:)?\s*(.+?)(?=[,;.]?\s*(?:sđt|số điện|đt\b|điện thoại|cccd|cmnd|căn cước|email|sinh ngày|ngày sinh|đã kết hôn|độc thân|chưa kết hôn|muốn|cần)|[.;\n]|$)", tin, re.I):
        t["dia_chi"] = m[1].strip(" ,")
    if m := re.search(r"giới tính\s*:?\s*(nam|nữ)\b|(?:^|,)\s*(nam|nữ)\s*(?=,|$|\.)", tin, re.I):
        t["gioi_tinh"] = (m[1] or m[2]).capitalize()
    if re.search(r"doc than|chua (?:ket hon|vo|chong|lap gia dinh)|(?:da|moi) (?:ket hon|lap gia dinh|co (?:vo|chong))", s):
        t["hon_nhan"] = "Độc thân" if re.search(r"doc than|chua", re.search(r"doc than|(?:chua|da|moi) (?:ket hon|co|vo|chong|lap)", s)[0]) else "Đã kết hôn"
    for m in re.finditer(r"\b(?:vợ|chồng)\s*(?:anh ấy|chị ấy)?\s*(?:tên|là|:)*\s*(?:là\s+)?", tin, re.I):
        if len(x := _ten_o(tin, m.end())) and len(x.split()) >= 2:
            t["vo_chong"] = x
            if t.get("ho_ten") == x:
                t.pop("ho_ten")
    r = chuan_hoa({"y_dinh": "dien_giay", "truong": t}, tin, hom_nay)
    return {"truong": {k: v for k, v in r["truong"].items() if k in NHAN}, "can_xac_nhan": [x for x in r["can_xac_nhan"] if x["khoa"] in NHAN]}


_CAN_NHA = r"\b(?:mua|tim|thue|kiem|quan tam)\b|\b(?:can|muon|dinh|xem|hoi) (?:\w+ ){0,3}(?:nha|dat|can|chung cu|biet thu|lo)\b"


def la_ke(tin):
    s = kd(tin).strip()
    if re.search(r"\bkh ?0*\d", s) or re.search(r"\bchu (?:nha|dat|so|can)\b|\b(?:ben|nguoi) ban\b", s) or re.search(r"\b(?:khong|chua) co (?:\w+ )?khach\b", s):
        return False
    khach = re.search(r"\bkhach\b", s)
    co = khach and re.search(r"\b(?:co|gap|nhan|them|duoc) (?:\w+ ){0,3}khach\b", s)
    nhu_cau = re.search(_CAN_NHA, s)
    if not (co or khach and nhu_cau or re.match(r"(?:co )?(?:anh|chi|ong|ba|co|chu|bac) ", s) and re.search(r"\b(?:muon|can|dinh|dang|co nhu cau) (?:\w+ ){0,2}(?:mua|tim|thue)\b", s)):
        return False
    ten = _ten(tin)
    if ten:
        return kd(ten.split()[0]) in _HO or bool(re.search(r"\bten\b", s))
    return bool(khach and re.search(r"(?<!\w)tên\s+(?:là\s+)?[A-ZĐÀ-Ỹ]\w*", tin))


def nhu_cau(tin):
    m = re.search(r"(?<!\w)(?:(?:đang|muốn|cần|định|có nhu cầu|có ý định|nhờ)\s+)*(?:hỏi\s+)?(?:mua|tìm|thuê|kiếm|xem|cần|muốn|quan tâm)(?!\w)\s*(?:được\s+)?\S.*", tin, re.I | re.S)
    if x := re.search(r"(?<!\w)(?:ngân sách|tài chính|tầm tiền|thích)(?!\w)\s*\S.*", tin, re.I | re.S):
        m = x if not m or x.start() < m.start() else m
    if not m or re.search(r"\bda (?:\w+ )?$", kd(tin[:m.start()])):
        return None
    chu = re.split(r"[,;.]?\s*(?:sđt|số điện thoại|điện thoại|đt|cccd|cmnd|căn cước|email|sinh ngày|ngày sinh)(?!\w)|\s+cho (?:một |1 )?(?:anh |chị )?khách", m[0], flags=re.I)[0]
    return chu.strip() if re.search(r"\b(?:nha|dat|can|chung cu|biet thu|lo|manh|ty|ti|tr|trieu|quan)\b", kd(re.sub(r"(?i)(?<!\w)(?:đặt|dat(?= (?:tien )?(?:coc|cọc)))(?!\w)", "", m[0]))) else None


def ten_goi(tin):
    m = re.search(r"(?<!\w)[Tt]ên\s+(?:gọi\s+)?(?:là\s+)?(?:anh |chị |ông |bà |cô |chú )?(\w+)(?=\s|[,.;!]|$)", tin)
    khach = re.search(r"\bkhach\b", kd(tin)) and not re.search(r"\bchu (?:nha|dat|so|can)\b|\b(?:ben|nguoi) ban\b", kd(tin))
    return m[1] if m and khach and m[1][0].isupper() and m[1].isalpha() and not _ten(tin) else None


def la_tao(tin):
    s = kd(tin)
    if la_ke(tin):
        return True
    return bool(re.search(_TAO, s)) and not re.search(r"\b(?:khong|chua|dung|thoi) (?:\w+ )?(?:them|tao|luu|co) ", s) and (bool(_ten(tin)) or not re.search(_HOI, s))


def doc(tin, hom_nay, goi=goi_model, ca_cau=False):
    from tro_ly_chung.goi_api import LoiModel
    r = doc_nhanh(tin, hom_nay, ca_cau)
    con = re.sub(_TAO + r"|\b(?:co|toi|minh|em|vua|moi|mot|1|day|nhe|a|ten|la|vao|he thong|csdl|db|giup|cho|hang)\b", " ", kd(tin))
    if "ho_ten" not in r["truong"] and re.search(r"[a-z]{2,} [a-z]{2,}", con):
        try:
            m = doc_tin(tin, hom_nay, goi)
            for k, v in m["truong"].items():
                if k in NHAN:
                    r["truong"].setdefault(k, v)
        except LoiModel:
            pass
    return r


def tom_tat(ma_kh):
    t = day_du(ma_kh)
    return [f"{NHAN[k][0].upper() + NHAN[k][1:]}: {t[k]}" for k in NHAN if t.get(k) and k != "ho_ten"], [NHAN[k] for k in CAN if not t.get(k)]


if __name__ == "__main__":
    if sys.argv[1:] == ["nap_lai"]:
        a, b = nap_lai()
        print("Đã thêm lại: " + (", ".join(a) or "không có ai thiếu") + (f"\nKhông thêm được vì mã đã thuộc người khác: {', '.join(b)}" if b else ""))
    else:
        for ma, x in sorted(_doc().items()):
            print(ma, x["truong"]["ho_ten"], "tạo ngày", x["ngay"])
