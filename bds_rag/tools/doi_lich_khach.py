import collections
import csv
import datetime as dt
import glob
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import docx
import openpyxl
from docx.oxml.ns import qn

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR
from tools import lich_ngay as L

LP = "\\\\?\\"
MOCK = os.path.join(str(DATASET_DIR), "Mock Data")
XLSX = os.path.join(str(DATASET_DIR), "Data", "Du_lieu_mau_100_final.xlsx")
OUT = os.path.join(ROOT, "data", "doi_lich")
GHI = "--ghi" in sys.argv
NOW = dt.datetime.now().isoformat(timespec="seconds")

NGAY_CHOT = dt.date(2028, 6, 30)
HD_MAX = dt.date(2027, 6, 30)
LUAT_HL = dt.date(2024, 8, 1)
QUA_KHU = dt.date(2026, 11, 30)

NHOM = {}
for n, ds in {"P": "001 031 032 044 046 050", "A": "002 003 004 006 007 012 023 025 042 048",
              "B": "011 018 024 027 033 034 037 043 047", "C": "005 014 020 022 035 038 045 049",
              "D": "008 017 021 026 028 030 041", "E1": "013 015 019", "E2": "010 016 040", "E3": "009 036",
              "E4": "039", "E5": "029"}.items():
    for k in ds.split():
        NHOM["KH" + k] = n
QUA_HAN_DOT4 = {"KH013": 40, "KH015": 62, "KH019": 85, "KH010": 50, "KH016": 75, "KH040": 35}
P_HE_SO = {"KH031": .15, "KH032": .35, "KH044": .5, "KH046": .65, "KH001": .8, "KH050": .95}
TRANG_THAI = {"P": "Hoàn tất", "A": "Hoàn tất", "B": "Đang chờ cấp GCN", "C": "Đã bàn giao, chờ nộp hồ sơ sang tên",
              "D": "Đang thanh toán, chờ bàn giao"}
NHOM_TT = {"P": "Đã hoàn thành", "A": "Đã hoàn thành", "B": "Chưa hoàn thành", "C": "Chưa hoàn thành",
           "D": "Chưa hoàn thành"}
DA_NOP_DOT = {"P": 5, "A": 5, "B": 4, "C": 4, "D": 3, "E1": 3, "E2": 3, "E3": 4, "E4": 4, "E5": 4}
fd = lambda d: d.strftime("%d/%m/%Y") if d else ""


DONG_TIEU_DE = 3


def bang(wb, ten):
    ws = wb[ten]
    hd = [c.value for c in ws[DONG_TIEU_DE]]
    rows = {}
    for r in range(DONG_TIEU_DE + 1, ws.max_row + 1):
        k = ws.cell(r, 1).value
        if isinstance(k, str) and k.startswith("KH"):
            rows[k] = r
    return ws, hd, rows


def ngay_excel(v):
    return v.date() if isinstance(v, dt.datetime) else v


def moc_khach(wb):
    gd, hg, rg = bang(wb, "TK_Giao dịch")
    bg, hb, rb = bang(wb, "Bàn giao")
    M = {}
    for k in rg:
        g = lambda h: ngay_excel(gd.cell(rg[k], hg.index(h) + 1).value)
        b = lambda h: ngay_excel(bg.cell(rb[k], hb.index(h) + 1).value)
        M[k] = dict(giu_cho=g("Ngày giữ chỗ"), dat_coc=g("Ngày đặt cọc"), hdmb=g("Ngày ký HĐMB"),
                    bg_dk=b("Ngày dự kiến bàn giao"), bg=b("Ngày bàn giao"), nop=b("Ngày nộp hồ sơ sang tên"),
                    gcn=b("Ngày nhận GCN"), vay=gd.cell(rg[k], hg.index("Vay ngân hàng?") + 1).value,
                    ngan_hang=gd.cell(rg[k], hg.index("Ngân hàng") + 1).value)
    return M


def tinh_delta(k, m):
    n, T = NHOM[k], NGAY_CHOT
    if n == "A":
        return 0
    if n == "E5":
        return 125
    if n == "P":
        lo, hi = (LUAT_HL - m["giu_cho"]).days, (QUA_KHU - m["gcn"]).days
        return round(lo + (hi - lo) * P_HE_SO[k])
    hd_max = (HD_MAX - m["hdmb"]).days
    if n == "B":
        lo, hi = (T - m["gcn"]).days + 8, (T - m["nop"]).days - 8
    elif n == "C":
        lo, hi = (T - m["nop"]).days + 8, (T - m["bg"]).days - 8
    elif n == "D":
        lo, hi = (T - m["bg_dk"]).days + 15, hd_max
    elif n in ("E1", "E2"):
        de = (T - m["bg_dk"]).days - QUA_HAN_DOT4[k]
        if de > hd_max:
            raise SystemExit(f"{k}: HĐMB sau 30/06/2027 nếu quá hạn {QUA_HAN_DOT4[k]} ngày")
        return de
    elif n == "E3":
        lo, hi = (T - m["bg"]).days - 110, (T - m["bg"]).days - 60
    else:
        lo, hi = max((T - m["nop"]).days - 90, (T - m["gcn"]).days + 8), (T - m["nop"]).days - 40
    if lo > hi:
        raise SystemExit(f"{k} nhóm {n}: không có Δ hợp lệ ({lo}, {hi})")
    return min((lo + hi) // 2, hd_max)


PHAP_LUAT_DUOI = re.compile(r"^/(?:TT-|NĐ-|NQ-|QĐ-TTg|QH\d|UBTVQH|L-CTN|TT-NHNN|TTLT-)")
HOA_DON = re.compile(r"\b1C(2[6-9])T[A-Z]{2}")
MA_GD = re.compile(r"\b(GD-KH\d{3}-)(20[2-4]\d)\b")


class Doi:
    NGAY, MA, HOA_DON, giu = L.NGAY, L.MA, HOA_DON, frozenset()

    def __init__(self, k, delta, ban_do_ma, nam_hd):
        self.k, self.delta, self.ma, self.nam_hd = k, dt.timedelta(days=delta), ban_do_ma, nam_hd
        self.dem = collections.Counter()

    def spans(self, text):
        if not text or (self.delta.days == 0 and not self.ma):
            return []
        sp, ngay_sp = [], []
        for m in self.NGAY.finditer(text):
            ngay_sp.append((m.start(), m.end()))
            d, mo, y, _ = L.lay_ngay(m)
            x = L.ngay_hop_le(d, mo, y)
            loai = L.loai_ngay(text, m) if x else "ngay_khong_hop_le"
            self.dem["ngay:" + loai] += 1
            if loai == "doi" and x in self.giu:
                loai = "giu_nguyen"
            if loai == "doi" and self.delta.days:
                sp.append((m.start(), m.end(), L.viet_ngay(m, x + self.delta)))
        for m in self.MA.finditer(text):
            if any(a < m.end() and m.start() < b for a, b in ngay_sp):
                continue
            moi = self.ma.get(m.group(0))
            if moi and moi != m.group(0):
                sp.append((m.start(), m.end(), moi))
                self.dem["ma"] += 1
        yy = str(self.nam_hd)
        for m in self.HOA_DON.finditer(text):
            if m.group(1) != yy[2:]:
                sp.append((m.start(1), m.end(1), yy[2:])); self.dem["ky_hieu_hoa_don"] += 1
        for m in MA_GD.finditer(text):
            if m.group(2) != yy:
                sp.append((m.start(2), m.end(2), yy)); self.dem["ma_giao_dich"] += 1
        sp.sort()
        out, last = [], -1
        for a, b, v in sp:
            if a >= last:
                out.append((a, b, v)); last = b
        return out

    def __call__(self, text):
        sp = self.spans(text)
        if not sp:
            return text
        out, last = [], 0
        for a, b, v in sp:
            out.append(text[last:a] + v); last = b
        out.append(text[last:])
        return "".join(out)


def lap_ban_do_ma(k, delta, texts, m, quy_tac="moi"):
    theo_tien_to = {"GC-": m["giu_cho"], "HĐC-": m["dat_coc"], "HĐMB-": m["hdmb"], "HDMB-": m["hdmb"],
                    "DKBD-": m["nop"], "GCN-": m["gcn"], "BN-HĐC-": m["dat_coc"]}
    chung = collections.defaultdict(collections.Counter)
    tat_ca = set()
    for t in texts:
        ngay_sp = [(x.start(), x.end()) for x in L.NGAY.finditer(t)]
        for x in L.MA.finditer(t):
            if any(a < x.end() and x.start() < b for a, b in ngay_sp):
                continue
            ma = x.group(0)
            if x.group("duoi") and PHAP_LUAT_DUOI.match(x.group("duoi")):
                continue
            if not re.search(r"[A-ZĐa-z]", ma) and not re.search(r"s[ốô]\s*:?\s*$", t[max(0, x.start() - 12):x.start()]):
                continue
            tat_ca.add(ma)
            sau = t[x.end():x.end() + 40]
            y = L.NGAY.search(sau)
            if y:
                d, mo, yy, _ = L.lay_ngay(y)
                nd = L.ngay_hop_le(d, mo, yy)
                if nd and abs(nd.year - int(x.group("y"))) <= 1:
                    chung[ma][nd] += 1
    bd, nguon = {}, collections.Counter()
    for ma in tat_ca:
        y_cu = int(L.MA.match(ma).group("y"))
        if chung[ma]:
            goc = chung[ma].most_common(1)[0][0]; nguon["ngay_sau_ma"] += 1
        else:
            tt = next((v for p, v in theo_tien_to.items() if ma.startswith(p)), None)
            if tt and abs(tt.year - y_cu) <= 1:
                goc = tt; nguon["moc_excel"] += 1
            else:
                goc = next((v for v in (m["hdmb"], m["bg"], m["nop"], m["gcn"]) if v.year == y_cu), None)
                if goc:
                    nguon["moc_cung_nam"] += 1
                else:
                    goc = dt.date(y_cu, 7, 1); nguon["giua_nam"] += 1
        if delta == 0:
            y_moi = y_cu
        elif quy_tac == "cu" or goc == dt.date(y_cu, 7, 1):
            y_moi = y_cu + ((goc + dt.timedelta(days=delta)).year - goc.year)
        else:
            y_moi = (goc + dt.timedelta(days=delta)).year
        x = L.MA.match(ma)
        bd[ma] = ma[:x.start("y")] + str(y_moi) + ma[x.end("y"):]
    return bd, nguon


W_T, W_SEP = qn("w:t"), {qn("w:br"): "\n", qn("w:cr"): "\n", qn("w:tab"): "\t"}


def _manh(p, tach=True):
    out = []
    for r in p.xpath("./w:r | ./w:hyperlink/w:r | ./w:ins/w:r | ./w:smartTag/w:r"):
        for ch in r:
            if ch.tag == W_T:
                out.append((ch, ch.text or ""))
            elif tach and ch.tag in W_SEP:
                out.append((None, W_SEP[ch.tag]))
    return out


def _runs(p):
    out = []
    for r in p.xpath("./w:r | ./w:hyperlink/w:r | ./w:ins/w:r | ./w:smartTag/w:r"):
        ts = r.xpath("./w:t")
        if ts:
            out.append(ts)
    return out


def ap_spans(manh, sp):
    bien, pos = [], 0
    for t, x in manh:
        bien.append((pos, pos + len(x), t)); pos += len(x)
    n = 0
    for a, b, moi in reversed(sp):
        cham = [(x0, x1, t) for x0, x1, t in bien if x0 < b and x1 > a]
        if any(t is None for _, _, t in cham) or not cham:
            continue
        dau = True
        for x0, x1, t in cham:
            txt = t.text or ""
            i0, i1 = max(a, x0) - x0, min(b, x1) - x0
            t.text = txt[:i0] + (moi if dau else "") + txt[i1:]
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            dau = False
        n += 1
    return n


def sua_doan(p, f):
    manh = _manh(p)
    if not manh:
        return 0
    sp = f.spans("".join(x for _, x in manh))
    return ap_spans(manh, sp) if sp else 0


def tat_ca_doan(d):
    els = [d.element.body]
    for s in d.sections:
        for hf in (s.header, s.footer, s.first_page_header, s.first_page_footer, s.even_page_header, s.even_page_footer):
            try:
                if hf is not None and hf._element is not None:
                    els.append(hf._element)
            except Exception:
                pass
    seen = set()
    for e in els:
        for p in e.iter(qn("w:p")):
            if p not in seen:
                seen.add(p)
                yield p


def chu_docx(path):
    d = docx.Document(LP + path)
    return "\n".join("".join(x for _, x in _manh(p)) for p in tat_ca_doan(d))


def xu_ly_docx(args):
    path, k, delta, bd, nam_hd = args
    f = Doi(k, delta, bd, nam_hd)
    d = docx.Document(LP + path)
    n = sum(sua_doan(p, f) for p in tat_ca_doan(d))
    if n and GHI:
        d.save(LP + path)
    return path, n, dict(f.dem)


def xu_ly_xlsx(path, f):
    wb = openpyxl.load_workbook(LP + path)
    n = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, dt.datetime) and v.year >= 2026 and f.delta.days:
                    c.value = v + f.delta; n += 1
                elif isinstance(v, str):
                    nv = f(v)
                    if nv != v:
                        c.value = nv; n += 1
    if n and GHI:
        wb.save(LP + path)
    return n


def xu_ly_txt(path, f):
    s = open(LP + path, encoding="utf-8").read()
    ns = f(s)
    if ns != s and GHI:
        open(LP + path, "w", encoding="utf-8").write(ns)
    return int(ns != s)


def thu_muc_khach(k):
    g = [p for p in glob.glob(os.path.join(MOCK, k + "*")) if os.path.isdir(p)]
    assert len(g) == 1, (k, g)
    return g[0]


def ngay_giay(t, delta, moc):
    tu, den = moc["giu_cho"] - dt.timedelta(days=60), moc["gcn"] + dt.timedelta(days=60)
    for m in L.NGAY.finditer(t):
        d, mo, y, kieu = L.lay_ngay(m)
        x = L.ngay_hop_le(d, mo, y)
        if (x and kieu == "chu" and tu <= x <= den
                and re.search(r"[^\W\d_][^\n,]{0,40},\s*$", t[max(0, m.start() - 45):m.start()])):
            return x + dt.timedelta(days=delta)
    c = collections.Counter()
    for m in L.NGAY.finditer(t):
        d, mo, y, kieu = L.lay_ngay(m)
        x = L.ngay_hop_le(d, mo, y)
        if x and kieu != "thang" and tu <= x <= den and L.loai_ngay(t, m) == "doi":
            c[x] += 1
    if not c:
        return None
    top = max(c.values())
    return min(x for x, v in c.items() if v == top) + dt.timedelta(days=delta)


def moc_dung(k, m, delta):
    n, D = NHOM[k], dt.timedelta(days=delta)
    if n in ("E1", "E2"):
        return m["bg_dk"] + D
    if n == "E3":
        return m["nop"] + D
    if n == "E4":
        return m["nop"] + D + dt.timedelta(days=1)
    return NGAY_CHOT + dt.timedelta(days=1)


def main():
    os.makedirs(OUT, exist_ok=True)
    wb = openpyxl.load_workbook(XLSX)
    M = moc_khach(wb)
    plan = {}
    for k in sorted(M):
        m = M[k]
        de = tinh_delta(k, m)
        D = dt.timedelta(days=de)
        loi = []
        if m["giu_cho"] + D < LUAT_HL:
            loi.append("giữ chỗ trước 01/08/2024")
        if m["hdmb"] + D > HD_MAX:
            loi.append("HĐMB sau 30/06/2027")
        plan[k] = dict(nhom=NHOM[k], delta=de, **{x: m[x] + D if isinstance(m[x], dt.date) else m[x] for x in m}, loi=loi)
    man = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "data_manifest.csv"), encoding="utf-8-sig"))
           if r["ma_kh"] and r["khu_vuc"] == "Mock Data"]
    texts = collections.defaultdict(list)
    giay = []
    for r in man:
        p = os.path.join(ROOT, "data", "text", r["sha256"] + ".json")
        t = "\n".join(x["text"] for x in json.load(open(p, encoding="utf-8"))["khoi"]) if os.path.exists(p) else ""
        texts[r["ma_kh"]].append(t)
        if r["nap"] == "co":
            giay.append((r, t))
    bd_all, nguon_ma = {}, collections.Counter()
    for k in plan:
        bd, ng = lap_ban_do_ma(k, plan[k]["delta"], texts[k], M[k])
        bd_all[k] = {a: b for a, b in bd.items() if a != b}
        nguon_ma.update(ng)
        plan[k]["nam_hd"] = plan[k]["hdmb"].year
    dot = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for r, t in giay:
        if r["stage"] == "3" and r["tranche"] and r["ma_kh"] in M:
            x = ngay_giay(t, 0, M[r["ma_kh"]])
            if x:
                dot[r["ma_kh"]][r["tranche"]][x] += 1
    ps_rows = []
    for r, t in giay:
        k = r["ma_kh"]
        if k not in plan:
            continue
        pl, D = plan[k], dt.timedelta(days=plan[k]["delta"])
        st, tr = r["stage"], r["tranche"]
        san = {"1": pl["giu_cho"], "2": pl["hdmb"] - dt.timedelta(days=15),
               "4": pl["bg_dk"] - dt.timedelta(days=45), "5": pl["bg"]}.get(st)
        if st == "3":
            san = (dot[k][tr].most_common(1)[0][0] + D) if tr and dot[k][tr] else pl["hdmb"]
        ng = ngay_giay(t, pl["delta"], M[k])
        cach = "ngay_trong_giay"
        if ng is None or (san and san > ng):
            ng, cach = san or pl["hdmb"], "moc_giai_doan"
        dung = moc_dung(k, M[k], pl["delta"])
        ps = ng < dung and ng <= NGAY_CHOT
        ps_rows.append([r["duong_dan"], k, fd(ng), cach, "co" if ps else "khong"])
    L1 = [f"# Phiếu dời lịch khách – {'ĐÃ GHI' if GHI else 'chạy thử'} {NOW}", "",
          f"Ngày chốt dữ liệu: **{fd(NGAY_CHOT)}**", "",
          "| KH | Nhóm | Δ (ngày) | Giữ chỗ | HĐMB | BG dự kiến | BG thực tế | Nộp sang tên | Nhận GCN | Lỗi |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for k, p in plan.items():
        L1.append(f"| {k} | {p['nhom']} | {p['delta']} | {fd(p['giu_cho'])} | {fd(p['hdmb'])} | {fd(p['bg_dk'])} | "
                  f"{fd(p['bg'])} | {fd(p['nop'])} | {fd(p['gcn'])} | {'; '.join(p['loi'])} |")
    L1 += ["", f"Mã có năm: {sum(len(v) for v in bd_all.values())} mã đổi năm; nguồn năm: {dict(nguon_ma)}", ""]
    for k in plan:
        for a, b in sorted(bd_all[k].items())[:6]:
            L1.append(f"- {k}: `{a}` → `{b}`")
    c = collections.Counter((x[1], x[4]) for x in ps_rows)
    L1 += ["", "Giấy đã phát sinh / chưa phát sinh tại ngày chốt:", ""]
    for k in plan:
        L1.append(f"- {k} ({plan[k]['nhom']}): {c[(k, 'co')]} đã phát sinh, {c[(k, 'khong')]} chưa")
    if "--chi-ke-hoach" in sys.argv:
        open(os.path.join(OUT, "phieu.md"), "w", encoding="utf-8").write("\n".join(L1) + "\n")
        with open(os.path.join(OUT, "phat_sinh_thu.csv"), "w", newline="", encoding="utf-8-sig") as fh:
            csv.writer(fh).writerows([["duong_dan", "ma_kh", "ngay_giay", "cach_xac_dinh", "da_phat_sinh"]] + ps_rows)
        return
    jobs, khac = [], []
    for k, p in plan.items():
        root = thu_muc_khach(k)
        for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
            if not os.path.isfile(f):
                continue
            ext = f.lower().rsplit(".", 1)[-1]
            if ext == "docx":
                jobs.append((f, k, p["delta"], bd_all[k], p["nam_hd"]))
            elif ext in ("xlsx", "md", "txt", "json", "svg"):
                khac.append((f, k, ext))
    tong = collections.Counter()
    so_file = collections.Counter()
    with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 2)) as ex:
        for i, (path, n, dem) in enumerate(ex.map(xu_ly_docx, jobs, chunksize=8), 1):
            tong.update(dem)
            so_file["docx_doi" if n else "docx_giu"] += 1
            if i % 1000 == 0:
                print(f"  docx {i}/{len(jobs)}", flush=True)
    for f, k, ext in khac:
        p = plan[k]
        fo = Doi(k, p["delta"], bd_all[k], p["nam_hd"])
        if ext == "xlsx":
            n = xu_ly_xlsx(f, fo)
        elif ext == "json":
            n = xu_ly_txt(f, fo)
        else:
            n = xu_ly_txt(f, fo)
        tong.update(fo.dem)
        so_file[ext + ("_doi" if n else "_giu")] += 1
    L1 += ["", f"File: {dict(so_file)}", f"Ngày/mã gặp trong hồ sơ: {dict(tong)}"]
    n_x = sua_excel(wb, plan, bd_all, M)
    L1 += [f"Excel: {n_x} ô đổi"]
    if GHI:
        wb.save(XLSX)
        with open(os.path.join(ROOT, "data", "nhat_ky_thay_doi_dataset.csv"), "a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            for k, p in plan.items():
                w.writerow([NOW, k, "doi_lich", f"Mock Data/{os.path.basename(thu_muc_khach(k))}",
                            f"dời lịch Δ={p['delta']} ngày, nhóm {p['nhom']}, ngày chốt {fd(NGAY_CHOT)}", ""])
    with open(os.path.join(OUT, "lich_khach.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["ma_kh", "nhom", "delta_ngay", "giu_cho", "hdmb", "bg_du_kien", "bg_thuc_te", "nop_sang_ten",
                    "nhan_gcn", "moc_dung"])
        for k, p in plan.items():
            w.writerow([k, p["nhom"], p["delta"], fd(p["giu_cho"]), fd(p["hdmb"]), fd(p["bg_dk"]), fd(p["bg"]),
                        fd(p["nop"]), fd(p["gcn"]), fd(moc_dung(k, M[k], p["delta"]))])
    with open(os.path.join(ROOT, "data", "phat_sinh_tai_lieu.csv") if GHI else os.path.join(OUT, "phat_sinh_thu.csv"),
              "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["duong_dan", "ma_kh", "ngay_giay", "cach_xac_dinh", "da_phat_sinh"])
        w.writerows(ps_rows)
    open(os.path.join(OUT, "phieu.md"), "w", encoding="utf-8").write("\n".join(L1) + "\n")
    print("\n".join(L1[:8] + L1[-4:]))


def ly_do_vuong(k, p, M):
    T = NGAY_CHOT
    n = p["nhom"]
    if n == "E1":
        qh = (T - p["bg_dk"]).days
        return ("Chưa thanh toán đợt 4 (khi bàn giao)",
                f"Khách chưa nộp đợt 4, đến hạn {fd(p['bg_dk'])} (cùng ngày dự kiến bàn giao), quá hạn {qh} ngày; "
                "chủ đầu tư tạm dừng bàn giao theo hợp đồng",
                "Khách nộp đợt 4 và tiền lãi chậm trả theo HĐMB; chủ đầu tư thông báo lại lịch bàn giao")
    if n == "E2":
        qh = (T - p["bg_dk"]).days
        return ("Chờ ngân hàng giải ngân đợt 4",
                f"{p['ngan_hang'] or 'Ngân hàng'} chưa giải ngân đợt 4 do hồ sơ đề nghị giải ngân chưa đủ điều kiện; "
                f"đợt 4 đến hạn {fd(p['bg_dk'])}, quá hạn {qh} ngày, chủ đầu tư chưa bàn giao",
                "Khách bổ sung hồ sơ theo yêu cầu của ngân hàng để được giải ngân, hoặc tự nộp đợt 4")
    if n == "E3":
        han = p["bg"] + dt.timedelta(days=50)
        return ("Chưa nộp hồ sơ sang tên, quá hạn 50 ngày",
                f"Bàn giao {fd(p['bg'])}; hạn nộp hồ sơ cấp GCN {fd(han)} đã qua {(T - han).days} ngày; khách chưa nộp "
                "lệ phí trước bạ và chưa ký tờ khai đăng ký biến động",
                "Khách nộp lệ phí trước bạ, ký tờ khai; chủ đầu tư nộp hồ sơ đến Văn phòng đăng ký đất đai")
    if n == "E4":
        return ("Hồ sơ sang tên bị trả",
                f"Hồ sơ nộp {fd(p['nop'])} bị Văn phòng đăng ký đất đai trả lại do diện tích trên tờ khai lệch với bản vẽ "
                "hoàn công",
                "Chủ đầu tư sửa tờ khai theo bản vẽ hoàn công, khách ký lại và nộp lại hồ sơ")
    chet = dt.date(2028, 2, 2) + dt.timedelta(days=p["delta"])
    return ("Bên mua qua đời, chờ khai nhận thừa kế",
            f"Bên mua mất ngày {fd(chet)}; ủy quyền chấm dứt; hồ sơ sang tên đã nộp phải rút lại; chưa có văn bản "
            "thỏa thuận phân chia di sản",
            "Người thừa kế niêm yết và công chứng văn bản thỏa thuận phân chia di sản; chủ đầu tư xác nhận người kế thừa "
            "hợp đồng; nộp lại hồ sơ cấp GCN cho người thừa kế")


def sua_excel(wb, plan, bd_all, M):
    return doi_excel(wb, plan, bd_all) + trang_thai_excel(wb, plan, M)


def doi_excel(wb, plan, bd_all):
    n = 0
    fo = {k: Doi(k, p["delta"], bd_all[k], p["nam_hd"]) for k, p in plan.items()}
    for ten in ("TK_Giao dịch", "Bàn giao", "TĐ_Thanh toán", "TT_Khách"):
        ws, hd, rows = bang(wb, ten)
        for k, r in rows.items():
            for j, h in enumerate(hd, 1):
                if not h or h in ("Mã KH", "Họ và tên", "Ngày sinh", "Ngày cấp CCCD", "Ngày ĐKKH", "Số ĐKKH", "CCCD",
                                  "CCCD vợ/chồng", "CCCD người được ủy quyền"):
                    continue
                c = ws.cell(r, j)
                v = c.value
                if isinstance(v, dt.datetime) and plan[k]["delta"]:
                    c.value = v + dt.timedelta(days=plan[k]["delta"]); n += 1
                elif isinstance(v, str):
                    nv = fo[k](v)
                    if nv != v:
                        c.value = nv; n += 1
    ws = wb["TH_bo_sung"]
    for r in range(4, ws.max_row + 1):
        k = ws.cell(r, 1).value
        if k not in plan:
            continue
        for j in (4, 5, 6):
            v = ws.cell(r, j).value
            if isinstance(v, str):
                nv = fo[k](v)
                if nv != v:
                    ws.cell(r, j).value = nv; n += 1
        ds = [L.ngay_hop_le(*L.lay_ngay(m)[:3]) for m in L.NGAY.finditer(str(ws.cell(r, 5).value or ""))]
        ds = [x for x in ds if x]
        if ds and min(ds) > NGAY_CHOT:
            g = ws.cell(r, 6).value or ""
            if "chưa xảy ra tại ngày chốt" not in g:
                ws.cell(r, 6).value = (g + "; " if g else "") + f"chưa xảy ra tại ngày chốt {fd(NGAY_CHOT)} (dự kiến)"; n += 1
    return n


def trang_thai_excel(wb, plan, M):
    n = 0
    bg, hb, rb = bang(wb, "Bàn giao")
    moi = ["Ngày nộp hồ sơ dự kiến", "Ngày nhận GCN dự kiến", "Nhóm trạng thái", "Bước đang dừng", "Lý do vướng",
           "Việc cần làm để tiếp tục"]
    col = {}
    for h in moi:
        if h in hb:
            col[h] = hb.index(h) + 1
        else:
            j = len([x for x in hb if x]) + 1
            bg.cell(DONG_TIEU_DE, j).value = h; hb = [c.value for c in bg[DONG_TIEU_DE]]; col[h] = j
    ci = lambda h: hb.index(h) + 1
    for k, r in rb.items():
        if k not in plan:
            continue
        p = plan[k]
        nh = p["nhom"]
        def ghi(h, v, r=r):
            bg.cell(r, ci(h) if h in hb else col[h]).value = v
        if nh in ("B", "C", "D", "E1", "E2", "E3", "E4", "E5"):
            ghi("Ngày nhận GCN dự kiến", dt.datetime.combine(p["gcn"], dt.time()) if nh in ("B", "C", "D") else None)
            ghi("Số GCN mới", None); ghi("Ngày nhận GCN", None)
        if nh in ("C", "D", "E1", "E2", "E3"):
            ghi("Ngày nộp hồ sơ dự kiến", dt.datetime.combine(p["nop"], dt.time()) if nh in ("C", "D") else None)
            ghi("Số hồ sơ đăng ký biến động", None); ghi("Ngày nộp hồ sơ sang tên", None)
        if nh in ("D", "E1", "E2"):
            ghi("Ngày bàn giao", None)
        if nh.startswith("E"):
            buoc, ly, viec = ly_do_vuong(k, p, M)
            ghi("Trạng thái hồ sơ", "Bị vướng"); ghi("Nhóm trạng thái", "Bị vướng – cần xử lý để tiếp tục")
            ghi("Bước đang dừng", buoc); ghi("Lý do vướng", ly); ghi("Việc cần làm để tiếp tục", viec)
        else:
            ghi("Trạng thái hồ sơ", TRANG_THAI[nh]); ghi("Nhóm trạng thái", NHOM_TT[nh])
            ghi("Bước đang dừng", {"P": "Đã nhận GCN", "A": "Đã nhận GCN", "B": "Chờ cơ quan đăng ký cấp GCN",
                                   "C": f"Chờ nộp hồ sơ sang tên (hạn {fd(p['bg'] + dt.timedelta(days=50))})",
                                   "D": f"Đã nộp đợt 3, chờ bàn giao (dự kiến {fd(p['bg_dk'])})"}[nh])
            ghi("Lý do vướng", None); ghi("Việc cần làm để tiếp tục", None)
        n += 1
    tt, ht, rt = bang(wb, "TĐ_Thanh toán")
    j = ht.index("Đã nộp đến đợt") + 1 if "Đã nộp đến đợt" in ht else len([x for x in ht if x]) + 1
    tt.cell(DONG_TIEU_DE, j).value = "Đã nộp đến đợt"
    for k, r in rt.items():
        if k in plan:
            tt.cell(r, j).value = DA_NOP_DOT[plan[k]["nhom"]]
    ws = wb["TH_bo_sung"]
    da_co = {(ws.cell(r, 1).value, ws.cell(r, 4).value) for r in range(4, ws.max_row + 1)}
    them = [("CHUNG", "Ngày chốt dữ liệu", "Bộ dữ liệu", "Ngày chốt dữ liệu (\"hôm nay\" của bộ mô phỏng)", fd(NGAY_CHOT),
             "Mô phỏng bổ sung 15/12/2026: dời lịch từng khách (data/doi_lich/lich_khach.csv) để các bộ hồ sơ có tiến độ "
             "khác nhau")]
    for k, p in plan.items():
        if p["nhom"].startswith("E"):
            buoc, ly, viec = ly_do_vuong(k, p, M)
            them.append((k, "Tình trạng tại ngày chốt", "Vướng mắc", buoc, ly,
                         "Mô phỏng bổ sung 15/12/2026" + (" – dựa trên tình huống TH-B07 có sẵn" if k == "KH029" else "")))
    for row in them:
        if (row[0], row[3]) in da_co:
            continue
        r = ws.max_row + 1
        for j, v in enumerate(row, 1):
            ws.cell(r, j).value = v
        n += 1
    return n


RE_HAN_TT = re.compile(r"Hạn thanh toán cuối cùng:[^\n]*?(\d{1,2})/(\d{1,2})/(\d{4})")
THONG_BAO_TT = re.compile(r"^thông báo thanh toán\s*\.docx$", re.I)


def lap_phat_sinh():
    p = lambda s: dt.datetime.strptime(s, "%d/%m/%Y").date() if s else None
    lk = {x["ma_kh"]: x for x in csv.DictReader(open(os.path.join(OUT, "lich_khach.csv"), encoding="utf-8-sig"))}
    M = {k: dict(giu_cho=p(x["giu_cho"]), hdmb=p(x["hdmb"]), bg_dk=p(x["bg_du_kien"]), bg=p(x["bg_thuc_te"]),
                 nop=p(x["nop_sang_ten"]), gcn=p(x["nhan_gcn"])) for k, x in lk.items()}
    giay = []
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "data_manifest.csv"), encoding="utf-8-sig")):
        if r["ma_kh"] in M and r["khu_vuc"] == "Mock Data" and r["nap"] == "co":
            f = os.path.join(ROOT, "data", "text", r["sha256"] + ".json")
            t = "\n".join(x["text"] for x in json.load(open(f, encoding="utf-8"))["khoi"]) if os.path.exists(f) else ""
            giay.append((r, t))
    dot = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for r, t in giay:
        if r["stage"] == "3" and r["tranche"]:
            x = ngay_giay(t, 0, M[r["ma_kh"]])
            if x:
                dot[r["ma_kh"]][r["tranche"]][x] += 1
    rows = []
    for r, t in giay:
        k, pl = r["ma_kh"], M[r["ma_kh"]]
        st, tr = r["stage"], r["tranche"]
        san = {"1": pl["giu_cho"], "2": pl["hdmb"] - dt.timedelta(days=15),
               "4": pl["bg_dk"] - dt.timedelta(days=45), "5": pl["bg"]}.get(st)
        if st == "3":
            san = dot[k][tr].most_common(1)[0][0] if tr and dot[k][tr] else pl["hdmb"]
        ng, cach = ngay_giay(t, 0, pl), "ngay_trong_giay"
        if ng is None or (san and san > ng):
            ng, cach = san or pl["hdmb"], "moc_giai_doan"
        han = (RE_HAN_TT.search(t) if NHOM[k] in ("E1", "E2") and st == "3"
               and THONG_BAO_TT.match(os.path.basename(r["duong_dan"])) else None)
        if han:
            ng, cach = dt.date(int(han[3]), int(han[2]), int(han[1])), "han_thanh_toan"
            ps = ng <= moc_dung(k, pl, 0) and ng <= NGAY_CHOT
        else:
            ps = ng < moc_dung(k, pl, 0) and ng <= NGAY_CHOT
        rows.append([r["duong_dan"], k, fd(ng), cach, "co" if ps else "khong"])
    with open(os.path.join(ROOT, "data", "phat_sinh_tai_lieu.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["duong_dan", "ma_kh", "ngay_giay", "cach_xac_dinh", "da_phat_sinh"])
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    if "--phat-sinh" in sys.argv:
        rs = lap_phat_sinh()
        print(len(rs), "giấy;", collections.Counter((NHOM[x[1]], x[4]) for x in rs))
    else:
        main()
