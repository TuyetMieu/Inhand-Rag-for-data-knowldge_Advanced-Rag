import datetime as dt
import re
import threading
import time

import numpy as np

from luat_rag import hoi, soan
from luat_rag.kho import Kho, cat_khoan, kd, khoa_dieu, khuc, tach_tu
from tro_ly_chung.goi_api import LoiModel, chat
from tro_ly_chung.hop_dong import ket_qua

CAU_HINH = {"bm": True, "nghia": True, "jina": True}
NGAN_SACH, MOI_NGUON, SO_NGUON = 9000, 2200, 6
MIEN_TRU = "Đây là thông tin tham khảo, không thay cho tư vấn của luật sư."
CHI_NAY = re.compile(r"\b(?:nay|do|kia|tren|vua roi)\b|\bphap ly\b|\brui ro\b|\bmua duoc\b|\bnen mua\b")
_KHO, _KHOA = None, threading.Lock()


def kho():
    global _KHO
    with _KHOA:
        if _KHO is None:
            _KHO = Kho()
        return _KHO


def nap_san(bao=None):
    r, t0 = {}, time.time()

    def buoc(ten, f):
        if bao:
            bao(f"Đang nạp {ten}…")
        t = time.time()
        f()
        r[ten] = round(time.time() - t, 2)
    buoc("kho", kho)
    buoc("bm25", lambda: kho().bm())
    if CAU_HINH["nghia"]:
        buoc("encoder", lambda: kho().mh.cau(["đặt cọc"]))
    if CAU_HINH["jina"]:
        buoc("jina", lambda: kho().jina.xep("đặt cọc", ["Đặt cọc là việc một bên giao tiền", "Thuế trước bạ"]))
    r["tong"] = round(time.time() - t0, 2)
    return r


def ngay_vn(s):
    return dt.date.fromisoformat(s).strftime("%d/%m/%Y")


def _cung_dieu(k, i, loc):
    x = k.doan[i]
    if x["loai"] == "phu_luc":
        return [i]
    return [j for j in k.theo_dieu[x["vb"], x["dieu"].lower()] if loc[j] and k.doan[j].get("tu") == x.get("tu")]


def _khoan_trong(k, js):
    ra = []
    for j in js:
        x = k.doan[j]
        ra += [x["khoan"]] if x["khoan"] else re.findall(r"(?m)^(\d+[a-z]?)\. ", x["chu"]) if x["loai"] != "dau_dieu" else []
    return ra


def _nguon(k, js, cau, dai=MOI_NGUON):
    x, chu = k.doan[js[0]], []
    for j in js:
        y = k.doan[j]
        c = y["chu"]
        if y["loai"] in ("dau_dieu", "dieu"):
            dong = c.split("\n")
            c = "\n".join(dong[1:]) if re.match(r"Điều \d+", dong[0]) and len(dong) > 1 else ("" if y["loai"] == "dau_dieu" else c)
        if c:
            chu.append(c)
    chu = chu or [x["chu"]]
    con, tran = dai, dai
    for n, d in enumerate(sorted(map(len, chu))):
        tran = con // (len(chu) - n)
        if d > tran:
            break
        con -= d
    else:
        tran = dai
    chu = "\n".join(khuc(c, cau, max(tran, 200)) for c in chu)
    return {"js": js, "vb": x["vb"], "dieu": x["dieu"], "khoan": _khoan_trong(k, js), "loai": x["loai"], "chu": chu,
            "dau": f"{k.vb[x['vb']]['ten']}, {khoa_dieu(x)}"}


def gom(k, xep, loc, cau, ngan_sach=NGAN_SACH, so_nguon=SO_NGUON):
    nhom, con, ra = {}, ngan_sach, []
    for i in xep:
        x = k.doan[i]
        nhom.setdefault((x["vb"], x["dieu"], x.get("tu")) if x["loai"] != "phu_luc" else i, []).append(i)
    for trung in nhom.values():
        ca = _cung_dieu(k, trung[0], loc)
        if sum(len(k.doan[j]["chu"]) for j in ca) <= MOI_NGUON:
            js = ca
        else:
            if all(k.doan[j]["loai"] == "dau_dieu" for j in trung):
                d = k.bm().diem(tach_tu(cau))
                trung = trung + sorted((j for j in ca if k.doan[j]["loai"] != "dau_dieu"), key=lambda j: -d[j])[:2]
            js = sorted(set(trung) | {j for j in ca if k.doan[j]["loai"] == "dau_dieu"})
        n = _nguon(k, js, cau, min(MOI_NGUON, con))
        if len(ra) >= so_nguon or con < 400:
            break
        ra.append(n)
        con -= len(n["chu"]) + len(n["dau"])
    return ra


def them_ban_sua(k, ds, ngay, cau):
    ra, co = list(ds), {j for n in ds for j in n["js"]}
    for n in ds:
        if len(ra) >= len(ds) + 2 or n["loai"] == "phu_luc" or k.doan[n["js"][0]].get("tu"):
            continue
        js = [k.vi_tri[m] for m in k.sua_doi.get(f"{n['vb']}|{n['dieu']}", [])]
        js = [j for j in js if j not in co and k.tu[j] <= ngay < k.den[j]]
        if js:
            d = k.bm().diem(tach_tu(cau + " " + n["chu"][:300]))
            j = max(js, key=lambda j: d[j])
            m = _nguon(k, [j], "", 10 ** 6)
            vt = re.search(rf"Điều {n['dieu']}\b", m["chu"])
            m["chu"] = m["chu"][m["chu"].rfind("\n", 0, vt.start()) + 1 if vt else 0:][:900]
            ra.append(m)
            co.add(j)
    return ra


def ma_so(ds):
    for n, x in enumerate(ds, 1):
        x["ma"] = f"L{n}"
    return ds


def canh_bao_hieu_luc(k, ds, ngay):
    ra = []
    han = (dt.date.fromisoformat(ngay) + dt.timedelta(days=365)).isoformat()
    for n in ds:
        v, ten = k.vb[n["vb"]], f"Điều {n['dieu']} {k.vb[n['vb']]['so_hieu']}"
        x0 = k.doan[n["js"][0]]
        if n["loai"] == "phu_luc":
            ten = f"Phụ lục, mẫu của {v['so_hieu']}"
        for s in v["sua_boi"]:
            w = k.vb[s]
            trung = [m for m in k.sua_doi.get(f"{n['vb']}|{n['dieu']}", []) if k.doan[k.vi_tri[m]]["vb"] == s] if n["loai"] != "phu_luc" else []
            if x0.get("tu") and w["tu"] <= x0["tu"]:
                continue
            o = "; ".join(dict.fromkeys(vi_tri_ngan(k, k.vi_tri[m]) for m in trung[:6] if k.doan[k.vi_tri[m]]["dieu"]))
            if w["tu"] <= ngay:
                if n["vb"] in w["uu_tien_hon"]:
                    ra += [f"{w['ten']} được áp dụng trước {v['so_hieu']} khi quy định khác nhau" + (f"; có nội dung liên quan {ten} tại {o}." if trung else ".")]
                elif trung:
                    ra.append(f"{ten} đã được sửa đổi, bổ sung bởi {w['so_hieu']} ({o}), hiệu lực từ {ngay_vn(w['tu'])}. Cần đọc cùng phần sửa.")
                elif not s.startswith("luat_43"):
                    ra.append(f"{v['so_hieu']} đã được sửa một phần bởi {w['so_hieu']}; chưa thấy phần sửa nhắc tới {ten}, nên kiểm lại bản mới nhất.")
            elif w["tu"] <= han and trung:
                ra.append(f"Từ {ngay_vn(w['tu'])}, {ten} được sửa bởi {w['so_hieu']} ({o}).")
        den = x0.get("den") or v["den"]
        if den and ngay < den <= han and not x0.get("den"):
            moi = next((c for c in k.chua_co if c["thay_the"] == n["vb"]), None)
            ra.append(f"{v['ten']} hết hiệu lực từ {ngay_vn(den)}" + (f", thay bằng {moi['ten']} {moi['so_hieu']} (chưa có trong dữ liệu)." if moi else "."))
        for g in v["huong_dan_cho"]:
            if k.vb[g]["den"] and k.vb[g]["den"] <= ngay:
                ra.append(f"{v['so_hieu']} hướng dẫn {k.vb[g]['ten']}, luật này đã hết hiệu lực từ {ngay_vn(k.vb[g]['den'])}. Cần kiểm nghị định còn áp dụng không.")
    ra = list(dict.fromkeys(ra))
    return [c for c in ra if not any(d != c and d.startswith(c.rstrip(".") + ";") for d in ra)]


MIEN = {("nd_10_2022", "8"): (("nd_10_2022", "10"), "trường hợp được miễn lệ phí trước bạ"),
        **{x: (("luat_tncn_2025", "4"), "thu nhập được miễn thuế") for x in (("luat_tncn_2025", "14"), ("nd_253_2026", "57"), ("nd_253_2026", "61"))}}


def nhac_mien(k, ds):
    co = {(n["vb"], n["dieu"]) for n in ds}
    return [f"Có {ten} tại Điều {m[1]} {k.vb[m[0]]['so_hieu']}; hãy hỏi thêm nếu bạn mua bán, tặng cho trong gia đình hoặc chỉ có một nhà."
            for x, (m, ten) in MIEN.items() if x in co and m not in co]


def vi_tri_ngan(k, i):
    x = k.doan[i]
    return (f"khoản {x['khoan']} " if x["khoan"] else "") + f"Điều {x['dieu']}"


def dong_hieu_luc(k, n):
    x, v = k.doan[n["js"][0]], k.vb[n["vb"]]
    den = x.get("den") or v["den"]
    return f"hiệu lực từ {ngay_vn(x.get('tu') or v['tu'])}" + (f", đến trước {ngay_vn(den)}" if den else "")


def _khoan_cua_trich(k, n, trich):
    for j in n["js"]:
        x = k.doan[j]
        if x["khoan"] and soan.tim_trich(trich, x["chu"]):
            return x["khoan"]
        if not x["khoan"]:
            for kh, c in cat_khoan(x["chu"].split("\n")):
                if kh and soan.tim_trich(trich, c):
                    return kh
    return None


MUC = (("ket_luan", "Kết luận"), ("phan_tich", "Căn cứ và phân tích"), ("rui_ro", "Rủi ro nếu làm sai"), ("nen_lam", "Nên làm"))


def _xep_muc(y, dong, van_de):
    ra = []
    for m, ten in MUC:
        ds = [(x.get("van_de") or 0, d) for x, d in zip(y, dong) if x.get("phan", "phan_tich") == m]
        if m == "ket_luan" and not ds:
            ra.append("Kết luận\nChưa đủ căn cứ để kết luận chắc chắn; xem từng vấn đề bên dưới.")
        elif m == "phan_tich" and ds:
            khoi = []
            for i, v in enumerate(van_de, 1):
                c = [d for j, d in ds if j == i]
                khoi += [f"{len(khoi) + 1}. {v['hoi']}\n" + "\n".join(c)] if c else []
            le = [d for j, d in ds if not 0 < j <= len(van_de)]
            ra.append(ten + "\n" + "\n".join(khoi + le))
        elif ds:
            ra.append(ten + "\n" + "\n".join(d for _, d in ds))
    return "\n\n".join(ra)


def _xuat(k, y, ds, ngay, tin_cb, thieu="", bo=(), them=None, van_de=(), hoi_lai=()):
    if van_de:
        y = sorted(y, key=lambda x: soan.PHAN.index(x.get("phan", "phan_tich")))
    da_trich = set()
    theo, so, nguon, luat, dong = {n["ma"]: n for n in ds}, {}, [], [], []
    doc_dieu = {}
    for x in y:
        ma, trich = [], []
        for c in x["can_cu"]:
            n = theo[c["ma"]]
            kh = _khoan_cua_trich(k, n, c["trich"])
            khoa = (c["ma"], kh)
            if khoa not in so:
                so[khoa] = f"[L{len(so) + 1}]"
                d, v = k.doan[n["js"][0]], k.vb[n["vb"]]
                noi = khoa_dieu(d) if d["loai"] == "phu_luc" else (f"Khoản {kh} " if kh else "") + f"Điều {n['dieu']}"
                nguon.append({"ma": so[khoa], "tieu_de": f"{noi}, {v['ten']}", "trich": c["trich"],
                              "vi_tri": f"{d['tep']}, trang {d['trang']}; {dong_hieu_luc(k, n)}"})
                luat.append({"so_hieu": v["so_hieu"], "dieu": n["dieu"], "khoan": kh, "trich": c["trich"],
                             "hieu_luc_tu": d.get("tu") or v["tu"], "het_hieu_luc": d.get("den") or v["den"]})
                doc_dieu[so[khoa]] = list(n["js"])
            ma.append(so[khoa])
            if (so[khoa], c["trich"]) not in da_trich:
                da_trich.add((so[khoa], c["trich"]))
                trich.append(f"    Trích {so[khoa]}: “{' '.join(c['trich'].split())}”")
                g = nguon[int(so[khoa][2:-1]) - 1]
                if c["trich"] not in g["trich"]:
                    g["trich"] += "\n" + c["trich"]
        dong.append("\n".join([f"- {x['chu']} {''.join(dict.fromkeys(ma))}", *trich]))
    dung = [theo[m] for m in dict.fromkeys(m for m, _ in so)]
    cb = [*tin_cb, *dict.fromkeys(nhac_mien(k, dung)), *canh_bao_hieu_luc(k, dung, ngay)]
    if bo:
        cb.append(f"Đã bỏ {len(bo)} ý của model vì không khớp nguồn.")
    if any(k.doan[j].get("so_lech") for n in dung for j in n["js"]):
        cb.append("Hai bản quét đọc khác nhau ở con số trong một nguồn đã dẫn; cần xem bản gốc trước khi dùng con số.")
    if any(k.vb[n["vb"]]["ocr"] for n in dung):
        cb.append("Có nguồn đọc từ bản quét nên chữ có thể sai dấu; nên đối chiếu bản gốc.")
    chu = _xep_muc(y, dong, van_de) if van_de else dong[0][2:] if len(dong) == 1 else "\n".join(dong)
    if hoi_lai:
        chu += "\n\nCần bạn cho biết thêm\n" + "\n".join(f"- {h}" for h in hoi_lai)
    chu += "\n\nCăn cứ:\n" + "\n".join(f"{n['ma']} {n['tieu_de']}" for n in nguon)
    if thieu:
        chu += f"\n\nChưa đủ căn cứ về: {thieu.rstrip('.')}."
    if cb:
        chu += "\n\nLưu ý:\n" + "\n".join(f"- {c}" for c in cb)
    chu += f"\n\nTính theo quy định tại ngày {ngay_vn(ngay)}. {MIEN_TRU}"
    return ket_qua("luat", chu, nguon=nguon, canh_bao=[*cb, MIEN_TRU], phieu={"luat": luat}, them={"ngay": ngay, "bo": list(bo), "doc_dieu": doc_dieu, "van_de": [v["hoi"] for v in van_de], "hoi_lai": list(hoi_lai), **(them or {})})


def ca_dieu(js):
    k = kho()
    x, js = k.doan[js[0]], list(js)
    if x["loai"] != "phu_luc":
        js = [j for j in k.theo_dieu[x["vb"], x["dieu"].lower()] if k.doan[j].get("tu") == x.get("tu")]
    n = _nguon(k, js, "", 10 ** 6)
    return {"tieu_de": n["dau"], "chu": n["chu"], "vi_tri": f"{x['tep']}, trang {x['trang']}; {dong_hieu_luc(k, n)}"}


def _dung(trang_thai, chu, cb=(), them=None):
    return ket_qua("luat", chu, trang_thai, canh_bao=cb, them=them)


def _lay_dieu(k, can, ngay):
    ra = {}
    for c in can:
        v = k.vb[c["vb"]]
        het = k.theo_dieu.get((c["vb"], c["dieu"]), [])
        js = [j for j in het if k.tu[j] <= ngay < k.den[j]]
        if not het:
            return None, f"Dữ liệu không có Điều {c['dieu']} trong {v['ten']}."
        if not js:
            tu, den = min(k.tu[j] for j in het), max(k.den[j] for j in het)
            moi = next((m for m in k.chua_co if m["thay_the"] == c["vb"]), None)
            if ngay < tu:
                return None, f"{v['ten']} có hiệu lực từ {ngay_vn(tu)}, chưa áp dụng tại ngày {ngay_vn(ngay)}. Dữ liệu chưa có quy định cũ hơn."
            return None, f"{v['ten']} đã hết hiệu lực từ {ngay_vn(den)}" + (f", thay bằng {moi['ten']} {moi['so_hieu']}. Dữ liệu chưa có luật mới nên tôi chưa trả lời được." if moi else ".")
        khoa = (c["vb"], c["dieu"])
        if c["khoan"]:
            trung = [j for j in js if k.doan[j]["khoan"] == c["khoan"]]
            if not trung:
                trung = [j for j in js if k.doan[j]["loai"] == "dieu" and c["khoan"] in _khoan_trong(k, [j])]
            if not trung:
                return None, f"Không thấy khoản {c['khoan']} trong Điều {c['dieu']} của {v['ten']}."
            ra.setdefault(khoa, set()).update(trung + [j for j in js if k.doan[j]["loai"] == "dau_dieu"])
        else:
            ra.setdefault(khoa, set()).update(js)
    return [sorted(x) for x in ra.values()], None


def _nguyen_van(k, nhom, can, ngay):
    ds, dong, nguon, luat = [], [], [], []
    for js in nhom:
        n = _nguon(k, js, "", 10 ** 6)
        x, v = k.doan[js[0]], k.vb[n["vb"]]
        kh = [c["khoan"] for c in can if (c["vb"], c["dieu"]) == (n["vb"], x["dieu"].lower()) and c["khoan"]]
        chu = n["chu"]
        if kh and k.doan[js[-1]]["loai"] == "dieu":
            chu = "\n".join(c for h, c in cat_khoan(k.doan[js[-1]]["chu"].split("\n")) if h in kh)
        ma = f"[L{len(ds) + 1}]"
        ds.append(n)
        dong.append(f"{khoa_dieu(x)} ({v['ten']}) {ma}\n{chu}")
        nguon.append({"ma": ma, "tieu_de": (f"Khoản {', '.join(kh)} " if kh else "") + f"Điều {n['dieu']}, {v['ten']}", "trich": chu,
                      "vi_tri": f"{x['tep']}, trang {x['trang']}; {dong_hieu_luc(k, n)}"})
        for h in kh or [None]:
            luat.append({"so_hieu": v["so_hieu"], "dieu": n["dieu"], "khoan": h, "trich": chu, "hieu_luc_tu": x.get("tu") or v["tu"], "het_hieu_luc": x.get("den") or v["den"]})
    cb = canh_bao_hieu_luc(k, ds, ngay)
    if any(k.vb[n["vb"]]["ocr"] for n in ds):
        cb.append("Có nguồn đọc từ bản quét nên chữ có thể sai dấu; nên đối chiếu bản gốc.")
    chu = "\n\n".join(dong) + ("\n\nLưu ý:\n" + "\n".join(f"- {c}" for c in cb) if cb else "") + f"\n\nTính theo quy định tại ngày {ngay_vn(ngay)}. {MIEN_TRU}"
    return ket_qua("luat", chu, nguon=nguon, canh_bao=[*cb, MIEN_TRU], phieu={"luat": luat}, them={"ngay": ngay, "cach": "nguyên văn"})


def _hoi_hieu_luc(k, p):
    ngay, dong, ds = p["ngay"], [], []
    for m in dict.fromkeys([c["vb"] for c in p["can"]] + p["vb_neu"]):
        v = k.vb[m]
        con = v["tu"] <= ngay and (not v["den"] or ngay < v["den"])
        chu = f"{v['ten']} có hiệu lực từ {ngay_vn(v['tu'])}" + (f", hết hiệu lực từ {ngay_vn(v['den'])}" if v["den"] else "")
        chu += f". Tại ngày {ngay_vn(ngay)}: " + ("đang có hiệu lực." if con else "chưa có hiệu lực." if ngay < v["tu"] else "đã hết hiệu lực.")
        if con and v["sua_boi"]:
            s = [k.vb[x]["so_hieu"] for x in v["sua_boi"] if k.vb[x]["tu"] <= ngay]
            chu += f" Văn bản đã được sửa hoặc có văn bản ưu tiên áp dụng: {', '.join(s)}." if s else ""
        dong.append(chu)
    if p["can"]:
        nhom, loi = _lay_dieu(k, p["can"], ngay)
        if nhom:
            r = _nguyen_van(k, nhom, p["can"], ngay)
            r["tra_loi"] = "\n".join(dong) + "\nDữ liệu xác nhận hiệu lực ở mức cả văn bản, chưa xác nhận riêng từng khoản.\n\n" + r["tra_loi"]
            r["them"]["cach"] = "hiệu lực"
            return r
        dong.append(loi) if not dong else None
    return ket_qua("luat", "\n".join(dong) + f"\n\n{MIEN_TRU}", canh_bao=[MIEN_TRU], them={"ngay": ngay, "cach": "hiệu lực"})


def _tinh_huong(phieu, tin):
    s = kd(tin)
    bds = phieu.get("bds") or []
    trung = [b for b in bds if b.get("ma_bds") and kd(b["ma_bds"]) in s]
    lay = trung or (bds[:3] if CHI_NAY.search(s) else [])
    dong = []
    for b in lay[:3]:
        t = [f"{ten}: {b[c]}" for c, ten in (("loai", "loại"), ("phap_ly", "pháp lý"), ("dien_tich_m2", "diện tích m2")) if b.get(c)]
        t += ["lưu ý: " + "; ".join(map(str, b["canh_bao"][:4]))] if b.get("canh_bao") else []
        dong.append(f"{b.get('ma_bds') or 'Bất động sản'} ({'; '.join(t)})")
    giay = [str(g).replace("_", " ") for g in phieu.get("giay") or []] if CHI_NAY.search(s) or "giay" in s else []
    if giay:
        dong.append("Giấy đang làm: " + ", ".join(giay[:8]))
    return "\n".join(dong)[:900]


def rac_roi(tin, van_de=()):
    from luat_rag.dau_hieu import xet
    s, n = kd(tin), len(tin.split())
    if len(van_de) > 1:
        return True
    ke = bool(re.search(r"[,;.]\s+\S|\b(?:nhung|ma|neu|trong khi|sau do|roi)\b", s))
    return n >= 24 and ke or n >= 11 and ke and len(xet(tin)) > 0


THEM_CA_KHO = {"uy_quyen": [("blds_2015", "140", None)], "ho_gia_dinh": [("luat_dat_dai_2024", "27", None), ("blds_2015", "212", None)]}


def tim_ca_kho(tin, c, van_de):
    k = kho()
    ngay, loc = c["p"]["ngay"], k.con_hieu_luc(c["p"]["ngay"])
    if not hoi.CAN_MAU.search(kd(tin)):
        loc = loc & [x["loai"] != "phu_luc" for x in k.doan]
    loc = bo_ve_von(k, tin, loc)
    hang, san = [], []
    from luat_rag.dau_hieu import BANG, xet
    dh = xet(tin) + (["ho_gia_dinh"] if re.search(r"\b(?:ho gia dinh|chu ho|cap (?:so )?cho ho)\b", kd(tin)) else [])
    for vb, d, kh in dict.fromkeys(x for m in dh for x in (*THEM_CA_KHO.get(m, ()), *(BANG[m][6] if m in BANG else ()))):
        js = [j for j in k.theo_dieu.get((vb, str(d).lower()), []) if loc[j]]
        if js:
            san.append(_nguon(k, js, tin, 1500))
    hang.append(san[:5])
    for v in van_de:
        cau = hoi.loi_luat(v["hoi"])
        q = list(dict.fromkeys(v["tim"] + hoi.mo_rong(v["hoi"])[0][:2]))[:4]
        vec = k.mh.cau([cau, *q]) if CAU_HINH["nghia"] else None
        hang.append([gom(k, [i], loc, " ".join([cau, *q]), 1500)[0] for i in k.tim_nhieu(cau, q, loc, top=5, vec=vec, dau=2, **CAU_HINH)])
    hang.append(list(c["nguon"]))
    ra, co, con = [], {}, 17000
    for vong in range(5):
        for h in hang:
            if vong >= len(h) or len(ra) >= 12:
                continue
            n = h[vong]
            khoa = (n["vb"], n["dieu"], n["loai"] == "phu_luc" and tuple(n["js"]))
            if khoa in co:
                cu = co[khoa]
                js = sorted(set(cu["js"]) | set(n["js"]))
                if js != cu["js"]:
                    moi = _nguon(k, js, tin, MOI_NGUON)
                    con -= len(moi["chu"]) - len(cu["chu"])
                    cu.update(moi)
            elif con >= 500:
                co[khoa] = n = dict(n)
                ra.append(n)
                con -= len(n["chu"]) + len(n["dau"])
    return ma_so(them_ban_sua(k, [{x: y for x, y in n.items() if x != "ma"} for n in ra], ngay, tin))


VE_VON = re.compile(r"\b(?:chuyen nhuong|dau tu) (?:von|chung khoan)\b|\bchung chi quy\b|\bquy dau tu\b")
HOI_VON = re.compile(r"\b(?:von|co phan|co phieu|chung khoan|trai phieu|co tuc|quy dau tu|chung chi quy)\b")
HOI_NHA_DAT = re.compile(r"\b(?:nha|dat|can ho|chung cu|biet thu|bat dong san|so do|so hong|can nay|manh|lo)\b")


def bo_ve_von(k, tin, loc):
    s = kd(tin)
    if HOI_VON.search(s) or not HOI_NHA_DAT.search(s) or not re.search(r"\bthue\b", s):
        return loc
    return loc & [not (x["vb"] in ("nd_253_2026", "luat_tncn_2025") and VE_VON.search(de := kd(x["de"])) and "bat dong san" not in de) for x in k.doan]


def tim_can_cu(tin, ngay, phieu=None, viet_lai=None, boi_canh=""):
    k = kho()
    p = hoi.doc_cau(tin, ngay, k.vb)
    r = {"p": p, "nguon": [], "nhom": None, "tinh_huong": "", "canh_bao": [p["ghi_chu"]] if p["ghi_chu"] else [], "loi": None, "trang_thai": "ok"}
    if p["la"]:
        return {**r, "trang_thai": "khong_co", "loi": f"Dữ liệu chưa có văn bản \"{p['la'].strip()}\" nên tôi không trả lời theo trí nhớ. Văn bản đang có: " + "; ".join(v["ten"] for v in k.vb.values() if "/QH" in v["so_hieu"]) + "; và các nghị định, thông tư hướng dẫn."}
    if p["loi"]:
        return {**r, "trang_thai": "thieu_thong_tin", "loi": p["loi"]}
    loc = k.con_hieu_luc(p["ngay"])
    if p["can"]:
        nhom, loi = _lay_dieu(k, p["can"], p["ngay"])
        if loi:
            return {**r, "trang_thai": "khong_co", "loi": loi}
        dai = max(800, NGAN_SACH // len(nhom))
        r["nhom"] = nhom
        r["nguon"] = ma_so(them_ban_sua(k, [_nguon(k, js, tin, dai) for js in nhom], p["ngay"], tin))
        return r
    r["tinh_huong"] = "\n".join(x for x in (_tinh_huong(phieu or {}, tin), boi_canh) if x)
    q, cb = hoi.mo_rong(tin + "\n" + r["tinh_huong"])
    if p["vb_neu"]:
        loc = loc & [x["vb"] in p["vb_neu"] for x in k.doan]
        if not loc.any():
            v = k.vb[p["vb_neu"][0]]
            return {**r, "trang_thai": "khong_co", "loi": f"{v['ten']} không có hiệu lực tại ngày {ngay_vn(p['ngay'])}, dữ liệu chưa có văn bản áp dụng tại ngày đó."}
    cau = hoi.loi_luat(tin)
    if not hoi.CAN_MAU.search(kd(tin)):
        loc = loc & [x["loai"] != "phu_luc" for x in k.doan]
    loc = bo_ve_von(k, tin, loc)
    vl = viet_lai(tin + "\n" + r["tinh_huong"]) if viet_lai else []
    if r["tinh_huong"]:
        q, dau = list(dict.fromkeys(q[:4] + vl[:2])), 1
    else:
        q, dau = list(dict.fromkeys(q[:2] + vl))[:5] if vl else list(dict.fromkeys(q[:3] + hoi.tach_y(cau)))[:4], 3
    vec = k.mh.cau([cau, *q]) if CAU_HINH["nghia"] else None
    xep = k.tim_nhieu(cau, q, loc, vec=vec, dau=dau, **CAU_HINH)
    het = None if p["vb_neu"] else _luat_cu(k, cau, None if vec is None else vec[0], p["ngay"])
    if het:
        r["canh_bao"].append(het)
    r["canh_bao"] += cb
    r["nguon"] = ma_so(them_ban_sua(k, gom(k, xep, loc, " ".join([cau, *q])), p["ngay"], tin))
    return r


def _luat_cu(k, tin, vec, ngay):
    xep = k.tim(tin, np.ones(len(k.doan), bool), vec=vec, top=3, **{**CAU_HINH, "jina": False})
    ngoai = [k.doan[i] for i in xep if not k.tu[i] <= ngay < k.den[i] and not k.doan[i].get("den") and not k.doan[i].get("tu")]
    if not ngoai:
        return None
    v = k.vb[ngoai[0]["vb"]]
    if ngay < v["tu"]:
        return f"{v['ten']} có quy định liên quan nhưng chỉ hiệu lực từ {ngay_vn(v['tu'])}, chưa áp dụng tại ngày {ngay_vn(ngay)}."
    moi = next((c for c in k.chua_co if c["thay_the"] == ngoai[0]["vb"]), None)
    return f"{v['ten']} có quy định liên quan nhưng đã hết hiệu lực từ {ngay_vn(v['den'])}" + (f"; {moi['ten']} {moi['so_hieu']} thay thế chưa có trong dữ liệu, nên câu trả lời có thể thiếu quy định chính." if moi else ".")


def _tra_loi_khach(yeu_cau, goi, gd):
    from luat_rag import soi_khach as S
    tin = str(yeu_cau.get("tin") or "").strip()
    x = S.soi(gd, S.lien_quan(tin))
    if not x:
        return None
    if not x["dong"]:
        return _dung("khong_co", x["chu"])
    them, r = {"cach": "đối chiếu số liệu", "doc_dieu": x["doc_dieu"], "ngay": x["ngay"], "muc": "canh_bao" if x["vuot"] else "nhac"}, None
    con = {k: v for k, v in yeu_cau.items() if k not in ("phieu", "hoi_truoc", "van_de")}
    if yeu_cau.get("hoi_truoc"):
        con["hoi_truoc"] = S.an_danh(str(yeu_cau["hoi_truoc"]), gd)
    cb = []
    try:
        r = tra_loi({**con, "tin": S.an_danh(tin, gd), "hom_nay": x["ngay"], "so_lieu": x["boi_canh"], "can_them": x["can"]}, goi)
    except LoiModel as e:
        cb.append(f"Chưa có phần diễn giải của model: {e}")
    chu, nguon, luat = x["chu"], x["nguon"], x["luat"]
    return _ghep_giai_thich(x, r, them, cb)


def _ghep_giai_thich(x, r, them, cb):
    chu, nguon, luat = x["chu"], x["nguon"], x["luat"]
    if r and r["trang_thai"] == "ok":
        cu, so = {g["tieu_de"]: g["ma"] for g in nguon}, {}
        for g in r["nguon"]:
            so[g["ma"]] = cu.get(g["tieu_de"]) or f"[L{len(nguon) + sum(v not in cu.values() for v in so.values()) + 1}]"
        doi = lambda c: re.sub(r"\[L\d+\]", lambda m: so.get(m[0], m[0]), c)
        chu += "\n\nGiải thích\n" + doi(r["tra_loi"])
        nguon = nguon + [{**g, "ma": so[g["ma"]]} for g in r["nguon"] if g["tieu_de"] not in cu]
        luat = luat + r["phieu"].get("luat", [])
        them = {**r["them"], **them, "doc_dieu": {**{doi(m): js for m, js in (r["them"].get("doc_dieu") or {}).items()}, **x["doc_dieu"]}}
        cb += r["canh_bao"]
    else:
        chu += "\n\nCăn cứ:\n" + "\n".join(f"{g['ma']} {g['tieu_de']}" for g in nguon) + (f"\n\nLưu ý:\n- {cb[0]}" if cb else "") + f"\n\nTính theo quy định tại ngày {ngay_vn(x['ngay'])}. {MIEN_TRU}"
        cb.append(MIEN_TRU)
    return ket_qua("luat", chu, nguon=nguon, canh_bao=cb, phieu={"luat": luat}, them=them)


def _tra_loi_thue(yeu_cau, goi, d):
    from luat_rag import tinh_thue as T
    ngay = yeu_cau.get("hom_nay") or dt.date.today().isoformat()
    con = {a: b for a, b in yeu_cau.items() if a != "tinh_thue"}
    x = T.tinh(d, ngay)
    if not x:
        if d.get("tiep"):
            return {**_dung("thieu_thong_tin", "Tôi chưa có giá mua bán nên chưa tính được. Bạn nhắn giá, ví dụ “tính theo giá 4,5 tỷ”."), "them": {"tinh_thue": {"ban": None, "mua": None, "hoi_bang": True}}}
        r = tra_loi(con, goi)
        if not d.get("gia") and r["trang_thai"] == "ok" and d.get("kieu") not in ("tang", "thua_ke"):
            r["tra_loi"] += "\n\nCần bạn cho biết thêm\n- Giá mua bán, và đây là đất trống hay có nhà. Có giá thì tôi tính ra thuế thu nhập cá nhân 2% của bên bán và lệ phí trước bạ 0,5% của bên mua."
            r["them"]["tinh_thue"] = {"ban": None, "mua": None, "hoi_bang": True}
        return r
    if not d.get("giai_thich"):
        return T.viet(x)
    them, r, cb = {"cach": "tính thuế và soạn", "doc_dieu": x["doc_dieu"], "ngay": ngay, "tinh_thue": {**x["so"], "hoi_bang": x["hoi_bang"]}}, None, []
    try:
        r = tra_loi(con, goi)
    except LoiModel as e:
        cb.append(f"Chưa có phần diễn giải của model: {e}")
    if r and r["trang_thai"] == "ok":
        r["tra_loi"] = "\n".join(z for z in r["tra_loi"].split("\n") if "hãy hỏi thêm nếu bạn mua bán, tặng cho trong gia đình" not in z)
        r["tra_loi"] = re.sub(r"\n\nLưu ý:\n(?=\n|$)", "\n", r["tra_loi"])
        if d.get("than"):
            cb.append("Phần giải thích là quy định chung; trường hợp của bạn xem ở bảng trên.")
    return _ghep_giai_thich(x, r, them, cb)


def tra_loi(yeu_cau, goi=None):
    gd = (yeu_cau.get("phieu") or {}).get("giao_dich")
    if gd and (r := _tra_loi_khach(yeu_cau, goi, gd)):
        return r
    if yeu_cau.get("tinh_thue"):
        return _tra_loi_thue(yeu_cau, goi, yeu_cau["tinh_thue"])
    goi, tin = goi or chat, str(yeu_cau.get("tin") or "").strip()
    ngay = yeu_cau.get("hom_nay") or dt.date.today().isoformat()
    if not tin:
        return _dung("thieu_thong_tin", "Bạn muốn hỏi quy định nào?")
    t0, k = time.time(), kho()
    p = hoi.doc_cau(tin, ngay, k.vb)
    if not p["loi"] and not p["la"] and p["hieu_luc"] and (p["can"] or p["vb_neu"]):
        return _hoi_hieu_luc(k, p)
    luot = []

    def hoi_model(tn, dai):
        luot.append(goi("luat", tn, yeu_cau.get("model"), json_out=True, max_tokens=dai))
        return luot[-1].get("json")

    ds_vd = [x for x in yeu_cau.get("van_de") or [] if isinstance(x, str)]
    truoc = f"Câu hỏi ngay trước đó: {yeu_cau['hoi_truoc'][:300]}" if yeu_cau.get("hoi_truoc") else ""
    boi_canh = "\n".join(x for x in (yeu_cau.get("so_lieu"), truoc) if x)
    kho_ = not p["can"] and not p["loi"] and not p["la"] and not yeu_cau.get("so_lieu") and rac_roi(tin + (". " + yeu_cau["hoi_truoc"] if truoc else ""), ds_vd)
    van_de = []

    def viet_lai(cau):
        if kho_:
            van_de.extend(soan.van_de(hoi_model([{"role": "system", "content": soan.PHAN_TICH}, {"role": "user", "content": cau.strip()}], 700), cau))
            if not van_de:
                van_de.extend({"hoi": x, "tim": []} for x in ds_vd[:4])
            return [x["tim"][0] for x in van_de if x["tim"]][:3]
        return soan.cum_tim(hoi_model([{"role": "system", "content": soan.VIET_LAI}, {"role": "user", "content": cau.strip()}], 250))
    nen_tim = tin + "\n" + boi_canh
    c = tim_can_cu(tin, ngay, yeu_cau.get("phieu"), viet_lai, boi_canh)
    if c["loi"]:
        return _dung(c["trang_thai"], c["loi"], c["canh_bao"])
    if c["nhom"] and p["nguyen_van"]:
        return _nguyen_van(k, c["nhom"], p["can"], p["ngay"])
    if yeu_cau.get("can_them"):
        loc, dau = k.con_hieu_luc(p["ngay"]), []
        for vb, d in dict.fromkeys((x[0], x[1]) for x in yeu_cau["can_them"]):
            js = [j for j in k.theo_dieu.get((vb, d), []) if loc[j]]
            dau += [_nguon(k, js, nen_tim, MOI_NGUON)] if js else []
        co = {(n["vb"], n["dieu"]) for n in dau}
        c["nguon"] = ma_so([{x: y for x, y in n.items() if x != "ma"} for n in [*dau, *(n for n in c["nguon"] if (n["vb"], n["dieu"]) not in co)][:SO_NGUON]])
    if not c["nguon"]:
        return _dung("khong_co", "Chưa tìm thấy căn cứ trong dữ liệu luật nên tôi chưa trả lời được. Bạn có thể nêu rõ hơn việc cần hỏi.", c["canh_bao"])
    kho_ = len(van_de) > 1
    if kho_:
        c["nguon"] = tim_ca_kho(tin, c, van_de)
    t1 = time.time()
    vl = sum(x.get("giay") or 0 for x in luot)
    nen = tin + "\n" + c["tinh_huong"]
    d = hoi_model(soan.loi_nhac_kho(tin, c["nguon"], van_de, c["tinh_huong"]), 3000) if kho_ else hoi_model(soan.loi_nhac(tin, c["nguon"], c["tinh_huong"]), 1400)
    y, bo, thieu = soan.kiem(d, {n["ma"]: n for n in c["nguon"]}, nen)
    cong = lambda c: round(sum(x.get(c) or 0 for x in luot), 2)
    do = {"giay_tim": round(t1 - t0 - vl, 2), "giay_model": cong("giay"), "luot_model": len(luot), "model": luot[-1].get("model"), "token_vao": cong("vao"), "token_ra": cong("ra"),
          "cach": "ca rắc rối" if kho_ else "tìm và soạn"}
    if y:
        return _xuat(k, y, c["nguon"], p["ngay"], c["canh_bao"], thieu, bo, do, van_de if kho_ else (), soan.hoi_lai(d, nen) if kho_ else ())
    gan = "\n".join(f"- {n['dau']}" for n in c["nguon"][:5])
    ly = "Model soạn được câu trả lời nhưng không ý nào khớp nguồn, nên tôi không đưa ra." if bo else "Các quy định tìm được chưa đủ để trả lời câu này."
    return _dung("khong_co", f"{ly}\nQuy định gần nhất trong dữ liệu, bạn có thể hỏi \"trích nguyên văn Điều …\":\n{gan}\n\n{MIEN_TRU}",
                 [*c["canh_bao"], MIEN_TRU], {**do, "ngay": p["ngay"], "bo": bo, "thieu": thieu})
