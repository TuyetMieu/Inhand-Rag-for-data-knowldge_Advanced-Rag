import collections
import csv
import datetime
import hashlib
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR
from tools.gen_metadata import docx_text, norm, stage_of, type_key

LP = "\\\\?\\"
MOCK = os.path.join(str(DATASET_DIR), "Mock Data")
XLSX = os.path.join(str(DATASET_DIR), "Data", "Du_lieu_mau_100_final.xlsx")
CACHE = os.path.join(ROOT, "data", "cache_text_hoso.json")

def excel_rows():
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, data_only=True, read_only=True)
    out = collections.defaultdict(dict)
    for sh in ["TT_Khách", "TT_Mua", "TK_Giao dịch", "Bàn giao", "TĐ_Thanh toán"]:
        rows = list(wb[sh].iter_rows(values_only=True))
        hdr = [str(h).replace("\n", " ").strip() if h else "" for h in rows[2]]
        for r in rows[3:]:
            if r and r[0] and re.match(r"KH\d{3}$", str(r[0])):
                for h, v in zip(hdr, r):
                    if h:
                        out[r[0]][f"{sh}.{h}"] = v
    return out


def fmt_date(v):
    if isinstance(v, datetime.datetime):
        return v.date()
    if isinstance(v, (int, float)):
        return (datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(v))).date()
    return None


def load_texts():
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    texts, changed = {}, False
    for folder in sorted(os.listdir(MOCK)):
        if not re.match(r"KH\d{3}", folder):
            continue
        base = os.path.join(MOCK, folder)
        for dp, dn, fn in os.walk(LP + base):
            for f in fn:
                if not f.lower().endswith(".docx"):
                    continue
                full = os.path.join(dp, f)
                rel = folder + "/" + full[len(LP + base) + 1:].replace("\\", "/")
                h = hashlib.md5(open(full, "rb").read()).hexdigest()
                if rel in cache and cache[rel]["h"] == h:
                    texts[rel] = cache[rel]["t"]
                    continue
                try:
                    t = docx_text(full)
                except Exception:
                    t = ""
                cache[rel] = {"h": h, "t": t}
                texts[rel] = t
                changed = True
    if changed:
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
    return texts


def all_files(folder):
    base = os.path.join(MOCK, folder)
    out = []
    for dp, dn, fn in os.walk(LP + base):
        for f in fn:
            out.append(os.path.join(dp, f)[len(LP + base) + 1:].replace("\\", "/"))
    return out


def cccd_text(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return str(int(v)).zfill(12)
    return str(v).strip()


def numbers_in(text):
    return {re.sub(r"[.,\s]", "", m) for m in re.findall(r"\d[\d.,]{6,}\d", text)}


MOI_GIOI = ["dan khach", "xac nhan giao dich", "doi soat", "gioi thieu nhan vien", "moi gioi",
            "phan phoi", "tu van", "nhan tien"]
VAY = ["thu nhap", "vay von", "tin dung", "the chap", "ba ben", "cam ket giao"]


def required_for(x):
    R = [
        (1, "Cốt lõi", "phiếu thông tin khác hàng"), (1, "Cốt lõi", "cccd"),
        (1, "Cốt lõi", "phiếu xác nhận căn không bị bán trùng"), (1, "Cốt lõi", "phiếu tính giá bán"),
        (1, "Cốt lõi", "hợp đồng đặt cọc"), (1, "Cốt lõi", "phiếu thu tiền đặt cọ"),
        (1, "Cốt lõi", "phiếu xác nhận đã nhận đủ tiền đặt cọc"),
        (2, "Cốt lõi", "hợp đồng mua bán"), (2, "Cốt lõi", "phụ lục bản vẽ"), (2, "Cốt lõi", "phụ lục giá bán"),
        (2, "Cốt lõi", "phụ lục thông tin sản phẩm"), (2, "Cốt lõi", "phụ lục tiến độ thanh toán"),
        (2, "Cốt lõi", "phụ lục trang thiết bị"),
        (3, "Cốt lõi", "đợt 1"), (3, "Cốt lõi", "đợt 2"), (3, "Cốt lõi", "đợt 3"),
    ]
    hn = str(x.get("TT_Khách.Tình trạng hôn nhân") or "").lower()
    if "kết hôn" in hn:
        R += [(1, "Hôn nhân", "giấy đăng kí kết hôn")]
    elif hn:
        R += [(1, "Hôn nhân", "giấy xác nhận tình trạng hôn nhân")]
    if str(x.get("TT_Khách.Có ủy quyền?") or "").lower().startswith("có"):
        R += [(1, "Ủy quyền", "văn bản uỷ quyền")]
    if str(x.get("TK_Giao dịch.Qua môi giới?") or "").lower().startswith("có"):
        R += [(2, "Môi giới", k) for k in MOI_GIOI]
    if str(x.get("TK_Giao dịch.Vay ngân hàng?") or "").lower().startswith("có"):
        R += [(2, "Vay", k) for k in VAY] + [(3, "Vay", "khế ước nhận nợ"), (3, "Vay", "đề nghị giải ngân")]
    if x.get("Bàn giao.Ngày bàn giao"):
        R += [(3, "Cốt lõi", "đợt 4"), (4, "Cốt lõi", "thông báo bàn giao nhà"),
              (4, "Cốt lõi", "biên bản bàn giao"), (4, "Cốt lõi", "phiếu kiểm tra hiện trạng")]
    if x.get("Bàn giao.Ngày nhận GCN"):
        R += [(3, "Cốt lõi", "đợt 5"), (5, "Cốt lõi", "đơn đăng ký biến động"),
              (5, "Cốt lõi", "biên bản giao nhận giấy chứng nhận")]
    return R


def plain(s):
    import unicodedata
    s = norm(s).replace("kí", "ký").replace("uỷ", "ủy").replace("thoả", "thỏa").replace("đ", "d")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return re.sub(r"[\s_]+", " ", s)


SYN = {"cccd": ["cccd", "can cuoc", "cmnd"]}
STAGES = {"giấy đăng kí kết hôn": (1, 2), "giấy xác nhận tình trạng hôn nhân": (1, 2), "cccd": (1, 2)}


def has_doc(files, stage, kw):
    alts = SYN.get(kw, [plain(kw)])
    if kw == "moi gioi":
        alts = ["chung chi", "ho so nguoi moi gioi"]
    stages = STAGES.get(kw, (stage,))
    for rel in files:
        parts = rel.split("/")
        if len(parts) < 2:
            continue
        st = stage_of(parts[0])
        if parts[0].startswith("00_") and len(parts) > 1:
            st = 1
        if st not in stages:
            continue
        p = plain(rel.replace("/", " "))
        if any(a in p for a in alts):
            return True
    return False


def main():
    X = excel_rows()
    texts = load_texts()
    folders = {d[:5]: d for d in os.listdir(MOCK) if re.match(r"KH\d{3}", d) and os.path.isdir(os.path.join(MOCK, d))}
    thieu, lech, tong = [], [], []
    for code in sorted(X):
        x = X[code]
        if code not in folders:
            tong.append(dict(ma_kh=code, ho_ten=x.get("TT_Khách.Họ và tên"), co_thu_muc="không",
                             so_giay_bat_buoc="", so_thieu="toàn bộ", so_lech="", ghi_chu="chưa có thư mục hồ sơ"))
            continue
        folder = folders[code]
        files = all_files(folder)
        req = required_for(x)
        miss = [(s, g, k) for s, g, k in req if not has_doc(files, s, k)]
        for s, g, k in miss:
            thieu.append(dict(ma_kh=code, giai_doan=s, nhom=g, giay_thieu=k))
        kt = {r: t for r, t in texts.items() if r.startswith(folder + "/")}
        alltxt = "\n".join(kt.values())
        nums_all = numbers_in(alltxt)
        def grp(word):
            return "\n".join(t for r, t in kt.items() if any(a in plain(r) for a in SYN.get(word, [plain(word)])))
        checks = [
            ("Họ tên", x.get("TT_Khách.Họ và tên"), "phiếu thông tin", "text"),
            ("CCCD", cccd_text(x.get("TT_Khách.CCCD")), "cccd", "text"),
            ("Mã căn", x.get("TT_Mua.Mã căn"), "hợp đồng mua bán", "text"),
            ("Số HĐ đặt cọc", x.get("TK_Giao dịch.Số HĐ đặt cọc"), "đặt cọc", "text"),
            ("Tiền đặt cọc", x.get("TK_Giao dịch.Tiền đặt cọc"), "đặt cọc", "num"),
            ("Số HĐMB", x.get("TK_Giao dịch.Số HĐMB"), "hợp đồng mua bán", "text"),
            ("Giá trị HĐMB", x.get("TK_Giao dịch.Giá trị HĐMB"), "hợp đồng mua bán", "num"),
        ]
        n_lech = 0
        for name, val, where, kind in checks:
            if val in (None, ""):
                continue
            g = grp(where)
            if kind == "num":
                v = str(int(round(float(val)))) if not isinstance(val, str) else re.sub(r"\D", "", val)
                dg = re.sub(r"[\s|.,]", "", g)
                in_grp = v in numbers_in(g) or (len(v) >= 9 and v in dg)
                in_all = v in nums_all or (len(v) >= 9 and v in re.sub(r"[\s|.,]", "", alltxt))
                shown = f"{int(v):,}".replace(",", ".") if v.isdigit() and len(v) > 6 else v
            else:
                v = str(val).strip()
                in_grp, in_all = v.lower() in g.lower(), v.lower() in alltxt.lower()
                shown = v
            if not in_grp and name == "CCCD" and not g:
                continue
            if not in_grp and name == "CCCD" and g:
                m = re.findall(r"định danh cá nhân:[ \t]*([0-9][0-9 ]{8,})?", g)
                so_giay = {re.sub(r"\D", "", v2) for v2 in m} - {""}
                if not so_giay:
                    n_lech += 1
                    lech.append(dict(ma_kh=code, truong=name, gia_tri_excel=shown, nhom_giay_kiem=where,
                                     ket_qua="phiếu căn cước để trống ô số định danh"))
                    continue
                if len(v) != 12:
                    n_lech += 1
                    lech.append(dict(ma_kh=code, truong=name, gia_tri_excel=shown, nhom_giay_kiem=where,
                                     ket_qua=f"Excel sai định dạng ({len(v)} chữ số); giấy ghi {'/'.join(sorted(so_giay))}"))
                    continue
            if not in_grp:
                n_lech += 1
                lech.append(dict(ma_kh=code, truong=name, gia_tri_excel=shown, nhom_giay_kiem=where,
                                 ket_qua="có ở giấy khác trong hồ sơ" if in_all else "không thấy trong hồ sơ"))
        tong.append(dict(ma_kh=code, ho_ten=x.get("TT_Khách.Họ và tên"), co_thu_muc="có",
                         so_giay_bat_buoc=len(req), so_thieu=len(miss), so_lech=n_lech, ghi_chu=""))
    sai = []
    for code, folder in sorted(folders.items()):
        byh = collections.defaultdict(list)
        base = os.path.join(MOCK, folder)
        for rel in all_files(folder):
            if rel.lower().endswith(".docx"):
                byh[hashlib.sha256(open(LP + os.path.join(base, rel.replace("/", os.sep)), "rb").read()).hexdigest()].append(rel)
        for rs in byh.values():
            if len({norm(os.path.splitext(os.path.basename(r))[0]) for r in rs}) > 1:
                sai.append(dict(ma_kh=code, loai="khác loại giấy nhưng nội dung y hệt", chi_tiet=" ≡ ".join(rs)))
        mp = os.path.join(base, "00_Quan_ly_ho_so", f"metadata_{code}.json")
        if os.path.exists(LP + mp):
            for t in json.load(open(LP + mp, encoding="utf-8"))["tai_lieu"]:
                if t.get("date") and t["date"][-4:] < "2024" and "cccd" not in t.get("file", "").lower() \
                        and "cccd" not in (t.get("loai_giay") or ""):
                    sai.append(dict(ma_kh=code, loai=f"ngày văn bản bất thường ({t['date']})", chi_tiet=t["file"]))
    out = os.path.join(ROOT, "data")
    for name, rows in [("doi_chieu_tong_hop.csv", tong), ("doi_chieu_thieu.csv", thieu),
                       ("doi_chieu_lech.csv", lech), ("doi_chieu_dien_sai.csv", sai)]:
        if rows:
            with open(os.path.join(out, name), "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
    print("khách:", len(tong), "| thiếu:", len(thieu), "| lệch:", len(lech), "| điền sai/ngày lạ:", len(sai))
    print("thiếu theo nhóm:", collections.Counter((r["nhom"], r["giay_thieu"]) for r in thieu).most_common(15))
    print("lệch theo trường:", collections.Counter((r["truong"], r["ket_qua"]) for r in lech).most_common())
    print("điền sai theo loại:", collections.Counter(r["loai"][:40] for r in sai).most_common(6))


if __name__ == "__main__":
    main()
