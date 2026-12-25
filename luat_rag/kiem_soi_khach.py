import datetime as dt
import json
import re

from dien_ho_so.doc_tin_nhan import ma_kh_trong
from dien_ho_so.hoi_ho_so import giao_dich
from luat_rag import soi_khach as S, tro_ly
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import HetMienPhi

from db import truy_van as q

tro_ly.CAU_HINH = {"bm": True, "nghia": False, "jina": False}
kq = []
ok = lambda ten, d: kq.append((ten, bool(d)))
CHOT = "2028-06-30"
CAU = "KH001 đóng cọc vậy có đúng luật không?"
GUI = []


def tat(tl, tn, *a, **k):
    raise HetMienPhi("luot", "Hết lượt miễn phí hôm nay")


def gia_lap(tl, tn, *a, **k):
    GUI.extend([json.dumps(tn, ensure_ascii=False)] if tl == "luat" else [])
    he = tn[0]["content"]
    d = {"tim": ["mức tiền đặt cọc tối đa khi mua nhà hình thành trong tương lai"]} if "cụm từ tìm kiếm" in he else \
        {"y": [{"chu": "Tiền cọc của khách bằng 10% giá hợp đồng, cao hơn mức 5% mà chủ đầu tư được thu.", "can_cu": [{"ma": "L1", "trich": "chỉ được thu tiền đặt cọc không quá 5% giá bán"}]},
               {"chu": "Mức phạt là 77%.", "can_cu": [{"ma": "L1", "trich": "chỉ được thu tiền đặt cọc không quá 5% giá bán"}]}], "thieu": ""}
    return {"chu": json.dumps(d), "json": d, "giay": 0, "vao": 1, "ra": 1, "model": "giả", "thay": None}


sql = q._q("""SELECT d.ma_kh, d.gia_tri coc, m.gia_tri gia, floor(m.gia_tri*0.05) m5, floor(m.gia_tri*0.3) m30, floor(m.gia_tri*0.7) m70, floor(m.gia_tri*0.95) m95,
  (SELECT sum(so_tien) FROM thanh_toan t WHERE t.ma_kh=d.ma_kh AND dot=1) d1, (SELECT sum(so_tien) FROM thanh_toan t WHERE t.ma_kh=d.ma_kh AND dot<=3) d3,
  (SELECT sum(so_tien) FROM thanh_toan t WHERE t.ma_kh=d.ma_kh AND dot<=4) d4, d.gia_tri > m.gia_tri*0.05 vuot
  FROM hop_dong d JOIN hop_dong m ON m.ma_kh=d.ma_kh AND m.loai='hdmb' WHERE d.loai='dat_coc' ORDER BY 1""")
sai = []
for r in sql:
    gd = giao_dich(r["ma_kh"], dt.date.fromisoformat(CHOT))
    x = S.soi(gd, {"coc", "dot"})
    so = [[int(v.replace(".", "")) for v in re.findall(r"(\d[\d.]*) đồng", d["chu"])][:2] for d in x["dong"]]
    can = [[r["coc"], r["m5"]], [r["d1"], r["m30"]], [r["d3"], r["m70"]], [r["d4"], r["m95"]]]
    v = [r["vuot"]] + [a - b > 5 for a, b in can[1:]]
    if so != can or [d["vuot"] for d in x["dong"]] != v:
        sai.append((r["ma_kh"], so, can))
ok(f"{len(sql)} khách khớp CSDL, sai {sai[:2]}", len(sql) == 50 and not sai)

g1 = giao_dich("KH001", dt.date(2025, 3, 30))
ok("chưa tới ngày cọc", g1 is None)
g2 = giao_dich("KH001", dt.date(2025, 4, 5))
ok("đã cọc, chưa ký: chỉ soi cọc", g2 and not g2["dot"] and len(S.soi(g2, {"coc", "dot"})["dong"]) == 1)
g3 = {**g2, "ngay_coc": "2023-05-01"}
ok("cọc trước khi luật có hiệu lực", not S.soi(g3, {"coc"})["dong"] and "chưa có luật áp dụng" in S.soi(g3, {"coc"})["chu"])
ok("đúng 5% không phải vượt", not S.so_nguong(50, 1000, 5)[0] and S.so_nguong(51, 1000, 5)[0])
ok("5,001% không viết thành 5%", S.ty_le(5001, 100000) != "5%" and S.ty_le(1202600017, 12026000167) == "10%")

for t, m in ((CAU, {"KH001"}), ("KH001 đóng tiền đợt 2 chưa", {"KH001"}), ("kh001 dong coc roi", {"KH001"}), ("cọc cho kh 500 đồng", set()), ("kh 5 triệu", set())):
    ok(f"mã khách: {t}", ma_kh_trong(t) == m)
for t, m in ((CAU, {"coc"}), ("KH001 thanh toán các đợt có vượt mức không", {"dot"}), ("hợp đồng của KH001 có đúng luật không", {"coc", "dot"}), ("KH001 sang tên có đúng luật không", set()), ("KH001 bán nhà chịu thuế gì", set())):
    ok(f"soi phần nào: {t}", S.lien_quan(t) == m)

r = DieuPhoi(goi=tat).gui(CAU, hom_nay="2026-12-25")
luat = next(p for p in r["phan"] if p["tro_ly"] == "luat")
ok("hết lượt vẫn có đối chiếu", luat["trang_thai"] == "ok" and "1.202.600.017 đồng" in luat["tra_loi"] and "601.300.008 đồng" in luat["tra_loi"] and "vượt 601.300.009" in luat["tra_loi"])
ok("theo ngày cọc", "01/04/2025" in luat["tra_loi"] and "Điều 23" in luat["tra_loi"])
ok("Hồ sơ nhận ra KH001", all("Bạn cần khách nào" not in p["tra_loi"] for p in r["phan"]))
r = DieuPhoi(goi=gia_lap).gui(CAU, hom_nay="2026-12-25")
luat = next(p for p in r["phan"] if p["tro_ly"] == "luat")
ok("có phần giải thích, bỏ số bịa", "Giải thích" in luat["tra_loi"] and "cao hơn mức 5%" in luat["tra_loi"] and "77%" not in luat["tra_loi"])
ma = [n["ma"] for n in luat["nguon"]]
ok("mã nguồn không trùng, mã trong chữ đều có nguồn", len(ma) == len(set(ma)) and set(re.findall(r"\[L\d+\]", luat["tra_loi"])) <= set(ma) and set(luat["them"]["doc_dieu"]) == set(ma))
ok("một khoản luật chỉ liệt kê một lần", len({n["tieu_de"] for n in luat["nguon"]}) == len(luat["nguon"]))
from dien_ho_so import tinh_huong, tro_ly_ho_so
ok("'vậy' không bị hiểu là vay ngân hàng", "vay" not in str(tinh_huong.xet(CAU)) and "vay" in str(tinh_huong.xet("khách này mua có vay ngân hàng")))
ok("không gửi mã, tên khách", GUI and not any(re.search(r"KH ?\d|Minh Anh|Ngọc Mai", x) for x in GUI))
ok("có gửi số liệu đã tính", any("1.202.600.017" in x for x in GUI))
GUI.clear()
d = DieuPhoi(goi=gia_lap)
d.gui("Nguyễn Minh Anh KH001 đang tới đâu", phien="a", hom_nay="2026-12-25")
r = d.gui("khách này đặt cọc vậy có đúng luật không?", phien="a", hom_nay="2026-12-25")
luat = next((p for p in r["phan"] if p["tro_ly"] == "luat"), None)
ok("hỏi tiếp 'khách này'", luat and "Đối chiếu số liệu của KH001" in luat["tra_loi"])
r = DieuPhoi(goi=gia_lap).gui("mức đặt cọc tối đa theo luật là bao nhiêu?", hom_nay="2026-12-25")
ok("câu hỏi chung không lẫn số khách", all("Đối chiếu" not in p["tra_loi"] for p in r["phan"]))

for t, d in kq:
    if not d:
        print("HỎNG", t)
print(f"{sum(d for _, d in kq)}/{len(kq)} đạt")
raise SystemExit(0 if all(d for _, d in kq) else 1)
