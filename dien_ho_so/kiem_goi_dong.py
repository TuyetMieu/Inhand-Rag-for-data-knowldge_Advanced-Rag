import json
import re
import sys

from dien_ho_so import bo_sua_van_ban as B, cau_hinh, dien, khach_moi as K, sua_giay as G, tim_dong as T, tro_ly_ho_so as H
from dien_ho_so import kiem_sua_giay as Q
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import LoiModel

ok, phieu = Q.ok, Q.phieu
X = "abc xyz"
CAU = [
    ("sửa dòng 1.1 thành abc xyz", {"29": "1.1. Abc xyz:"}), ("sửa câu 1.1 thành abc xyz", {"29": "1.1. Abc xyz:"}), ("sửa 1.1 thành abc xyz", {"29": "1.1. Abc xyz:"}), ("sửa câu 1.1 điều 1 thành abc xyz", {"29": "1.1. Abc xyz:"}),
    ("sửa dòng tên dự án thành Vinhomes Riverside", {"30": "Tên dự án/khu đô thị: Vinhomes Riverside"}), ("sửa dòng tên dự án trong 1.1 thành Vinhomes Riverside", {"30": "Tên dự án/khu đô thị: Vinhomes Riverside"}),
    ("sửa dòng dưới 1.1 thành abc xyz", {"30": "Tên dự án/khu đô thị: abc xyz"}), ("sửa dòng ngay sau 1.1 thành abc xyz", {"30": "Tên dự án/khu đô thị: abc xyz"}), ("sửa dòng trên dòng loại bất động sản thành abc xyz", {"31": "Mã sản phẩm/căn/lô: abc xyz"}),
    ("sửa dòng mã sản phẩm và loại bất động sản thành abc xyz", {"31": "Mã sản phẩm/căn/lô: abc xyz", "32": "Loại bất động sản: abc xyz"}),
    ("xóa từ dòng mục đích sử dụng đến dòng nguồn gốc sử dụng", {"36": None, "37": None, "38": None}), ("xóa dòng thời hạn sử dụng và dòng nguồn gốc sử dụng", {"37": None, "38": None}),
    ("sửa dòng cuối cùng của hợp đồng thành abc xyz", "cuoi"), ("sửa dòng đầu tiên của điều 2 thành abc xyz", {"45": "2.1. Abc xyz."}),
    ("sửa phần bên mua dòng nơi ở hiện tại thành 12 Láng Hạ", {"23": "Nơi ở hiện tại: 12 Láng Hạ"}), ("sửa điện thoại bên B thành 0900000000", {"24": "Điện thoại: 0900000000"}), ("sửa dòng điện thoại của bên bán thành 0900000000", {"12": "Điện thoại: 0900000000"}),
    ("sửa dòng email bên B thành a@b.vn", {"24": "Email: a@b.vn"}), ("gộp dòng thời hạn sử dụng với dòng nguồn gốc sử dụng", {"37": "Nguồn gốc sử dụng:", "38": None}), ("trong 1.1 đổi bên A thành bên bán", {"29": "1.1. Bên bán đồng ý bán"}),
    ("sửa điều về đặt cọc thành abc xyz", "dieu 4"), ("sửa điều đối tượng hợp đồng thành abc xyz", "dieu 1"), ("xóa điều về thuế phí", "dieu 9"), ("sửa cả mục 1.1 thành abc xyz", {str(i): None for i in range(30, 41)} | {"29": "1.1. Abc xyz"}),
    ("sửa 2 dòng cuối của 1.1 thành abc xyz", {"39": "Abc xyz", "40": None}),
]
HOI = [
    ("sửa trong điều 1 phần 1.1 là bên B đồng ý mua bán", ["29", "29"]), ("điều 1.1 sửa lại bên B đồng ý mua bán", ["29", "29"]), ("sửa dòng thứ 3 của 1.1 thành abc xyz", ["32", "31"]), ("sửa dòng 3 mục 1.1 thành abc xyz", ["32", "31"]),
    ("sửa đoạn mở đầu thành abc xyz", ["6", "27"]), ("sửa phần chữ ký bên A thành abc xyz", ["139", "140"]), ("sửa dòng điện thoại thành 0900000000", ["12", "24"]), ("xóa dòng email bên B", ["24", "24"]), ("sửa 2.1 thành 5 tỷ", ["45", "45"]),
]
DANG = [("in đậm dòng tên dự án và mã sản phẩm", ["30", "31"]), ("in đậm 1.1", ["29"]), ("gạch chân dòng địa chỉ bất động sản", ["34"])]
KHONG = ["sửa giá bán thành 5 tỷ", "sửa dòng 1.9 thành abc", "đổi giá thành 1.2 tỷ", "sửa điều kiện vay thành abc", "đổi tên bên mua thành Nguyễn Bịa", "sửa 1.5 tỷ thành 2 tỷ"]


def chay(g, c, op=None):
    p = phieu(g)
    v = dien.dung(p)[1]
    truoc = G.chup(v)
    r = {"op": op} if op else G.hieu(c, v)
    if not r or not r.get("op"):
        return r, None, truoc
    hong = B.kiem_op(r["op"], v.dong()) or G.ap(v, [G.lo_moi(c, r["op"])])
    a, b = {x["id"]: x["chu"] for x in truoc}, {x["id"]: x["chu"] for x in G.chup(v)}
    return {**r, "hong": hong}, {k: b.get(k) for k in a if a[k] != b.get(k)}, truoc


def kiem_cau():
    for c, can in CAU:
        r, doi, truoc = chay("hdmb", c)
        ten = {x["id"]: x["chu"] for x in truoc}
        if doi is None:
            ok(c, False, r)
            continue
        if can == "cuoi":
            dung = len(doi) == 1 and X in next(iter(doi.values())) and int(next(iter(doi))) > 120
        elif isinstance(can, str):
            i = next(n for n, x in enumerate(truoc) if x["chu"].startswith(f"ĐIỀU {can[5:]}."))
            vung = {x["id"] for x in G._doan_cua(truoc, i)}
            dung = set(doi) <= vung and (len(doi) >= len(vung) - 1)
        else:
            dung = set(doi) == set(can) and all((doi[k] is None) if x is None else doi[k] and x in re.sub(r"\s+", " ", doi[k]) for k, x in can.items())
        ok(c, dung and not r["hong"], (r["hong"], doi))
        ok(f"{c}: ô khác trên cùng dòng còn nguyên", all(G._chu_nhan(o["nhan"]) in G._chu_nhan(doi[k]) for k in doi if doi[k] and r["op"][0]["l"] == "dien" for o in G.cac_o(ten[k])), doi)
    for c, can in HOI:
        r, doi, _ = chay("hdmb", c)
        ok(f"hỏi trước: {c}", doi is None and [next(iter(B.dung_toi(o))) for _, o in r.get("lua") or []] == can, r)
    r = chay("hdmb", HOI[0][0])[0]
    _, doi, _ = chay("hdmb", "chỉ vế bên B", r["lua"][0][1])
    ok("chỉ đổi vế bên B, vế bên A còn nguyên", doi == {"29": "1.1. Bên A đồng ý bán/chuyển nhượng và Bên B đồng ý mua bán bất động sản có thông tin như sau:"}, doi)
    for c, can in DANG:
        r, doi, _ = chay("hdmb", c)
        ok(c, doi == {} and r["op"][0]["ids"] == can, r)
    for c, thu in (("chuyển dòng địa chỉ bất động sản lên trên dòng tên dự án", ["34", "30", "31"]), ("đổi chỗ dòng thời hạn sử dụng và dòng nguồn gốc sử dụng", ["36", "38", "37", "39"])):
        v = dien.dung(phieu("hdmb"))[1]
        r = G.hieu(c, v)
        hong = G.ap(v, [G.lo_moi(c, r["op"])])
        ids = [x["id"] for x in v.dong()]
        ok(c, not hong and ids[ids.index(thu[0]):][:len(thu)] == thu, ids[25:45])
    for c in KHONG:
        r = T.doc(*(lambda t, v: (t, G.kd(t), v, G._Dong(v.dong())))(c, dien.dung(phieu("hdmb"))[1]))
        ok(f"không tự nhận vơ: {c}", r is None, r)


def kiem_muc():
    n = 0
    for g in json.loads((Q.Path(cau_hinh.__file__).parent / "du_lieu" / "ban_do_o.json").read_text(encoding="utf-8")):
        try:
            ds = dien.dung(phieu(g))[1].dong()
        except (KeyError, StopIteration, ValueError):
            continue
        for i, x in enumerate(ds):
            loai, so = G._nhan_dau(x["chu"])
            than = [y for y in G._doan_cua(ds, i)[1:] if not y["bang"]] if loai in ("N", "L") and not x["bang"] else []
            if not than or x["chu"].isupper():
                continue
            cha = next((G._nhan_dau(y["chu"]) for y in reversed(ds[:i]) if G._nhan_dau(y["chu"])[0] in ("D", "R") and not y["bang"]), None)
            duoi = f" {'điều' if cha[0] == 'D' else 'phần'} {cha[1]}" if cha and "." not in so else ""
            goi = "điểm" if loai == "L" else "mục"
            n += 1
            for c in (f"sửa {goi} {so}{duoi} thành {X} mới", f"sửa {'điểm' if loai == 'L' else 'câu'} {so}{duoi} thành {X} mới"):
                r, doi, _ = chay(g, c)
                if doi is None:
                    lua = [B.dung_toi(o) for _, o in r.get("lua") or []]
                    ok(f"{g}: {c}: hỏi hoặc báo, không tự sửa", r.get("hoi") or r.get("bao") or r.get("chua_ro") is not None, r)
                    ok(f"{g}: {c}: các lựa chọn không gom dòng con", not lua or len(lua[0]) == 1, lua)
                else:
                    ok(f"{g}: {c}: chỉ đụng một dòng", len(doi) == 1 and None not in doi.values() and not r["hong"], (x["id"], doi))
            r, doi, _ = chay(g, f"xóa {goi} {so}{duoi}")
            ok(f"{g}: xóa {goi} {so}{duoi}: hỏi trước", doi is None or None not in doi.values(), doi)
    print("mục có dòng con:", n)
    ok("đủ mục để thử", n >= 25, n)


def kiem_o(mau):
    n = m = tim_khong_ra = 0
    for g in mau:
        ds = dien.dung(phieu(g))[1].dong()
        for x in ds:
            for o in G.cac_o(x["chu"]):
                nhan = o["nhan"]
                if len(G._chu_nhan(nhan)) < 5 or G.REF.match(G.kd(f"dòng {nhan}")) or re.search(r"[\"“”]|\bthành\b", nhan) or re.search(r"\bbên\b", nhan.lower()):
                    continue
                c = f"sửa dòng {nhan} thành ZZZ 123"
                r, doi, _ = chay(g, c)
                if doi is None:
                    m += 1
                    tim_khong_ra += bool(r and r.get("chua_ro") is not None)
                    ok(f"{g}: {c}: hỏi đúng dòng", r and (x["id"] in {i for _, a in r.get("lua") or [] for i in B.dung_toi(a)} | set(r.get("chon") or []) or r.get("chua_ro") is not None), r)
                    continue
                n += 1
                cu = [G._chu_nhan(k["nhan"]) for k in G.cac_o(x["chu"])]
                ok(f"{g}: {c}", set(doi) == {x["id"]} and "ZZZ 123" in doi[x["id"]] and all(k in G._chu_nhan(doi[x["id"]]) for k in cu), (x["chu"][:100], doi))
    print("ô điền thẳng:", n, "| ô phải hỏi:", m, "| trong đó không tìm ra:", tim_khong_ra)


def kiem_lenh():
    dong = [{"id": "1", "chu": "Địa chỉ thường trú: ......"}, {"id": "2", "chu": "3. Các bên cam kết bảo mật."}, {"id": "3", "chu": "Điện thoại: ....."}]
    tot = [{"lenh": "dien_o", "dong": [1], "trich": ["Địa chỉ thường trú"], "cu": "Địa chỉ thường trú", "moi": "a"}, {"lenh": "xoa", "dong": [2, 3], "trich": ["cam kết bảo mật", "Điện thoại"]}, {"lenh": "chuyen", "dong": [1], "trich": ["Địa chỉ thường trú"], "toi": 3},
           {"lenh": "khong_ro", "dong": [], "moi": ""}, {"lenh": "thay_dong", "dong": [2], "trich": ["Các bên cam kết"], "moi": "x", "cu": ""}]
    for d in tot:
        ok(f"lệnh đúng khuôn thì nhận: {d['lenh']}", B.kiem(d, dong)[0], B.kiem(d, dong))
    xau = [None, "xoa", {"lenh": "format_o_cung"}, {"lenh": "xoa", "dong": [2]}, {"lenh": "xoa", "dong": ["2"], "trich": ["cam kết bảo mật"]}, {"lenh": "xoa", "dong": [True], "trich": ["Địa chỉ thường trú"]}, {"lenh": "xoa", "dong": [9], "trich": ["cam kết bảo mật"]}, {"lenh": "xoa", "dong": [1], "trich": ["cam kết bảo mật"]},
           {"lenh": "xoa", "dong": [2, 2], "trich": ["cam kết bảo mật", "cam kết bảo mật"]}, {"lenh": "xoa", "dong": [2, 3], "trich": ["cam kết bảo mật"]}, {"lenh": "xoa", "dong": [2], "trich": [""]}, {"lenh": "xoa", "dong": [2], "trich": ["cam kết bảo mật"], "moi": "thêm"}, {"lenh": "thay_dong", "dong": [2], "trich": ["cam kết bảo mật"], "moi": " "},
           {"lenh": "dien_o", "dong": [1, 3], "trich": ["Địa chỉ thường trú", "Điện thoại"], "cu": "Địa chỉ", "moi": "a"}, {"lenh": "dinh_dang", "dong": [2], "trich": ["cam kết bảo mật"], "kieu": "do"}, {"lenh": "chuyen", "dong": [2], "trich": ["cam kết bảo mật"], "toi": 2}]
    for d in xau:
        ok(f"lệnh sai khuôn thì bỏ: {d}", B.kiem(d, dong)[0] is None)
    ok("mọi ví dụ gửi model đều đúng khuôn", all(set(d) == {"lenh", *B.LENH[d["lenh"]]["can"]} for *_, d in B.VI_DU))


def kiem_chat():
    gui, TRA = [], [None]

    def goi(tl, tn, model=None, **k):
        gui.append("\n".join(x["content"] for x in tn))
        if TRA[0] is None:
            raise LoiModel("tắt model")
        return {"chu": json.dumps(TRA[0]), "json": TRA[0], "model": "gia"}
    with K.dung_thu():
        d = DieuPhoi(goi=goi, luu=True)
        g = lambda t: d.gui(t, "goi", "2026-12-24", giay_xem="hdmb")
        lay = lambda r: {x["id"]: x["chu"] for x in dien.dung(next(x for p in reversed(r["phan"]) for x in p["them"].get("phieu_soan") or []))[1].dong()}
        g("chọn căn HN-023")
        goc = lay(g("soạn hợp đồng mua bán"))
        khac = lambda r: {k for k in goc if lay(r).get(k) != goc[k]}
        n = len(gui)
        r = g("sửa trong điều 1 phần 1.1 là bên B đồng ý mua bán")
        ok("câu trong ảnh: hỏi ngắn hai kiểu, chưa sửa, không gọi model", not khac(r) and "cả hai bên" in r["tra_loi"] and "11 dòng" in r["tra_loi"] and "3." not in r["tra_loi"].split("Bạn nhắn")[0].replace("1.1.", "") and len(gui) == n, r["tra_loi"])
        r = g("1")
        ok("chọn 1: chỉ đổi vế bên B", khac(r) == {"29"} and "Bên A đồng ý bán/chuyển nhượng và Bên B đồng ý mua bán bất động sản" in lay(r)["29"], r["tra_loi"][:300])
        g("hoàn tác")
        r = g("sửa 1.1 thành hai bên mua bán căn nhà")
        ok("sửa 1.1: chỉ một dòng, báo các dòng dưới giữ nguyên", khac(r) == {"29"} and "11 dòng bên dưới" in r["tra_loi"], r["tra_loi"][:400])
        g("hoàn tác")
        r = g("xóa 1.1")
        ok("xóa 1.1: hỏi phần nào", not khac(r) and "Chỉ xóa câu 1.1" in r["tra_loi"], r["tra_loi"][:300])
        r = g("1")
        ok("xóa đúng câu 1.1, dòng con còn", khac(r) == {"29"} and "30" in lay(r), r["tra_loi"][:300])
        g("hoàn tác")
        r = g("sửa dòng điện thoại thành 0912345678")
        ok("hai bên đều có ô điện thoại: hỏi, có ghi bên nào", not khac(r) and "BÊN BÁN" in r["tra_loi"] and "BÊN MUA" in r["tra_loi"], r["tra_loi"])
        r = g("2")
        ok("chọn xong điền đúng bên mua, ô Email còn", khac(r) == {"24"} and "0912345678" in lay(r)["24"] and "Email" in lay(r)["24"], r["tra_loi"][:300])
        g("hoàn tác")
        r = g("sửa dòng điện thoại thành 0912345678")
        cho = next(x["cho_sua"] for x in H._PHIEN.values() if x.get("cho_sua") and x["cho_sua"]["tin"].endswith("0912345678"))
        cho["van"]["24"] = "chữ cũ khác"
        r = g("2")
        ok("dòng đã đổi từ lúc hỏi: không ghi đè", not khac(r) and "đã đổi từ lúc tôi hỏi" in r["tra_loi"], r["tra_loi"])
        TRA[0] = {"lenh": "xoa", "dong": [1], "trich": ["chữ không có thật"]}
        r = g("xóa cái chỗ nói về phong thủy")
        ok("model trích chữ không có trong giấy: không làm", not khac(r) and len(gui) > n, r["tra_loi"][:300])


PHAN = {"cau": kiem_cau, "muc": kiem_muc, "o": kiem_o, "lenh": kiem_lenh, "chat": kiem_chat}


def main(viec):
    cau_hinh.KHO_TAI_LIEU, dien.RA = Q.tam / "kho", Q.tam / "ra"
    cau_hinh.KHO_TAI_LIEU.mkdir()
    phan = next((x for x in viec if "/" in x), "1/1")
    viec, (i, n) = viec - {phan}, map(int, phan.split("/"))
    for k, f in PHAN.items():
        if not viec or k in viec:
            f(*([Q.MAU[i - 1::n]] if k == "o" else []))
    print(f"{Q.SO[0] - len(Q.HONG)}/{Q.SO[0]} đạt")
    raise SystemExit(bool(Q.HONG))


if __name__ == "__main__":
    main(set(sys.argv[1:]))
