import re

from luat_rag.kho import kd

KD = "luat_kdbds_2023"
COC = r"\b(?:dat |tien |dong |thu |nop |giao |chuyen |muc )?coc\b"
DOT = r"\bthanh toan\b|\bdot (?:\d|dau|may|nao)\b|\b(?:nop|dong|tra|thu) (?:\w+ ){0,2}tien\b|\btien do (?:nop|dong|tra)\b|\blan dau\b|\btruoc (?:khi )?(?:ban giao|co so|nhan so)\b"
CHUNG = r"\b(?:dung|trai|sai|hop|vi pham|theo) (?:\w+ )?(?:luat|phap luat|phap ly|quy dinh)\b|\bhop le\b|\bvuot (?:muc|qua|tran)\b|\bco (?:gi )?sai\b"
KHAC = r"\bthue\b|\ble phi\b|\bcong chung\b|\bthe chap\b|\bthua ke\b|\bly hon\b|\buy quyen\b|\bsang ten\b|\bbao hanh\b|\bcham (?:ban giao|giao)\b"


def lien_quan(tin):
    s = re.sub(r"\s+", " ", kd(tin))
    ra = {m for m, mau in (("coc", COC), ("dot", DOT)) if re.search(mau, s)}
    if not ra and re.search(CHUNG, s) and not re.search(KHAC, s):
        ra = {"coc", "dot"}
    return ra


def vnd(n):
    return f"{n:,}".replace(",", ".") + " đồng"


def ty_le(a, b):
    x = round(a * 100 / b, 2)
    if a * 100 != x * b and x == int(x) and abs(a * 100 - x * b) > b * 1e-4:
        return ("hơn " if a * 100 > x * b else "gần ") + f"{int(x)}%"
    return f"{x:g}".replace(".", ",") + "%"


def ngay_vn(s):
    return "/".join(reversed(s.split("-")))


def so_nguong(so, gia, tran):
    return so * 100 > gia * tran, gia * tran // 100


def _dong(ten, so, gia, tran):
    vuot, muc = so_nguong(so, gia, tran)
    lech = so - muc
    ket = f"vượt {vnd(lech)}" if vuot and lech > 5 else "trong mức cho phép"
    return f"{ten}: {vnd(so)}, bằng {ty_le(so, gia)} giá hợp đồng. Mức tối đa {tran}% là {vnd(muc)}: {ket}.", vuot and lech > 5


def _so_lieu(gd, muc):
    gia, ra = gd.get("gia"), []
    if not gia:
        return ra
    if "coc" in muc and gd.get("coc"):
        ra.append((*_dong(f"Tiền cọc ngày {ngay_vn(gd['ngay_coc'])}", gd["coc"], gia, 5), (KD, "23", "5"), gd["ngay_coc"]))
    dot = gd.get("dot") or []
    if "dot" in muc and dot and gd.get("ngay_ky"):
        ky = gd["ngay_ky"]
        ra.append((*_dong("Lần thanh toán đầu, gồm cả cọc", dot[0]["so_tien"], gia, 30), (KD, "25", "1"), ky))
        i = next((i for i, d in enumerate(dot) if kd(d["ten"]) == "ban giao"), None)
        if i:
            ra.append((*_dong("Tổng các đợt trước bàn giao", sum(d["so_tien"] for d in dot[:i]), gia, 70), (KD, "25", "1"), ky))
        i = next((i for i, d in enumerate(dot) if "gcn" in kd(d["ten"])), None)
        if i:
            ra.append((*_dong("Tổng các đợt trước khi có sổ", sum(d["so_tien"] for d in dot[:i]), gia, 95), (KD, "25", "3"), ky))
    return ra


def soi(gd, muc, k=None):
    from luat_rag.dau_hieu import _doan
    from luat_rag.tro_ly import kho
    ds = _so_lieu(gd, muc)
    if not ds:
        return None
    k = k or kho()
    vt, nguon, luat, doc, dong, can, chua = {}, [], [], {}, [], [], []
    for cau, vuot, c, ngay in ds:
        if c not in vt:
            r = _doan(k, *c, ngay)
            if not r:
                chua.append(ngay)
                continue
            vt[c] = f"[L{len(nguon) + 1}]"
            nguon.append({"ma": vt[c], **r[0]})
            luat.append(r[1])
            doc[vt[c]] = [j for j in k.theo_dieu[c[0], c[1]] if k.tu[j] <= ngay < k.den[j]]
            can.append(c)
        dong.append({"chu": f"{cau} {vt[c]}", "vuot": vuot, "loai": c[1]})
    if not dong:
        return {"dong": [], "nguon": [], "luat": [], "doc_dieu": {}, "can": [], "vuot": False, "ngay": chua[0], "boi_canh": "",
                "chu": f"Giao dịch ngày {ngay_vn(chua[0])} nằm ngoài thời gian áp dụng của Luật Kinh doanh bất động sản 2023, dữ liệu chưa có luật áp dụng lúc đó nên tôi không so ngưỡng."}
    vuot = any(d["vuot"] for d in dong)
    dau = f"Đối chiếu số liệu của {gd['ma_kh']} (giá hợp đồng mua bán {vnd(gd['gia'])})"
    luu = []
    if any(d["loai"] == "23" for d in dong):
        luu.append("Mức cọc 5% áp dụng khi chủ đầu tư thu cọc nhà hình thành trong tương lai, và chỉ được thu khi nhà đã đủ điều kiện đưa vào kinh doanh; chưa đủ điều kiện thì chưa được thu cọc. "
                   "Cần xem văn bản xác nhận nhà đủ điều kiện bán tại ngày nhận cọc.")
    if any(d["loai"] == "25" for d in dong):
        luu.append("Các đợt tính theo lịch trong hợp đồng, chưa phải ngày tiền thật sự được nộp. Bên bán có vốn đầu tư nước ngoài thì mức trước bàn giao là 50%, không phải 70%.")
    ngay = min(c[3] for c in ds)
    return {"dong": dong, "nguon": nguon, "luat": luat, "doc_dieu": doc, "can": can, "vuot": vuot, "ngay": ngay,
            "chu": "\n".join([dau, *("- " + d["chu"] for d in dong), "", *luu]),
            "boi_canh": "Số liệu giao dịch mua căn hộ của chủ đầu tư, nhà hình thành trong tương lai, đã tính sẵn:\n" + "\n".join("- " + re.sub(r" \[L\d+\]$", "", d["chu"]) for d in dong)}


def an_danh(chu, gd):
    for t in sorted(filter(None, gd.get("ten") or []), key=len, reverse=True):
        chu = re.sub(rf"(?<!\w){re.escape(t)}(?!\w)", "người này", chu, flags=re.I)
    return re.sub(r"(?i)(?:khách (?:hàng )?)?\bkh\s?0*\d{1,3}\b", "khách này", chu)
