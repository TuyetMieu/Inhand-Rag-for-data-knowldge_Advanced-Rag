import collections
import csv
import datetime as dt
import glob
import json
import os
import re
import sys
import time

import docx
import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import doi_lich_khach as T
from tools import lich_ngay as L

GHI = "--ghi" in sys.argv
T.GHI = GHI
MOC_CHU_CU = dt.datetime(2026, 12, 15, 5, 40, 0).timestamp()
NAM_MOI = r"(?:19[5-9]\d|20[0-4]\d)"
GIU_048 = frozenset({dt.date(2025, 11, 30), dt.date(2023, 9, 16), dt.date(2023, 6, 15), dt.date(2025, 6, 24),
                     dt.date(2024, 5, 15)})
D048, D001 = 560, -557


class DoiMoiNam(T.Doi):
    NGAY = re.compile(L.NGAY.pattern.replace(L.NAM_DOI, NAM_MOI), re.I)
    MA = re.compile(L.MA.pattern.replace(L.NAM_DOI, NAM_MOI))
    HOA_DON = re.compile(r"\b1C(2\d)T[A-Z]{2}")
    giu = GIU_048


def chu_cu():
    out = collections.defaultdict(dict)
    for f in glob.glob(os.path.join(ROOT, "data", "text", "*.json")):
        if os.path.getmtime(f) >= MOC_CHU_CU:
            continue
        j = json.load(open(f, encoding="utf-8"))
        dd = j.get("duong_dan") or ""
        if dd[10:15] in ("KH048", "KH001") and dd.startswith("Mock Data/KH"):
            out[dd[10:15]][dd] = "\n".join(x["text"] for x in j["khoi"])
    return out


def ngay_doi(t):
    s = set()
    for m in L.NGAY.finditer(t):
        x = L.ngay_hop_le(*L.lay_ngay(m)[:3])
        if x and L.loai_ngay(t, m) == "doi":
            s.add(x)
    return s


def main():
    t0 = time.time()
    wb = openpyxl.load_workbook(T.XLSX)
    lk = {x["ma_kh"]: x for x in csv.DictReader(open(os.path.join(T.OUT, "lich_khach.csv"), encoding="utf-8-sig"))}
    assert lk["KH048"]["delta_ngay"] == "-560" and lk["KH001"]["delta_ngay"] == "0", "đã chạy rồi?"
    M = T.moc_khach(wb)
    cu = chu_cu()
    g048 = {x: (v + dt.timedelta(days=D048) if isinstance(v, dt.date) else v) for x, v in M["KH048"].items()}
    g048.update({x: (dt.datetime.strptime(lk["KH048"][c], "%d/%m/%Y").date() + dt.timedelta(days=D048))
                 for x, c in (("bg", "bg_thuc_te"), ("nop", "nop_sang_ten"), ("gcn", "nhan_gcn"))})
    bd48, _ = T.lap_ban_do_ma("KH048", -D048, list(cu["KH048"].values()), g048)
    nguoc48 = {b: a for a, b in bd48.items() if a != b}
    assert len(nguoc48) == len({a for a, b in bd48.items() if a != b}), "bảng mã KH048 không 1-1"
    bd01, ng01 = T.lap_ban_do_ma("KH001", D001, list(cu["KH001"].values()), M["KH001"])
    bd01 = {a: b for a, b in bd01.items() if a != b}
    print("KH048 mã trả về:", len(nguoc48), "| KH001 mã đổi:", len(bd01), dict(ng01))
    dem, sai = collections.Counter(), []
    root = T.thu_muc_khach("KH048")
    for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
        if not os.path.isfile(f):
            continue
        ext = f.lower().rsplit(".", 1)[-1]
        rel = "Mock Data/" + os.path.relpath(f, T.MOCK).replace("\\", "/")
        fo = DoiMoiNam("KH048", D048, nguoc48, 2026)
        goc_t = cu["KH048"].get(rel)
        if ext == "docx":
            d = docx.Document(T.LP + f)
            moi_ngay = []
            n = 0
            for p in T.tat_ca_doan(d):
                manh = T._manh(p)
                s = "".join(x for _, x in manh)
                sp = fo.spans(s)
                for a, b, v in sp:
                    m = L.NGAY.fullmatch(v)
                    if m:
                        moi_ngay.append(L.ngay_hop_le(*L.lay_ngay(m)[:3]))
                n += T.ap_spans(manh, sp) if sp else 0
            if goc_t is not None:
                thieu = {x for x in moi_ngay if x} - ngay_doi(goc_t)
                if thieu:
                    sai.append((rel, sorted(thieu)[:3]))
            else:
                dem["docx_khong_co_chu_goc"] += 1
            if n and GHI:
                d.save(T.LP + f)
            dem["docx_" + ("sua" if n else "giu")] += 1
        elif ext in ("md", "txt", "json", "svg"):
            s = open(T.LP + f, encoding="utf-8").read()
            ns = fo(s)
            if ns != s and GHI:
                open(T.LP + f, "w", encoding="utf-8").write(ns)
            dem[ext + ("_sua" if ns != s else "_giu")] += 1
        elif ext == "xlsx":
            wbx = openpyxl.load_workbook(T.LP + f)
            n = 0
            for ws in wbx.worksheets:
                for row in ws.iter_rows():
                    for c in row:
                        v = c.value
                        if isinstance(v, dt.datetime) and dt.date(2024, 1, 1) <= v.date() and v.date() not in GIU_048:
                            c.value = v + dt.timedelta(days=D048); n += 1
                        elif isinstance(v, str) and fo(v) != v:
                            c.value = fo(v); n += 1
            if n and GHI:
                wbx.save(T.LP + f)
            dem["xlsx_" + ("sua" if n else "giu")] += 1
    print("KH048:", dict(dem), "| ngày trả về KHÔNG có trong chữ gốc:", len(sai))
    for x in sai[:10]:
        print("   ", x)
    dem1 = collections.Counter()
    jobs = []
    for f in glob.glob(os.path.join(T.thu_muc_khach("KH001"), "**", "*"), recursive=True):
        if not os.path.isfile(f):
            continue
        ext = f.lower().rsplit(".", 1)[-1]
        fo = T.Doi("KH001", D001, bd01, (M["KH001"]["hdmb"] + dt.timedelta(days=D001)).year)
        if ext == "docx":
            _, n, _ = T.xu_ly_docx((f, "KH001", D001, bd01, fo.nam_hd))
        elif ext == "xlsx":
            n = T.xu_ly_xlsx(f, fo)
        elif ext in ("md", "txt", "json", "svg"):
            n = T.xu_ly_txt(f, fo)
        else:
            continue
        dem1[ext + ("_sua" if n else "_giu")] += 1
    print("KH001:", dict(dem1))
    nx = 0
    for ten in ("TK_Giao dịch", "Bàn giao", "TĐ_Thanh toán", "TT_Khách"):
        ws, hd, rows = T.bang(wb, ten)
        for k, de, fo in (("KH048", D048, DoiMoiNam("KH048", D048, nguoc48, 2026)),
                          ("KH001", D001, T.Doi("KH001", D001, bd01, 2025))):
            r = rows[k]
            for j, h in enumerate(hd, 1):
                if not h or h in ("Mã KH", "Họ và tên", "Ngày sinh", "Ngày cấp CCCD", "Ngày ĐKKH", "Số ĐKKH", "CCCD",
                                  "CCCD vợ/chồng", "CCCD người được ủy quyền", "Ngày nộp hồ sơ dự kiến",
                                  "Ngày nhận GCN dự kiến"):
                    continue
                c = ws.cell(r, j)
                v = c.value
                if isinstance(v, dt.datetime):
                    c.value = v + dt.timedelta(days=de); nx += 1
                elif isinstance(v, str) and fo(v) != v:
                    c.value = fo(v); nx += 1
    ws = wb["TH_bo_sung"]
    for r in range(4, ws.max_row + 1):
        k = ws.cell(r, 1).value
        if k in ("KH048", "KH001"):
            fo = DoiMoiNam("KH048", D048, nguoc48, 2026) if k == "KH048" else T.Doi("KH001", D001, bd01, 2025)
            for j in (4, 5, 6):
                v = ws.cell(r, j).value
                if isinstance(v, str) and fo(v) != v:
                    ws.cell(r, j).value = fo(v); nx += 1
    M2 = T.moc_khach(wb)
    for k in ("KH048", "KH001"):
        print(k, "sau:", {x: T.fd(v) for x, v in M2[k].items() if isinstance(v, dt.date)})
    plan = {k: dict(M2[k], nhom=n, delta=de, nam_hd=M2[k]["hdmb"].year)
            for k, n, de in (("KH048", "A", 0), ("KH001", "P", D001))}
    assert M2["KH001"]["gcn"] <= T.QUA_KHU and M2["KH001"]["giu_cho"] >= T.LUAT_HL
    nx += T.trang_thai_excel(wb, plan, M2)
    print("ô Excel:", nx, f"| {time.time() - t0:.0f}s")
    if sai:
        raise SystemExit("có ngày trả về không khớp chữ gốc: dừng, không ghi Excel/bảng")
    if GHI:
        wb.save(T.XLSX)
        rows = list(csv.DictReader(open(os.path.join(T.OUT, "lich_khach.csv"), encoding="utf-8-sig")))
        for x in rows:
            if x["ma_kh"] in plan:
                m, k = M2[x["ma_kh"]], x["ma_kh"]
                x.update(nhom=plan[k]["nhom"], delta_ngay=plan[k]["delta"], giu_cho=T.fd(m["giu_cho"]),
                         hdmb=T.fd(m["hdmb"]), bg_du_kien=T.fd(m["bg_dk"]), bg_thuc_te=T.fd(m["bg"]),
                         nop_sang_ten=T.fd(m["nop"]), nhan_gcn=T.fd(m["gcn"]),
                         moc_dung=T.fd(T.NGAY_CHOT + dt.timedelta(days=1)))
        with open(os.path.join(T.OUT, "lich_khach.csv"), "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
        with open(os.path.join(ROOT, "data", "nhat_ky_thay_doi_dataset.csv"), "a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow([T.NOW, "KH048", "doi_lich_tra_ve_goc", f"Mock Data/{os.path.basename(root)}",
                        "trả về lịch gốc (+560 ngày): CCCD cấp 30/11/2025 sau ngày giữ chỗ khi dời về quá khứ", ""])
            w.writerow([T.NOW, "KH001", "doi_lich", f"Mock Data/{os.path.basename(T.thu_muc_khach('KH001'))}",
                        f"dời lịch Δ={D001} ngày, nhóm P (thay KH048), ngày chốt 30/06/2028", ""])


if __name__ == "__main__":
    main()
