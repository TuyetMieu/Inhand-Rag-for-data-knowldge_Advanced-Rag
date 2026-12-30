import json
import re
import socket
from datetime import date, timedelta

from du_lieu_dat import dia_danh_tay, doc_cau, doi_chieu, kho, tro_ly
from du_lieu_dat.nap_du_lieu import TRIEU, TY
from tro_ly_chung.goi_api import HetMienPhi, LoiModel
from tro_ly_chung.hop_dong import kiem


def cam_mang(*_a, **_k):
    raise AssertionError("bài kiểm không được dùng mạng")


socket.create_connection = cam_mang

kq = []
NGAY = kho.ngay_tai()


def ok(ten, dung):
    kq.append((ten, bool(dung)))


def hoi_(tin, goi=cam_mang, phien="t", ngay=NGAY, phieu=None, che_do=None):
    yc = {"tin": tin, "hom_nay": ngay, "phien": phien, "phieu": phieu or {}, "model": None}
    if che_do:
        yc["che_do"] = che_do
    r = tro_ly.tra_loi(yc, goi)
    kiem(r)
    json.dumps(r, ensure_ascii=False)
    return r


def bat_loi(loai, fn):
    try:
        fn()
    except loai:
        return True
    return False


# 1. Dữ liệu & đối chiếu tay
ok("tổng 96 tin", kho.dem_tin() == 96)
ok("đối chiếu tay 66x12", doi_chieu.lech() == [])
try:
    date.fromisoformat(NGAY)
    ok("ngay_tai ISO hợp lệ", True)
except ValueError:
    ok("ngay_tai ISO hợp lệ", False)

# 2. Địa danh "ở" vs "gần" (dia_danh_tay.py)
lech_o = []
for ten in dia_danh_tay.O:
    got = {b["ma_bds"] for b in kho.tim({"khu": [ten]})["khop"]}
    exp = dia_danh_tay.o(ten)
    if got != exp:
        lech_o.append((ten, sorted(got - exp), sorted(exp - got)))
# HN-061 chỉ ghi "Mỹ Đình" (không ghi "KĐT") trong nguồn nên chỉ có 1 sai khác đã biết
ok(f"địa danh HN khớp {len(dia_danh_tay.O)} tên (trừ ngoại lệ KĐT Mỹ Đình/HN-061)",
   lech_o == [("KĐT Mỹ Đình", [], ["HN-061"])])
if lech_o and lech_o != [("KĐT Mỹ Đình", [], ["HN-061"])]:
    print("  LỆCH dia_danh_tay.O:", lech_o[:5])

lech_vsc = []
for ten in dia_danh_tay.O_VSC:
    got = {b["ma_bds"] for b in kho.tim({"khu": [ten]})["khop"]}
    exp = dia_danh_tay.o(ten)
    if got != exp:
        lech_vsc.append((ten, sorted(got - exp), sorted(exp - got)))
ok(f"địa danh VSC khớp {len(dia_danh_tay.O_VSC)} tên", not lech_vsc)
if lech_vsc:
    print("  LỆCH dia_danh_tay.O_VSC:", lech_vsc[:5])

lech_gan = []
for ten, ids in dia_danh_tay.GAN.items():
    got = set(kho.chi_o_gan({"khu": [ten]}))
    exp = {f"HN-{i:03d}" for i in ids}
    if got != exp:
        lech_gan.append((ten, sorted(got - exp), sorted(exp - got)))
ok(f"địa danh gần khớp {len(dia_danh_tay.GAN)} tên", not lech_gan)
if lech_gan:
    print("  LỆCH dia_danh_tay.GAN:", lech_gan[:5])

# 3. Rule parser (doc_cau.doc_luat)
y = doc_cau.doc_luat("nhà dưới 8 tỷ ở Đống Đa")
ok("doc_luat nhà dưới 8 tỷ Đống Đa",
   y["loc"].get("loai") == kho.NHA
   and y["loc"].get("quan") == ["Đống Đa"]
   and y["loc"].get("gia_den") == 8 * TY
   and y["loc"].get("gia_den_ho") is True
   and y["con_lai"] == [])

y = doc_cau.doc_luat("chung cư khoảng 4 tỷ ở Vinhomes Smart City")
ok("doc_luat chung cư khoảng 4 tỷ VSC",
   y["loc"].get("gia_quanh") == 4 * TY
   and y["loc"].get("gia_tu") == round(3.6 * TY)
   and y["loc"].get("gia_den") == round(4.4 * TY)
   and y["loc"].get("bo") == "VSC"
   and y["loc"].get("loai") == ["chung_cu"])

y = doc_cau.doc_luat("nhà nhỉnh 5 tỷ")
ok("doc_luat nhà nhỉnh 5 tỷ để lại từ lạ cho model",
   y["loc"].get("gia_quanh") == 5 * TY and "nhỉnh" in y["con_lai"])

y = doc_cau.doc_luat("trên 5 tỷ")
ok("doc_luat trên 5 tỷ",
   y["loc"].get("gia_tu") == 5 * TY and y["loc"].get("gia_tu_ho") is True)

y = doc_cau.doc_luat("so sánh HN-003 và HN-058")
ok("doc_luat so sánh 2 mã",
   y["y_dinh"] == "so_sanh" and y["ma"] == ["HN-003", "HN-058"])

ok("doc_luat căn thứ 2", doc_cau.doc_luat("căn thứ 2")["vi_tri"] == [2])
ok("doc_luat xem thêm", bool(doc_cau.doc_luat("xem thêm").get("xem_them")))
ok("doc_luat rẻ hơn nữa", doc_cau.doc_luat("rẻ hơn nữa")["tuong_doi"] == "re_hon")

# 4. Guardrail chống bịa (doc_cau.kiem_model)
gia_model = {
    "y_dinh": "tim",
    "gia_den": 7,
    "quan": ["Cầu Giấy", "Ba Đình"],
    "dia_danh": ["Phố Cổ"],
    "tu_khoa": ["bể bơi"],
    "vi_tri": [5],
}
mk = doc_cau.kiem_model({**gia_model, "gia_den": 99}, "nhà dưới 7 tỷ ở Cầu Giấy")
ok("kiem_model bỏ gia_den bịa", "gia_den=99" in mk["da_bo"] and "gia_den" not in mk["loc"])
ok("kiem_model bỏ quan bịa", "quan=Ba Đình" in mk["da_bo"] and mk["loc"].get("quan") == ["Cầu Giấy"])
ok("kiem_model bỏ dia_danh bịa", "dia_danh=Phố Cổ" in mk["da_bo"] and "khu" not in mk["loc"])
ok("kiem_model bỏ tu_khoa bịa", "tu_khoa=bể bơi" in mk["da_bo"] and "tu_khoa" not in mk["loc"])
ok("kiem_model bỏ vi_tri bịa", mk["vi_tri"] == [])

mk2 = doc_cau.kiem_model(gia_model, "nhà dưới 7 tỷ ở Cầu Giấy")
ok("kiem_model giữ giá trị đúng", mk2["loc"].get("gia_den") == 7 * TY and mk2["loc"].get("quan") == ["Cầu Giấy"])

# 5. Luồng tro_ly.tra_loi() & phiên hội thoại
r = hoi_("nhà dưới 8 tỷ ở Đống Đa", phien="p_tim")
ok("tìm trả ok", r["trang_thai"] == "ok")
ok("tìm có nguồn [B1]", bool(r["nguon"]) and r["nguon"][0]["ma"] == "[B1]")
ok("tìm có phieu bds", bool(r["phieu"].get("bds")))
ok("tìm che SĐT", re.search(r"\b0\d{8,10}\b", r["tra_loi"]) is None)
ok("tìm không gọi model", r["them"]["doc_cau"]["goi_model"] is False)

# Follow-up trên phiên có nhiều kết quả
r_ds = hoi_("chung cư dưới 5 tỷ ở Vinhomes Smart City", phien="p_vsc")
ok("tìm VSC dưới 5 tỷ", r_ds["trang_thai"] == "ok" and len(r_ds["nguon"]) >= 2)
ma2 = r_ds["phieu"]["bds"][1]["ma_bds"]
r_2 = hoi_("căn thứ hai", phien="p_vsc")
ok("căn thứ hai đúng mã", r_2["trang_thai"] == "ok" and r_2["them"].get("ma") == [ma2])
gia_moc = r_2["phieu"]["bds"][0]["gia_vnd"]
r_re = hoi_("rẻ hơn nữa", phien="p_vsc")
khop_re = kho.lay(r_re["them"]["ma_khop"])
ok("rẻ hơn nữa đúng hướng",
   r_re["trang_thai"] == "ok"
   and r_re["them"]["loc"].get("gia_den") == gia_moc
   and r_re["them"]["loc"].get("gia_den_ho") is True
   and bool(khop_re)
   and all((b["gia_vnd"] or 0) < gia_moc for b in khop_re if b["gia_vnd"]))

# Xem thêm
r_xt_src = hoi_("tìm tất cả căn ở Vinhomes Smart City", phien="p_xt")
r_xt = hoi_("xem thêm", phien="p_xt")
ok("xem thêm hoạt động", r_xt["trang_thai"] in ("ok", "khong_co") and bool(r_xt["tra_loi"]))

# Chi tiết vi bằng, không tồn tại, tin rỗng
r_vb = hoi_("HN-051", phien="p_vb")
cb_vb = " ".join(r_vb["phieu"]["bds"][0]["canh_bao"]).lower()
ok("HN-051 cảnh báo vi bằng", r_vb["trang_thai"] == "ok" and bool(cb_vb) and "vi bằng" in cb_vb)
ok("HN-999 khong_co", hoi_("HN-999", phien="p_999")["trang_thai"] == "khong_co")
ok("tin rỗng thieu_thong_tin", hoi_("", phien="p_rong")["trang_thai"] == "thieu_thong_tin")

# So sánh, tương tự, thống kê
r_ss = hoi_("so sánh HN-003 và HN-058", phien="p_ss")
ok("so sánh có bảng và 2 mã",
   r_ss["trang_thai"] == "ok"
   and bool(r_ss["them"].get("bang"))
   and "HN-003" in r_ss["tra_loi"] and "HN-058" in r_ss["tra_loi"])

r_g = hoi_("tìm căn giống VSC-01", phien="p_g")
ok("tìm giống VSC-01",
   r_g["trang_thai"] == "ok" and r_g["them"].get("giong") == "VSC-01" and bool(r_g["nguon"]))

r_tk = hoi_("giá trung bình theo quận", phien="p_tk")
ok("thống kê giá theo quận", r_tk["trang_thai"] == "ok" and bool(r_tk["them"].get("dong")))

# Cảnh báo dữ liệu cũ
ngay_cu = (date.fromisoformat(NGAY) + timedelta(days=45)).isoformat()
r_cu = hoi_("HN-017", phien="p_cu", ngay=ngay_cu)
ok("cảnh báo dữ liệu cũ > 30 ngày", any("ngày" in c for c in r_cu["canh_bao"]))

# Mock model + HetMienPhi / LoiModel
def loi_het(*_a, **_k):
    raise HetMienPhi("luot", "Hết lượt miễn phí giả lập")


def loi_model(*_a, **_k):
    raise LoiModel("Lỗi model giả lập")


def model_gia(*_a, **_k):
    return {
        "json": {
            "y_dinh": "tim",
            "quan": ["Đống Đa"],
            "gia_den": 8,
            "khong_hieu": ["phong thủy đẹp"],
        },
        "giay": 0,
        "model": "giả",
        "vao": 0,
        "ra": 0,
    }


cau_mo_ho = "tôi muốn căn phong thủy đẹp hợp mệnh hỏa"
ok("câu không lọc nổi ném HetMienPhi", bat_loi(HetMienPhi, lambda: hoi_(cau_mo_ho, goi=loi_het, phien="p_e1")))
ok("câu không lọc nổi ném LoiModel", bat_loi(LoiModel, lambda: hoi_(cau_mo_ho, goi=loi_model, phien="p_e2")))

cau_co_loc = "nhà dưới 8 tỷ ở Đống Đa phong thủy đẹp"
r_l = hoi_(cau_co_loc, goi=loi_model, phien="p_e3")
ok("có lọc + LoiModel hạ cấp có cảnh báo",
   r_l["trang_thai"] == "ok" and any("Không gọi được model" in c for c in r_l["canh_bao"]))

# Vì HetMienPhi là lớp con của LoiModel, tro_ly.py cũng bắt và hạ cấp khi đã có bộ lọc hợp lệ
r_h = hoi_(cau_co_loc, goi=loi_het, phien="p_e4")
ok("có lọc + HetMienPhi hạ cấp nhất quán với LoiModel",
   r_h["trang_thai"] == "ok" and any("Không gọi được model" in c for c in r_h["canh_bao"]))

r_m = hoi_(cau_co_loc, goi=model_gia, phien="p_m")
ok("mock model hợp lệ bật goi_model",
   r_m["trang_thai"] == "ok"
   and r_m["them"]["doc_cau"]["goi_model"] is True
   and any("phong thủy đẹp" in c for c in r_m["canh_bao"]))

# 6. UI APIs (bo_loc_co_san, danh_sach, chi_tiet, kiem_loc)
bl = tro_ly.bo_loc_co_san()
ok("bo_loc_co_san đủ khóa",
   {"quan", "loai", "phap_ly", "gia_vnd", "ngay_tai"} <= set(bl))

ds = tro_ly.danh_sach({"quan": ["Đống Đa"], "gia_den": 8 * TY})
ok("danh_sach đúng cấu trúc",
   {"tong", "trang", "dieu_kien", "dong"} <= set(ds)
   and isinstance(ds["dong"], list) and ds["trang"] == 1)

ok("danh_sach quận lạ ném ValueError",
   bat_loi(ValueError, lambda: tro_ly.danh_sach({"quan": ["Quận Không Tồn Tại"]})))
ok("danh_sach khóa lạ ném ValueError",
   bat_loi(ValueError, lambda: tro_ly.danh_sach({"khoa_la": 123})))

ct = tro_ly.chi_tiet("HN-017")
ok("chi_tiet HN-017 đủ khóa",
   isinstance(ct, dict) and {"chu_goc", "nguon", "chu"} <= set(ct))
ok("chi_tiet HN-999 trả None", tro_ly.chi_tiet("HN-999") is None)

# Tổng kết
sai = [ten for ten, d in kq if not d]
for ten in sai:
    print("FAIL:", ten)
print(f"Đạt {len(kq) - len(sai)}/{len(kq)} kiểm tra (không dùng mạng).")
raise SystemExit(0 if not sai else 1)
