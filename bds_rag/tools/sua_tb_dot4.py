import csv
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys

import docx

from tools import doi_lich_khach as T

GHI = "--ghi" in sys.argv
KHACH = ["KH010", "KH013", "KH015", "KH016", "KH019", "KH040"]
NA = "[chưa có dữ liệu]"
MOCK = os.path.join(T.ROOT, "..", "dataset", "Mock Data")
RE_NGAY = re.compile(r"\d{1,2}/\d{1,2}/\d{4}")
NHAN_XOA = ("Chứng từ gần nhất:", "Ngày ghi nhận tiền:", "Số chứng từ đối soát:")


def tim_file(k):
    ds = [p for p in glob.glob(os.path.join(MOCK, f"{k}*", "*", "hồ sơ của từng đợt thanh toán", "Đợt 4*",
                                            "thông báo thanh toán.docx"))]
    if len(ds) != 1:
        raise SystemExit(f"{k}: tìm thấy {len(ds)} file thông báo đợt 4")
    return os.path.normpath(ds[0])


class Sua:
    def __init__(self, han):
        self.han = han
        self.muc8 = False
        self.ghi = []

    def spans(self, s):
        sp = []
        st = s.strip()
        if re.match(r"^VIII\.", st):
            self.muc8 = True
        elif re.match(r"^IX\.", st):
            self.muc8 = False
        if st.startswith("Hạn thanh toán cuối cùng:") or st.startswith("Mốc/Điều kiện phát sinh:"):
            sp += [(m.start(), m.end(), self.han) for m in RE_NGAY.finditer(s)]
        for nhan in NHAN_XOA:
            i = s.find(nhan)
            if i >= 0 and s[i + len(nhan):].strip() and s[i + len(nhan):].strip() != NA:
                a = i + len(nhan)
                a += len(s[a:]) - len(s[a:].lstrip())
                sp.append((a, len(s.rstrip()), NA))
        i = s.find("Số tiền thực nhận:")
        if i >= 0 and re.search(r"\d", s[i:]):
            a = i + len("Số tiền thực nhận:")
            a += len(s[a:]) - len(s[a:].lstrip())
            sp.append((a, len(s.rstrip()), NA))
        if self.muc8:
            sp += [(m.start(), m.end(), "[ ]") for m in re.finditer(r"\[x\]", s, re.I)]
        sp.sort()
        if sp:
            self.ghi.append((s.strip()[:110], [(s[a:b], moi) for a, b, moi in sp]))
        return sp


def sha(p):
    return hashlib.sha256(open(T.LP + os.path.abspath(p), "rb").read()).hexdigest()


def main():
    lk = {x["ma_kh"]: x for x in csv.DictReader(open(os.path.join(T.OUT, "lich_khach.csv"), encoding="utf-8-sig"))}
    nk = []
    for k in KHACH:
        han = lk[k]["bg_du_kien"]
        p = tim_file(k)
        d = docx.Document(T.LP + os.path.abspath(p))
        f = Sua(han)
        n = sum(T.ap_spans(T._manh(e), f.spans("".join(x for _, x in T._manh(e)))) or 0
                for e in T.tat_ca_doan(d) if T._manh(e))
        print(f"\n== {k} (hạn mới {han}): {n} chỗ – {os.path.relpath(p, MOCK)}")
        for dong, thay in f.ghi:
            print(f"   «{dong}»\n      " + "; ".join(f"{a!r} -> {b!r}" for a, b in thay))
        if not GHI:
            continue
        cu = sha(p)
        d.save(T.LP + os.path.abspath(p))
        moi = sha(p)
        mp = glob.glob(os.path.join(MOCK, f"{k}*", "00_Quan_ly_ho_so", f"metadata_{k}.json"))[0]
        m = json.load(open(mp, encoding="utf-8"))
        so = 0
        for t in m["tai_lieu"]:
            if t.get("sha256") == cu:
                t["sha256"] = moi
                so += 1
        with open(mp, "wb") as fh:
            fh.write((json.dumps(m, ensure_ascii=False, indent=1) + "\n").replace("\n", "\r\n").encode("utf-8"))
        print(f"   sha256 {cu[:12]} -> {moi[:12]}; metadata cập nhật {so} mục")
        nk.append([dt.datetime.now().isoformat(timespec="seconds"), k, "sua_noi_dung",
                   "Mock Data/" + os.path.relpath(p, MOCK).replace("\\", "/"),
                   f"thông báo đợt 4 khớp tình huống chưa nộp, quá hạn: hạn thanh toán -> {han} (ngày bàn giao dự kiến); "
                   f"bỏ đánh dấu đã thu tiền mục VIII; ngày ghi nhận tiền, chứng từ -> {NA}; {n} chỗ", ""])
    if GHI:
        with open(os.path.join(T.ROOT, "data", "nhat_ky_thay_doi_dataset.csv"), "a", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(nk)
        print(f"\nĐã ghi {len(nk)} file, {len(nk)} dòng nhật ký")


if __name__ == "__main__":
    main()
