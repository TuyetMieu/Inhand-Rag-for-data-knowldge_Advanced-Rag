import collections
import csv
import datetime as dt
import glob
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import docx
import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import doi_lich_khach as T
from tools import lich_ngay as L

GHI = "--ghi" in sys.argv
REGEX = (L.NGAY, L.MA, T.HOA_DON, T.MA_GD)


def _goc(manh, s):
    m, pos, k = [], 0, 0
    for t, x in manh:
        for _ in x:
            m.append(k if t is not None else None)
            if t is not None:
                k += 1
    m.append(k)
    return m


def tho(s, manh):
    g = _goc(manh, s)
    return {khoa(R, a, g) for R in REGEX for a in R.finditer(s)}


def khoa(R, m, g):
    return R.pattern[:20], g[m.start()], g[m.end() - 1], m.group(0)


def xu_ly(args):
    path, k, delta, bd, nam_hd = args
    f = T.Doi(k, delta, bd, nam_hd)
    d = docx.Document(T.LP + path)
    n = bo = 0
    for p in T.tat_ca_doan(d):
        moi = T._manh(p, tach=True)
        if not any(t is None for t, _ in moi):
            continue
        s = "".join(x for _, x in moi)
        cu = T._manh(p, tach=False)
        da_thay = tho("".join(x for _, x in cu), cu)
        g = _goc(moi, s)
        chua = []
        for a, b, v in f.spans(s):
            ok = False
            for R in REGEX:
                for m in R.finditer(s):
                    if m.start() <= a and b <= m.end():
                        ok = ok or khoa(R, m, g) in da_thay
            if ok:
                bo += 1
            else:
                chua.append((a, b, v))
        if chua:
            n += T.ap_spans(moi, chua)
    if n and GHI:
        d.save(T.LP + path)
    return path, n, bo


def main():
    t0 = time.time()
    lk = {x["ma_kh"]: x for x in csv.DictReader(open(os.path.join(T.OUT, "lich_khach.csv"), encoding="utf-8-sig"))}
    wb = openpyxl.load_workbook(T.XLSX)
    gd, hg, rg = T.bang(wb, "TK_Giao dịch")
    p = lambda s: dt.datetime.strptime(s, "%d/%m/%Y").date() if s else None
    goc, plan = {}, {}
    for k, x in lk.items():
        D = dt.timedelta(days=int(x["delta_ngay"]))
        dc = gd.cell(rg[k], hg.index("Ngày đặt cọc") + 1).value
        goc[k] = dict(giu_cho=p(x["giu_cho"]) - D, dat_coc=dc.date() - D, hdmb=p(x["hdmb"]) - D,
                      bg_dk=p(x["bg_du_kien"]) - D, bg=p(x["bg_thuc_te"]) - D, nop=p(x["nop_sang_ten"]) - D,
                      gcn=p(x["nhan_gcn"]) - D)
        plan[k] = dict(delta=int(x["delta_ngay"]), nam_hd=p(x["hdmb"]).year)
    moc = max(os.path.getmtime(f) for f in glob.glob(os.path.join(ROOT, "data", "text", "*.json"))) - 600
    texts = collections.defaultdict(list)
    for f in glob.glob(os.path.join(ROOT, "data", "text", "*.json")):
        if os.path.getmtime(f) >= moc:
            continue
        j = json.load(open(f, encoding="utf-8"))
        dd = j.get("duong_dan") or ""
        if dd.startswith("Mock Data/KH"):
            texts[dd[10:15]].append("\n".join(x["text"] for x in j["khoi"]))
    bd = {k: {a: b for a, b in T.lap_ban_do_ma(k, plan[k]["delta"], texts[k], goc[k])[0].items() if a != b}
          for k in plan}
    print("bảng mã:", sum(len(v) for v in bd.values()), "mã;", "chữ cũ:", sum(len(v) for v in texts.values()), "giấy")
    jobs = []
    for k in plan:
        if not plan[k]["delta"] and not bd[k]:
            continue
        for f in glob.glob(os.path.join(T.thu_muc_khach(k), "**", "*.docx"), recursive=True):
            jobs.append((f, k, plan[k]["delta"], bd[k], plan[k]["nam_hd"]))
    T.GHI = GHI
    dem = collections.Counter()
    vd = []
    with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 2)) as ex:
        for path, n, bo in ex.map(xu_ly, jobs, chunksize=8):
            dem["file_sua"] += bool(n); dem["cho_sua"] += n; dem["da_xu_ly_lan_dau"] += bo
            if n and len(vd) < 12:
                vd.append(path)
    print(dict(dem), f"{time.time() - t0:.0f}s")
    for x in vd:
        print("  ", x[-100:])
    if GHI:
        with open(os.path.join(ROOT, "data", "nhat_ky_thay_doi_dataset.csv"), "a", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow([T.NOW, "", "doi_lich_cho_sot_xuong_dong", "Mock Data/KH*/**/*.docx",
                                     f"mã/ngày đứng sát dòng sau (w:br) bị sót ở lần ghi đầu: {dict(dem)}", ""])


if __name__ == "__main__":
    main()
