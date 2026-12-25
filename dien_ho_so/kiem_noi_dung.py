import datetime as dt
import json
import re

from dien_ho_so import tim_noi_dung as T, tro_ly_ho_so as H
from dien_ho_so.che_thong_tin import Che
from luat_rag import tro_ly as L
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import HetMienPhi

T.CAU_HINH.update({k: False for k in T.CAU_HINH})
L.CAU_HINH = {"bm": True, "nghia": False, "jina": False}
NAY = dt.date(2026, 12, 25)
kq, GUI = [], []
ok = lambda ten, d: kq.append((ten, bool(d)))
CAU = "hợp đồng của KH001 phạt chậm bàn giao thế nào?"


def tat(*a, **k):
    raise HetMienPhi("luot", "Hết lượt miễn phí hôm nay")


def gia(y):
    def f(tl, tn, *a, **k):
        GUI.append((tl, json.dumps(tn, ensure_ascii=False)))
        d = y(tn[-1]["content"]) if tl == "ho_so" else {}
        return {"chu": json.dumps(d, ensure_ascii=False), "json": d, "giay": 0, "vao": 1, "ra": 1, "model": "giả", "thay": None}
    return f


def y_that(tn):
    ma = next(m[1] for m in re.finditer(r"\[(H\d)\][^\n]*\n((?:(?!\n\n\[H).)*)", tn, re.S) if "Lãi chậm bàn giao" in m[2])
    tr = "bên bán trả lãi trên toàn bộ số tiền đã nhận"
    return {"y": [{"chu": "Bên bán trả lãi 0,05%/ngày trên số tiền đã nhận [H1], đây là mức mẫu.", "can_cu": [{"ma": ma, "trich": tr}]},
                  {"chu": "Phạt thêm 200 triệu đồng.", "can_cu": [{"ma": ma, "trich": tr}]},
                  {"chu": "Bên bán phải xin lỗi.", "can_cu": [{"ma": ma, "trich": "bên bán có trách nhiệm xin lỗi công khai trên báo"}]}], "thieu": ""}


for t, m in ((CAU, True), ("KH001 bảo hành bao lâu", True), ("phí quản lý của KH025 bao nhiêu", True), ("KH001 đã nộp bao nhiêu tiền", False), ("KH001 đang tới đâu", False), ("KH001 quá hạn đợt 3 chưa", False),
             ("cho tôi phiếu kích hoạt bảo hành của KH001", False), ("soạn hợp đồng đặt cọc cho KH001", False), ("đợt 2 của KH004 bao nhiêu", False), ("KH001 vay ngân hàng nào", False)):
    ok(f"chọn việc: {t}", H._la_noi_dung(t, H.chon_viec(t)) == m)

ds = T.doan_cua("KH003", NAY)
goc = {}
for d in open(T.KHO, encoding="utf-8"):
    x = json.loads(d)
    goc[x["id"]] = x
ok("chỉ giấy của đúng khách", ds and all(goc[x["id"]]["ds_ma_kh"] == ["KH003"] for x in ds))
ok("không có giấy ngày sau hôm nay", all(x["ngay"] <= NAY for x in ds) and len(T.doan_cua("KH003", dt.date(2028, 12, 31))) > len(ds))
ok("không có bảng danh mục", not any("danh mục bộ hồ sơ" in x["ten"].lower() for x in ds))
ok("tổng chữ trong giới hạn", all(sum(len(x["chu"]) for x in T.tim(k, "phạt chậm bàn giao", NAY)) <= T.TOI_DA_CHU for k in ("KH001", "KH003", "KH044")))

r = H.tra_loi({"tin": CAU, "phien": "nd1", "hom_nay": "2026-12-25"}, gia(y_that))
ok("đúng việc", r["them"]["viec"] == "noi_dung" and r["trang_thai"] == "ok")
ok("giữ ý đúng, bỏ số bịa và trích bịa", "0,05%/ngày" in r["tra_loi"] and "200 triệu" not in r["tra_loi"] and "xin lỗi" not in r["tra_loi"])
ok("một lượt model", sum(t == "ho_so" for t, _ in GUI) == 1)
ok("mã nguồn khớp, có file để mở", set(re.findall(r"\[H\d+\]", r["tra_loi"])) == {n["ma"] for n in r["nguon"]} and r["them"]["tai_lieu"] and r["nguon"][0]["vi_tri"] == r["them"]["tai_lieu"][0]["duong_dan"])
ok("chữ gửi đi không có tên, mã, số riêng", not any(re.search(r"KH ?0*\d{1,3}\b|Minh Anh|Ngọc Mai|MINH ANH|minhanh|001091763486|0907129851|Trần Duy Hưng|1234 5678 9999|Phạm Văn Hùng", x) for _, x in GUI))
ok("nguồn mở ra là chữ thật, không còn ký hiệu", not re.search(r"\[(?:NGƯỜI|SỐ|ĐỊA_CHỈ|EMAIL)_", json.dumps(r, ensure_ascii=False)))

r = H.tra_loi({"tin": CAU, "phien": "nd2", "hom_nay": "2026-12-25"}, gia(lambda t: {"y": [], "thieu": "mức phạt"}))
ok("giấy không có thì nói không thấy", r["trang_thai"] == "khong_co" and "chưa thấy nội dung này" in r["tra_loi"])
r = H.tra_loi({"tin": CAU, "phien": "nd3", "hom_nay": "2026-12-25"}, tat)
ok("hết lượt: chép nguyên văn đoạn", r["trang_thai"] == "ok" and "nguyên văn" in r["tra_loi"] and r["nguon"] and "Hết lượt" in r["canh_bao"][0])
for bay in ({"y": "abc"}, {"y": [None, 3]}, {"y": [{"chu": 5}]}, {}):
    r = H.tra_loi({"tin": CAU, "phien": "nd4", "hom_nay": "2026-12-25"}, gia(lambda t, b=bay: b))
    ok(f"model trả bậy {bay}", r["tra_loi"])

chat_that, T.chat = T.chat, tat
ok("không truyền model thì dùng cửa gọi chung", "nguyên văn" in H.tra_loi({"tin": CAU, "phien": "nd5", "hom_nay": "2026-12-25"})["tra_loi"])
T.chat = chat_that

that = T.kho_tl.ds
T.kho_tl.ds = lambda tt=None, ma=None: [{"ma": "TL9", "loai": "khac", "ten": "thu.pdf", "ngay_giay": None, "duong_dan": "D:/x/thu.pdf", "du_lieu": {"dong": [[1, 1, "Hai bên thống nhất bể cá cảnh ngoài ban công để lại cho bên mua", 99]]}}] if ma == "KH001" else []
r1, r2 = T.tim("KH001", "bể cá cảnh ngoài ban công", NAY), T.tim("KH003", "bể cá cảnh ngoài ban công", NAY)
ok("tài liệu vừa duyệt tìm được, không sang khách khác", r1 and r1[0]["nguon"] == "dua_vao" and all(x["nguon"] == "goc" for x in r2))
T.kho_tl.ds = that

b = Che(["Nguyễn Minh Anh"], [])
v = "Ông Nguyễn Minh Anh (NGUYEN MINH ANH), CCCD 001091763486, ĐT 0907 129 851, a.b@gmail.com, thường trú: Số 18 phố Trần Duy Hưng, quận Cầu Giấy, Hà Nội; cọc 1.202.600.017 đồng ngày 01/04/2025, bằng 10%"
c = b.che(v)
ok("che đủ, giữ tiền, ngày, tỷ lệ", not re.search(r"(?i)minh anh|0010|0907|gmail|trần duy", c) and all(x in c for x in ("1.202.600.017 đồng", "01/04/2025", "10%")))
ok("một người một ký hiệu; mở lại đúng", c.count("[NGƯỜI_1]") == 2 and "001091763486" in b.mo(c) and "Trần Duy Hưng" in b.mo(c))
ok("model viết thiếu ngoặc vẫn mở được", b.mo("NGƯỜI_1 đã ký") == "Nguyễn Minh Anh đã ký")

GUI.clear()
r = DieuPhoi(goi=gia(y_that)).gui(CAU, hom_nay="2026-12-25")
ok("qua điều phối: phần Hồ sơ trả nội dung hợp đồng", any(p["tro_ly"] == "ho_so" and "0,05%/ngày" in p["tra_loi"] for p in r["phan"]))
ok("qua điều phối: không gửi tên, mã trong phần hồ sơ", not any(re.search(r"KH001|Minh Anh", x) for t, x in GUI if t == "ho_so"))

for t, d in kq:
    if not d:
        print("HỎNG", t)
print(f"{sum(d for _, d in kq)}/{len(kq)} đạt")
raise SystemExit(0 if all(d for _, d in kq) else 1)
