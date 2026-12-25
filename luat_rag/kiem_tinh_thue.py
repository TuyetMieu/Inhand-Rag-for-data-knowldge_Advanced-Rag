import json
import re
import socket
import sys
import uuid

from luat_rag import soan, tro_ly
from luat_rag import tinh_thue as T
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import LoiModel


def cam_mang(*_a, **_k):
    raise AssertionError("bài kiểm không được dùng mạng")


socket.create_connection = cam_mang
tro_ly.CAU_HINH.update(nghia=False, jina=False)
NGAY, kq = "2026-12-25", []
TY, TR = 10 ** 9, 10 ** 6


def ok(ten, dk, them=""):
    kq.append((ten, bool(dk)))
    if not dk:
        print("  HỎNG", ten, str(them)[:900])


def tat(*_a, **_k):
    raise LoiModel("model tắt")


def doc():
    for tin, gia in (("sửa dòng 2 của điều 1 là tổng giá trị chuyển nhượng được 2 bên thống nhất là 4,5 tỷ đồng", 4.5 * TY), ("soạn hợp đồng thanh toán mảnh đất ở Mê Linh Hà Nội giá 4 tỷ", 4 * TY),
                     ("cọc 300 triệu, giá chốt 19,2 tỷ", 19.2 * TY), ("giá chốt 4 tỷ 8, cọc 200 triệu", 4.8 * TY), ("giá 4 tỷ rưỡi", 4.5 * TY), ("giá 4 tỷ 100 m2", 4 * TY), ("giá hợp đồng 4 tỷ", 4 * TY), ("giá bán lại là 5 tỷ", 5 * TY),
                     ("Giá chuyển nhượng: 4.500.000.000 đồng", 4.5 * TY), ("Giá trị thanh toán đợt 1 là 500 triệu", None), ("đặt cọc 200 triệu", None), ("giá dưới 5 tỷ", None), ("giá bán 45 triệu/m2", None), ("khách trả giá 4,2 tỷ", None),
                     ("bảng giá đất tính ra 2 tỷ", None), ("Bên mua thanh toán toàn bộ số tiền 4 tỷ đồng", None), ("gia đình có 4 tỷ", None)):
        g = T.doc_gia(tin)
        ok(f"giá trong “{tin[:50]}”", (g and g[0]) == (gia and round(gia)), g)
    ok("giá khoảng 4 tỷ là ước chừng, có giá 4 tỷ thì không", T.doc_gia("giá khoảng 4 tỷ")[1] and not T.doc_gia("căn này có giá 4 tỷ")[1])
    ok("hỏi thuế có tiền vay: lấy giá nhà", T.doc_gia("vay 2 tỷ mua nhà 5 tỷ thuế bao nhiêu", True)[0] == 5 * TY)
    ok("hỏi thuế chỉ có tiền cọc: không coi là giá", T.doc_gia("đặt cọc 200 triệu thì thuế bao nhiêu", True) is None)
    for tin, can in (("bảng giá 20 triệu/m², 100 m²", {"bang_m2": 20 * TR, "dt": 100.0}), ("bảng giá đất là 20 triệu một m2, diện tích 100,5 m2", {"bang_m2": 20 * TR, "dt": 100.5}), ("theo bảng giá nhà nước là 2 tỷ", {"bang_tong": 2 * TY}),
                     ("đây là nhà duy nhất", {"duy_nhat": True, "loai": "nha"}), ("không phải nhà duy nhất", {"duy_nhat": False, "loai": "nha"}), ("bên bán còn căn nhà khác", {"duy_nhat": False, "loai": "nha"}),
                     ("bố mẹ bán cho con", {"than": True, "kieu": "ban"}), ("mẹ tặng cho con gái", {"than": True, "kieu": "tang"}), ("thừa kế từ bố", {"than": True, "kieu": "thua_ke"}), ("bán cho anh ruột", {"than": True, "kieu": "ban"}),
                     ("mua của bố mẹ bạn tôi", {}), ("bán cho con nợ", {}), ("mua nhà cho con", {"loai": "nha"}), ("bán ba căn", {"loai": "nha"}), ("bán nhà của bố mẹ", {"loai": "nha"}), ("bán nhà lấy tiền cho con", {"loai": "nha"}),
                     ("vợ chồng tôi bán nhà cho người khác", {"loai": "nha"}), ("bán cho vợ chồng anh Nam", {}), ("hai vợ chồng cùng đứng tên", {"so_chu": 2}), ("3 người đứng tên", {"so_chu": 3}), ("mỗi người một nửa", {"so_chu": 2}),
                     ("bên mua chịu hết thuế", {"mua_nop": True}), ("người mua phải nộp thuế gì", {}), ("bên bán tự nộp thuế", {"mua_nop": False}), ("đây là đất trống", {"loai": "dat"}), ("mảnh đất này", {"loai": "dat"}),
                     ("sổ mới được 3 tháng", {"so_ngay": 90}), ("mua căn hộ của chủ đầu tư", {"loai": "nha", "chu_dau_tu": True})):
        d = T.doc_du_kien(tin)
        ok(f"dữ kiện trong “{tin}”", d == can, d)
    for tin, co in (("pháp lý liên quan tới thuế khi mua mảnh đất này là gì", True), ("mua nhà 5 tỷ đóng thuế bao nhiêu", True), ("tinh thue giup toi", True), ("phí sang tên bao nhiêu", True), ("khách muốn thuê nhà", False), ("thue nha 5 trieu", False),
                    ("thuế GTGT là gì", False), ("thuế chuyển nhượng vốn góp", False), ("Điều 57 nói gì về thuế", False), ("cho thuê nhà nộp thuế gì", False)):
        ok(f"hỏi thuế mua bán: “{tin}”", T.hoi_thue(tin) == co)
    for n, chu in ((90 * TR, "90 triệu"), (22_500_000, "22,5 triệu"), (4_500_000_000, "4,5 tỷ"), (4_050_000_000, "4,05 tỷ"), (12_345_678, "12.345.678 đồng"), (1_234_567_000_000, "1.234,567 tỷ")):
        ok(f"viết tiền {chu}", T.tien(n) == chu, T.tien(n))


def tinh():
    for ten, d, ban, mua, chu in (
            ("đất trống, chưa có bảng giá", {"gia": 4.5 * TY, "loai": "dat"}, 90 * TR, None, "Chưa tính được"),
            ("đất trống, có bảng giá", {"gia": 4.5 * TY, "loai": "dat", "bang_m2": 20 * TR, "dt": 100.0}, 90 * TR, 10 * TR, "10 triệu"),
            ("nhà gắn với đất", {"gia": 5 * TY, "loai": "nha"}, 100 * TR, 25 * TR, "ghi chung giá nhà với đất"),
            ("hợp đồng ghi thấp hơn bảng giá", {"gia": TY, "loai": "dat", "bang_tong": 2 * TY}, 40 * TR, 10 * TR, "thấp hơn bảng giá"),
            ("nhà duy nhất", {"gia": 5 * TY, "loai": "nha", "duy_nhat": True}, 0, 25 * TR, "183 ngày"),
            ("nhà duy nhất, sổ mới 90 ngày", {"gia": 5 * TY, "loai": "nha", "duy_nhat": True, "so_ngay": 90}, 100 * TR, 25 * TR, "chưa đủ 183 ngày"),
            ("nhà duy nhất, bán một phần", {"gia": 5 * TY, "loai": "nha", "duy_nhat": True, "mot_phan": True}, 100 * TR, 25 * TR, "không được miễn"),
            ("bán cho người thân", {"gia": 5 * TY, "loai": "nha", "than": True, "kieu": "ban"}, 0, 25 * TR, "Miễn"), ("tặng cho người thân", {"than": True, "kieu": "tang"}, 0, 0, "Miễn khi tặng cho"),
            ("thừa kế từ người thân", {"than": True, "kieu": "thua_ke", "gia": 3 * TY}, 0, 0, "Miễn khi thừa kế"), ("hai người đứng tên", {"gia": 4.5 * TY, "loai": "nha", "so_chu": 2}, 90 * TR, 22.5 * TR, "mỗi người 45 triệu"),
            ("bên mua nộp thay", {"gia": 4.5 * TY, "loai": "nha", "mua_nop": True}, 90 * TR, 22.5 * TR, "112,5 triệu"), ("giá ước chừng", {"gia": 4 * TY, "uoc": "tu"}, 80 * TR, None, "từ khoảng 80 triệu"),
            ("mua của chủ đầu tư", {"gia": 3 * TY, "loai": "nha", "chu_dau_tu": True}, None, None, "Không áp mức 2%"), ("trước bạ chạm trần", {"gia": 200 * TY, "loai": "nha"}, 4 * TY, 500 * TR, "tối đa 500 triệu")):
        x = T.tinh({a: int(b) if a == "gia" else b for a, b in d.items()}, NGAY)
        ok(ten, x and x["so"] == {"ban": ban, "mua": mua} and chu in x["chu"], x and (x["so"], x["chu"]))
        r = T.viet(x)
        json.dumps(r, ensure_ascii=False)
        dung = set(re.findall(r"\[L\d+\]", x["chu"]))
        ok(f"  {ten}: mã căn cứ khớp danh sách", dung <= {g["ma"] for g in r["nguon"]} and all(g["trich"] for g in r["nguon"]), dung)
    ok("chưa có giá thì không tính", T.tinh({"loai": "nha"}, NGAY) is None)
    ok("tặng cho người ngoài thì không tính", T.tinh({"gia": TY, "kieu": "tang"}, NGAY) is None)
    ok("ngày chưa có luật áp dụng thì không tính", T.tinh({"gia": TY}, "2026-01-01") is None)


class Cuoc:
    def __init__(self, goi=tat, **nho):
        self.d, self.id = DieuPhoi(goi=goi), uuid.uuid4().hex
        self.d.nap_phien(self.id, {"phieu": {}, "cau": [], "da_xem": {}, **nho})

    def __call__(self, *cau, **k):
        for t in cau:
            r = self.d.gui(t, self.id, NGAY, **k)
        return r


CAN = {"ma_bds": "HN-055", "tieu_de": "Nhà Đông Mỹ", "dia_chi": "Đông Mỹ – Thanh Trì", "loai": "Nhà riêng", "dien_tich_m2": 50.0, "gia_vnd": None, "gia_tu_vnd": 4 * TY, "gia_den_vnd": None}
RAO = {**CAN, "ma_bds": "HN-017", "tieu_de": "Nhà trung tâm Cầu Giấy", "gia_vnd": 7_500_000_000, "gia_tu_vnd": None}


def chat():
    so = lambda r: next((x["them"]["tinh_thue"] for x in r["phan"] if x["them"].get("tinh_thue")), None)
    c = Cuoc()
    r = c("mua nhà 5 tỷ đóng thuế bao nhiêu")
    ok("có giá trong câu hỏi: tính ngay, không gọi model", so(r) and so(r)["ban"] == 100 * TR and so(r)["mua"] == 25 * TR and not r["phan"][0]["them"]["model_dung"], r["tra_loi"])
    r = c("hai người đứng tên")
    ok("nhắn thêm hai người đứng tên: tính lại, vẫn cần giá", so(r), r["tra_loi"])
    c = Cuoc()
    r = c("anh Nam mua mảnh đất giá chốt 4,5 tỷ, cọc 200 triệu", "tính thuế giúp tôi")
    ok("nhớ giá chốt, không lấy tiền cọc", so(r) and so(r)["ban"] == 90 * TR and so(r)["mua"] is None and "bạn nêu trong cuộc trò chuyện" in r["tra_loi"], r["tra_loi"])
    r = c("20 triệu/m2, 100 m2")
    ok("trả lời bảng giá: ra trước bạ 10 triệu", so(r) and so(r)["mua"] == 10 * TR, r["tra_loi"])
    c2 = Cuoc(**json.loads(json.dumps(c.d.xuat_phien(c.id))))
    r = c2("đây là nhà duy nhất")
    ok("mở lại cuộc trò chuyện vẫn tính tiếp", so(r) == {"ban": 0, "mua": 10 * TR, "hoi_bang": False}, r["tra_loi"])
    r = c2("nếu giá 5 tỷ thì sao")
    ok("giả sử giá 5 tỷ", "Tính theo giá 5 tỷ" in r["tra_loi"], r["tra_loi"])
    r = c2("thuế bao nhiêu")
    ok("giả sử xong vẫn về giá đã chốt", "Tính theo giá 4,5 tỷ" in r["tra_loi"], r["tra_loi"])
    r = c2("giá chốt 4,2 tỷ")
    ok("chốt giá mới: tính lại theo giá mới", "Tính theo giá 4,2 tỷ" in r["tra_loi"], r["tra_loi"])
    c = Cuoc()
    r = c("khách mua đất, đã đặt cọc 200 triệu", "thuế bao nhiêu")
    ok("chỉ có tiền cọc: không tính theo tiền cọc", not (so(r) or {}).get("ban") and "4 triệu" not in r["tra_loi"], r["tra_loi"])
    c = Cuoc(phieu={"bds": [CAN]}, can=CAN)
    r = c("mua căn này thuế bao nhiêu")
    ok("tin rao ghi ước chừng: nói rõ là tạm tính", so(r) and so(r)["ban"] == 80 * TR and "tạm tính" in r["tra_loi"] and "chưa phải giá chốt" in r["tra_loi"], r["tra_loi"])
    c = Cuoc(phieu={"bds": [CAN, RAO]}, can=CAN)
    r = c("giá chốt 4,1 tỷ", "mua HN-017 thuế bao nhiêu")
    ok("hỏi căn khác: không lấy giá chốt của căn đang làm", "7,5 tỷ" in r["tra_loi"] and "4,1 tỷ" not in r["tra_loi"], r["tra_loi"])
    for t in ("tìm nhà dưới 5 tỷ ở Cầu Giấy", "khách muốn thuê nhà 10 triệu ở Cầu Giấy"):
        ok(f"không chen phần thuế: “{t}”", so(Cuoc()(t)) is None)
    c = Cuoc()
    c("mua nhà 5 tỷ đóng thuế bao nhiêu")
    ok("sau khi tính thuế, tìm nhà vẫn là tìm nhà", so(c("tìm nhà dưới 7 tỷ ở Cầu Giấy")) is None)

    def model(t, tn, *a, **k):
        gui.append(tn[1]["content"])
        if tn[0]["content"] == soan.VIET_LAI:
            return {"json": {"tim": ["chi phí hợp lý được trừ khi tính thuế thu nhập từ chuyển nhượng"]}, "model": "giả", "giay": 0, "vao": 0, "ra": 0}
        m = re.search(r"\[?(L\d+)\]?[^\n]*Điều 57", tn[1]["content"])
        return {"json": {"y": [{"chu": "Bên bán nộp thuế 2% trên giá chuyển nhượng.", "can_cu": [{"ma": m[1] if m else "L1", "trich": "nhân (x) với thuế suất 2%"}]}], "thieu": ""}, "model": "giả", "giay": 0, "vao": 0, "ra": 0}
    gui = []
    c = Cuoc(goi=model)
    r = c("anh Nam mua mảnh đất giá chốt 4,5 tỷ", "pháp lý liên quan tới thuế khi mua mảnh đất này là gì")
    chu = r["tra_loi"]
    ok("hỏi pháp lý: bảng tính đứng trước, giải thích theo sau", chu.startswith("Số tiền phải nộp") and "90 triệu" in chu and "Giải thích" in chu and "Bên bán nộp thuế 2%" in chu, chu)
    ok("không còn điều về chuyển nhượng vốn trong nguồn gửi model", gui and not re.search(r"(?m)^(?:Điều|\[L\d+\].*Điều) (?:53|54|13|10)\b", gui[-1]), gui and re.findall(r"(?m)^.*Điều \d+\..*$", gui[-1]))
    ok("mã căn cứ không trùng", len({g["ma"] for g in r["phan"][0]["nguon"]}) == len(r["phan"][0]["nguon"]))
    r = Cuoc(goi=model)("thuế khi mua nhà đất gồm gì")
    ok("chưa có giá: vẫn trả lời luật và hỏi giá", "Giá mua bán" in r["tra_loi"], r["tra_loi"])
    from so_sanh_model.kho_chat import ve
    h = ve(chu, {"[L1]"})
    ok("bảng hiện thành bảng trong app", h.count("<table") == 1 and h.count("<tr>") == 3 and "| " not in re.sub("<[^>]+>", "", h) and "href='L1'" in h, h[:600])
    k = tro_ly.kho()
    het = k.con_hieu_luc(NGAY)
    ten = {(k.doan[i]["vb"], k.doan[i]["dieu"]) for i, (a, b) in enumerate(zip(het, tro_ly.bo_ve_von(k, "thuế khi mua nhà đất", het))) if a and not b}
    ok("chỉ bỏ điều về vốn, chứng khoán", ("nd_253_2026", "53") in ten and ("nd_253_2026", "57") not in ten and ("nd_253_2026", "11") not in ten and ("luat_tncn_2025", "14") not in ten, ten)
    ok("hỏi về vốn thì vẫn giữ điều về vốn", (tro_ly.bo_ve_von(k, "thuế chuyển nhượng vốn góp bằng nhà đất", het) == het).all())


for f in [x for x in (doc, tinh, chat) if x.__name__ in (sys.argv[1:] or ("doc", "tinh", "chat"))]:
    f()
hong = [t for t, d in kq if not d]
print(f"{len(kq) - len(hong)}/{len(kq)} đạt" + (f"; {len(hong)} HỎNG" if hong else ""))
sys.exit(bool(hong))
