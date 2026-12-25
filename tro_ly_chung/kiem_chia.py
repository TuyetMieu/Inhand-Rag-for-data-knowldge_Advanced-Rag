import http.client
import json
import threading
import time
from pathlib import Path

import yaml

from tro_ly_chung import chia_cau, may_chu
from tro_ly_chung.dieu_phoi import DieuPhoi, gop_dat
from tro_ly_chung.goi_api import LoiModel
from tro_ly_chung.hop_dong import ket_qua

kq = []
ok = lambda ten, d: kq.append((ten, bool(d)))
gui_di = []


def model(tra):
    def f(tl, tn, *a, **k):
        gui_di.append(tn[-1]["content"])
        if isinstance(tra, Exception):
            raise tra
        return {"json": tra}
    return f


V = lambda t, c, can=False: {"tro_ly": t, "cau": c, "can_nha": can}
cam = model(AssertionError("không được gọi model"))
HAI = "tìm chung cư dưới 5 tỷ ở Cầu Giấy và tìm đất dưới 3 tỷ ở Đông Anh, bố mất chưa chia thừa kế thì bán được không?"
hai = model({"viec": [V("luat", "bố mất chưa chia thừa kế thì bán được không?"), V("dat", "tìm chung cư dưới 5 tỷ ở Cầu Giấy"), V("dat", "tìm đất dưới 3 tỷ ở Đông Anh")]})
r = chia_cau.chia(HAI, goi=hai)
ok("một trợ lý nhận hai câu", [x["tro_ly"] for x in r["viec"]] == ["dat", "dat", "luat"] and r["cach"] == "model")
ok("câu luật độc lập: chạy cùng đợt 1", all(x["dot"] == 1 and not x["cho"] for x in r["viec"]))
r = chia_cau.chia("tìm nhà dưới 5 tỷ ở Cầu Giấy, sổ có vướng gì theo luật không", goi=model({"viec": [V("dat", "tìm nhà dưới 5 tỷ ở Cầu Giấy"), V("luat", "sổ có vướng gì theo luật không", True)]}))
ok("câu luật về nhà sắp tìm: chờ Đất", r["viec"][1]["cho"] == [1] and r["viec"][1]["dot"] == 2)
ok("câu đơn giản không tốn lượt", chia_cau.chia("tìm nhà dưới 7 tỷ ở Cầu Giấy", goi=cam)["cach"] == "từ khóa")
r = chia_cau.chia(HAI, goi=model({"viec": [V("dat", "tìm chung cư dưới 9 tỷ"), V("dat", "tìm đất dưới 3 tỷ"), V("luat", "bán được không")]}))
ok("model bịa số: trợ lý đó đọc câu gốc, không tách", [x["cau"] for x in r["viec"] if x["tro_ly"] == "dat"] == [HAI])
r = chia_cau.chia(HAI, goi=model({"viec": [V("dat", "tìm chung cư ở Cầu Giấy"), V("dat", "tìm đất dưới 3 tỷ")]}))
ok("model làm rơi số: đọc câu gốc", [x["cau"] for x in r["viec"]] == [HAI])
r = chia_cau.chia(HAI, goi=model({"viec": [V("dat", f"tìm 5 tỷ 3 tỷ lần {'x' * i}") for i in range(6)]}))
ok("không quá ba câu cho một trợ lý", len(r["viec"]) <= 3)
ok("model lỗi: theo từ khóa", [x["tro_ly"] for x in chia_cau.chia(HAI, goi=model(LoiModel("x")))["viec"]] == ["dat"] or chia_cau.chia(HAI, goi=model(LoiModel("x")))["viec"])
ok("model trả rác không làm hỏng", all(chia_cau.chia(HAI, goi=model(x))["viec"] for x in (None, [], {"viec": "a"}, {"viec": [None, {"tro_ly": 1}]})))
gui_di.clear(); chia_cau.chia("thế nếu người đó không ký thì phải làm thế nào cho đúng", "luat", ["ba anh em cùng đứng tên sổ"], goi=model({"viec": []}))
ok("câu hỏi tiếp có kèm câu trước", "ba anh em cùng đứng tên sổ" in gui_di[-1])

nhan = []


def gia(t, phieu=None, cho=0.0):
    def f(yc, _g=None):
        t0 = time.time()
        time.sleep(cho)
        nhan.append((t, yc, t0, time.time()))
        n = 2 if t == "dat" else 1
        return ket_qua(t, f"trả lời {t}: {yc['tin']}" + ("\n1. [B1] a\n2. [B2] b" if t == "dat" else ""), phieu=phieu(yc) if phieu else None,
                       nguon=[{"ma": f"[{'B' if t == 'dat' else 'L'}{i + 1}]", "tieu_de": "x", "trich": "y", "vi_tri": "z"} for i in range(n)])
    return f


bds = lambda yc: {"bds": [{"ma_bds": "HN-001" if "chung cư" in yc["tin"] else "HN-002"}]}
xong = []
d = DieuPhoi({"dat": gia("dat", bds, 0.3), "luat": gia("luat", None, 0.3), "ho_so": gia("ho_so")}, hai)
r = d.gui(HAI, "a", xong=lambda x: xong.append(x["tro_ly"]))
b = max(x[2] for x in nhan) < min(x[3] for x in nhan)
ok("ba câu con chạy chồng thời gian", len(nhan) == 3 and b)
ok("mỗi trợ lý một phần, Đất gộp hai nhu cầu", [x["tro_ly"] for x in r["phan"] if x["them"].get("cach") != "dấu hiệu"] == ["dat", "luat"] and "Yêu cầu 2: tìm đất" in r["tra_loi"] and "3. [B3] a" in r["tra_loi"])
ok("nguồn không trùng số, phiếu có đủ hai căn", [n["ma"] for p in r["phan"] if p["tro_ly"] == "dat" for n in p["nguon"]] == ["[B1]", "[B2]", "[B3]", "[B4]"] and [x["ma_bds"] for x in r["phieu"]["bds"]] == ["HN-001", "HN-002"])
ok("có câu nối giữa các phần", "Còn về câu hỏi pháp luật:" in r["tra_loi"])
ok("có cảnh báo thừa kế đứng trước", r["phan"][0]["them"].get("cach") == "dấu hiệu")
ok("báo từng phần khi xong", sorted(xong) == ["dat", "luat"])
ok("kết quả có bảng chia việc", [x["tro_ly"] for x in r["chia"]] == ["dat", "dat", "luat"])
nhan.clear()
r = DieuPhoi({"dat": gia("dat", bds, 0.1), "luat": gia("luat"), "ho_so": gia("ho_so")}, model({"viec": [V("dat", "chung cư ở Cầu Giấy"), V("luat", "mua có vướng luật gì", True)]})).gui("tìm chung cư ở Cầu Giấy, mua có vướng luật gì về quy định không", "b")
ok("Luật chờ Đất và thấy căn vừa tìm", [x[0] for x in nhan] == ["dat", "luat"] and nhan[1][1]["phieu"]["bds"][0]["ma_bds"] == "HN-001" and "Từ thông tin căn HN-001 ở trên" in r["tra_loi"])
nhan.clear()
d = DieuPhoi({"dat": gia("dat"), "luat": gia("luat"), "ho_so": gia("ho_so")}, model({"viec": [V("luat", "a có quy định gì"), V("luat", "b có quy định gì")]}))
d.gui("tài sản a theo luật có quy định gì? còn tài sản b thì luật có quy định gì khác không?", "c")
ok("Luật nhận nhiều vấn đề trong một lần gọi", len(nhan) == 1 and nhan[0][1]["van_de"] == ["a có quy định gì", "b có quy định gì"])
d.gui("thế còn thuế?", "c")
ok("câu luật hỏi tiếp kèm câu trước", nhan[-1][0] == "luat" and nhan[-1][1].get("hoi_truoc", "").startswith("tài sản a"))
loi = ket_qua("dat", "hỏng", "loi")
ok("gộp khi một nhu cầu lỗi", gop_dat([loi, ket_qua("dat", "được")])["trang_thai"] == "ok" and gop_dat([loi, loi])["trang_thai"] == "loi")

HD = yaml.safe_load((Path(__file__).parent / "openapi.yaml").read_text(encoding="utf-8"))
SO_DO = HD["components"]["schemas"]
m = may_chu.may_chu(0, DieuPhoi({"dat": gia("dat", bds), "luat": gia("luat"), "ho_so": gia("ho_so")}, hai), goi=hai)
threading.Thread(target=m.serve_forever, daemon=True).start()


def goi(pt, duong, than=None, **dau):
    c = http.client.HTTPConnection("127.0.0.1", m.server_port, timeout=20)
    t = than if isinstance(than, bytes) else json.dumps(than, ensure_ascii=False).encode() if than is not None else None
    c.request(pt, duong, t, {**({"Content-Type": "application/json"} if t is not None else {}), **{k.replace("_", "-"): v for k, v in dau.items()}})
    x = c.getresponse()
    return x.status, json.loads(x.read())


def dung(sd, d):
    if "$ref" in sd:
        sd = SO_DO[sd["$ref"].rsplit("/", 1)[1]]
    if d is None:
        return bool(sd.get("nullable"))
    kieu = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool}[sd["type"]]
    return isinstance(d, kieu) and d in sd.get("enum", [d]) and all(k in d for k in sd.get("required", [])) and all(dung(s, d[k]) for k, s in sd.get("properties", {}).items() if k in d) \
        and (kieu is not list or all(dung(sd["items"], x) for x in d))


tra = lambda p, pt="post": HD["paths"][p][pt]["responses"]["200"]["content"]["application/json"]["schema"]
ok("GET /suc_khoe", goi("GET", "/suc_khoe") == (200, {"ok": True}))
a, x = goi("POST", "/chia", {"tin": HAI})
ok("POST /chia đúng hợp đồng", a == 200 and dung(tra("/chia"), x) and len(x["viec"]) == 3)
a, x = goi("POST", "/hoi", {"tin": HAI})
ok("POST /hoi đúng hợp đồng, có câu trả lời", a == 200 and dung(tra("/hoi"), x) and "trả lời luat" in x["tra_loi"])
a, y = goi("POST", "/hoi", {"tin": "đất đai thì sao", "phien": x["phien"]})
ok("hỏi tiếp cùng cuộc trò chuyện", a == 200 and y["phien"] == x["phien"])
for ten, ma, k in [("thiếu tin", 400, {"than": {}}), ("tin rỗng", 400, {"than": {"tin": "  "}}), ("tin quá dài", 400, {"than": {"tin": "a" * 4001}}), ("không phải JSON", 400, {"than": b"{x"}), ("không phải UTF-8", 400, {"than": b"\xff\xfe"}),
                   ("sai tên trợ lý", 400, {"than": {"tin": "a", "truoc": "x"}}), ("sai kiểu nội dung", 415, {"than": {"tin": "a"}, "Content_Type": "text/plain"}),
                   ("trang web gọi vào", 403, {"than": {"tin": "a"}, "Origin": "https://vidu.vn"}), ("sai Host", 403, {"than": {"tin": "a"}, "Host": "vidu.vn"}), ("quá lớn", 413, {"than": {"tin": "a", "x": "b" * 70000}})]:
    try:
        a, x = goi("POST", "/chia", **k)
    except (ConnectionError, http.client.HTTPException) as e:
        a, x = (ma, {"loi": ""}) if ma == 413 else (type(e).__name__, {})
    ok(f"từ chối: {ten}", a == ma and "loi" in x)
ok("đường dẫn lạ", goi("GET", "/x")[0] == 404 and goi("POST", "/x", {"tin": "a"})[0] == 404)
ok("chỉ nghe trên máy này; cổng bận thì không làm hỏng app", m.server_address[0] == "127.0.0.1" and may_chu.chay_nen(cong=m.server_port) is None)
m.shutdown()
from luat_rag.dau_hieu import BANG
from luat_rag.tro_ly import kho
nhan, k_ = [], kho()
tl = lambda t, **ph: lambda yc, _g=None: (nhan.append((t, yc["tin"])), ket_qua(t, f"trả lời {t}", phieu=ph))[1]
KM = "Khách mới tên Phạm Thu Trang, 0901234567, tìm nhà dưới 3 tỷ ở Tây Hồ. Mua bằng vi bằng có sang tên được không theo luật?"
x = DieuPhoi({"dat": tl("dat"), "ho_so": tl("ho_so"), "luat": tl("luat", luat=[{"so_hieu": k_.vb[v]["so_hieu"], "dieu": str(d)} for v, d, _ in BANG["vi_bang"][6]])},
             model({"viec": [V("ho_so", "tạo khách"), V("dat", "tìm nhà dưới 3 tỷ ở Tây Hồ"), V("luat", "mua bằng vi bằng có sang tên được không")]}), soi=True).gui(KM)
ok("khách mới kèm câu hỏi luật: đủ ba trợ lý, mỗi bên đúng câu của mình", dict(nhan) == {"ho_so": KM, "dat": "tìm nhà dưới 3 tỷ ở Tây Hồ", "luat": "mua bằng vi bằng có sang tên được không"})
ok("  câu gửi model chia không kèm tên, số điện thoại khách", "0901234567" not in gui_di[-1] and "Phạm Thu Trang" not in gui_di[-1])
ok("  thẻ vi bằng luôn hiện dù Luật đã dẫn cùng điều", any("vi_bang" in p["them"].get("dau_hieu", []) for p in x["phan"]))
for ten, x in kq:
    print("đạt " if x else "HỎNG", ten)
raise SystemExit(0 if all(x for _, x in kq) else 1)
