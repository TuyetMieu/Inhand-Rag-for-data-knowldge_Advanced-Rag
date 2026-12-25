import collections
import csv
import datetime as dt
import glob
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import doi_lich_khach as T
from tools import lich_ngay as L

GHI = "--ghi" in sys.argv
T.GHI = GHI


def xu_ly_docx(args):
    path, k, bd, nam_hd = args
    return T.xu_ly_docx((path, k, 0, bd, nam_hd))


def main():
    wb = openpyxl.load_workbook(T.XLSX)
    moi = T.moc_khach(wb)
    lk = {x["ma_kh"]: x for x in csv.DictReader(open(os.path.join(T.OUT, "lich_khach.csv"), encoding="utf-8-sig"))}
    plan, goc = {}, {}
    for k, m in moi.items():
        de = int(lk[k]["delta_ngay"])
        D = dt.timedelta(days=de)
        assert T.fd(m["hdmb"]) == lk[k]["hdmb"], k
        plan[k] = dict(m, nhom=lk[k]["nhom"], delta=de, nam_hd=m["hdmb"].year)
        goc[k] = {x: (v - D if isinstance(v, dt.date) else v) for x, v in m.items()}
    man = [r for r in csv.DictReader(open(os.path.join(T.ROOT, "data", "data_manifest.csv"), encoding="utf-8-sig"))
           if r["ma_kh"] and r["khu_vuc"] == "Mock Data"]
    texts = collections.defaultdict(list)
    for r in man:
        p = os.path.join(T.ROOT, "data", "text", r["sha256"] + ".json")
        if os.path.exists(p):
            texts[r["ma_kh"]].append("\n".join(x["text"] for x in json.load(open(p, encoding="utf-8"))["khoi"]))
    corr, va_cham = {}, []
    for k in plan:
        cu, _ = T.lap_ban_do_ma(k, plan[k]["delta"], texts[k], goc[k], quy_tac="cu")
        dung, _ = T.lap_ban_do_ma(k, plan[k]["delta"], texts[k], goc[k], quy_tac="moi")
        c = {cu[a]: dung[a] for a in cu if cu[a] != dung[a]}
        sau_dung = set(dung.values()) | set(a for a in cu if a not in c)
        for sai, d in c.items():
            if sai in set(dung[a] for a in dung if cu[a] == dung[a]):
                va_cham.append((k, sai, d))
        corr[k] = {s: d for s, d in c.items() if not any(v[0] == k and v[1] == s for v in va_cham)}
        _ = sau_dung
    print("mã cần sửa:", sum(len(v) for v in corr.values()), "· va chạm (không sửa được bằng thay chuỗi):", va_cham)
    for k in plan:
        for a, b in list(corr[k].items())[:3]:
            print(f"  {k}: {a} → {b}")
    jobs, khac = [], []
    for k, p in plan.items():
        root = T.thu_muc_khach(k)
        for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
            if not os.path.isfile(f):
                continue
            ext = f.lower().rsplit(".", 1)[-1]
            if ext == "docx" and corr[k]:
                jobs.append((f, k, corr[k], p["nam_hd"]))
            elif ext in ("xlsx", "md", "txt", "json", "svg"):
                khac.append((f, k, ext))
    dem = collections.Counter()
    with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 2)) as ex:
        for path, n, _ in ex.map(xu_ly_docx, jobs, chunksize=8):
            dem["docx_sua" if n else "docx_giu"] += 1
    RA = re.compile(r'("ngay_ra_soat":\s*")(\d{2})/(\d{2})/(\d{4})(")')
    for f, k, ext in khac:
        fo = T.Doi(k, 0, corr[k], plan[k]["nam_hd"])
        if ext == "xlsx":
            n = T.xu_ly_xlsx(f, fo) if corr[k] else 0
        else:
            s = open(T.LP + f, encoding="utf-8").read()
            ns = fo(s) if corr[k] else s
            if ext == "json" and plan[k]["delta"]:
                D = dt.timedelta(days=plan[k]["delta"])
                ns = RA.sub(lambda m: m.group(1) + (dt.date(int(m.group(4)), int(m.group(3)), int(m.group(2))) - D)
                            .strftime("%d/%m/%Y") + m.group(5), ns)
            n = int(ns != s)
            if n and GHI:
                open(T.LP + f, "w", encoding="utf-8").write(ns)
        dem[ext + ("_sua" if n else "_giu")] += 1
    nx = 0
    for ten in ("TK_Giao dịch", "Bàn giao", "TĐ_Thanh toán", "TT_Khách"):
        ws, hd, rows = T.bang(wb, ten)
        for k, r in rows.items():
            fo = T.Doi(k, 0, corr[k], plan[k]["nam_hd"])
            for j in range(1, len(hd) + 1):
                v = ws.cell(r, j).value
                if isinstance(v, str) and corr[k]:
                    nv = fo(v)
                    if nv != v:
                        ws.cell(r, j).value = nv; nx += 1
    ws = wb["TH_bo_sung"]
    for r in range(4, ws.max_row + 1):
        k = ws.cell(r, 1).value
        if k in corr and corr[k]:
            fo = T.Doi(k, 0, corr[k], plan[k]["nam_hd"])
            for j in (4, 5, 6):
                v = ws.cell(r, j).value
                if isinstance(v, str) and fo(v) != v:
                    ws.cell(r, j).value = fo(v); nx += 1
    nx += T.trang_thai_excel(wb, plan, goc)
    print("file:", dict(dem), "· ô Excel:", nx)
    if GHI:
        wb.save(T.XLSX)
        with open(os.path.join(T.ROOT, "data", "nhat_ky_thay_doi_dataset.csv"), "a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            for k in plan:
                if corr[k]:
                    w.writerow([T.NOW, k, "sua_nam_ma", f"Mock Data/{os.path.basename(T.thu_muc_khach(k))}",
                                "năm mã theo năm sự kiện sau dời: " + "; ".join(f"{a}→{b}" for a, b in corr[k].items()), ""])
            w.writerow([T.NOW, "", "tra_ngay_ra_soat", "Mock Data/*/00_Quan_ly_ho_so/metadata_*.json",
                        "ngay_ra_soat là dấu mô phỏng, không dời", ""])
            w.writerow([T.NOW, "", "xoa_moc_chua_xay_ra", "Data/Du_lieu_mau_100_final.xlsx",
                        "xóa ngày bàn giao/nộp/GCN chưa xảy ra tại ngày chốt 30/06/2028", ""])


if __name__ == "__main__":
    main()
