import re
import unicodedata

from tro_ly_chung.hop_dong import ket_qua

TNCN, TRUOC_BA, TRAN = 2, 0.5, 500_000_000
CC = {
    "tncn": ("nd_253_2026", "57", "1", "thuế suất 2%"), "bang_dat": ("nd_253_2026", "57", "2", "bảng giá đất"), "bang_nha": ("nd_253_2026", "57", "3", "bảng giá đất"),
    "thoi_diem": ("nd_253_2026", "57", "5", "bên mua là người nộp thuế thay cho bên bán thì thời điểm xác định thu nhập tính thuế là thời điểm làm thủ tục"),
    "dong_so_huu": ("nd_253_2026", "57", "6", "đồng sở hữu"), "duy_nhat": ("nd_253_2026", "19", "1", "duy nhất"), "dk_duy_nhat": ("nd_253_2026", "19", "2", "183 ngày"),
    "than": ("nd_253_2026", "18", "1", "vợ với chồng"), "tb": ("nd_10_2022", "8", "1", "0,5%"), "tb_tran": ("nd_10_2022", "8", "8", "500 triệu"),
    "tb_dat": ("nd_10_2022", "7", "1", "a) Giá tính lệ phí trước bạ đối với đất"), "tb_nha": ("nd_175_2025", "1", "2", "đất gắn liền với nhà"), "tb_tang": ("nd_10_2022", "10", "10", "quà tặng"),
}
_SO = {"hai": 2, "ba": 3, "bon": 4, "nam": 5, "sau": 6}
_TIEN = re.compile(r"\d+(?:[.,]\d+)? ?(?:ty|ti|toi)\b(?: ruoi\b| ?\d{1,3}(?:(?= ?(?:trieu|tr)\b) ?(?:trieu|tr)|(?!\d|[.,]\d| ?(?:m2|met|m|ngay|thang|nam|can|nguoi|%)\b)))?|\d+(?:[.,]\d+)? ?(?:trieu|tr)\b|(?<![\d.,])\d{1,3}(?:\.\d{3}){2,4}(?!\d)|(?<!\d)\d{8,12}(?!\d)")
_CO_GIA = re.compile(r"\b(?:gia(?! (?:dinh|han|re|thue|coc|dat trong bang)\b)|chot|chuyen nhuong|ban(?! (?:giao|nhap|than|do)\b)|mua|sang ten)\b")
_CHAN = re.compile(r"\b(?:coc|dot|tra(?: gia)?|nop|(?<!hop )dong(?! y)|thanh toan|vay|duoi|tren|den|lai suat|tien lai|bot|giam(?: gia)?|moi gioi|thue|phi|gia (?:thue|coc|rao)|rao|doi|ung|con lai|phat|boi thuong)\b")
_BANG = re.compile(r"\bbang gia\b|\bgia (?:dat )?(?:cua )?(?:nha nuoc|uy ban|ubnd|tinh|thanh pho)\b|\bkhung gia\b")
_MOI_M2 = re.compile(r" ?(?:dong|d)? ?(?:/|mot |1 |moi |tren )\s*(?:1 )?m(?:2|et(?: vuong)?)?\b")
_UOC = re.compile(r"\b(?:khoang|tam|gan|hon|nhinh)(?: gia)? ?$")
BEN = r"(?:(?:bố|ba|cha) mẹ|bố(?! mẹ)|ba(?= (?:tôi|em|mình|ruột|chồng|vợ)(?!\w))|cha(?! mẹ)|mẹ|vợ(?! chồng)|chồng|con(?: đẻ| ruột| trai| gái| dâu| rể| nuôi)?|anh ruột|chị ruột|em ruột|anh chị em ruột|anh em ruột|chị em ruột|ông (?:nội|ngoại)|bà (?:nội|ngoại)|cháu (?:nội|ngoại))"
_NGOAI = r"(?!\s+(?:bạn|của bạn|người|khách|hàng xóm|đồng nghiệp|họ|số|nợ|đường))(?!\w)"


def chuan(tin):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(tin)).lower().replace("m²", "m2"))


def kd(tin):
    s = unicodedata.normalize("NFD", chuan(tin).replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def tien(n):
    n = int(round(n))
    for dv, ten, le in ((10 ** 9, "tỷ", 10 ** 6), (10 ** 6, "triệu", 10 ** 5)):
        if n >= dv and n % le == 0:
            nguyen, du = divmod(n, dv)
            thap = f"{du / dv:.3f}"[2:].rstrip("0")
            return f"{nguyen:,}".replace(",", ".") + (f",{thap}" if thap else "") + f" {ten}"
    return f"{n:,}".replace(",", ".") + " đồng"


def _so_tien(chu):
    s = chu.replace("ruoi", "").strip()
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?) ?(?:ty|ti|toi)(?: ?(\d{1,3})( ?(?:trieu|tr))?)?", s)
    if m:
        le = 0 if not m[2] else int(m[2]) * 10 ** 6 if m[3] else int(m[2]) * 10 ** (9 - len(m[2]))
        return round(float(m[1].replace(",", ".")) * 1e9) + le + (5 * 10 ** 8 if "ruoi" in chu else 0)
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?) ?(?:trieu|tr)", s)
    return round(float(m[1].replace(",", ".")) * 1e6) if m else int(re.sub(r"\D", "", s))


def _cac_tien(tin):
    s, cuoi, ra = kd(tin), 0, []
    for m in _TIEN.finditer(s):
        truoc, sau = s[max(cuoi, m.start() - 110):m.start()], s[m.end():]
        dau_cau = re.split(r"[;!?]|,(?= )|\.(?= )", truoc)[-1]
        m2 = _MOI_M2.match(sau)
        gan = lambda mau, chu=truoc: max((x.end() for x in mau.finditer(chu)), default=-1)
        ra.append({"so": _so_tien(m[0]), "m2": bool(m2), "bang": gan(_BANG, dau_cau) >= 0, "co_gia": gan(_CO_GIA), "chan": gan(_CHAN), "tim_gia": gan(re.compile(r"\b(?:gia(?! (?:dinh|han|re|thue|coc|rao)\b)|chot)\b")),
                   "coc_sau": bool(re.match(r" (?:dong )?(?:tien )?(?:dat )?coc\b", sau)), "uoc": bool(_UOC.search(truoc))})
        cuoi = m.end() + (m2.end() if m2 else 0)
    return ra


def doc_gia(tin, cau_hoi=False):
    for x in reversed(_cac_tien(tin)) if not cau_hoi else _cac_tien(tin):
        if x["m2"] or x["bang"] or x["coc_sau"] or x["so"] < 5 * 10 ** 7:
            continue
        diem = x["co_gia"] if cau_hoi else x["tim_gia"]
        if diem > x["chan"] or cau_hoi and x["chan"] < 0:
            return x["so"], x["uoc"]
    return None


def _than(c):
    if re.search(r"không phải (?:là )?(?:người thân|người nhà|họ hàng|trong gia đình)", c):
        return False
    vat = r"(?:lại|nhà|đất|căn này|mảnh này|căn nhà|mảnh đất|căn hộ|này|sổ)"
    mau = (rf"(?<!\w)giữa\s+{BEN}\s+(?:và|với)\s+{BEN}{_NGOAI}", r"(?<!\w)giữa (?:hai |2 )?vợ chồng(?!\w)|(?<!\w)vợ chồng (?:bán|tặng|sang tên|chuyển nhượng)(?: \w+){0,3} cho nhau",
           rf"(?<!\w)(?:bán|sang tên|chuyển nhượng|tặng|để lại|cho tặng)(?:\s+{vat}){{0,4}}\s+(?:cho\s+)?{BEN}{_NGOAI}", rf"(?<!\w)cho\s+{vat}(?:\s+{vat})?\s+(?:cho\s+)?{BEN}{_NGOAI}",
           rf"(?<!\w)(?:mua|nhận)(?:\s+(?:{vat}|tặng|cho|chuyển nhượng|thừa kế)){{0,4}}\s+(?:của|từ)\s+{BEN}{_NGOAI}",
           rf"(?<!\w)thừa kế\s+(?:\w+\s+){{0,3}}?(?:của|từ)\s+{BEN}{_NGOAI}", r"(?:bán|tặng|sang tên|chuyển nhượng)\s+(?:cho\s+)?(?:người thân ruột thịt|người trong nhà|trong gia đình)")
    return True if any(re.search(m, c) for m in mau) else None


def _so_chu(s):
    if re.search(r"\bmoi nguoi (?:mot|1) nua\b", s):
        return 2
    n = r"(\d{1,2}|hai|ba|bon|nam|sau)"
    m = re.search(rf"\b{n} (?:nguoi|anh em|chi em|anh chi em|vo chong|chu|dong so huu)\b(?: \w+){{0,4}} (?:dung ten|so huu|dong so huu|chung)\b|\b(?:dung ten|dong so huu|chung so|chung ten)(?: \w+){{0,3}} {n} (?:nguoi|anh em|chi em|vo chong|chu)\b", s)
    if m:
        so = m[1] or m[2]
        so = _SO.get(so) or int(so)
        return so if 2 <= so <= 20 else None
    return 2 if re.search(r"\bvo chong(?: \w+){0,3} (?:cung )?dung ten\b|\bdung ten(?: \w+){0,2} vo chong\b", s) else None


def _loai(c):
    c = re.sub(r"nhà đất|nhà nước|chủ nhà|nhà (?:nội|ngoại|chồng|vợ)|người nhà|đất đai|bảng giá (?:nhà|đất)|giá đất", " ", c)
    if re.search(r"đất trống|đất nền|(?:không|chưa) có nhà|đất nông nghiệp|đất vườn", c):
        return "dat"
    if re.search(r"(?<!\w)(?:nhà|căn hộ|chung cư|biệt thự|căn|liền kề)(?!\w)", c):
        return "nha"
    return "dat" if re.search(r"(?<!\w)(?:(?:mảnh|lô|thửa|miếng) (?:đất|này|đó)|đất)(?!\w)", c) else None


def doc_du_kien(tin, cho_bang=False):
    c, s, ra = chuan(tin), kd(tin), {}
    for x in _cac_tien(tin):
        co_bang = x["bang"] or cho_bang and x["m2"]
        if co_bang:
            ra["bang_m2" if x["m2"] else "bang_tong"] = x["so"]
    sach = re.sub(r"(?:/|mot |1 |moi |tren )\s*(?:1 )?m(?:2|et vuong)\b", " ", s)
    dt = re.findall(r"(\d+(?:[.,]\d+)?) ?(?:m2|met vuong)\b", sach)
    if dt and float(dt[0].replace(",", ".")) > 0:
        ra["dt"] = float(dt[0].replace(",", "."))
    if re.search(r"(?:không|chưa|chẳng) phải (?:\w+ ){0,5}duy nhất|còn (?:\w+ ){0,3}(?:nhà|căn|mảnh|lô|đất)(?: \w+){0,2} khác|có (?:hai|ba|bốn|nhiều|[2-9]) (?:căn |ngôi )?(?:nhà|căn|mảnh|lô)", c):
        ra["duy_nhat"] = False
    elif re.search(r"duy nhất|chỉ có (?:một|1|mỗi|đúng)(?: \w+){0,2} (?:nhà|căn|mảnh|đất|này)", c) and not re.search(r"(?:bên|người|khách) mua (?:\w+ ){0,3}(?:chỉ|duy)", c):
        ra["duy_nhat"] = True
    m = re.search(r"(?:sổ|giấy chứng nhận|cấp|sở hữu|đứng tên)(?: \w+){0,4} (\d{1,4}|một|hai|ba|bốn|năm|sáu) (ngày|tháng|năm)(?!\w)", c)
    if m:
        so = int(m[1]) if m[1].isdigit() else {"một": 1, **{"hai": 2, "ba": 3, "bốn": 4, "năm": 5, "sáu": 6}}[m[1]]
        if so < 1900:
            ra["so_ngay"] = so * {"ngày": 1, "tháng": 30, "năm": 365}[m[2]]
    if re.search(r"(?:bán|chuyển nhượng) (?:\w+ ){0,2}một phần", c):
        ra["mot_phan"] = True
    if (t := _than(c)) is not None:
        ra["than"] = t
    if re.search(r"thừa kế|di chúc", c):
        ra["kieu"] = "thua_ke"
    elif re.search(r"tặng", c) and not re.search(r"(?:không|chứ không) (?:phải )?tặng", c):
        ra["kieu"] = "tang"
    elif t and re.search(r"(?<!\w)(?:bán|mua)(?!\w)", c):
        ra["kieu"] = "ban"
    if n := _so_chu(s):
        ra["so_chu"] = n
    if re.search(r"(?:bên mua|người mua|khách)(?: \w+){0,3} (?:nộp|chịu|đóng|trả|lo)(?: \w+){0,3} (?:thay|hộ|hết|toàn bộ)(?!\w)|(?:bên mua|người mua|khách)(?: \w+){0,2} (?:chịu|lo) (?:cả |mọi |các )?(?:thuế|khoản thuế)", c):
        ra["mua_nop"] = True
    elif re.search(r"(?:bên bán|người bán|chủ nhà)(?: \w+){0,2} (?:tự )?(?:nộp|chịu|đóng|lo) (?:hết |toàn bộ )?thuế", c):
        ra["mua_nop"] = False
    if l := _loai(c):
        ra["loai"] = l
    if re.search(r"(?:mua|của|từ|với)(?: \w+){0,4} chủ đầu tư", c):
        ra["chu_dau_tu"] = True
    return ra


def hoi_thue(tin):
    c, s = chuan(tin), kd(tin)
    khong_dau = c == s
    co = re.search(r"(?<!\w)thuế(?!\w)|trước bạ|(?:chi phí|lệ phí|phí|tiền) (?:\w+ )?(?:sang tên|chuyển nhượng)", c) or khong_dau and re.search(r"\bthue (?:tncn|thu nhap|gi|bao nhieu|the nao)\b|\b(?:nop|dong|tinh|tien) thue\b|\btruoc ba\b|\bphi sang ten\b", s)
    khac = r"\bgia tri gia tang\b|\bgtgt\b|\bvat\b|\bmon bai\b|\bphi nong nghiep\b|\bthue su dung dat\b|\bdoanh nghiep\b|\bo to\b|\bxe\b|\bchung khoan\b|\bco phan\b|\bvon\b|\bluong\b|\bcho thue\b|\bdieu \d|\bnguyen van\b|\bmon bai\b|\btrung thuong\b"
    return bool(co) and not re.search(khac, s)


def can_giai_thich(tin):
    s = kd(tin)
    if re.search(r"\bo dau\b|\bkhi nao\b|\bbao gio\b|\bbao lau\b|\bthu tuc\b|\bho so\b|\bhan\b|\bphap ly\b|\bquy dinh\b|\btai sao\b|\bvi sao\b|\bphat\b|\brui ro\b|\blach\b|\btron\b|\bkhai\b|\bthue gi\b|\bnhung gi\b|\bcac loai\b", s):
        return True
    return not re.search(r"\bbao nhieu\b|\bmay tien\b|\bhet may\b|\btinh\b|\bmien\b|\bphai (?:nop|dong) (?:thue )?khong\b", s)


def la_tiep(tin, cho_bang=False):
    s, d = kd(tin), doc_du_kien(tin, cho_bang)
    if len(s.split()) > 30 or re.search(r"\b(?:tim|kiem|loc|soan|lap|dien(?! tich)|sua|xoa|hoan tac|cccd|kh ?\d+)\b", s):
        return False
    if {"bang_m2", "bang_tong", "duy_nhat", "than", "so_chu", "mua_nop", "mot_phan"} & set(d) or d.get("kieu") in ("tang", "thua_ke"):
        return True
    if doc_gia(tin, True) and re.search(r"\btinh (?:lai|theo|voi)\b|\bneu\b|\bthi (?:sao|the nao|bao nhieu)\b", s):
        return True
    if chi_gia(tin):
        return True
    return len(s.split()) <= 9 and bool({"dt", "loai", "so_ngay"} & set(d)) and not re.search(r"\?|\b(?:mua|xem|gia|coc|ky)\b", s)


def chi_gia(tin):
    s = kd(tin)
    return len(s.split()) <= 8 and not re.search(r"\?|\b(?:coc|mua|tim|bao nhieu)\b", s) and bool(doc_gia(tin) or len(s.split()) <= 4 and doc_gia(tin, True))


def _nguon(k, ngay):
    from luat_rag.dau_hieu import _doan
    vt, nguon, luat, doc = {}, [], [], {}

    def lay(khoa):
        if khoa in vt:
            return vt[khoa]
        vb, dieu, khoan, dau = CC[khoa]
        r = _doan(k, vb, dieu, khoan, ngay)
        if not r:
            return ""
        dong = [x for x in r[0]["trich"].split("\n") if dau in x]
        if not dong:
            return ""
        trich = dong[0].strip()
        vt[khoa] = f"[L{len(nguon) + 1}]"
        nguon.append({"ma": vt[khoa], **r[0], "trich": trich})
        luat.append({**r[1], "trich": trich})
        doc[vt[khoa]] = [j for j in k.theo_dieu[vb, dieu] if k.tu[j] <= ngay < k.den[j]]
        return vt[khoa]
    return lay, nguon, luat, doc


def _uoc(d, n):
    return {"tu": "từ khoảng ", "khoang": "khoảng "}.get(d.get("uoc") or "", "") + tien(n)


def _m2(x):
    return f"{x:g}".replace(".", ",")


def _bang(d):
    if d.get("bang_tong"):
        return d["bang_tong"], tien(d["bang_tong"])
    if d.get("bang_m2") and d.get("dt"):
        return round(d["bang_m2"] * d["dt"]), f"{tien(d['bang_m2'])}/m² × {_m2(d['dt'])} m²"
    return None, ""


def _phan_ban(d, lay, them):
    gia, (bang, cach_bang) = d["gia"], _bang(d)
    if d.get("than"):
        return "0 đồng", f"Miễn khi chuyển giữa người thân thuộc diện quy định {lay('than')}", 0
    nen, cach = gia, f"{_uoc(d, gia)} × 2% {lay('tncn')}"
    if bang and bang > gia:
        nen = bang
        cach = f"Giá hợp đồng thấp hơn bảng giá nên lấy bảng giá: {tien(bang)} × 2% {lay('tncn')}{lay('bang_nha' if d.get('loai') == 'nha' else 'bang_dat')}"
        if d.get("loai") == "nha":
            them.append("Bảng giá đất mới là phần đất. Phần nhà cũng được tính theo giá của tỉnh, nên thuế có thể cao hơn số trên.")
    elif not bang and not (d.get("duy_nhat") and d.get("so_ngay", 183) >= 183 and not d.get("mot_phan")):
        them.append(f"Số thuế bên bán đúng khi giá hợp đồng không thấp hơn bảng giá của tỉnh; thấp hơn thì tính theo bảng giá {lay('bang_nha' if d.get('loai') == 'nha' else 'bang_dat')}.")
    so = nen * TNCN // 100
    if d.get("duy_nhat"):
        dk = lay("duy_nhat") + lay("dk_duy_nhat")
        if d.get("so_ngay") is not None and d["so_ngay"] < 183:
            them.append(f"Nhà, đất duy nhất nhưng có sổ chưa đủ 183 ngày nên chưa được miễn {dk}.")
        elif d.get("mot_phan"):
            them.append(f"Bán một phần nhà, đất duy nhất thì phần bán đó không được miễn {dk}.")
        else:
            du = d.get("so_ngay") is not None
            them.append(f"Mức 0 đồng áp dụng khi đây là nhà, đất ở duy nhất{'' if du else ', có sổ từ 183 ngày'} và bán toàn bộ; không áp dụng với nhà hình thành trong tương lai. Thiếu một điều kiện thì bên bán nộp {_uoc(d, so)} {dk}.")
            return "0 đồng", f"Miễn vì là nhà, đất ở duy nhất {dk}", 0
    elif d.get("duy_nhat") is None and d.get("than") is None:
        them.append(f"Bên bán có thể được miễn khoản này nếu đây là nhà, đất ở duy nhất {lay('duy_nhat')}{lay('dk_duy_nhat')} hoặc bán cho người thân như vợ chồng, cha mẹ, con, anh chị em ruột {lay('than')}.")
    chu = _uoc(d, so)
    if n := d.get("so_chu"):
        chu += f", mỗi người {_uoc(d, so / n)}"
        cach += f"; {n} người cùng đứng tên, chia đều {lay('dong_so_huu')}"
        them.append("Đang chia đều cho các chủ. Có giấy tờ ghi tỷ lệ khác thì mỗi người nộp theo tỷ lệ của mình.")
    return chu, cach, so


def _phan_mua(d, lay, them, hoi):
    gia, (bang, cach_bang) = d["gia"], _bang(d)
    if d.get("than") and d.get("kieu") in ("tang", "thua_ke"):
        return "0 đồng", f"Miễn khi {'tặng cho' if d['kieu'] == 'tang' else 'thừa kế'} giữa người thân thuộc diện quy định {lay('tb_tang')}", 0
    if d.get("than") and not d.get("kieu"):
        them.append(f"Nếu là tặng cho hoặc thừa kế giữa người thân thì được miễn cả lệ phí trước bạ {lay('tb_tang')}; mua bán thì vẫn nộp.")
    m = lay("tb")

    def ra(nen):
        so = nen * 5 // 1000
        return (TRAN, f" (tối đa 500 triệu một lần {lay('tb_tran')})") if so > TRAN else (so, "")
    if d.get("loai") == "nha" and gia:
        nen = max(gia, bang or 0)
        so, tran = ra(nen)
        if bang and bang > gia:
            them.append("Trước bạ của bên mua đang tính trên bảng giá đất; phần nhà theo giá của tỉnh sẽ cộng thêm.")
            return _uoc(d, so) + " trở lên", f"{tien(nen)} × 0,5%{tran} {m}{lay('tb_nha')}", so
        them.append(f"Trước bạ tính trên giá hợp đồng khi giá này cao hơn giá của tỉnh và hợp đồng ghi chung giá nhà với đất {lay('tb_nha')}.")
        return _uoc(d, so), f"{_uoc(d, nen)} × 0,5%{tran} {m}{lay('tb_nha')}", so
    if bang:
        so, tran = ra(bang)
        if d.get("loai") is None:
            them.append("Trước bạ đang tính như đất trống. Nếu có nhà trên đất và hợp đồng ghi chung một giá thì tính theo giá hợp đồng khi giá đó cao hơn giá của tỉnh.")
        return tien(so), f"Bảng giá đất: {cach_bang} × 0,5%{tran} {m}{lay('tb_dat')}", so
    thieu = "giá đất trong bảng giá của tỉnh" + ("" if d.get("dt") else " và diện tích")
    if d.get("loai") == "dat":
        hoi.append(f"Giá đất theo bảng giá của tỉnh{'' if d.get('dt') else ' và diện tích'}, ví dụ nhắn “bảng giá 20 triệu/m2, 100 m2”.")
        return "Chưa tính được", f"Bảng giá đất × 0,5% {m}{lay('tb_dat')}, cần {thieu}; đất trống không lấy giá hợp đồng", None
    so, tran = ra(gia)
    hoi.append("Đây là đất trống hay có nhà trên đất? Đất trống thì cần thêm giá đất theo bảng giá của tỉnh và diện tích.")
    return f"{_uoc(d, so)} nếu có nhà", f"Có nhà: {_uoc(d, gia)} × 0,5%{tran} {m}{lay('tb_nha')}. Đất trống: tính theo bảng giá đất {lay('tb_dat')}", None


def tinh(d, ngay, k=None):
    from luat_rag.tro_ly import kho
    d, k = {**d}, k or kho()
    lay, nguon, luat, doc = _nguon(k, ngay)
    mien_het = d.get("than") and d.get("kieu") in ("tang", "thua_ke")
    if not d.get("gia") and not mien_het or d.get("kieu") in ("tang", "thua_ke") and not d.get("than") or not (lay("tncn") and lay("tb")):
        return None
    if mien_het or d.get("than"):
        nguon.clear(), luat.clear(), doc.clear()
        lay, nguon, luat, doc = _nguon(k, ngay)
    d["gia"] = d.get("gia") or 0
    them, hoi = [], []
    if d.get("chu_dau_tu"):
        lay, nguon, luat, doc = _nguon(k, ngay)
        hang = [("Thuế khi bán", "Chủ đầu tư", "Không áp mức 2% của cá nhân", "Không thuộc phần này"),
                ("Lệ phí trước bạ", "Bên mua", f"Mức 0,5% {lay('tb')}", "Chưa tính được")]
        them.append("Mua của chủ đầu tư thì giá thường gồm thuế giá trị gia tăng và phí bảo trì. Tôi chưa đủ dữ liệu để tách các khoản này nên chưa tính ra tiền.")
        so = {"ban": None, "mua": None}
    else:
        a, ca, sa = _phan_ban(d, lay, them)
        b, cb, sb = _phan_mua(d, lay, them, hoi)
        thay = d.get("mua_nop") and sa
        chuyen = d.get("kieu") in ("tang", "thua_ke")
        hang = [("Thuế thu nhập cá nhân", "Người nhận" if chuyen else "Bên mua nộp thay bên bán" if thay else "Bên bán", ca, a), ("Lệ phí trước bạ", "Người nhận" if chuyen else "Bên mua", cb, b)]
        if thay:
            them.append(f"Bên mua trả tổng cộng {_uoc(d, sa + sb)}, gồm thuế nộp thay và trước bạ." if sb is not None else f"Bên mua trả {_uoc(d, sa)} tiền thuế nộp thay, cộng thêm lệ phí trước bạ.")
            them.append(f"Việc nộp thay cần ghi trong hợp đồng; thuế khi đó tính tại lúc làm thủ tục đăng ký {lay('thoi_diem')}.")
        so = {"ban": sa, "mua": sb}
    dau = ""
    if d["gia"]:
        dau = f"Tính theo giá {_uoc(d, d['gia'])}" + (f" ({d['nguon_gia']})" if d.get("nguon_gia") else "") + "."
        dau += " Đây là số tạm tính vì giá mới là ước chừng." if d.get("uoc") else ""
        dau += f" {d['lech']}" if d.get("lech") else ""
    if d.get("dt_tin") and d.get("bang_m2") and not d.get("bang_tong"):
        them.append(f"Diện tích {_m2(d['dt'])} m² lấy từ tin đăng; đối chiếu lại với sổ.")
    them.append("Chưa tính phí công chứng và phí làm sổ, vì dữ liệu chưa có mức thu.")
    dong = ["Số tiền phải nộp", *([dau] if dau else []), "| Khoản | Ai nộp | Cách tính | Số tiền |", *("| " + " | ".join(x) + " |" for x in hang), "", *("- " + x for x in them)]
    if hoi:
        dong += ["", "Cần bạn cho biết thêm", *("- " + x for x in hoi)]
    return {"chu": "\n".join(dong), "nguon": nguon, "luat": luat, "doc_dieu": doc, "so": so, "hoi_bang": bool(hoi), "ngay": ngay}


def can_cu(x):
    return "Căn cứ:\n" + "\n".join(f"{g['ma']} {g['tieu_de']}" for g in x["nguon"])


def viet(x):
    from luat_rag.tro_ly import MIEN_TRU, ngay_vn
    return ket_qua("luat", f"{x['chu']}\n\n{can_cu(x)}\n\nTính theo quy định tại ngày {ngay_vn(x['ngay'])}. {MIEN_TRU}", nguon=x["nguon"], canh_bao=[MIEN_TRU], phieu={"luat": x["luat"]},
                   them={"cach": "tính thuế", "doc_dieu": x["doc_dieu"], "ngay": x["ngay"], "tinh_thue": {**x["so"], "hoi_bang": x["hoi_bang"]}})
