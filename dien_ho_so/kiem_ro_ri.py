import collections
import json
import re
import sys

from dien_ho_so import hoi_ho_so, tra_ho_so
from dien_ho_so.che_thong_tin import Che, nfc
from dien_ho_so.doc_tin_nhan import kd

from db import truy_van as q

i, n = map(int, (sys.argv[1] if len(sys.argv) > 1 else "1/1").split("/"))
KH = q._q("SELECT ma_kh, ho_ten, ho_ten_vo_chong, nguoi_duoc_uy_quyen FROM khach_hang ORDER BY ma_kh")
TEN_DB = {kd(nfc(v)) for r in KH for k, v in r.items() if k != "ma_kh" and v}
mau_ten = re.compile(r"(?<![a-z0-9])(?:" + "|".join(r"[\s_.\-]*".join(t.split()) for t in sorted(TEN_DB, key=len, reverse=True)) + r")(?![a-z])")
phan = [r for j, r in enumerate(KH) if j % n == i - 1]
doan = collections.defaultdict(list)
for d in open(tra_ho_so.KHO, encoding="utf-8"):
    x = json.loads(d)
    doan[x["ma_kh"]].append(x)
sot, tong, che_tong, ky_mo = collections.defaultdict(list), 0, collections.Counter(), 0
for r in phan:
    van = [nfc(x["text"]) for x in doan[r["ma_kh"]]]
    b = Che([v for k in KH for c, v in k.items() if c != "ma_kh" and v], van)
    so, chu_mat = set(), set()
    for v in van:
        for k, m in tra_ho_so.NGUOI.items():
            for t in re.findall(m, v, re.I):
                if k in ("cccd", "sdt"):
                    so.add(re.sub(r"\D", "", t))
                elif k == "email" or k.startswith("dia_chi") and re.match(r"(?i)(?:số|ngõ|thôn|xóm|tổ|nhà)\s", t.strip()) and len(t.strip()) > 14 and "nha mau vinhomes" not in kd(t):
                    chu_mat.add(kd(t.strip(" .,")))
    for x, v in zip(doan[r["ma_kh"]], van):
        tong += 1
        c = b.che(v)
        che_tong.update(re.findall(r"\[([A-ZĐ-ỹ_]+)_\d+\]", c))
        ky_mo += b.mo(c) != v and re.sub(r"\D", "", b.mo(c)) != re.sub(r"\D", "", v)
        sach = re.sub(r"\[[A-ZĐ-ỹ_]+_\d+\]", " # ", c)
        k = kd(sach)
        ghi = lambda loai, t: sot[loai].append((r["ma_kh"], x["ten_giay"], str(t)[:90]))
        if m := mau_ten.search(k):
            ghi("tên", m[0])
        if "@" in sach:
            ghi("email", sach[max(0, sach.index("@") - 25):sach.index("@") + 20])
        for t in so:
            if re.search(r"(?<!\d)" + r"[ .\-]?".join(t) + r"(?!\d)", sach):
                ghi("số có nhãn", t)
        for t in chu_mat:
            if t in k:
                ghi("địa chỉ, email có nhãn", t)
        for m in re.finditer(r"(?<![\d.,/])(?:\+?84[ .\-]?\d{3}|0\d{2,3})[ .\-]?\d{3}[ .\-]?\d{3,4}(?!\d)", sach):
            ghi("giống điện thoại", sach[max(0, m.start() - 25):m.end() + 10])
        for m in re.finditer(r"(?<![\d.,])\d{12,}(?![\d.,])", sach):
            ghi("12 số trở lên", sach[max(0, m.start() - 25):m.end() + 10])
        for m in re.finditer(r"(?i)(?:tài khoản|stk|cccd|cmnd|hộ chiếu|điện thoại|sđt)[^\n\d#]{0,30}\d[\d ]{7,}\d", sach):
            ghi("số sau nhãn", m[0])
        if re.search(r"(?i)(?<![a-z0-9])kh ?0*\d{3}(?!\d)", sach):
            ghi("mã khách", re.search(r"(?i).{0,20}kh ?0*\d{3}", sach)[0])
        for m in re.finditer(r"(?:Ông|Bà|Họ và tên|Họ tên)[^:\n#]{0,20}:?\s+([A-ZĐÀ-Ỹ][a-zà-ỹ]+(?: [A-ZĐÀ-Ỹ][a-zà-ỹ]+){2,3})", sach):
            if not re.search(r"(?i)tập đoàn|vinhomes|: đường|công ty|ngân hàng|ban quản|người đăng", m[0]):
                ghi("tên sau nhãn", m[0])
print(f"phần {i}/{n}: {len(phan)} khách, {tong} đoạn; che {dict(che_tong)}; mở lại sai số {ky_mo}")
for k, v in sot.items():
    print(f"  SÓT {k}: {len(v)}", [x for x, _ in collections.Counter((a, c.replace(chr(10), '|')) for a, _, c in v).most_common(7)])
print("0 sót" if not sot else "CÒN SÓT")
raise SystemExit(bool(sot))
