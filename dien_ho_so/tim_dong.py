import re

from dien_ho_so import bo_sua_van_ban as B, sua_giay as S

CUNG_BEN = {"ban": ("ban", "nhan dat coc", "nhan coc", "chuyen nhuong", "giao tien ban"), "mua": ("mua", "dat coc", "nhan chuyen nhuong"), "chu nha": ("ban", "nhan dat coc"), "nhan coc": ("nhan dat coc", "nhan coc"), "nhan dat coc": ("nhan dat coc", "nhan coc")}
CUNG_TEN = {"sdt": ("dien thoai",), "so dien thoai": ("dien thoai",), "dt": ("dien thoai",), "cmnd": ("cccd", "cmnd"), "can cuoc": ("cccd", "can cuoc"), "so cccd": ("cccd",), "mail": ("email",), "thua dat": ("thua dat so",), "to ban do": ("to ban do so",)}
_LOAI = r"(?:dong|cau|doan|o|muc|phan|cho)"
_CUOI_GIAY = r"dong (?P<dau>dau(?: tien)?|cuoi(?: cung)?) (?:cua |trong |o )?(?:ca )?(?:hop dong|hdmb|giay|van ban|phieu|bien ban|ban nhap|file)(?: nay)?"
_MO_DAU = r"(?:phan |doan |cau |dong |loi )*mo dau"
_TACH = r"\s*(?:\b(?:thanh|sang|ghi la|ghi thanh)\b\s*:?|=>|->)\s*"
_TACH_NHE = r"\s+la\s+|\s*:\s*|\s+ghi\s+"
_DUOI = r"(?:\s+(?:di|nhe|giup toi|luon|a|nha))+[ .!]*$"


def so_muc(tin, ds=None):
    s = S.kd(tin)
    het = re.search(r"\bthanh\b|:|[\"“”\n]", s)
    het = het.start() if het else len(s)
    co = None if ds is None else {S._nhan_dau(x["chu"])[1] for x in ds if not x["bang"] and S._nhan_dau(x["chu"])[0] == "N"}
    for m in reversed(list(re.finditer(r"(?<![\w.,])(?P<loai>(?:cai )?(?:dong|cau|y|doan|so) (?:so )?)?(?P<n>\d{1,2}\.\d{1,2})\.?(?![\d\w]|[.,]\d| (?:ty|ti|trieu|tr|m2|m|met|thang|nam|phan tram|%))", s[:het]))):
        truoc = s[:m.start()].rstrip(" ,")
        if co is not None and m["n"] not in co:
            continue
        if not m["loai"] and not re.search(r"(?:^|\b(?:trong|o|tai|cua|thuoc|duoi|tren|sau|truoc|vao|den|toi|tu|va|voi|cuoi|dau|ca|dam|nghieng|chan))$", truoc):
            continue
        tin = tin[:m.start()] + f"mục {m['n']}" + tin[m.end():]
    return tin


def ca_giay(tin):
    tin = S.nfc(tin).strip()
    s = S.kd(tin)
    n = re.match(S._DEM, s).end()
    m = re.match(rf"(?:{S._SUA}|{S._XOA}|{S._VIEC_DINH})(?: lai)? {_CUOI_GIAY}(?=\s|$|[:,])", s[n:])
    return tin[n:] if m else None


def _dieu_theo_ten(tin, ds, chon):
    s = S.kd(tin)
    het = re.search(r"\bthanh\b|:|[\"“”\n]", s)
    s_ = s[:het.start() if het else None]
    if re.match(r"(?:\w+ ){0,3}?" + S._THEM + r"\b(?!.*\b(?:vao|cuoi|sau|truoc|trong) dieu)", s_):
        return tin, None
    for m in re.finditer(r"\b(?P<loai>dieu(?: khoan)?|muc|phan) (?P<ve>(?:(?:co ten|ten|noi ve|quy dinh ve|ve)(?: la)? )?)(?P<ten>\w+(?: \w+)*)", s_):
        if S.REF.match(s, m.start()) or re.match(r"(?:kien|chinh|tra|do|nay|kia|ay|vua|moi)\b", m["ten"]) or not m["ve"] and m["loai"] != "dieu":
            continue
        ten = re.split(r" (?:o|trong|cua|tai|thuoc) (?=dieu |muc |phan |khoan )", m["ten"])[0]
        if ten != m["ten"] and S.REF.search(s_, m.start("ten") + len(ten)):
            continue
        tu = ten.split()
        for n in range(len(tu), 0 if m["ve"] else 1, -1):
            cum = rf"(?<!\w){S._noi_tu(tu[:n])}(?!\w)"
            goc = " ".join(re.findall(r"\w+", tin[m.start("ten"):m.start("ten") + len(" ".join(tu[:n]))].lower()))
            co = [x for x in ds if not x["bang"] and S._nhan_dau(x["chu"])[0] == "D" and re.search(cum, S.kd(x["chu"])) and (S.kd(goc) == goc or f" {goc} " in f" {' '.join(re.findall(r'\w+', x['chu'].lower()))} ")]
            if len(co) > 1 and chon is not None:
                co = [x for x in co if x["id"] == chon] or co
            if len(co) > 1:
                return tin, {"hoi": f"có {len(co)} điều nói về “{' '.join(tin[m.start('ten'):m.end('ten')].split()[:n])}”, bạn muốn điều nào?", "chon": [x["id"] for x in co], "dong": [S._gon(x["chu"]) for x in co]}
            if co:
                cuoi = m.start("ten") + len(" ".join(tu[:n]))
                return f"{tin[:m.start()]}điều {S._nhan_dau(co[0]['chu'])[1]}{tin[cuoi:]}", None
    return tin, None


def chuan(tin, ds, chon=None):
    tin = so_muc(S.nfc(tin), ds)
    s = S.kd(tin)
    if m := re.match(r"(?:(?:trong|o|tai) )?dieu (\d+) (?:muc|phan|khoan|y) (\1\.\d+)(?=\s)", s):
        tin = f"mục {m[2]}{tin[m.end():]}"
    return _dieu_theo_ten(tin, ds, chon)


def dau_ben(ds):
    ra = []
    for i, x in enumerate(ds):
        c = S.kd(x["chu"])
        if x["bang"] or not re.match(r"\s*(?:\w{1,4}[.)]\s*)?(?:dai dien )?ben ", c) or len(c) > 200 or "ky, ghi" in c or re.search(r"\s{6,}ben ", c):
            continue
        goc = x["chu"][len(S._loi_dau(x["chu"])):]
        if " ".join(goc.split()[:2]).isupper() or re.search(r"goi (?:la|tat)|\(\s*ben [ab]\b", c):
            ra.append((i, c))
    return ra


def vung_ben(ds, ten):
    dau = dau_ben(ds)
    for t in dict.fromkeys((ten, *CUNG_BEN.get(ten, ()))):
        for n, (i, c) in enumerate(dau):
            if re.search(rf"\bben {re.escape(t)}\b", c):
                het = dau[n + 1][0] if n + 1 < len(dau) else len(ds)
                ngung = next((j for j in range(i + 1, het) if S._nhan_dau(ds[j]["chu"])[0] in ("D",) and not ds[j]["bang"]), het)
                return ds[i:ngung]
    return None


def _ben(c, ds):
    if m := re.search(r"[\s,]*\b(?:(?:cua|o|trong|ben phan|phan|cho) )*(?:ben (?P<ten>\w+(?: \w+){0,2})|(?P<chu>chu nha))$", c):
        ten = (m["ten"] or m["chu"]).split() if m["ten"] else [m["chu"]]
        if vung := vung_ben(ds, " ".join(ten)):
            return c[:m.start()], vung
    if m := re.match(r"(?:(?:cua|o|trong|phan) )*ben (?P<ten>\w+(?: \w+){0,2}?)[ ,]+(?=(?:dong|cau|o|cho|phan) )", c):
        if vung := vung_ben(ds, m["ten"]):
            return c[m.end():], vung
    return c, None


def _ben_nao(ds, x):
    i = next((n for n, y in enumerate(ds) if y["id"] == x["id"]), 0)
    dau = [j for j, _ in dau_ben(ds) if j <= i]
    if dau and not any(S._nhan_dau(y["chu"])[0] == "D" and not y["bang"] for y in ds[dau[-1] + 1:i + 1]):
        return S._gon(re.split(r"[(:]", ds[dau[-1]]["chu"][len(S._loi_dau(ds[dau[-1]]["chu"])):])[0], 50)
    return S.thuoc(ds, x["id"])


def theo_nhan(c, ds, chat=False):
    c = re.sub(r"^(?:(?:cai|noi dung|gia tri) )*(?:(?:dong|cau|o|muc|phan|cho|thong tin) )?", "", c).strip(" ,.")
    gon = re.sub(r"^(?:(?:ghi|co|ve|noi ve) )?(?:chu )?", "", c)
    return _khop_nhan(c, ds, chat) or (_khop_nhan(gon, ds, chat) if gon != c else [])


def _khop_nhan(c, ds, chat):
    tu = " ".join(re.findall(r"\w+", c))
    if not tu or len(tu) < 3:
        return []
    diem = []
    for x in ds:
        for o in S.cac_o(x["chu"]):
            n = S._chu_nhan(o["nhan"])
            ngan = S._chu_nhan(re.sub(r"\([^)]*\)", " ", o["nhan"]))
            d = 0
            for t in (tu, *CUNG_TEN.get(tu, ())):
                d = max(d, 4 if t in (n, ngan) else 3 if any(t == S._chu_nhan(k) for k in o["nhan"].split("/")) else 2 if n.startswith(t + " ") else 1 if f" {t} " in f" {n} " else 0)
            if d >= (3 if chat else 1) and not (d < 3 and len(tu) < 5):
                diem.append((d, x, o["nhan"]))
    cao = max((d for d, *_ in diem), default=0)
    return [(x, n) for d, x, n in diem if d == cao]


def _mot_dong(k):
    return k["ds"][0] if k and not k.get("hoi") and len(k["ds"]) == 1 else None


def _la_muc(x):
    return x and x.get("muc") and x["dau"] is not None and not x["dau"]["chu"].isupper()


def _co_cau(x):
    return bool(x["dau"] and x["than"] and S._nhan_dau(x["dau"]["chu"])[0] in ("N", "L") and not x["dau"]["chu"].isupper())


def _nhan_ref(c, ds, chon):
    m = S.REF.match(c)
    if not m or c[m.end():].strip(" ,."):
        return None
    cap = S._cap(m)
    if len(cap) > 1 and S._HANG[cap[-1][0]] == 4 and S._so(cap[-1][1]).isdigit():
        cha, _ = S.tim(S.REF.match(" ".join(f"{a} {b}" for a, b in reversed(cap[:-1]))), ds, chon)
        if _la_muc(cha) and not any(S._nhan_dau(y["chu"])[0] in ("N", "L") for y in cha["than"]):
            ke, n = [cha["dau"], *S._dong_that(cha["than"], None)], int(S._so(cap[-1][1]))
            if ke and 1 <= n < len(ke):
                return {"ds": [], "hoi": [{"x": ke[n], "vi": f"dòng {n} tính từ dòng dưới {S._loi_dau(ke[0]['chu']).strip()}"}, {"x": ke[n - 1], "vi": f"dòng {n} nếu tính cả dòng {S._loi_dau(ke[0]['chu']).strip()}"}]}
            return None
    x, _ = S.tim(m, ds, chon)
    return {"ds": [{"x": x["dau"], "than": x["than"]}]} if _la_muc(x) else {"ds": [], "vung": x, "tieu": _co_cau(x)} if x else None


def _gan_dong(ds, x, buoc):
    ke = [y for y in ds if S.CHAM.sub("", y["chu"]) or re.search(r"[.…]{4}", y["chu"])]
    i = next((n for n, y in enumerate(ke) if y["id"] == x["id"]), None)
    return ke[i + buoc] if i is not None and 0 <= i + buoc < len(ke) else None


def _vi_tri(c, ds, chon):
    if m := re.fullmatch(_CUOI_GIAY, c):
        ke = [x for x in ds if not x["bang"] and re.search(r"\w", x["chu"])]
        if m["dau"].startswith("dau"):
            return {"ds": [{"x": ke[0]}]}
        i = next((n for n, x in enumerate(ke) if n > len(ke) // 2 and S._CHU_KY.search(x["chu"])), len(ke))
        return {"ds": [{"x": ke[i - 1]}]} if i else None
    if re.fullmatch(_MO_DAU, c):
        het = next((n for n, x in enumerate(ds) if S._nhan_dau(x["chu"])[0] in ("D", "R", "N") and not x["bang"]), len(ds) // 3)
        ke = [x for x in ds[:het] if not x["bang"] and not x["chu"].isupper() and (re.match(r"\s*(?:hom nay|can cu|sau khi|chung toi|hai ben)", S.kd(x["chu"])) or len(re.findall(r"\w+", x["chu"])) >= 14 and not S.cac_o(x["chu"]))]
        return {"ds": [{"x": ke[0]}]} if len(ke) == 1 else {"ds": [], "hoi": [{"x": x} for x in ke]} if ke else None
    if m := re.fullmatch(r"(?:phan |cho |o |dong )*(?:chu ky|ky ten)(?: (?:cua )?ben (?P<ten>\w+(?: \w+){0,2}))?", c):
        ky = [n for n, x in enumerate(ds) if n > len(ds) // 2 and re.search(r"\bky\b", S.kd(x["chu"])) and re.search(r"ghi ro|ky ten|dong dau", S.kd(x["chu"]))]
        ra = [ds[j] for n in ky for j in ([n] if re.search(r"\bben\b", S.kd(ds[n]["chu"])) else [n - 1, n])]
        if m["ten"]:
            ten = (m["ten"], *CUNG_BEN.get(m["ten"], ()))
            dau = next((x["chu"] for i, _ in dau_ben(ds) for x in [ds[i]] if any(re.search(rf"\bben {re.escape(t)}\b", S.kd(x["chu"])) for t in ten)), "")
            ten = {*ten, *re.findall(r"\bben ([ab])\b", S.kd(dau))}
            giu = [n for n, x in enumerate(ra) if any(re.search(rf"\bben {re.escape(t)}\b", S.kd(x["chu"])) for t in ten)]
            ra = [y for n in giu for y in (ra[n:n + 1] if re.search(r"ghi ro|ky ten", S.kd(ra[n]["chu"])) else ra[n:n + 2])]
        ra = list({x["id"]: x for x in ra}.values())
        return {"ds": [{"x": ra[0]}]} if len(ra) == 1 else {"ds": [], "hoi": [{"x": x} for x in ra]} if ra else None
    if m := re.match(rf"(?P<n>\d|hai|ba|bon|nam) (?:dong|cau|y) (?P<o>cuoi|dau)(?: cung| tien)?(?: (?:cua|trong|o))? (?=\S)", c):
        k = tim(c[m.end():], ds, chon)
        if k and not k.get("hoi"):
            than = k["ds"][0].get("than") if len(k["ds"]) == 1 else k.get("vung") and k["vung"]["than"]
            n = int(S._so(m["n"]))
            than = [x for x in than or [] if not x["bang"]]
            if len(than) >= n:
                return {"ds": [{"x": x} for x in (than[-n:] if m["o"] == "cuoi" else than[:n])], "lien": True}
        return None
    if m := re.match(r"(?:dong|cau|doan|y)(?: (?:o|nam))?(?: (?:ngay|lien|ke|phia|ben))*(?: (?P<ben>duoi|sau|tren|truoc|tiep theo))(?: cua)? (?=\S)", c):
        if x := _moc(c[m.end():], ds, chon):
            y = _gan_dong(ds, x, -1 if m["ben"] in ("tren", "truoc") else 1)
            return {"ds": [{"x": y}]} if y else None
    return None


def _moc(c, ds, chon=None):
    k = tim(c, ds, chon)
    if k and k.get("vung"):
        return k["vung"]["dau"] or (k["vung"]["than"][0] if len(k["vung"]["than"]) == 1 else None)
    return (_mot_dong(k) or {}).get("x")


def _theo_chu(c, ds):
    m = re.match(r"(?:cai )?(?:dong|cau|doan) (?=\S)", c)
    if not m:
        return None
    co, muc = S.khop_cum(ds, c[m.end():], False)
    if not co:
        return None
    giu, _ = S._loc_dong({"khop": co, "loai": "dong"}, None)
    return {"ds": [{"x": giu[0][0]}], "chu": True} if len(giu) == 1 else None


def _nhieu(c, ds, chon):
    if m := re.match(r"(?:tu )?(?P<a>\S.+?) (?:den|toi) (?P<b>\S.+)$", c):
        loai = re.match(r"(?:dong|cau|doan|muc) ", m["a"])
        a, b = _moc(m["a"], ds, chon), _moc(m["b"], ds, chon) or loai and _moc(loai[0] + m["b"], ds, chon)
        i, j = (next((n for n, x in enumerate(ds) if y and x["id"] == y["id"]), None) for y in (a, b))
        if i is not None and j is not None and i < j:
            return {"ds": [{"x": x} for x in ds[i:j + 1]], "lien": True}
    phan = re.split(r"\s*,\s*(?:va )?|\s+(?:va|voi|cung|lan)\s+", c)
    if 1 < len(phan) <= 12:
        loai = re.match(r"(?:dong|cau|doan|muc) ", phan[0])
        ra = []
        for p in phan:
            k = tim(p, ds, chon, False)
            if not _mot_dong(k) and loai:
                k = tim(loai[0] + p, ds, chon, False)
            if not (x := _mot_dong(k)) or x["x"]["id"] in {y["x"]["id"] for y in ra}:
                return None
            ra.append(x)
        return {"ds": ra, "ke": True}
    return None


def tim(c, ds, chon=None, nhieu=True):
    c = re.sub(r"\s+", " ", c).strip(" ,.:")
    c = re.sub(r"^(?:(?:trong|o|tai|cua|cai|cho toi|giup toi) )+(?=\S)", "", c)
    if not c or S.NEO.match(c) or re.match(r"(?:ca|toan bo|nguyen|het|tat ca|moi) ", c) or re.search(r"[\"“”]", c):
        return None
    if k := _nhan_ref(c, ds, chon):
        return k
    if S.REF.match(c) and not c[S.REF.match(c).end():].strip():
        return None
    if k := _vi_tri(c, ds, chon):
        return k
    vung, con = ds, c
    if (m := re.search(r"[ ,]+(?:(?:cua|o|trong|tai|thuoc) )+(?=\S+ )", con)) and (r := S.REF.match(con, m.end())) and not con[r.end():].strip():
        x, _ = S.tim(r, ds, chon)
        if not x:
            return None
        con, vung = con[:m.start()], [x["dau"]] * bool(x["dau"]) + x["than"]
    elif (r := S.REF.match(con)) and re.match(rf"[ ,]+(?={_LOAI} )", con[r.end():]):
        x, _ = S.tim(r, ds, chon)
        if not x:
            return None
        con, vung = con[r.end():].strip(" ,"), [x["dau"]] * bool(x["dau"]) + x["than"]
    con, ben = _ben(con, vung if vung is not ds else ds)
    vung = ben or vung
    ro = bool(re.match(rf"(?:cai )?{_LOAI} ", con))
    if ben and not re.sub(rf"^{_LOAI}$", "", con.strip()):
        return None
    if ro or ben:
        co = theo_nhan(con, vung, chat=not ro)
        if len(co) == 1:
            return {"ds": [{"x": co[0][0], "nhan": co[0][1]}]}
        if co and nhieu and not re.search(r"\b(?:va|den|toi)\b|,", con):
            return {"ds": [], "hoi": [{"x": x, "nhan": n} for x, n in co]}
    if nhieu and (k := _nhieu(con, vung, chon)):
        return k
    return _theo_chu(con, vung)


def _vi_du(x, ds):
    ben = _ben_nao(ds, x["x"]) if x.get("nhan") else ""
    return S._gon(x["x"]["chu"], 90) + (f" ({x['vi']})" if x.get("vi") else f" ({ben})" if ben else "")


def _ve_doi(cu, moi):
    goc = cu[len(S._loi_dau(cu)):]
    c, n = S.kd(goc), S.kd(moi).strip()
    ai = re.match(r"ben (\w+)\b", n)
    if not ai:
        return None
    moc = [m for m in re.finditer(r"\bben (\w+)\b", c)]
    dung = next((m for m in moc if m[1] == ai[1]), None)
    khac = [m for m in moc if m[1] != ai[1]]
    if not dung or not khac or re.search(rf"\bben {khac[0][1]}\b", n) or len(n.split()) >= len(c.split()):
        return None
    het = next((m.start() for m in khac if m.start() > dung.start()), len(c))
    if g := re.search(r"[;.]|,? va(?= ben )", c[dung.end():het]):
        het = dung.end() + g.start()
    ngat = r"\b(?:bat dong san|nha dat|can nha|tai san|so tien|hop dong|theo|tai|trong|voi|cho|de|khi|neu|truoc|sau|co thong tin|nhu sau)\b|:"
    ca = next((m.start() for m in re.finditer(ngat, c[dung.end():het]) if m[0] not in n), None)
    cuoi = dung.end() + ca if ca is not None else het
    giu = goc[dung.start():dung.start() + 1]
    dau = moi.strip().rstrip(" ;.:,")
    dau = (dau[:1].upper() if giu.isupper() else dau[:1].lower()) + dau[1:]
    return (goc[:dung.start()] + dau + (" " if goc[cuoi:cuoi + 1] not in (":", ";", ".", ",", "") else "") + goc[cuoi:].lstrip()).strip()


def _sua_muc(x, moi, ten, ds):
    cu, than = x["x"]["chu"], [y for y in x.get("than") or [] if not y["bang"]]
    moi = moi.strip()
    so = S._loi_dau(cu).strip()
    ten_so = so.rstrip(".)")
    ca = moi + (":" if than and cu.rstrip().endswith(":") and moi[-1:].isalnum() else "")
    thay = B.lenh_op("thay_dong", [x["x"]], moi=ca)
    con = {"them_bao": f"{len(than)} dòng bên dưới câu {ten_so} giữ nguyên. Muốn thay cả cụm thì nhắn “sửa cả mục {ten_so} thành …”."} if than else {}
    if "\n" in moi:
        return None
    o = S.cac_o(cu)
    if len(o) == 1 and len(moi.split()) <= 8 and S._chu_nhan(o[0]["nhan"]) not in S._chu_nhan(moi) and (o[0]["trong"].strip() or not than):
        return {"hoi": f"dòng “{S._gon(cu, 70)}”: bạn muốn sửa kiểu nào?", "lua": [(f"Giữ chữ “{o[0]['nhan']}”, ghi “{S._gon(moi, 60)}” vào sau dấu hai chấm", B.lenh_op("dien_o", [x["x"]], cu=o[0]["nhan"], moi=moi)), (f"Thay cả dòng bằng “{S._gon(moi, 60)}”", thay)]}
    if ve := _ve_doi(cu, moi):
        bo = [f"Chỉ đổi vế “{S._gon(moi.split(',')[0], 40)}”: “{so} {S._gon(ve, 220)}”", f"Thay cả câu: “{so} {S._gon(thay[0]['chu'], 150)}”"]
        return {"hoi": f"câu {ten_so} đang nói về cả hai bên, câu mới chỉ nhắc một bên. Bạn muốn sửa kiểu nào?" + (f" ({len(than)} dòng bên dưới đều giữ nguyên.)" if than else ""), "lua": [(bo[0], B.lenh_op("thay_dong", [x["x"]], moi=ve)), (bo[1], thay)]}
    return {"op": thay, **con}


def _dien(x, moi):
    nhan = S._chu_nhan(x["nhan"])
    if m := re.match(r"\s*([^:]{1,80}):\s*(\S.*)$", moi, re.S):
        if S._chu_nhan(m[1]) == nhan:
            moi = m[2]
    chung = set(nhan.split()) & set(S._chu_nhan(moi).split())
    return None if f" {nhan} " in f" {S._chu_nhan(moi)} " or len(chung) * 2 >= len(nhan.split()) and len(S._chu_nhan(moi).split()) <= len(nhan.split()) + 3 else B.lenh_op("dien_o", [x["x"]], cu=x["nhan"], moi=moi)


def _sua(k, moi, c, ds):
    moi = re.sub(r"^[\"“”'‘](.*)[\"“”'’]$", r"\1", moi.strip(), flags=re.S).strip()
    if k.get("hoi"):
        lua = []
        for x in k["hoi"]:
            nhan = x.get("nhan") or (o[0]["nhan"] if len(o := S.cac_o(x["x"]["chu"])) == 1 else None)
            op = nhan and _dien({**x, "nhan": nhan}, moi) or None
            if x.get("nhan") and not op:
                return None
            lua.append((_vi_du(x, ds), op or B.lenh_op("thay_dong", [x["x"]], moi=moi)))
        return {"hoi": "có nhiều dòng khớp, bạn muốn sửa dòng nào?", "lua": lua}
    ds_ = k["ds"]
    if k.get("tieu"):
        x = k["vung"]
        so = S._loi_dau(x["dau"]["chu"]).strip().rstrip(".)")
        than = [y for y in x["than"] if not y["bang"]]
        return than and {"hoi": f"mục {so} có dòng “{S._gon(x['dau']['chu'], 60)}” và {len(than)} dòng bên dưới. Bạn muốn sửa phần nào?", "lua": [(f"Chỉ sửa dòng {so} thành “{so}. {S._gon(moi, 60)}”", B.lenh_op("thay_dong", [x["dau"]], moi=moi)), (f"Giữ dòng {so}, thay cả {len(than)} dòng bên dưới bằng “{S._gon(moi, 60)}”", S._thay_vung(x, moi))]}
    if not ds_:
        return None
    if k.get("lien"):
        return {"op": B.lenh_op("thay_dong", [x["x"] for x in ds_], moi=moi)}
    if len(ds_) > 1:
        cac = [_dien({**x, "nhan": x.get("nhan") or (S.cac_o(x["x"]["chu"]) or [{"nhan": ""}])[0]["nhan"]}, moi) if x.get("nhan") or len(S.cac_o(x["x"]["chu"])) == 1 else None for x in ds_]
        return {"op": [o for y in cac for o in y]} if all(cac) else {"op": B.lenh_op("thay_dong", [x["x"] for x in ds_], moi=moi)}
    x = ds_[0]
    if "than" in x:
        return _sua_muc(x, moi, c, ds)
    if x.get("nhan"):
        op = _dien(x, moi)
        return {"op": op} if op else None
    if k.get("chu"):
        return None
    o = S.cac_o(x["x"]["chu"])
    if len(o) == 1 and (op := _dien({**x, "nhan": o[0]["nhan"]}, moi)):
        return {"op": op}
    return {"op": B.lenh_op("thay_dong", [x["x"]], moi=moi)}


def _xoa(k, ds):
    if k.get("hoi"):
        return {"hoi": "có nhiều dòng khớp, bạn muốn xóa dòng nào?", "lua": [(_vi_du(x, ds), B.lenh_op("xoa", [x["x"]])) for x in k["hoi"]]}
    if k.get("tieu"):
        k = {"ds": [{"x": k["vung"]["dau"], "than": k["vung"]["than"]}]}
    if not k["ds"] or k.get("chu"):
        return None
    x = k["ds"][0]
    if len(k["ds"]) == 1 and [y for y in x.get("than") or [] if not y["bang"]]:
        so, than = S._loi_dau(x["x"]["chu"]).strip().rstrip(".)"), [y for y in x["than"] if not y["bang"]]
        return {"hoi": f"mục {so} có {len(than)} dòng bên dưới. Bạn muốn xóa phần nào?", "lua": [(f"Chỉ xóa câu {so}: “{S._gon(x['x']['chu'], 80)}”", B.lenh_op("xoa", [x["x"]])), (f"Xóa câu {so} và cả {len(than)} dòng bên dưới", B.lenh_op("xoa", [x["x"], *than]))]}
    if len(k["ds"]) == 1 and x.get("nhan") and len(S.cac_o(x["x"]["chu"])) > 1:
        return {"hoi": f"dòng “{S._gon(x['x']['chu'], 80)}” có nhiều ô. Bạn muốn xóa phần nào?", "lua": [(f"Chỉ xóa ô “{x['nhan']}”", B.lenh_op("bo_o", [x["x"]], cu=x["nhan"])), ("Xóa cả dòng", B.lenh_op("xoa", [x["x"]]))]}
    return {"op": B.lenh_op("xoa", [y["x"] for y in k["ds"]])}


def _dang(k, kieu, ds):
    if k.get("hoi"):
        return {"hoi": "có nhiều dòng khớp, bạn muốn định dạng dòng nào?", "lua": [(_vi_du(x, ds), B.lenh_op("dinh_dang", [x["x"]], kieu=kieu)) for x in k["hoi"]]}
    return {"op": B.lenh_op("dinh_dang", [x["x"] for x in k["ds"]], kieu=kieu)} if k["ds"] and not k.get("chu") else None


def _chuyen(tin, s, ds, chon):
    if m := re.match(r"(?:chuyen|dua|di chuyen|keo) (?P<a>.+?) (?:(?:len|xuong|ra|vao|ve) )*(?P<ben>tren|truoc|duoi|sau|len|xuong)(?: cua)? (?P<b>.+)$", s):
        if S.REF.fullmatch(m["a"]) and S.REF.fullmatch(m["b"]):
            return None
        k, b = tim(m["a"], ds, chon), _moc(m["b"], ds, chon)
        if not k or k.get("hoi") or not k["ds"] or not b:
            return None
        a = [y for x in k["ds"] for y in [x["x"], *(x.get("than") or [])]]
        return {"bao": "Hai chỗ này nằm trong nhau nên không chuyển được."} if b["id"] in {x["id"] for x in a} else {"op": B.lenh_op("chuyen", a, toi=b, truoc=m["ben"] in ("tren", "truoc", "len"))}
    if m := re.match(r"(?:doi cho|dao(?: cho)?) (?P<a>.+?) (?:va|voi|cho) (?P<b>.+)$", s):
        a, b = _mot_dong(tim(m["a"], ds, chon)), _mot_dong(tim(m["b"], ds, chon) or tim("dong " + m["b"], ds, chon))
        if not a or not b or a["x"]["id"] == b["x"]["id"] or "than" in a or "than" in b:
            return None
        thu = [x["id"] for x in ds]
        a, b = sorted((a["x"], b["x"]), key=lambda x: thu.index(x["id"]))
        truoc_b = ds[thu.index(b["id"]) - 1]
        return {"op": [*B.lenh_op("chuyen", [b], toi=a, truoc=True), *(B.lenh_op("chuyen", [a], toi=truoc_b) if truoc_b["id"] != a["id"] else [])]}
    return None


def _gop(s, ds, chon):
    if not (m := re.match(r"(?:gop|noi|nhap)(?: chung)? (?P<c>.+?)(?: (?:lai|thanh mot(?: dong)?|thanh 1 dong|vao mot dong|vao 1 dong|lam mot))*$", s)):
        return None
    k = _nhieu(re.sub(r" (?:vao) (?=dong |cau |muc )", " voi ", m["c"]), ds, chon)
    if not k or not 1 < len(k["ds"]) <= 6 or any("than" in x and x["than"] for x in k["ds"]):
        return None
    x = [y["x"] for y in k["ds"]]
    if any(y["bang"] for y in x):
        return {"bao": "Tôi chưa gộp được các ô trong bảng."}
    ngan = [re.sub(r"[.…_]{30,}", "." * 30, y["chu"]).strip() for y in x]
    noi = ("  " if all(S.cac_o(y["chu"]) for y in x) else " ").join([ngan[0], *(c[len(S._loi_dau(c)):] for c in ngan[1:])])
    return {"op": [{"l": "thay", "id": x[0]["id"], "chu": noi, "giu": False}, *B.lenh_op("xoa", x[1:])], "chac": True}


def _trong_vung(c, moi, ds, chon):
    r = S.REF.match(c)
    vung, con = None, None
    if r and (con := c[r.end():].strip(" ,")):
        x, _ = S.tim(r, ds, chon)
        vung = x and [x["dau"]] * bool(x["dau"]) + x["than"]
    if not vung or re.match(rf"{_LOAI} |(?:cho|la|lai|di|sao)\b", con):
        return None
    con = re.sub(r"^(?:tu|chu|cum tu) ", "", con)
    co, muc = S.khop_cum(vung, con, False)
    if not co:
        return None
    tu = S.nfc(co[0][0]["chu"])[co[0][1]:co[0][2]].lower()
    return {"op": B.lenh_op("thay_chu", S._chua([x for x in vung], tu), cu=tu, moi=moi.strip().strip("\"“”"))}


def doc(tin, s, v, ds, chon=None):
    if S._trich(re.split(r"(?i)\bthành\b", tin)[0]):
        return None
    if re.match(r"(?:chuyen|dua|di chuyen|keo|doi cho|dao)\b", s):
        return _chuyen(tin, s, ds, chon)
    if re.match(r"(?:gop|noi|nhap chung)\b", s):
        return _gop(s, ds, chon)
    if m := re.match(rf"(?:cho )?(?P<viec>(?:doi )?{S._VIEC_DINH})(?: cho| vao| o)? (?P<c>\S.*?)(?:{_DUOI})?$", s):
        k, kieu = tim(m["c"], ds, chon), S._kieu_dang(tin[m.start("viec"):m.end("viec")], v, ds)
        return k and kieu and _dang(k, kieu, ds)
    if m := re.match(rf"{S._XOA}(?: di| luon| giup| cho| toi| minh)* (?P<c>\S.*?)(?:{_DUOI})?$", s):
        k = tim(m["c"], ds, chon)
        return k and _xoa(k, ds)
    if m := re.match(rf"{S._THEM}\s+(?P<nd>.+?)\s+(?:vao |o |xuong )*(?:ngay |phia |lien )*(?P<ben>duoi|tren) (?P<c>[^:]+)$", s, re.S):
        k = tim(m["c"], ds, chon)
        nd = re.sub(r"(?i)^(?:một |1 )?(?:dòng|câu|đoạn|ý|nội dung)(?: mới)?(?: là| ghi)?\s*:?\s*", "", tin[m.start("nd"):m.end("nd")]).strip()
        if nd and k and len(k["ds"]) == 1 and k["ds"][0].get("than"):
            x = k["ds"][0]
            return {"op": B.lenh_op("chen", [x["x"]], moi=nd, truoc=m["ben"] == "tren", kieu=x["than"][0])}
        return None
    m = re.match(rf"{S._SUA}\s+(?:lai\s+|giup\s+|cho\s+(?=toi|minh)|toi\s+|minh\s+)*", s)
    if not m:
        return None
    bat = m.end()
    if re.match(r"(?:het|tat ca|toan bo|moi|ca)\b", s[bat:]):
        return None
    for mau in (_TACH, _TACH_NHE):
        for g in re.finditer(mau, s[bat:]):
            a, b = bat + g.start(), bat + g.end()
            moi = tin[b:].strip()
            if a <= bat or not moi or re.fullmatch(rf"(?:chu )?{S._VIEC_DINH}[ .!]*", S.kd(moi)):
                continue
            c = s[bat:a]
            k = tim(c, ds, chon)
            if k and (r := _sua(k, moi, c, ds)):
                return r
            if mau == _TACH and (r := _trong_vung(c, moi, ds, chon)):
                return r
    if (r := S.REF.match(s, bat)) and re.match(r"\s*,?\s*(?:lai )?ben (?:a|b|ban|mua)\b", s[r.end():]) and not re.search(_TACH, s[r.end():]):
        k = _nhan_ref(s[bat:r.end()], ds, chon)
        if k and k["ds"]:
            return _sua_muc(k["ds"][0], re.sub(r"(?i)^\s*,?\s*(?:lại )?", "", tin[r.end():]), s, ds)
    return None
