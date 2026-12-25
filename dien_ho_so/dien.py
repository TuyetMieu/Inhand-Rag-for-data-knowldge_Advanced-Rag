HUONG_DAN = """Điền giấy: soạn phiếu -> người xem bảng xác nhận -> xuất file Word. Mẫu gốc trong dataset/ chỉ được đọc.

  python -m dien_ho_so.dien soan hdmb KH008 [--tin "tin nhắn giả lập"] [--dat mua.dia_chi="..." ...]
  python -m dien_ho_so.dien xuat <mã phiếu> <mã xác nhận>

Mã xác nhận tính từ toàn bộ giá trị trong phiếu: sửa một giá trị là phải xem và xác nhận lại.
"""
import copy
import hashlib
import html
import json
import os
import re
import sys

from dien_ho_so.ban_do import FORM, GAP, LP, W, bam, docx
from dien_ho_so.cau_hinh import DU_LIEU, GOC
from dien_ho_so.gom_du_lieu import Gom
from dien_ho_so import sua_giay, tu_soan
from dien_ho_so.truong_giay import T
from dien_ho_so.tu_soan import nhan

RA = GOC / "ket_qua"
KHONG_TU_DIEN = {"khac", "huong_dan", "nv.ghi", "hd.dieu_khoan", "so_giay"}
NHAN_ML = {"ban.dai_dien": "Họ tên bên bán", "ban.dd_ngay_sinh": "Ngày sinh bên bán", "ban.dd_cccd": "Số CCCD bên bán", "ban.dd_ngay_cap": "Ngày cấp CCCD bên bán", "ban.dd_noi_cap": "Nơi cấp CCCD bên bán", "ban.dia_chi": "Địa chỉ bên bán",
           "sp.dt_gia": "Diện tích mua bán", "hd.gia": "Giá mua bán", "hd.gia_chu": "Giá mua bán bằng chữ"}
DOI_ML = {"ban.ten": "ban.dai_dien", "ban.mst": "ban.dd_cccd", "ban.mst_ngay": "ban.dd_ngay_cap", "ban.mst_noi": "ban.dd_noi_cap", "sp.vi_tri": "sp.dia_chi", "sp.mo_ta": "sp.dia_chi",
          "sp.du_an": "khac", "sp.ma_can": "khac", "ban.chuc_vu": "khac", "ban.can_cu": "khac"}
MOT_LAN = {"sp.tai_san_kem", "bd.noi_dung", "bd.kem"}
DUOI_SO = {("hdmb", 5): "hd.so", ("giu_cho", 5): "hd.so_gc"}
IN_SAN = {"phieu_thong_tin": [(5, r"THE ARENA", "sp.du_an", "{}")],
          "phieu_thu": [(4, r"(?<=năm )2026", "lap.y", "{}"), (26, r"2026(?= đến)", "dc.ngay.y", "{}"), (26, r"2026(?=\D*$)", "dc.den.y", "{}")],
          "dat_coc": [(11, r"^Ông(?=:)", "ban.goi", "{}"), (15, r"^Bà(?=:)", None, "Ông/Bà cùng đứng tên (nếu có)"), (33, r"(?<=năm 20)\.\.", "lap.yy", "{}"),
                      (35, r"(?<=cam kết mua )đất", "sp.goi", "{}"), (36, r"(?<=sẽ bán )đất", "sp.goi", "{}"), (36, r"mảnh đất(?= mà)", "sp.goi", "{}"),
                      (38, r"quyền sử dụng đất(?= cho)", "sp.goi_quyen", "{}"), (38, r"(?<=mua bán )đất", "sp.goi", "{}"),
                      (51, r"giao đất để trả lại mặt bằng đất thổ cư", "sp.goi", "giao {}"), (55, r"mảnh đất(?= trên)", "sp.goi", "{}")],
          "giao_nhan_tien": [(6, r"CMND", None, "CCCD"), (11, r"CMND", None, "CCCD"), (22, r"CMND", None, "CCCD"), (15, r"biện nhận", None, "biên nhận"), (15, r"xác nhận ông(?=:)", None, "xác nhận ông/bà"), (15, r"(?<=cho )bà", None, "ông/bà")],
          "uy_quyen": [(3, r"(?<=năm )2026", "lap.y", "{}"), (40, r"2026(?= đến)", "uq.tu.y", "{}"), (40, r"2026(?= hoặc)", "uq.den.y", "{}"),
                       (32, r"(?<=đặt cọc )chuyển nhượng", None, "nhận chuyển nhượng"), (33, r"(?<=hợp đồng )chuyển nhượng", None, "nhận chuyển nhượng"), (34, r"(?<=việc )chuyển nhượng", None, "nhận chuyển nhượng"),
                       (36, r"Nhận tiền chuyển nhượng theo thỏa thuận với bên mua", None, "Thanh toán tiền cho bên bán theo thỏa thuận"), (38, r"(?<=việc )chuyển nhượng", None, "nhận chuyển nhượng")],
          "uq_ban": [(3, r"(?<=năm )2026", "lap.y", "{}"), (40, r"2026(?= đến)", "uq.tu.y", "{}"), (40, r"2026(?= hoặc)", "uq.den.y", "{}")],
          "bg_thiet_bi": [(3, r"(?<=năm )2026", "lap.y", "{}"), (72, r"(?<=năm )2026", "bg.ngay.y", "{}")],
          "giao_nhan_gcn": [(17, r"năm(?= ?bên A)", "lap.y", "năm {} ")]}
LOAI = {"Chung cư": "Căn hộ", "Biệt thự": "Biệt thự", "Liền kề": "Liền kề", "Shophouse": "Shophouse"}


class KhongDien(Exception):
    pass


def ban_do(giay):
    if giay in tu_soan.KHUNG:
        return {"ten": tu_soan.KHUNG[giay]["ten"], "duong_dan": None, "path": None, "sha256": None, "canh_bao": tu_soan.KHUNG[giay]["canh"], "o": []}
    bd = json.loads((DU_LIEU / "ban_do_o.json").read_text(encoding="utf-8"))
    if giay not in bd:
        raise KhongDien(f"Không có giấy {giay!r}. Các giấy: {', '.join(bd)}")
    m = bd[giay]
    m["path"] = LP + os.path.normpath(os.path.join(FORM, m["duong_dan"]))
    if bam(m["path"]) != m["sha256"]:
        raise KhongDien(f"Mẫu {m['ten']} đã đổi so với lúc lập bản đồ; chạy lại dien_ho_so.ban_do và soát lại")
    khoa = [c for c in m["canh_bao"] if "NGHIÊM TRỌNG" in c]
    if khoa:
        raise KhongDien(f"{m['ten']} đang khóa. {khoa[0]}")
    return m


def soan(giay, ma_kh=None, tin=None, dat=None, hom_nay=None, doc=None, mua_lai=None, than=None):
    m = ban_do(giay)
    if ma_kh:
        from dien_ho_so.de_cu import de_cu
        k = de_cu(ma_kh, hom_nay)
        if k["tam_dung"]:
            raise KhongDien(f"{ma_kh} đang tạm dừng: {' '.join(k['luu_y'])}")
    if tin and doc is None:
        from dien_ho_so.doc_tin_nhan import doc_tin
        doc = doc_tin(tin, hom_nay)
    if doc and doc["truong"].get("ma_kh") and ma_kh and doc["truong"]["ma_kh"] != ma_kh.upper():
        raise KhongDien(f"Tin nhắn nói {doc['truong']['ma_kh']} nhưng đang soạn cho {ma_kh}")
    if giay in tu_soan.KHUNG:
        return tu_soan.soan_phieu(giay, than, ma_kh, tin, dat, hom_nay, doc, mua_lai)
    g = Gom(giay, ma_kh, doc, dat, tin or "", hom_nay=hom_nay, mua_lai=mua_lai)
    muc, thu = {}, {}
    o_ghi = []
    ds = [(o["doan"], o["o"], o["khoa"]) for o in m["o"]] + ([("+5", i, f"tt5.{a}") for i, a in enumerate(("moc", "tl", "tien", "gc"), 1)] if giay == "hdmb" and "tt5.tien" in g.v else [])
    if mua_lai:
        ds = [(n, i, "khac" if giay == "hdmb" and k == "ban.dai_dien" else DOI_ML.get(k, k)) for n, i, k in ds]
    for n, i, k in ds:
        c = None if k in KHONG_TU_DIEN or (k in MOT_LAN and k in thu) else g.chu(k)
        thu[k] = 1
        if c is not None:
            o_ghi.append([n, i, k, c])
        goc = g.goc(k)
        if k in KHONG_TU_DIEN:
            continue
        hoi = next((h for h in g.hoi if h["khoa"] == goc), None)
        muc.setdefault(goc, {"khoa": goc, "nhan": mua_lai and NHAN_ML.get(goc) or (T[goc][0] if goc in T else T[k][0]), "gia_tri": g.chu(goc), "nguon": g.nguon.get(goc),
                             "trang_thai": "hoi_lai" if hoi else "co" if goc in g.v else "nhan_vien" if T[k][1] == "nv" else "thieu",
                             "ly_do": g.ly_do.get(goc) if goc not in g.v else None})
    for h in g.hoi:
        if h["khoa"] in muc:
            muc[h["khoa"]].update(gia_tri=h["gia_tri"], nguon=h.get("nguon", "Tin nhắn"), ly_do=h["ly_do"])
        elif "nguon" not in h:
            g.luu_y.append(f"{T[h['khoa']][0] if h['khoa'] in T else h['khoa']} trong tin nhắn là {h['gia_tri']}, nhưng {h['ly_do']}. {m['ten']} không dùng thông tin này.")
    hoi_khoa = {k for k, x in muc.items() if x["trang_thai"] == "hoi_lai"}
    o_ghi = [x for x in o_ghi if g.goc(x[2]) not in hoi_khoa]
    du = {n for n, i, *_ in o_ghi if i == 1 and (giay, n) in DUOI_SO}
    o_ghi = [x for x in o_ghi if x[0] not in du or x[1] == 1]
    in_san = []
    for n, mau, k, viet in IN_SAN.get(giay, []):
        c = "" if k is None else g.chu(k) or ("....." if k.endswith((".y", ".yy", ".du_an")) else None)
        if c is not None:
            in_san.append([n, mau, viet.format(c)])
    p = {"giay": giay, "ten": m["ten"], "ma_kh": g.v.get("mua.ma_kh"), "khach": g.v.get("mua.ho_ten"), "tin": tin, "mau": m["duong_dan"], "sha256": m["sha256"],
         "luu_y": g.luu_y + m["canh_bao"], "muc": list(muc.values()), "o": o_ghi, "in_san": in_san, "tich": LOAI.get(getattr(g, "loai_can", None)),
         "o_trong": len(ds) - len(o_ghi)}
    p["ma_xac_nhan"] = ma(p)
    p["id"] = f"{p['ma_kh'] or 'KHACHMOI'}_{giay}_{p['ma_xac_nhan']}"
    return p


def dat_sua(p, cac_lo):
    p.pop("sua", None)
    if cac_lo:
        p["sua"] = cac_lo
    p["ma_xac_nhan"] = ma(p)
    p["id"] = f"{p['ma_kh'] or 'KHACHMOI'}_{p['giay']}_{p['ma_xac_nhan']}"
    return p


def ma(p):
    return hashlib.sha256(json.dumps({k: p[k] for k in ("giay", "ma_kh", "sha256", "muc", "o", "in_san", "tich")} | ({"sua": p["sua"]} if p.get("sua") else {}), ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:6].upper()


def _nut(p):
    ra, s = [], ""
    for e in p.iter(W + "t", W + "tab"):
        if e.tag == W + "t":
            t = e.text or ""
        elif e.getparent().tag == W + "r":
            t = "\t"
        else:
            continue
        ra.append((e, len(s), len(s) + len(t)))
        s += t
    return ra, s


def _thay(p, a, b, moi):
    nut, _ = _nut(p)
    dau = True
    for e, x, y in nut:
        if e.tag != W + "t" or y <= a or x >= b:
            continue
        t = e.text or ""
        e.text = t[:max(0, a - x)] + (moi if dau else "") + t[max(0, b - x):]
        e.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        dau = False
    if dau:
        raise RuntimeError("không tìm được chỗ ghi trong đoạn")


def _ghi_doan(p, gt, trong_bang, bo_duoi=False, to=False):
    _, s = _nut(p)
    g = list(GAP.finditer(s))
    for i in sorted(gt, reverse=True):
        a, b, c = g[i - 1].start(), g[i - 1].end(), gt[i]
        if bo_duoi:
            b = len(s)
        else:
            m = re.match(r"[.…]+(?=\S)|[.…]{2,}| ?[.…]{2,}|[.…\s]*…(?=,)|\.(?=\s+[a-zà-ỹđ])| \.(?=m2)", s[b:])
            if m:
                b += m.end()
        if a and not re.search(r"năm 20$", s[:a]) and (s[a - 1].isalnum() or s[a - 1] in ":),%"):
            c = " " + c
        if b < len(s) and (s[b].isalnum() or s[b] == "("):
            c += " "
        if re.fullmatch(r"\s?\d{1,3}(\.\d{3})+\s?", c) and not trong_bang and not re.match(r"\s*(đồng|vnđ|đ\b)", s[b:], re.I):
            c = c.rstrip() + " đồng" + (" " if c.endswith(" ") else "")
        _thay(p, a, b, f"\ue001{c}\ue002" if to else c)


def _to_mau(body):
    trong = False
    for r in list(body.iter(W + "r")):
        if not trong and not any("\ue001" in (t.text or "") for t in r.iter(W + "t")):
            continue
        dd, truoc = r.find(W + "rPr"), r
        for e in [x for x in r if x is not dd]:
            for x in re.split("([\ue001\ue002])", e.text or "") if e.tag == W + "t" else [None]:
                if x in ("\ue001", "\ue002"):
                    trong = x == "\ue001"
                    continue
                if x == "":
                    continue
                moi = r.makeelement(W + "r", {})
                kieu = copy.deepcopy(dd) if dd is not None else r.makeelement(W + "rPr", {})
                if trong and x is not None:
                    for cu in kieu.findall(W + "shd"):
                        kieu.remove(cu)
                    mau = r.makeelement(W + "shd", {W + "val": "clear", W + "color": "auto", W + "fill": "FFF2B3"})
                    sau = next((y for y in kieu if y.tag in {W + t for t in ("fitText", "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath")}), None)
                    kieu.append(mau) if sau is None else sau.addprevious(mau)
                moi.append(kieu)
                con = copy.deepcopy(e)
                if x is not None:
                    con.text = x
                    con.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                moi.append(con)
                truoc.addnext(moi)
                truoc = moi
        r.getparent().remove(r)


def xuat(p, ma_xn, thu_muc=None, nhap=False):
    if ma(p) != p["ma_xac_nhan"] or ma_xn != p["ma_xac_nhan"]:
        raise KhongDien("Mã xác nhận không khớp với nội dung phiếu; hãy xem lại bảng và lấy mã mới")
    hoi = [x["nhan"] for x in p["muc"] if x["trang_thai"] == "hoi_lai"]
    if hoi and not nhap:
        raise KhongDien("Còn chỗ phải xác nhận: " + "; ".join(hoi))
    dich = (thu_muc or RA) / (p["ma_kh"] or "KHACHMOI")
    dich.mkdir(parents=True, exist_ok=True)
    f = dich / f"{p['id']}{'_NHAP' if nhap else ''}.docx"
    dung(p, nhap)[0].save(f)
    return f


def dung(p, nhap=False):
    if p.get("khoi"):
        d, ma_doan = tu_soan.dung(p, nhap)
        v = sua_giay.Van(d, [], ma_doan)
        return d, v, sua_giay.ap(v, p.get("sua"), nhap)
    m = ban_do(p["giay"])
    if m["sha256"] != p["sha256"]:
        raise KhongDien("Mẫu đã đổi sau khi soạn phiếu")
    d = docx.Document(m["path"])
    ps = list(d.element.body.iter(W + "p"))
    theo, them = {}, {}
    for n, i, _, c in p["o"]:
        theo.setdefault(n, {})[i] = c
    if "+5" in theo:
        hang = next(a for a in ps[73].iterancestors() if a.tag == W + "tr")
        moi = copy.deepcopy(hang)
        hang.addnext(moi)
        q = list(moi.iter(W + "p"))
        them = {f"+5.{i}": x for i, x in enumerate(q)}
        nut, s = _nut(q[0])
        _thay(q[0], 0, len(s), "5")
        for i, c in theo.pop("+5").items():
            _ghi_doan(q[i], {1: c}, True, to=nhap)
    for n, mau, viet in p["in_san"]:
        _, s = _nut(ps[n])
        x = re.search(mau, s)
        if not x:
            raise RuntimeError(f"đoạn {n}: không thấy chữ in sẵn {mau}")
        _thay(ps[n], x.start(), x.end(), viet.replace(".....", "\ue000"))
    for n, gt in theo.items():
        bang = any(a.tag == W + "tc" for a in ps[n].iterancestors())
        _ghi_doan(ps[n], gt, bang, DUOI_SO.get((p["giay"], n)) is not None and 1 in gt, nhap)
    for e in d.element.body.iter(W + "t"):
        if e.text and "\ue000" in e.text:
            e.text = e.text.replace("\ue000", ".....")
    if p["tich"]:
        for q in ps:
            _, s = _nut(q)
            if "□ Căn hộ" in s and "□ Liền kề" in s:
                a = s.index("□ " + p["tich"])
                _thay(q, a, a + 1, "☑")
    if nhap:
        _to_mau(d.element.body)
    v = sua_giay.Van(d, ps, them)
    return d, v, sua_giay.ap(v, p.get("sua"), nhap)


TT = {"hoi_lai": "PHẢI XÁC NHẬN", "co": "Sẽ điền", "thieu": "Còn thiếu", "nhan_vien": "Nhân viên ghi tay"}


def ghi_bang(p):
    e = lambda s: html.escape("" if s is None else str(s))
    b = ""
    for t, ten in TT.items():
        ds = [x for x in p["muc"] if x["trang_thai"] == t]
        if ds:
            b += f"<h2 class='{t}'>{ten} ({len(ds)})</h2><table><tr><th>Thông tin</th><th>Giá trị</th><th>Nguồn / lý do</th><th>Mã trường</th></tr>" + "".join(
                f"<tr><td>{e(x['nhan'])}</td><td><b>{e(x['gia_tri'])}</b></td><td>{e(' – '.join(y for y in (x['nguon'], x['ly_do']) if y))}</td><td><code>{e(x['khoa'])}</code></td></tr>" for x in ds) + "</table>"
    RA.mkdir(exist_ok=True)
    f = RA / f"{p['id']}.html"
    f.write_text(f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e(p['ten'])}</title><style>
body{{font:15px/1.55 "Segoe UI",sans-serif;max-width:980px;margin:0 auto;padding:24px 16px;color:#1d2430;background:#fff}}h1{{font-size:24px;margin:0}}h2{{font-size:17px;margin:28px 0 6px}}
table{{border-collapse:collapse;width:100%;table-layout:fixed}}td,th{{border:1px solid #d9dde4;padding:6px 9px;text-align:left;vertical-align:top;overflow-wrap:anywhere}}th{{background:#f1f3f6}}
.hoi_lai{{color:#a32414}}.co{{color:#10502a}}.thieu{{color:#7a4300}}.ly{{background:#fff7e8;border:1px solid #ecd39b;padding:8px 12px;margin:8px 0}}code{{font-size:12px;color:#5b6473}}</style></head><body>
<h1>{e(p['ten'])}</h1><p>{e(p['ma_kh'] or 'Khách mới')} – {e(p['khach'])} · điền {len(p['o'])} ô, để trống {p['o_trong']} ô · mã xác nhận <b>{p['ma_xac_nhan']}</b></p>
{''.join(f"<p class='ly'>{e(x)}</p>" for x in p['luu_y'])}{b}</body></html>""", encoding="utf-8")
    (RA / f"{p['id']}.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    return f


def main(a):
    if len(a) >= 2 and a[0] == "soan":
        kh = a[2] if len(a) > 2 and not a[2].startswith("--") else None
        tin = a[a.index("--tin") + 1] if "--tin" in a else None
        dat = dict(x.split("=", 1) for x in a[a.index("--dat") + 1:] if "=" in x) if "--dat" in a else {}
        p = soan(a[1], kh, tin, dat)
        f = ghi_bang(p)
        print(f"{p['ten']} – {p['ma_kh'] or 'khách mới'} {p['khach'] or ''}: điền {len(p['o'])} ô, để trống {p['o_trong']} ô")
        for x in p["luu_y"]:
            print("  Lưu ý:", x)
        for t in ("hoi_lai", "thieu"):
            for x in p["muc"]:
                if x["trang_thai"] == t:
                    print(f"  {TT[t]}: {x['nhan']} [{x['khoa']}]" + (f" = {x['gia_tri']}" if x["gia_tri"] else "") + (f" – {x['ly_do']}" if x["ly_do"] else ""))
        print(f"Bảng xác nhận: {f}\nXem xong, xuất Word: python -m dien_ho_so.dien xuat {p['id']} {p['ma_xac_nhan']}")
    elif len(a) == 3 and a[0] == "xuat":
        f = RA / f"{a[1]}.json"
        if not re.fullmatch(r"\w+", a[1]) or not f.exists():
            raise KhongDien(f"Không có phiếu {a[1]}")
        print("Đã ghi", xuat(json.loads(f.read_text(encoding="utf-8")), a[2].upper()))
    else:
        raise SystemExit(HUONG_DAN)


if __name__ == "__main__":
    from dien_ho_so.doc_tin_nhan import LoiModel
    try:
        main(sys.argv[1:])
    except (KhongDien, LoiModel, ValueError, LookupError) as e:
        raise SystemExit(f"KHÔNG THỰC HIỆN: {e}")
