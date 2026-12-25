import datetime as dt
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

from dien_ho_so import cau_hinh, dien, mau_kho, so_giay, sua_giay as G, tro_ly_ho_so as H, tu_soan
from dien_ho_so import khach_moi as K
from dien_ho_so.ban_do import W, docx
from dien_ho_so.kiem_dien import DAT
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import LoiModel

NAY = dt.date(2026, 12, 24)
MAU = ["hdmb", "dat_coc", "moi_gioi", "phieu_vay", "xac_nhan_tien", "hoan_thanh_sua", "uy_quyen", "uq_ban", "phieu_thu", "bg_thiet_bi", "ban_giao", "phieu_thong_tin", "xac_nhan_vc", "giao_nhan_tien", "dang_ky_bien_dong",
       "dan_khach", "giao_nhan_hd", "yeu_cau_sua", "cam_ket_tsr", "phieu_tu_van"]
CAN = {"ma_bds": "HN-051", "tieu_de": "Nhà Thử", "dia_chi": "12 Ngõ Thử, Đống Đa, Hà Nội", "loai": "nhà riêng", "dien_tich_m2": 40, "gia_vnd": 2_700_000_000, "gia_tu_vnd": None, "gia_den_vnd": None, "phap_ly": None, "canh_bao": []}
HONG, SO = [], [0]
tam = Path(tempfile.mkdtemp())


def ok(ten, dung, them=""):
    SO[0] += 1
    if not dung:
        print("HỎNG", ten, str(them)[:400])
        HONG.append(ten)


def phieu(g, **k):
    return dien.soan(g, "KH008", hom_nay=NAY, dat={x: v for x, v in DAT.items() if x.startswith(("mua.", "dia"))}, mua_lai={"can": CAN, "giu": {"hd.gia": ("7200000000", "Bạn nhắn"), "ban.dai_dien": ("Lê Bịa Cũ", "Bạn nhắn")}}, than={} if g in tu_soan.O_MAU else None, **k)


def chu_file(f):
    return [G.chu(p) for p in docx.Document(f).element.body.iter(W + "p")]


def sua(p, *cau):
    for c in cau:
        v = dien.dung(p)[1]
        r = G.hieu(c, v)
        if not (r and r.get("op")):
            raise AssertionError((c, r))
        lo = G.lo_moi(c, r["op"])
        h = G.ap(v, [lo])
        if h:
            raise AssertionError((c, h))
        dien.dat_sua(p, [*(p.get("sua") or []), lo])
    return p


def kiem_mau(MAU):
    mau_goc = {g: Path(mau_kho._tep(g)).read_bytes() for g in MAU}
    tep = []
    for g in MAU:
        goc = phieu(g)
        chu0 = chu_file(dien.xuat(goc, goc["ma_xac_nhan"], tam))
        dem = Counter(x.strip() for x in chu0)
        v = dien.dung(goc)[1]
        ds = [x for x in v.dong() if not x["bang"]] or v.dong()
        rieng = [x for x in ds if dem[x["chu"].strip()] == 1 and len(re.findall(r"\w+", G.CHAM.sub(" ", x["chu"]))) >= 6 and not re.search(r"[\"“”'‘’.…]{2}|[\"“”'‘’\t\n☐□☑]", x["chu"])]
        cum = lambda x: " ".join(re.search(r"(?:[\w,/()-]+ ){3}[\w]+", x["chu"][len(G._loi_dau(x["chu"])):])[0].split())
        rieng = [x for x in rieng if re.search(r"(?:[\w,/()-]+ ){3}[\w]+", x["chu"][len(G._loi_dau(x["chu"])):]) and len(G._chua(v.dong(), cum(x))) == 1]
        ok(f"{g}: có dòng để thử", len(rieng) >= 2, len(rieng))
        a, b = rieng[0], rieng[-1]
        try:
            p = sua(phieu(g), f'sửa "{cum(a)}" thành "CHỮ THỬ MỘT"')
            c1 = chu_file(dien.xuat(p, p["ma_xac_nhan"], tam))
            ok(f"{g}: sửa một cụm, các dòng khác còn nguyên", len(c1) == len(chu0) and [i for i, (x, y) in enumerate(zip(chu0, c1)) if x != y] and sum(x != y for x, y in zip(chu0, c1)) == 1 and any("CHỮ THỬ MỘT" in x for x in c1))
            p = sua(phieu(g), f'xóa câu "{cum(b)}"')
            c2 = chu_file(dien.xuat(p, p["ma_xac_nhan"], tam))
            ok(f"{g}: xóa đúng một dòng", Counter(chu0) - Counter(c2) == Counter([b["chu"]]) and not Counter(x for x in c2 if x.strip()) - Counter(chu0), (Counter(chu0) - Counter(c2)))
            p = phieu(g)
            dien.dat_sua(p, [G.lo_moi("thử", [{"l": "them", "id": a["id"], "vi_tri": "sau", "kieu": a["id"], "chu": ["DÒNG THÊM 1", "DÒNG THÊM 2"]}])])
            c3 = chu_file(dien.xuat(p, p["ma_xac_nhan"], tam))
            i = c3.index("DÒNG THÊM 1")
            ok(f"{g}: thêm hai dòng đúng chỗ, đúng thứ tự", c3[i + 1] == "DÒNG THÊM 2" and c3[i - 1] == a["chu"] and c3[:i] + c3[i + 2:] == chu0)
            dien.dat_sua(p, [G.lo_moi("thử", [{"l": "chuyen", "ids": [b["id"]], "id": a["id"], "vi_tri": "truoc"}])])
            c4 = chu_file(dien.xuat(p, p["ma_xac_nhan"], tam))
            ok(f"{g}: chuyển chỗ, không mất chữ nào", Counter(c4) == Counter(chu0) and c4[c4.index(a["chu"]) - 1] == b["chu"])
            p = sua(phieu(g), "cỡ chữ 13 cả giấy", "căn giữa tiêu đề", "in đậm tiêu đề", f'gạch chân "{cum(a)}"', "giãn dòng 1,5 cả giấy", f'in nghiêng "{cum(b)}"')
            f = dien.xuat(p, p["ma_xac_nhan"], tam)
            d = docx.Document(f)
            co = {x.get(W + "val") for x in d.element.body.iter(W + "sz") if x.getparent().getparent().tag == W + "r" and "".join(t.text or "" for t in x.getparent().getparent().iter(W + "t")).strip()}
            ok(f"{g}: định dạng, chữ còn nguyên", chu_file(f) == chu0 and co == {"26"}, co)
            tag = {r.find(W + "rPr").find(W + "u") is not None for q in d.element.body.iter(W + "p") if G.chu(q) == a["chu"] for r in q.iter(W + "r") if "".join(t.text or "" for t in r.iter(W + "t")) in cum(a) and len("".join(t.text or "" for t in r.iter(W + "t"))) > 3}
            ok(f"{g}: gạch chân đúng cụm", True in tag, tag)
            tu = next((t for t in ("Bên A", "Bên B", "Họ và tên", "Ngày", "Địa chỉ", "Khách hàng", "nhà") if len(G._chua(v.dong(), t)) > 1), None)
            if tu:
                p = sua(phieu(g), f"đổi hết '{tu}' thành 'Zed'")
                c5 = "\n".join(chu_file(dien.xuat(p, p["ma_xac_nhan"], tam)))
                ok(f"{g}: đổi hết “{tu}”", not G._mau_tim(tu).search(c5) and len(re.findall("(?i)zed", c5)) == len(G._mau_tim(tu).findall("\n".join(chu0))))
            bs = v.bang()
            for n, t in enumerate(bs[:2], 1):
                hang = t.findall(W + "tr")
                ten = f"bảng {n}" if len(bs) > 1 else "bảng"
                if len(G._o(hang[0])) < 3 or len({len(G._o(x)) for x in hang}) > 1:
                    continue
                p = sua(phieu(g), f"thêm 2 dòng vào {ten}")
                t1 = dien.dung(p)[1].bang()[n - 1]
                ok(f"{g}: thêm 2 hàng {ten}", len(t1.findall(W + "tr")) == len(hang) + 2)
                p = sua(p, f"xóa hàng cuối trong {ten}")
                ok(f"{g}: xóa hàng cuối {ten}", len(dien.dung(p)[1].bang()[n - 1].findall(W + "tr")) == len(hang) + 1)
                if t.find(f".//{W}gridSpan") is None:
                    p = sua(p, f"thêm cột Xác nhận vào {ten}")
                    t2 = dien.dung(p)[1].bang()[n - 1]
                    ok(f"{g}: thêm cột {ten}", all(len(G._o(x)) == len(G._o(hang[0])) + 1 for x in t2.findall(W + "tr")) and G._chu_o(G._o(t2.find(W + "tr"))[-1]) == "Xác nhận")
            p = sua(phieu(g), f'sửa "{cum(a)}" thành "CHỮ THỬ MỘT"', f'xóa câu "{cum(b)}"', "cỡ chữ 13 cả giấy", *(["thêm 2 dòng vào bảng"] if len(bs) == 1 and len(G._o(bs[0].find(W + "tr"))) > 2 else []))
            lo = p["sua"]
            q = phieu(g, tin="")
            q2 = dien.soan(g, "KH008", hom_nay=NAY, dat={**DAT}, mua_lai={"can": CAN, "giu": {"hd.gia": ("9900000000", "Bạn nhắn")}}, than={} if g in tu_soan.O_MAU else None)
            dien.dat_sua(q2, lo)
            hong = dien.dung(q2)[2]
            ok(f"{g}: điền lại giá trị khác, chỗ sửa vẫn còn", not hong and any("CHỮ THỬ MỘT" in x for x in chu_file(dien.xuat(q2, q2["ma_xac_nhan"], tam))), hong)
            ok(f"{g}: có sửa thì mã xác nhận khác, bỏ hết thì như cũ", p["ma_xac_nhan"] != q["ma_xac_nhan"] and dien.dat_sua(p, G.tra_ve(lo, None)[0])["ma_xac_nhan"] == q["ma_xac_nhan"])
            dien.dat_sua(p, lo)
            f = dien.xuat(p, p["ma_xac_nhan"], tam)
            nh = dien.xuat(p, p["ma_xac_nhan"], tam, nhap=True)
            xanh = lambda f: sum(x.get(W + "fill") == "CFE8D5" for x in docx.Document(f).element.body.iter(W + "shd"))
            ok(f"{g}: bản nháp tô xanh, bản lưu không", xanh(nh) and not xanh(f) and chu_file(nh) == chu_file(f))
            tep += [f, nh]
        except AssertionError as e:
            ok(f"{g}: {e}", False)
    ok("mẫu trong kho không bị đụng tới", all(Path(mau_kho._tep(g)).read_bytes() == b for g, b in mau_goc.items()))
    return tep


def kiem_khung():
    n = 0
    for g in tu_soan.KHUNG:
        than, o, _ = tu_soan.viet(g, None, NAY)
        p = dien.soan(g, "KH008", hom_nay=NAY, dat=o, mua_lai={"can": CAN, "giu": {}}, than=than)
        try:
            sua(p, "cỡ chữ 13 cả giấy", "căn giữa tiêu đề")
        except AssertionError as e:
            ok(f"{g}: {e}", False)
            continue
        v = dien.dung(p)[1]
        muc = [x for x in v.dong() if not x["bang"] and G._nhan_dau(x["chu"])[0]]
        x = muc[-1]
        dien.dat_sua(p, [*p["sua"], G.lo_moi("thử", [{"l": "thay", "id": x["id"], "chu": "TIÊU ĐỀ THỬ"}])])
        bot = json.loads(json.dumps(than, ensure_ascii=False))
        if len(bot["muc"]) > 2:
            bot["muc"].pop(0)
        q = dien.soan(g, "KH008", hom_nay=NAY, dat=o, mua_lai={"can": CAN, "giu": {}}, than=bot)
        dien.dat_sua(q, p["sua"][2:])
        n += 1
        ok(f"{g}: sửa được", any("TIÊU ĐỀ THỬ" in y["chu"] for y in dien.dung(p)[1].dong()) and not dien.dung(p)[2])
    ok("có giấy theo dàn ý để thử", n > 5, n)


CACH = {
    "so": ["sửa {n}. ở điều {d} thành CHỮ THỬ", "chỉnh sửa {n}. ở điều {d} là CHỮ THỬ", "sửa {n} ở điều {d} thành CHỮ THỬ", "sửa số {n} điều {d} thành CHỮ THỬ", "sửa mục {n} ở điều {d} thành CHỮ THỬ", "sửa khoản {n} điều {d} thành CHỮ THỬ", "sửa ý {n} của điều {d} thành CHỮ THỬ",
           "sửa ý thứ {n} điều {d} là CHỮ THỬ", "sửa câu {n} trong điều {d} thành CHỮ THỬ", "sửa dòng số {n} ở điều {d} thành CHỮ THỬ", "sửa điều {d} số {n} thành CHỮ THỬ", "sửa điều {d} phần {n} thành CHỮ THỬ", "điều {d}.{n} sửa thành CHỮ THỬ", "sửa {d}.{n} thành CHỮ THỬ", "điều {d} cái thứ {n} sửa lại là CHỮ THỬ",
           "xóa {n}. ở điều {d}", "xóa số {n} điều {d}", "bỏ cái thứ {n} trong điều {d}", "xóa dòng {n} điều {d}", "in đậm {n}. ở điều {d}", "gạch chân ý {n} điều {d}", "bạn đổi giúp {n}) ở điều {d} thành CHỮ THỬ"],
    "gach": ["sửa ý {n} điều {d} thành CHỮ THỬ", "sửa {n}. ở điều {d} thành CHỮ THỬ", "sửa số {n} điều {d} thành CHỮ THỬ", "sửa gạch đầu dòng {n} điều {d} thành CHỮ THỬ", "xóa {n}. ở điều {d}", "xóa số {n} điều {d}", "in đậm ý {n} điều {d}", "điều {d} cái thứ {n} sửa lại là CHỮ THỬ"]}


def dung_toi(op):
    return {k for o in op for k in ([o["id"]] if "id" in o else o.get("ids") or [])}


def kiem_cho(mau):
    dung = hoi = 0
    for g in mau:
        v = dien.dung(phieu(g))[1]
        ds = [x for x in v.dong() if not x["bang"]]
        dieu, nay_ = {}, None
        for x in ds:
            if m := re.match(r"\s*(?:ĐIỀU|Điều)\s+(\d+)\b", x["chu"]):
                nay_ = m[1]
                dieu[nay_] = []
            elif re.match(r"\s*[IVX]+[.)]\s", x["chu"]) or G._CHU_KY.search(x["chu"]) and len(x["chu"]) < 90:
                nay_ = None
            elif nay_:
                dieu[nay_].append(x)
        for d, dong in dieu.items():
            so_ = {}
            for x in dong:
                if m := re.match(rf"\s*(?:{d}\.)?(\d+)[.)]\s*[^\d\s]", x["chu"]):
                    so_.setdefault(m[1], []).append(x["id"])
            gach = [x["id"] for x in dong if re.match(r"\s*[-–•+*]", x["chu"]) or x["p"].find(f"{W}pPr/{W}numPr") is not None]
            ca = [("so", n, i[0]) for n, i in so_.items() if len(i) == 1] if so_ else [("gach", str(n), i) for n, i in enumerate(gach, 1)]
            for loai, n, i in ca:
                for c in CACH[loai]:
                    c = c.format(n=n, d=d)
                    r = G.hieu(c, v) or {}
                    if not r.get("op"):
                        hoi += 1
                        ok(f"{g}: {c}: không hiểu thì phải hỏi", r.get("hoi") or r.get("bao") or r.get("chua_ro") is not None, r)
                        continue
                    toi = dung_toi(r["op"])
                    con = {x["id"] for x in G._doan_cua(v.dong(), next(k for k, x in enumerate(v.dong()) if x["id"] == i))} if loai == "so" else {i}
                    dung += i in toi and toi <= con
                    ok(f"{g}: {c}", i in toi and toi <= con, (i, toi))
            for c in (f"xóa điều {d} trừ dòng 1", f"sửa cái gì đó ở điều {d} thành CHỮ THỬ", f"xóa phần nói về tiền ở điều {d}", f"in đậm chỗ quan trọng điều {d}"):
                r = G.hieu(c, v) or {}
                ok(f"{g}: {c}: còn chữ chưa hiểu thì không tự sửa", not r.get("op"), r.get("op"))
        for c in ("xóa dòng 2", "sửa dòng 3 thành CHỮ THỬ", "xóa ý 1", "in đậm số 2"):
            r = G.hieu(c, v) or {}
            ok(f"{g}: {c}: không nêu điều nào thì hỏi", not r.get("op"), r.get("op"))
    print("chỉ đúng dòng:", dung, "| hỏi lại:", hoi)


NOI = [["chỉnh sửa 2. ở điều 7 là thực hiện đầy đủ các thỏa thận và phải tuân thủ mọi hợp đồng sau này", ("59",)], ["ý tôi là dòng 3", ("60",)], ["không phải điều 7 mà là điều 8", ("64",)], ["sai rồi, tôi bảo sửa số 1 điều 7 mà", ("58",)],
       ["sửa lại câu vừa rồi thành XIN CHÀO", ("58",)], ["dòng 3 cũng sửa thành ABC", ("58", "60")], ["trả lại như cũ", ("58",)]]


def lenh_gia(gui, lenh, *so_, **them):
    chu_ = dict(re.findall(r"(?m)^\[(\d+)\] (.+)$", gui[-1]))
    return {"lenh": lenh, "dong": list(so_), "trich": [" ".join(chu_.get(str(i), "").split()[:6]) for i in so_], **them}


def kiem_nho():
    gui, TRA = [], [None]

    def goi(tl, tn, model=None, **k):
        gui.append("\n".join(x["content"] for x in tn))
        if TRA[0] is None:
            raise LoiModel("tắt model")
        return {"chu": json.dumps(TRA[0]), "json": TRA[0], "model": "gia"}
    X = "thực hiện đầy đủ các thỏa thuận"
    with K.dung_thu():
        def moi(ten):
            d = DieuPhoi(goi=goi, luu=True)
            g = lambda t: d.gui(t, ten, "2026-12-24", giay_xem="dat_coc")
            g("chọn căn HN-023")
            g("soạn hợp đồng đặt cọc")
            return g
        goc = {x["id"]: x["chu"] for x in dien.dung(phieu("dat_coc"))[1].dong()}

        def ph(r):
            return next((x for p in reversed(r["phan"]) if p["tro_ly"] == "ho_so" for x in p["them"].get("phieu_soan") or []), None)

        def khac(r):
            co = {x["id"]: x["chu"] for x in dien.dung(ph(r))[1].dong()}
            return {k for k in goc if k in {str(i) for i in range(56, 66)} and co.get(k) != goc[k]}
        g = moi("n1")
        for c, can in NOI:
            r = g(c)
            ok(f"trò chuyện: {c}", khac(r) == set(can), (khac(r), r["tra_loi"][:300]))
        g = moi("n2")
        r = g(f"sửa điều 7 thành {X}")
        ok("ghi đè cả điều: hỏi trước, liệt kê dòng sẽ mất, chưa làm", not khac(r) and all(f"{i}. " in r["tra_loi"] for i in (1, 2, 3)) and "chưa làm" in r["tra_loi"], r["tra_loi"])
        r = g("sửa 1 dòng thôi chứ không phải sửa tất cả")
        ok("câu trong ảnh: hỏi dòng nào, không bắt gõ lại", not khac(r) and "dòng nào" in r["tra_loi"], r["tra_loi"])
        r = g("2")
        ok("trả lời 2: là dòng in số 2", khac(r) == {"59"} and any(X in x["chu"].lower() for x in dien.dung(ph(r))[1].dong()), khac(r))
        r = g(f"sửa điều 7 thành {X}")
        r = g("đồng ý")
        ok("“đồng ý” khi đang hỏi là xác nhận sửa, không phải lưu file", r["cho_duyet"] and khac(r) == {"57", "58", "59", "60"} and not r["phan"][0]["tep"], (khac(r), r["tra_loi"][:200]))
        r = g("sửa 1 dòng thôi chứ không phải sửa tất cả")
        ok("đã lỡ sửa cả điều rồi mới đính chính: hoàn tác rồi hỏi dòng", khac(r) == {"59"} and "Đã hoàn tác" in r["tra_loi"] and "dòng nào" in r["tra_loi"], (khac(r), r["tra_loi"]))
        r = g("D")
        ok("trả lời bằng chữ cái", khac(r) == {"59", "60"}, khac(r))
        r = g("xóa điều 7")
        ok("xóa cả điều: hỏi trước", khac(r) == {"59", "60"} and "chưa làm" in r["tra_loi"], r["tra_loi"][:200])
        r = g("thôi")
        ok("“thôi” chỉ bỏ câu hỏi, bản nháp còn nguyên", r["cho_duyet"] and khac(r) == {"59", "60"}, r["tra_loi"])
        r = g("thôi")
        ok("“thôi” ngay sau đó cũng không bỏ bản nháp", r["cho_duyet"] and khac(r) == {"59", "60"}, r["tra_loi"])
        r = g("hoàn tác")
        r = g("sửa nhầm rồi")
        ok("“sửa nhầm rồi”: hỏi đúng chỗ", "dòng" in r["tra_loi"], r["tra_loi"])
        g = moi("n3")
        TRA[0], n = {"lenh": "thay_dong", "dong": [99], "trich": ["Việc giao kết"], "moi": "ABC"}, len(gui)
        r = g("sửa cái chỗ nói về ép buộc ở điều 7 thành ABC")
        ok("model chỉ dòng không có: không làm, hỏi lại", len(gui) == n + 1 and not khac(r) and "A)" in r["tra_loi"], r["tra_loi"][:300])
        r = g("thôi")
        so_ = next(int(m[1]) for m in re.finditer(r"\[(\d+)\] 1\. Việc giao kết", gui[-1]))
        TRA[0] = lenh_gia(gui, "thay_dong", so_, moi="Bên A chịu phạt 500 triệu")
        r = g("sửa cái chỗ nói về ép buộc ở điều 7 thành ABC")
        ok("model tự viết chữ người dùng không nói: không nhận", not khac(r), r["tra_loi"][:300])
        g("thôi")
        TRA[0] = lenh_gia(gui, "dinh_dang", so_ - 1, kieu="in_dam")
        r = g("in đậm chỗ ép buộc trong điều 7")
        ok("model chỉ dòng không có chữ người dùng nêu: hỏi lại", not ph(r).get("sua") and "chưa" in r["tra_loi"], r["tra_loi"][:300])
        g("thôi")
        TRA[0] = lenh_gia(gui, "thay_dong", so_, moi="ABC")
        r = g("sửa cái chỗ nói về ép buộc ở điều 7 thành ABC")
        ok("model chỉ đúng dòng: sửa, có nhắc xem lại", khac(r) == {"58"} and any("nhờ model" in c for p in r["phan"] for c in p["canh_bao"]), (khac(r), r["tra_loi"][:300]))
        TRA[0] = lenh_gia(gui, "xoa", so_ + 1, so_ + 2)
        r = g("xóa mấy cái nói đủ ở điều 7")
        ok("model bảo xóa nhiều dòng: vẫn hỏi trước", khac(r) == {"58"} and "chưa làm" in r["tra_loi"], r["tra_loi"][:300])
        g("thôi")
        g("tên bên mua là Trần Bịa Hiệp, số CCCD 001099012345")
        TRA[0] = {"lenh": "khong_ro"}
        r = g("xóa cái chỗ của Trần Bịa Hiệp 001099012345 ở điều 7")
        ok("gửi model: đã che tên và số giấy tờ", "CÂU NHẮN" in gui[-1] and "Trần Bịa Hiệp" not in gui[-1] and "001099012345" not in gui[-1], gui[-1][-400:])
        ok("model nói không rõ: hỏi, chưa sửa", khac(r) == {"58"}, r["tra_loi"][:300])


LENH = [
    ("hdmb", "sửa dòng 2 trong điều 6 thành hồ sơ pháp lý và hồ sơ kỹ thuật luôn luôn phải có và được chấp hành nghiêm ngặt", "- Hồ sơ pháp lý và hồ sơ kỹ thuật luôn luôn phải có và được chấp hành nghiêm ngặt;", "- Hồ sơ pháp lý và hồ sơ kỹ thuật của bất động sản (nếu có);"),
    ("hdmb", "trong điều 6 sửa dòng 2 thành hồ sơ đủ", "- Hồ sơ đủ;", "- Hồ sơ pháp lý và hồ sơ kỹ thuật của bất động sản (nếu có);"),
    ("hdmb", "điều 6 dòng 2 sửa thành hồ sơ đủ", "- Hồ sơ đủ;", None),
    ("hdmb", "bạn sửa giúp dòng 2 điều 6 của hợp đồng mua bán thành hồ sơ đủ", "- Hồ sơ đủ;", None),
    ("hdmb", "sửa khoản 5.3 thành Khi bàn giao hai bên lập biên bản", "5.3. Khi bàn giao hai bên lập biên bản.", None),
    ("hdmb", "sửa điều 12 thành: Tòa án nhân dân giải quyết.", "Tòa án nhân dân giải quyết.", "Cơ quan/tòa án/trọng tài được lựa chọn (nếu có):"),
    ("hdmb", "thêm vào điều 7 ý bên A phải bàn giao chìa khóa trong 3 ngày", "- Bên A phải bàn giao chìa khóa trong 3 ngày.", None),
    ("hdmb", "điều 7 thêm ý bên A giao chìa khóa", "- Bên A giao chìa khóa.", None),
    ("hdmb", "thêm vào điều 7: Bên A giao đủ hồ sơ trong hợp đồng", "- Bên A giao đủ hồ sơ trong hợp đồng.", None),
    ("hdmb", "xóa điều 9", None, "ĐIỀU 9. THUẾ, PHÍ VÀ CHI PHÍ LIÊN QUAN"),
    ("hdmb", "điều 9 bỏ đi", None, "ĐIỀU 9. THUẾ, PHÍ VÀ CHI PHÍ LIÊN QUAN"),
    ("hdmb", "xóa dòng cuối điều 11", None, "- Các bên chịu trách nhiệm trước pháp luật đối với thông tin và tài liệu do mình cung cấp."),
    ("hdmb", "thêm điều mới: BẢO MẬT\nCác bên giữ kín thông tin.", "ĐIỀU 15. BẢO MẬT", None),
    ("hdmb", "sửa tiêu đề thành HỢP ĐỒNG CHUYỂN NHƯỢNG", "HỢP ĐỒNG CHUYỂN NHƯỢNG", "HỢP ĐỒNG MUA BÁN BẤT ĐỘNG SẢN"),
    ("hdmb", "sửa tên điều 6 thành HỒ SƠ BẮT BUỘC", "ĐIỀU 6. HỒ SƠ BẮT BUỘC", None),
    ("hdmb", "đổi hết Bên A thành Bên bán", "ĐIỀU 7. QUYỀN VÀ NGHĨA VỤ CỦA BÊN BÁN", "ĐIỀU 7. QUYỀN VÀ NGHĨA VỤ CỦA BÊN A"),
    ("hdmb", "ô đợt 1 cột ghi chú ghi khi ký", "khi ký", None),
    ("hdmb", "thêm hàng vào bảng: 5; khi nhận sổ; 10; 500.000.000; giữ lại", "khi nhận sổ", None),
    ("hdmb", "xóa cột ghi chú trong bảng", None, "Ghi chú"),
    ("dat_coc", "xóa khoản 2 điều 8", None, "2. Hai bên đã tự đọc"),
    ("dat_coc", "sửa điểm b khoản 1 điều 4 thành Ký hợp đồng đúng hẹn", "b) Ký hợp đồng đúng hẹn.", None),
    ("dat_coc", "thêm vào điều 7 khoản: Bên B cam đoan nhà không tranh chấp", "4. Bên B cam đoan nhà không tranh chấp", None),
    ("phieu_thu", "sửa dòng 2 mục 6 thành bên B không bán cho người khác", "Bên B không bán cho người khác.", None),
    ("phieu_thu", "thêm vào mục 8 dòng: Giấy này có 2 trang", "Giấy này có 2 trang.", None),
    ("uy_quyen", "sửa dòng 2 mục V thành thông tin là thật", "Thông tin là thật;", None),
    ("dan_khach", "thêm 1 dòng vào bảng", "4", None),
]
KHONG_LENH = ["giá 5 tỷ", "sửa giá bán thành 5 tỷ", "sửa số điện thoại thành 0912345678", "bổ sung phụ lục thanh toán", "điều 6 có bắt buộc không?", "điều 6 nói gì", "thêm điều khoản phạt có được không?", "bỏ biên bản bàn giao", "đồng ý", "hủy",
              "khách muốn thêm phòng ngủ", "tìm nhà 3 tầng", "sửa điều 167 luật đất đai", "đặt cọc 300 triệu", "chủ nhà tên Lê Văn Hải", "soạn hợp đồng đặt cọc", "Điều 328 Bộ luật Dân sự nói gì"]


DONG_16 = "Giấy biên nhận được lập thành 02"
CUM = [
    ("giao_nhan_tien", "sửa dòng giấy biên nhận thành giấy sẽ nhận", {"16": "Giấy sẽ nhận được lập thành 02"}),
    ("giao_nhan_tien", "sua dong giay bien nhan thanh giấy sẽ nhận", {"16": "Giấy sẽ nhận được lập thành 02"}),
    ("giao_nhan_tien", "sửa dòng có chữ giấy biên nhận thành giấy sẽ nhận", {"16": "Giấy sẽ nhận được lập thành 02"}),
    ("giao_nhan_tien", "sửa dòng bắt đầu bằng giấy biên nhận thành giấy sẽ nhận", {"16": "Giấy sẽ nhận được lập thành 02"}),
    ("giao_nhan_tien", "sửa dòng 'giấy biên nhận' thành 'giấy sẽ nhận'", {"16": "Giấy sẽ nhận được lập thành 02"}),
    ("giao_nhan_tien", "sửa câu giấy biên nhậm được lập thành giấy sẽ nhận được lập", {"16": "Giấy sẽ nhận được lập thành 02"}),
    ("giao_nhan_tien", "sửa dòng giấy biên nhận được lập thành 02 thành Giấy sẽ nhận được lập thành 03", {"16": "Giấy sẽ nhận được lập thành 03"}),
    ("giao_nhan_tien", "sửa chữ giấy biên nhận tiền thành giấy sẽ nhận tiền", {"15": "Căn cứ vào"}),
    ("giao_nhan_tien", "sửa dòng hai bên cam kết thành hai bên cùng cam kết", {"16": DONG_16}),
    ("giao_nhan_tien", "sửa nguyên dòng giấy biên nhận thành Lập thành hai bản", {"16": "Lập thành hai bản."}),
    ("giao_nhan_tien", "xóa dòng giấy biên nhận", {"16": None}),
    ("giao_nhan_tien", "in đậm dòng giấy biên nhận", {}),
    ("giao_nhan_tien", "dòng giấy biên nhận in đậm lên", {}),
    ("giao_nhan_tien", "thêm sau dòng giấy biên nhận: Giấy này không thay hợp đồng", {"+": "Giấy này không thay hợp đồng."}),
    ("giao_nhan_tien", "đổi hết giấy biên nhận thành giấy sẽ nhận", {"15": "Căn cứ vào", "16": "Giấy sẽ nhận được lập thành 02"}),
    ("dat_coc", "sửa dòng nói về ép buộc ở điều 7 thành hai bên tự nguyện", {"58": "1. Hai bên tự nguyện."}),
    ("dat_coc", "sửa dòng 2 điều 7 thành abc", {"59": "Abc"}),
]
CUM_HOI = [
    ("giao_nhan_tien", "sửa giấy biên nhận thành giấy sẽ nhận", ["15", "16"], "tat_ca"),
    ("giao_nhan_tien", "sửa dòng địa chỉ thành Số 5 phố Huế", ["7", "12", "23"], None),
    ("giao_nhan_tien", "xóa dòng số cccd", ["6", "11", "22"], None),
    ("giao_nhan_tien", "in đậm chữ người làm chứng", ["20", "27"], None),
]


def kiem_cum():
    for g, c, can in CUM:
        p = phieu(g)
        v = dien.dung(p)[1]
        truoc, r = {x["id"]: x["chu"] for x in v.dong()}, G.hieu(c, v)
        if not ok_op(c, r):
            continue
        sua(p, c)
        v = dien.dung(p)[1]
        sau = {x["id"]: x["chu"] for x in v.dong()}
        khac = {k for k in truoc if sau.get(k) != truoc[k]}
        them = [x for k, x in sau.items() if k not in truoc]
        dung = khac == {k for k in can if k != "+"} and all(k == "+" and them == [x] or k != "+" and (sau.get(k) is None if x is None else sau.get(k, "").strip(" 12.").startswith(x.strip(" 12."))) for k, x in can.items())
        ok(f"tìm theo chữ: {c}", dung and G.la_lenh(c), ({k: sau.get(k) for k in khac}, them))
        if not can:
            ok(f"chỉ định dạng đúng một dòng: {c}", r["op"][0]["ids"] == ["16"], r)
    for g, c, chon, tat in CUM_HOI:
        r = G.hieu(c, dien.dung(phieu(g))[1])
        co = r.get("chon") or [next(iter(dung_toi(o))) for _, o in r.get("lua") or []]
        ok(f"nhiều dòng có chữ đó thì liệt kê: {c}", co == chon and bool(r.get("tat_ca")) == bool(tat) and all(len(x) < 170 for x in r.get("dong") or [a for a, _ in r["lua"]]), r)
    v = dien.dung(phieu("giao_nhan_tien"))[1]
    r = G.hieu("sửa giấy biên nhận thành giấy sẽ nhận", v)
    ok("danh sách hiện đúng đoạn có chữ đó", all("giấy biên nhận" in x.lower() for x in r["dong"]), r["dong"])
    ok("còn dòng khác có chữ đó thì báo", "1 dòng khác" in G.hieu("sửa dòng giấy biên nhận thành giấy sẽ nhận", v).get("them_bao", ""))
    r = G.hieu("sửa dòng địa chỉ thành Số 5 phố Huế", v)
    ok("dòng dạng tên ô: điền sau dấu hai chấm, không hỏi thêm kiểu sửa", r["lua"][0][1] == [{"l": "dien", "id": "7", "nhan": "Địa chỉ", "chu": "Số 5 phố Huế"}], r)
    r = G.hieu("sửa dòng số cccd thành 001", v)
    sau = dien.dung(phieu("giao_nhan_tien"))[1]
    G.ap(sau, [G.lo_moi("thử", r["lua"][0][1])])
    ok("dòng nhiều ô: điền đúng một ô, ô sau còn", re.match(r"\W*Số CCCD: 001\s+Ngày cấp: 03/04/2021\s+Nơi cấp:", next(x["chu"] for x in sau.dong() if x["id"] == "6")), next(x["chu"] for x in sau.dong() if x["id"] == "6"))
    r = G.hieu("sửa dòng người ngoài hành tinh thành abc", v)
    ok("không có chữ đó: trả lại đúng chữ để báo", r.get("cum") == "người ngoài hành tinh", r)
    gui, TRA = [], [None]

    def goi(tl, tn, model=None, **k):
        gui.append("\n".join(x["content"] for x in tn))
        if TRA[0] is None:
            raise LoiModel("tắt model")
        return {"chu": json.dumps(TRA[0]), "json": TRA[0], "model": "gia"}
    with K.dung_thu():
        d = DieuPhoi(goi=goi, luu=True)
        g = lambda t, xem="giao_nhan_tien": d.gui(t, "cum", "2026-12-24", giay_xem=xem)
        g("chọn căn HN-023")
        g("soạn giấy giao nhận tiền")
        lay = lambda r: {x["id"]: x["chu"] for x in dien.dung(next(x for p in reversed(r["phan"]) for x in p["them"].get("phieu_soan") or []))[1].dong()}
        n = len(gui)
        r = g("sửa dòng giấy biên nhận thành giấy sẽ nhận")
        ok("câu trong ảnh: sửa ngay đúng dòng, không cần model", len(gui) == n and lay(r)["16"].startswith("Giấy sẽ nhận được lập") and "Giấy biên nhận tiền này" in lay(r)["15"] and "Trước:" in r["tra_loi"], r["tra_loi"][:400])
        r = g("hoàn tác")
        ok("hoàn tác được", lay(r)["16"].startswith(DONG_16), r["tra_loi"])
        r = g("sửa giấy biên nhận thành giấy sẽ nhận")
        r = g("tất cả")
        ok("chọn tất cả: đổi cả hai dòng", "giấy biên nhận" not in "\n".join(lay(r).values()).lower(), r["tra_loi"][:300])
        r = g("sửa dòng địa chỉ thành Số 5 phố Huế")
        r = g("1")
        ok("điền vào đúng dòng", lay(r)["7"] == "Địa chỉ: Số 5 phố Huế" and lay(r)["23"].startswith("Địa chỉ:…"), r["tra_loi"][:300])
        r = g("sửa dòng người ngoài hành tinh thành abc")
        ok("không có chữ đó: nói rõ, không sửa", "không có chữ “người ngoài hành tinh”" in r["tra_loi"], r["tra_loi"][:300])
        TRA[0] = {"lenh": "thay_dong", "dong": [99], "trich": ["Xác nhận việc"], "moi": "abc"}
        g("sửa dòng nói về nhân chứng thành abc")
        ok("giấy không chia điều: model vẫn được xem các dòng", "Tên tôi là" in gui[-1] and "Xác nhận việc hai bên" in gui[-1], gui[-1][-300:])
        so_ = next(int(m[1]) for m in re.finditer(r"\[(\d+)\] Xác nhận việc hai bên", gui[-1]))
        TRA[0] = lenh_gia(gui, "thay_dong", so_, moi="abc")
        r = g("sửa dòng nói về nhân chứng thành abc")
        ok("model đoán dòng: hỏi lại trước khi sửa", "phải không" in r["tra_loi"] and lay(r)["26"].startswith("Xác nhận việc"), r["tra_loi"][:300])
        r = g("đúng")
        ok("xác nhận rồi mới sửa", lay(r)["26"].lower().startswith("abc"), r["tra_loi"][:300])


def ok_op(c, r):
    ok(f"hiểu được: {c}", bool(r and r.get("op")), r)
    return bool(r and r.get("op"))


def kiem_cau():
    for g, c, co, mat in LENH:
        try:
            chu_ = [x["chu"].strip() for x in dien.dung(sua(phieu(g), c))[1].dong()]
            ok(f"{g}: {c}", G.la_lenh(c) and (not co or co in chu_) and (not mat or not any(x.startswith(mat) for x in chu_)), [x for x in chu_ if co and co[:12] in x][:3])
        except AssertionError as e:
            ok(f"{g}: {c}", False, e)
    for c in KHONG_LENH:
        ok(f"không phải lệnh sửa giấy: {c}", not G.la_lenh(c))
    v = dien.dung(phieu("hdmb"))[1]
    for c, chu_ in (("sửa điều 20 thành abc", "không có Điều 20"), ("sửa dòng 9 điều 6 thành abc", "chỉ có 5 dòng")):
        ok(f"chỗ không có thì nói rõ: {c}", chu_ in (G.hieu(c, v) or {}).get("bao", ""))
    ok("nhiều chỗ khớp thì hỏi", len(G.hieu("sửa 'nếu có' thành 'bắt buộc'", v)["chon"]) > 3)
    p = sua(phieu("hdmb"), "thêm vào điều 1: Xem thêm Điều 10 và Điều 328 Bộ luật Dân sự, Điều 10 của Luật Nhà ở", "xóa điều 9", "đánh lại số điều")
    s = "\n".join(x["chu"] for x in dien.dung(p)[1].dong())
    ok("đánh lại số điều", "ĐIỀU 9. VI PHẠM" in s and "\n9.1. Bên vi phạm" in s and "Xem thêm Điều 9 và Điều 328 Bộ luật Dân sự, Điều 10 của Luật Nhà ở" in s and "ĐIỀU 14" not in s, s[-1500:])
    p = sua(phieu("hdmb"), "đổi chỗ điều 7 và điều 8")
    s = "\n".join(x["chu"] for x in dien.dung(p)[1].dong())
    ok("đổi chỗ hai điều", s.index("ĐIỀU 6.") < s.index("ĐIỀU 8.") < s.index("- Sử dụng bất động sản") < s.index("ĐIỀU 7.") < s.index("ĐIỀU 9."))
    p = sua(phieu("hdmb"), "đưa điều 3 lên trước điều 2")
    s = [x["chu"] for x in dien.dung(p)[1].dong()]
    i = {k: next(n for n, x in enumerate(s) if x.startswith(k)) for k in ("ĐIỀU 2.", "ĐIỀU 3.", "Đợt", "3.2.")}
    ok("chuyển điều có bảng: bảng đi theo", i["ĐIỀU 3."] < i["Đợt"] < i["3.2."] < i["ĐIỀU 2."], i)


def kiem_chat():
    gui = []

    def goi(tl, tn, model=None, **k):
        gui.append("\n".join(x["content"] for x in tn))
        if TRA[0] is None:
            raise LoiModel("tắt model")
        return {"chu": json.dumps(TRA[0], ensure_ascii=False), "json": TRA[0], "model": "gia"}
    TRA = [None]
    with K.dung_thu():
        d = DieuPhoi(goi=goi, luu=True)
        g = lambda t, xem="hdmb", **k: d.gui(t, "sg", "2026-12-24", giay_xem=xem, **k)
        ph = lambda r: next((x for p in reversed(r["phan"]) if p["tro_ly"] == "ho_so" for x in p["them"].get("phieu_soan") or []), None)
        doc = lambda r: [x["chu"] for x in dien.dung(ph(r))[1].dong()]
        g("tìm 1 căn nhà ở gần khu vực đại học Bách Khoa")
        r = g("Chọn nhà lạc long quân- tây hồ")
        ok("chọn nhà bằng tên: đúng căn, đủ thông số, cảnh báo vi bằng, điều còn thiếu", r["can"] == "HN-051" and all(x in r["tra_loi"] for x in ("2,7 tỷ", "33 m²", "81,8 triệu/m²", "3 phòng ngủ", "vi bằng", "Cảnh báo", "cần hỏi chủ nhà", "Tiếp theo")), r["tra_loi"][:300])
        r = g("khách tên Hiệp và muốn đặt cọc")
        ok("“đặt cọc” không bị hiểu là tìm đất; có nhắc họ tên đầy đủ", not any(p["tro_ly"] == "dat" for p in r["phan"]) and r["buoc"] == "dat_coc" and "họ tên đầy đủ" in r["tra_loi"], r["tra_loi"][:200])
        r = g("soạn hợp đồng mua bán")
        ok("tên gọi được điền tạm", any(m["khoa"] == "mua.ho_ten" and m["gia_tri"] == "Hiệp" for m in ph(r)["muc"]))
        r = g("sửa dòng 2 trong điều 6 thành hồ sơ pháp lý và hồ sơ kỹ thuật luôn luôn phải có và được chấp hành nghiêm ngặt")
        CAU = "- Hồ sơ pháp lý và hồ sơ kỹ thuật luôn luôn phải có và được chấp hành nghiêm ngặt;"
        ok("câu trong ảnh: sửa đúng dòng, báo Trước / Sau", CAU in doc(r) and "Trước:" in r["tra_loi"] and "Sau: " + CAU in r["tra_loi"] and r["cho_duyet"], r["tra_loi"][:300])
        r = g("giá 7,2 tỷ")
        ok("điền giá sau đó: chỗ sửa vẫn còn", CAU in doc(r) and any("7.200.000.000" in x for x in doc(r)) and r["buoc"] == "ky_hd", r["tra_loi"][:200])
        r = g("sửa 'nếu có' thành 'bắt buộc'")
        ok("nhiều chỗ khớp: hỏi, chưa sửa", "1." in r["tra_loi"] and "tất cả" in r["tra_loi"] and r["cho_duyet"])
        r = g("B" if "A)" in r["tra_loi"] else "2")
        ok("trả lời danh sách thì sửa đúng chỗ", sum("bắt buộc" in x for x in doc(r)) == 1)
        r = g("khách tên đầy đủ là Trần Bịa Hiệp")
        ma = r["phieu"]["ma_kh"]
        ok("có họ tên đầy đủ: tạo khách, điền lại, chỗ sửa vẫn còn", ma and any("Trần Bịa Hiệp" in x for x in doc(r)) and CAU in doc(r), r["tra_loi"][:300])
        n = len(so_giay.cac_ban(ma, "hdmb", "HN-051"))
        r = g("thêm vào điều 10: Bên vi phạm chịu phạt 300 triệu đồng")
        ok("chỉ sửa chữ cũng thành phiên bản mới trong sổ", len(so_giay.cac_ban(ma, "hdmb", "HN-051")) == n + 1)
        r2 = g("soạn đi")
        ok("tiền trong điều khoản không bị coi là tiền cọc", not any(m["khoa"] == "dc.tien" and m["gia_tri"] for m in ph(r)["muc"]) and "300" not in r2["tra_loi"])
        r = g("hoàn tác")
        ok("hoàn tác: chỉ bỏ lần cuối", not any("300 triệu" in x for x in doc(r)) and CAU in doc(r) and "đã hoàn tác" in r["tra_loi"])
        r = g("trả điều 6 về như mẫu")
        ok("trả một điều về như mẫu, chỗ sửa khác còn", CAU not in doc(r) and any("(nếu có);" in x for x in doc(r)) and any("bắt buộc" in x for x in doc(r)))
        r = g("xóa điều 12")
        ok("xóa cả điều: hỏi trước", "ĐIỀU 12. GIẢI QUYẾT TRANH CHẤP" in doc(r) and "chưa làm" in r["tra_loi"], r["tra_loi"][:200])
        r = g("đúng")
        ok("xóa phần quan trọng: làm nhưng cảnh báo", "ĐIỀU 12. GIẢI QUYẾT TRANH CHẤP" not in doc(r) and any("giải quyết tranh chấp" in c for p in r["phan"] for c in p["canh_bao"]))
        g("hoàn tác")
        TRA[0], n = {"dong": ["Thanh toán đầy đủ, đúng hạn; chậm thì chịu lãi theo thỏa thuận.", "Phối hợp cung cấp hồ sơ nhân thân, hồ sơ vay khi Bên A yêu cầu bằng văn bản."]}, len(gui)
        r = g("viết lại điều 8 chặt chẽ hơn")
        ok("bản viết lại bỏ bớt dòng: hỏi trước", "chưa" in r["tra_loi"], r["tra_loi"][:200])
        r = g("đúng")
        ok("viết lại một điều: một lượt model", len(gui) == n + 1 and any("chậm thì chịu lãi" in x for x in doc(r)) and any("model viết" in c for p in r["phan"] for c in p["canh_bao"]), r["tra_loi"][:300])
        ok("chỉ gửi điều đó, không gửi tên và số của khách", "Thanh toán đầy đủ" in gui[-1] and not any(x in gui[-1] for x in ("Trần Bịa Hiệp", "7.200.000.000", "ĐIỀU 6", "Lạc Long Quân")))
        TRA[0] = {"dong": ["Bên B chịu phạt 8% giá trị hợp đồng khi chậm quá 15 ngày."]}
        r = g("rút gọn điều 8")
        ok("model tự thêm con số: không nhận, giấy còn nguyên", not any("8%" in x for x in doc(r)) and "không dùng" in r["tra_loi"], r["tra_loi"][:300])
        TRA[0] = {"phan": "J", "dong": ["Bên A chậm bàn giao thì chịu phạt 0,05% mỗi ngày chậm trên số tiền đã nhận."]}
        r = g("thêm điều khoản phạt chậm bàn giao 0,05% mỗi ngày")
        s = doc(r)
        i = next((n for n, x in enumerate(s) if "0,05%" in x), 0)
        ok("soạn điều khoản mới: vào đúng điều, đúng số khoản", s[i].startswith("10.5. ") and s[i + 1].startswith("ĐIỀU 11"), (s[i], r["tra_loi"][:300]))
        TRA[0] = {"phan": "J", "dong": ["Trường hợp Bên A chậm bàn giao quá ..... ngày kể từ thời hạn bàn giao tại Điều 5, Bên A chịu phạt với mức .....% giá bán."]}
        r = g("thêm điều khoản phạt khi giao nhà trễ")
        ok("model nhắc điều khác của chính hợp đồng: nhận", any("tại Điều 5, Bên A chịu phạt" in x for x in doc(r)), r["tra_loi"][:300])
        TRA[0] = {"phan": "J", "dong": ["Bên A chậm bàn giao thì xử lý theo Điều 5 Luật Nhà ở và Điều 418 Bộ luật Dân sự."]}
        r = g("thêm điều khoản xử lý khi giao nhà trễ")
        ok("model tự dẫn điều luật người dùng không nêu: không nhận", not any("418" in x for x in doc(r)) and "không dùng" in r["tra_loi"], r["tra_loi"][:300])
        TRA[0] = None
        r = g("viết lại điều 8 cho gọn")
        ok("model tắt: nói rõ, giấy còn nguyên", "Chưa viết lại được" in r["tra_loi"] and r["cho_duyet"])
        r = g("in đậm điều 4")
        cu = doc(r)
        r = g("đồng ý")
        ok("lưu: file Word có đủ chỗ sửa, không tô màu", r["phan"][0]["tep"] and [x.strip() for x in chu_file(r["phan"][0]["tep"][0]) if x.strip()] == [x.strip() for x in cu if x.strip()] and "CFE8D5" not in docx.Document(r["phan"][0]["tep"][0]).element.xml, r["tra_loi"][:200])
        r = g("sửa dòng 1 điều 6 thành abc")
        ok("đã lưu mà bảo sửa: hướng dẫn mở lại", "mở lại" in r["tra_loi"] and not r["cho_duyet"], r["tra_loi"][:200])
        r = g("mở lại hợp đồng mua bán")
        ok("mở lại từ sổ: còn nguyên mọi chỗ sửa", r["cho_duyet"] and doc(r) == cu, r["tra_loi"][:200])
        r = g("sửa dòng 1 điều 6 thành bản chính sổ đỏ")
        ok("sửa tiếp được", "- Bản chính sổ đỏ;" in doc(r))
        r = g("thêm giấy đặt cọc vào")
        r = g("sửa dòng 1 điều 6 thành hai bên thương lượng", xem="dat_coc")
        hai = {x["giay"]: "\n".join(y["chu"] for y in dien.dung(x)[1].dong()) for x in next(p for p in r["phan"] if p["tro_ly"] == "ho_so")["them"]["phieu_soan"]}
        ok("hai giấy đang mở: sửa giấy đang xem", "dat_coc" not in hai or "Hai bên thương lượng" in hai["dat_coc"] and "Hai bên thương lượng" not in hai["hdmb"], (list(hai), r["tra_loi"][:200]))
        r = g("đổi hết 'Bên A' thành 'Bên bán' trong hợp đồng mua bán", xem="dat_coc")
        hai = {x["giay"]: "\n".join(y["chu"] for y in dien.dung(x)[1].dong()) for x in next(p for p in r["phan"] if p["tro_ly"] == "ho_so")["them"]["phieu_soan"]}
        ok("nói tên giấy thì sửa giấy đó", "BÊN BÁN\n" in hai["hdmb"] and "Bên A" not in hai["hdmb"] and ("dat_coc" not in hai or "Bên A" in hai["dat_coc"]), r["tra_loi"][:200])


def main(viec):
    cau_hinh.KHO_TAI_LIEU, dien.RA = tam / "kho", tam / "ra"
    cau_hinh.KHO_TAI_LIEU.mkdir()
    tep = []
    phan = next((x for x in viec if "/" in x), "1/1")
    viec, (i, n) = viec - {phan}, map(int, phan.split("/"))
    mau = MAU[i - 1::n]
    if not viec or viec & {"mau", "word"}:
        tep = kiem_mau(mau)
        if i == 1:
            kiem_khung()
    if not viec or "cau" in viec:
        kiem_cau()
    if not viec or "cum" in viec:
        kiem_cum()
    if not viec or "chat" in viec:
        kiem_chat()
    if not viec or "cho" in viec:
        kiem_cho(mau)
    if not viec or "nho" in viec:
        kiem_nho()
    if "word" in viec:
        from so_sanh_model.xem_truoc import doi_pdf
        pdf = doi_pdf(tep, cho=170)
        ok("Word thật mở được mọi file đã sửa", all(p.exists() and p.stat().st_size > 2000 for p in pdf) and len(pdf) == 2 * len(mau), len(pdf))
        print("PDF:", tam)
    print(f"{SO[0] - len(HONG)}/{SO[0]} đạt")
    raise SystemExit(bool(HONG))


if __name__ == "__main__":
    main(set(sys.argv[1:]))
