from tro_ly_chung.dieu_phoi import DieuPhoi, chon
from tro_ly_chung.goi_api import LoiModel
from tro_ly_chung.hop_dong import ket_qua

kq, goi_model, nhan = [], [], []
ok = lambda ten, d: kq.append((ten, bool(d)))


def model(tra):
    def f(*a, **k):
        goi_model.append(a)
        if isinstance(tra, Exception):
            raise tra
        return {"json": tra}
    return f


def gia(t, phieu=None, **them):
    def f(yc, _goi=None):
        nhan.append((t, yc))
        return ket_qua(t, f"trả lời {t}", phieu=phieu, them=them)
    return f


cam = model(AssertionError("không được gọi model"))
for tin, can in [("tìm nhà dưới 7 tỷ ở Cầu Giấy", "dat"), ("HN-051 thế nào", "dat"), ("nhà không có sổ ở Ba Đình", "dat"), ("chung cư 2 ngủ gần Mỹ Đình", "dat"), ("Điều 45 Luật Đất đai nói gì", "luat"),
                 ("đất đai ở nông thôn được quy định thế nào", None), ("KH022 giờ cần giấy tờ gì?", "ho_so"),
                 ("cho toi phieu thu cua kh8", "ho_so"), ("mua bán vi bằng có rủi ro gì", "luat")]:
    if can:
        ok(f"một trợ lý, không tốn lượt: {tin}", chon(tin, goi=cam)[0] == [(can, tin)])
    else:
        ok(f"không rõ thì hỏi model: {tin}", chon(tin, goi=model({"viec": [{"tro_ly": "luat", "cau": tin}]}))[0] == [("luat", tin)])
ok("câu hỏi tiếp về trợ lý trước", chon("căn thứ hai thì sao?", "dat", cam)[0][0][0] == "dat")
ba = model({"viec": [{"tro_ly": "ho_so", "cau": "cần giấy gì"}, {"tro_ly": "dat", "cau": "HN-051"}, {"tro_ly": "luat", "cau": "vi bằng 99 rủi ro"}, {"tro_ly": "la", "cau": "x"}]})
v, _ = chon("HN-051 pháp lý ổn không, cần giấy tờ gì?", goi=ba)
ok("ba trợ lý, đúng thứ tự Đất Luật Hồ sơ, bỏ tên lạ", [t for t, _ in v] == ["dat", "luat", "ho_so"])
ok("model thêm số lạ thì dùng câu gốc", v[1][1].startswith("HN-051 pháp lý"))
v, c = chon("HN-051 pháp lý ổn không?", goi=model(LoiModel("hết lượt")))
ok("model lỗi: theo từ khóa", [t for t, _ in v] == ["dat", "luat"] and "không trả lời" in c)
ok("model trả rác: theo từ khóa", [t for t, _ in chon("HN-051 pháp lý ổn không?", goi=model(None))[0]] == ["dat", "luat"])

bds = [{"ma_bds": "HN-051", "canh_bao": ["vi bằng"]}]
d = DieuPhoi({"dat": gia("dat", {"bds": bds}), "luat": gia("luat", {"luat": [{"dieu": "1"}]}), "ho_so": gia("ho_so", cho_duyet=True)}, ba)
r = d.gui("HN-051 pháp lý ổn không, cần giấy tờ gì?", "a")
ok("phiếu của Đất tới được Luật và Hồ sơ", all(x[1]["phieu"]["bds"] == bds for x in nhan[1:3]) and {x[0] for x in nhan[1:3]} == {"luat", "ho_so"})
ok("ghép đủ ba phần", all(f"trả lời {t}" in r["tra_loi"] for t in ("dat", "luat", "ho_so")) and r["cho_duyet"])
n = len(goi_model)
ok("đang chờ duyệt: 'đồng ý' về Hồ sơ, không gọi model", d.gui("đồng ý", "a")["chon"][1] == ["ho_so"] and len(goi_model) == n)
ok("đang chờ duyệt vẫn hỏi luật được", d.gui("Điều 45 Luật Đất đai nói gì", "a")["chon"][1] == ["luat"])
ok("  và bản nháp vẫn đang chờ", d.phien["a"]["cho_duyet"])
nhan.clear(); d.gui("tìm nhà dưới 7 tỷ", "b")
ok("cuộc trò chuyện khác không lẫn phiếu", nhan[0][1]["phieu"] == {})


def hong(_yc, _goi):
    raise RuntimeError("hỏng")


r = DieuPhoi({"dat": hong, "luat": gia("luat"), "ho_so": gia("ho_so")}, ba).gui("HN-051 pháp lý ổn không, cần giấy tờ gì?")
ok("một trợ lý hỏng: hai phần kia vẫn trả lời", [x["trang_thai"] for x in r["phan"]] == ["loi", "ok", "ok"])
ok("trả sai chuẩn thì báo lỗi ở đúng trợ lý", DieuPhoi({"luat": lambda _y, _g: {**ket_qua("luat", "x"), "tra_loi": ""}}).gui("Điều 1 luật", ep=["luat"])["phan"][0]["trang_thai"] == "loi")
nhan.clear(); d.gui("", "c", viec="bo_sung", dat={"a": "1"}, tep=None)
ok("bấm nút ở bảng duyệt: thẳng tới Hồ sơ, đủ dữ liệu", [t for t, _ in nhan] == ["ho_so"] and nhan[0][1]["viec"] == "bo_sung" and nhan[0][1]["dat"] == {"a": "1"} and "tep" not in nhan[0][1])
ok("mã tài liệu chờ duyệt về Hồ sơ", chon("TL0001 đúng hết", goi=cam)[0][0][0] == "ho_so")
ok("ngoài phạm vi: nói rõ giúp được gì", not DieuPhoi({}, model({"viec": []})).gui("hôm nay trời có mưa ở chỗ bạn không vậy nhỉ")["phan"])
for ten, x in kq:
    print("đạt " if x else "HỎNG", ten)
raise SystemExit(0 if all(x for _, x in kq) else 1)
