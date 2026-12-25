import re
from collections import OrderedDict
from datetime import date
from threading import Lock

from du_lieu_dat import doc_cau, kho
from du_lieu_dat.kho import hien_don_gia, hien_gia, tien
from du_lieu_dat.nap_du_lieu import LOAI, PHAP_LY, QUAN, TRIEU, TY, so_vn
from tro_ly_chung.goi_api import LoiModel, chat
from tro_ly_chung.hop_dong import ket_qua

_PHIEN, _KHOA = OrderedDict(), Lock()
VI = {"gia": "giá", "thue": "giá thuê", "quan": "quận", "dt": "diện tích", "don_gia": "đơn giá", "ngu": "số phòng ngủ", "tang": "số tầng", "phap_ly": "giấy tờ pháp lý", "thang_may": "thang máy",
      "o_to": "chỗ ô tô", "khu": "địa danh", "gan": "địa danh", "wc": "số vệ sinh", "mt": "mặt tiền", "quan_tru": "quận"}
CO_THE = {"gia": "giá chỉ nêu ước chừng", "quan_tru": "quận là suy luận, tin không ghi rõ", "don_gia": "đơn giá tính từ giá ước chừng", "quan": "quận là suy luận, tin không ghi rõ", "dt": "diện tích ghi gần đúng hoặc hai con số", "khu": "địa danh chỉ nhắc ở phần xung quanh",
          "ngu": "số phòng ngủ ghi theo khoảng", "thang_may": "tin không nhắc tới thang máy", "o_to": "tin không nhắc tới ô tô"}
KHONG_TU_VAN = "Tôi không khuyên nên mua hay không và không dự đoán giá. Tôi chỉ nêu được điều tin rao ghi và những điểm cần kiểm tra."
GIUP = f"Tôi tìm trong {kho.dem_tin()} tin nhà đất ở Hà Nội. Bạn có thể hỏi theo giá, quận, loại nhà, diện tích, số phòng ngủ; ví dụ \"nhà dưới 8 tỷ ở Đống Đa\", \"so sánh HN-003 và HN-058\"."


def dien_tich(b):
    if b["dt_san_m2"]:
        return f"tổng sàn {so_vn(b['dt_san_m2'])} m², chưa nêu diện tích đất"
    if not b["dt_tu"]:
        return "chưa nêu diện tích"
    x = f"{so_vn(b['dt_tu'])} m²" if b["dt_tu"] == b["dt_den"] else f"{so_vn(b['dt_tu'])}/{so_vn(b['dt_den'])} m² (tin ghi hai số)"
    return ("khoảng " if b["dt_gan_dung"] else "") + x + (f" (đất ở {so_vn(b['dat_o_m2'])} m²)" if b["dat_o_m2"] else "")


def phong(b):
    if b["ngu_tu"] is None:
        return f"{b['so_phong']} phòng" if b["so_phong"] else None
    return "studio" if b["ngu_tu"] == 0 else f"{b['ngu_tu']}{'' if b['ngu_tu'] == b['ngu_den'] else '–' + str(b['ngu_den'])} phòng ngủ"


def noi_o(b):
    return b["quan"] or (f"{b['quan_suy_luan']} (suy luận)" if b["quan_suy_luan"] else "chưa nêu quận")


def dong_tom_tat(b):
    return " · ".join(x for x in (hien_gia(b), dien_tich(b), hien_don_gia(b), noi_o(b), f"{so_vn(b['so_tang'])} tầng" if b["so_tang"] else None, phong(b), PHAP_LY[b["phap_ly"]]) if x)


def che_lien_he(s):
    return re.sub(r"\b0\d{8,10}\b", "[số điện thoại trong tin]", s)


def nguon(b, i):
    return {"ma": f"[B{i}]", "tieu_de": f"{b['ma_bds']} – {b['tieu_de']}",
            "trich": che_lien_he(f"Giá: {b['gia_goc']}. Diện tích: {b['dt_goc']}. Pháp lý: {b['phap_ly_goc']}. Địa chỉ: {b['dia_chi']}"),
            "vi_tri": f"Google Sheet, tab {'Trang tính1' if b['bo'] == 'HN' else 'Vinhomes Smart City'}, STT {b['stt']} (dòng {b['dong']}), bản tải {_ngay(kho.ngay_tai())}"}


def _ngay(s):
    return "/".join(reversed(s.split("-")))


def ban_phieu(b):
    return {"ma_bds": b["ma_bds"], "tieu_de": b["tieu_de"], "dia_chi": b["dia_chi"], "loai": LOAI[b["loai"]], "dien_tich_m2": b["dt_m2"], "gia_vnd": b["gia_vnd"],
            "gia_tu_vnd": b["gia_tu"], "gia_den_vnd": b["gia_den"], "phap_ly": None if b["phap_ly"] == "khong_neu" else b["phap_ly_goc"], "canh_bao": b["canh_bao"] + b["co"]}


def chu_chi_tiet(b, i=1):
    d = [f"[B{i}] {b['ma_bds']} – {b['tieu_de']}", f"- Địa chỉ: {b['dia_chi']}", f"- Loại: {LOAI[b['loai']]}{', ' + b['loai_can'] if b['loai_can'] else ''}{' (tin cho thuê, không phải bán)' if b['muc_dich'] == 'thue' else ''}",
         f"- Giá: {hien_gia(b)}" + (f"; {b['giam_gia']} (theo lời người đăng, đây không phải giá bán)" if b["giam_gia"] else ""), f"- Diện tích: {dien_tich(b)}"]
    if hien_don_gia(b):
        d.append(f"- Đơn giá tính ra: {hien_don_gia(b)}")
    d += [f"- {t}: {v}" for t, v in (("Số tầng", so_vn(b["so_tang"]) if b["so_tang"] else None), ("Phòng", phong(b)), ("Mặt tiền", f"{so_vn(b['mat_tien_m'])} m" if b["mat_tien_m"] else None),
                                     ("Thang máy", {1: "có", 0: "không có sẵn"}.get(b["thang_may"])), ("Thu nhập cho thuê", f"{tien(b['dong_tien_thang'])}/tháng (lời người đăng)" if b["dong_tien_thang"] else None)) if v]
    d.append(f"- Pháp lý: {b['phap_ly_goc'] if b['phap_ly'] != 'khong_neu' else 'tin không nêu'}")
    d.append(f"- Giao dịch: {b['san_sang']}") if not kho.bo_dau(b["san_sang"]).startswith("khong neu") else None
    d += [f"- Chưa có dữ liệu: {', '.join(b['thieu'])}"] if b["thieu"] else []
    return "\n".join(d + (["Cần lưu ý:"] + [f"- {x}" for x in b["canh_bao"] + b["co"]] if b["canh_bao"] or b["co"] else []))


KE_THEM = (("Xung quanh", ("Vị trí xung quanh",)), ("Xây dựng", ("Số tầng & Chất lượng xây dựng",)), ("Bố trí", ("Phân chia không gian từng tầng",)), ("Đi lại, an toàn", ("Hệ thống di chuyển & An toàn",)),
           ("Nội thất", ("Mức độ hoàn thiện nội thất", "Nội thất & Điểm nổi bật")), ("Hợp để", ("Tiềm năng khai thác dòng tiền",)), ("Thương lượng", ("Tính chất thương lượng",)))


def chu_gioi_thieu(b):
    goc = b["chu_goc"] or {}
    co = [(t, che_lien_he(v)) for t, ks in KE_THEM for k in ks if (v := str(goc.get(k) or "").strip()) and not re.match(r"khong(?: neu| co|$)", kho.bo_dau(v))]
    thieu = [] if re.search(r"\bso (?:nha )?\d|\b\d+\w? (?:ngo|ngach|hem)|\btoa\b", kho.bo_dau(b["dia_chi"])) else ["số nhà cụ thể"]
    thieu += ["giá chốt"] if b["muc_gia"] != "chinh_xac" else []
    thieu += ["mặt tiền"] if b["bo"] == "HN" and not b["mat_tien_m"] and b["loai"] != "chung_cu" else []
    thieu += ["tên chủ nhà", "số Giấy chứng nhận (sổ)"]
    return "\n".join((["Mô tả trong tin:"] + [f"- {t}: {v}" for t, v in co] if co else []) + [f"Tin chưa nêu, cần hỏi chủ nhà để làm giấy: {', '.join(thieu)}.",
                     "Tiếp theo: muốn xem nhà trước thì nhắn “dẫn khách đi xem nhà”; đã chắc thì nhắn tên khách, giá chốt, tiền cọc và bảo tôi soạn giấy."])


def _doc_phien(yc):
    with _KHOA:
        t = _PHIEN.get(yc.get("phien")) if yc.get("phien") else None
    if t:
        return dict(t)
    ds = [b["ma_bds"] for b in (yc.get("phieu") or {}).get("bds") or [] if isinstance(b, dict) and b.get("ma_bds")]
    return {"loc": {}, "ds": ds, "chon": ds[0] if len(ds) == 1 else None, "con": []}


def nho_ds(phien, ds):
    _ghi_phien({"phien": phien}, loc={}, ds=list(ds), chon=None, con=[])


def _ghi_phien(yc, **t):
    if yc.get("phien"):
        with _KHOA:
            _PHIEN[yc["phien"]] = t
            _PHIEN.move_to_end(yc["phien"])
            while len(_PHIEN) > 500:
                _PHIEN.popitem(last=False)


def _bo_khoa(loc, k):
    return {x: v for x, v in loc.items() if x != k and not re.fullmatch(rf"{k}_(tu|den)(_ho)?|{k}_quanh", x)}


def _gop(cu, moi):
    r = dict(cu)
    for k in {re.sub(r"_(tu|den|quanh)(_ho)?$", "", x) for x in moi}:
        r = _bo_khoa(r, k)
        for cap in (("quan", "quan_tru", "khu", "bo", "gan"), ("loai", "loai_tru", "can")):
            if k in cap:
                r = {x: v for x, v in r.items() if x not in cap}
    return {**r, **moi}


def doc(tin, truoc, goi, model, che_do):
    y, cb = doc_cau.doc_luat(tin), []
    if che_do == "luat" or (che_do != "model" and not y["con_lai"]):
        if y["con_lai"]:
            cb.append("Chưa hiểu phần: " + "; ".join(f"\"{x}\"" for x in y["con_lai"]) + ". Kết quả chưa xét phần này.")
        return y, cb
    if che_do != "model" and y["ma"] and not y["loc"]:
        cb.append("Tôi hiện toàn bộ thông tin của tin; chưa xét riêng phần: " + "; ".join(f"\"{x}\"" for x in y["con_lai"]) + ".")
        return y, cb
    try:
        m = doc_cau.doc_model(tin, "; ".join(d[1] for d in kho.dieu_kien(truoc["loc"])), goi or chat, model, truoc["loc"].get("quan") or ())
    except LoiModel as e:
        du = y["loc"] or y["ma"] or y["vi_tri"] or y["tuong_doi"] or y["y_dinh"] == "tu_van"
        if che_do == "model" or not du:
            raise
        cb.append(f"Không gọi được model để đọc kỹ câu hỏi ({e}). Chưa hiểu phần: " + "; ".join(f"\"{x}\"" for x in y["con_lai"]) + ". Kết quả chưa xét phần này.")
        return y, cb
    if che_do != "model":
        m["loc"] = _gop(y["loc"], m["loc"])
        m["ma"], m["vi_tri"] = m["ma"] or y["ma"], m["vi_tri"] or y["vi_tri"]
        m["noi_tiep"] = m["noi_tiep"] or y["noi_tiep"]
        m["bo"] = y["bo"]
        for k in ("chi_vao", "ca_nhom", "xem_them", "trong_ds", "tuong_doi", "nhom", "so_luong"):
            m[k] = m.get(k) or y.get(k)
        if y["y_dinh"] == "tu_van":
            m["y_dinh"] = "tu_van"
    if m["con_lai"]:
        cb.append("Chưa xét được phần: " + "; ".join(f"\"{x}\"" for x in m["con_lai"]) + ".")
    m["da_goi_model"] = True
    return m, cb


def _chon_ma(y, t):
    ma = list(y["ma"])
    for i in y["vi_tri"]:
        if not t["ds"] or i > len(t["ds"]):
            return None
        ma.append(t["ds"][i - 1] if i > 0 else t["ds"][-1])
    if y.get("ca_nhom") and not ma:
        ma = t["ds"][:4]
    if y.get("chi_vao") and (t["chon"] or len(t["ds"]) == 1):
        ma.append(t["chon"] or t["ds"][0])
    return list(dict.fromkeys(ma))


def tra_loi(yeu_cau, goi=None):
    tin = str(yeu_cau.get("tin") or "").strip()
    if not tin:
        return ket_qua("dat", "Bạn muốn tìm nhà đất như thế nào? " + GIUP, "thieu_thong_tin")
    t = _doc_phien(yeu_cau)
    y, cb = doc(tin, t, goi, yeu_cau.get("model"), yeu_cau.get("che_do"))
    try:
        cu = (date.fromisoformat(yeu_cau["hom_nay"]) - date.fromisoformat(kho.ngay_tai())).days
        if cu > 30:
            cb.append(f"Dữ liệu tin rao tải ngày {_ngay(kho.ngay_tai())}, đã {cu} ngày; giá và tình trạng có thể đã đổi.")
    except (KeyError, TypeError, ValueError):
        pass
    r = _xu_ly(yeu_cau, y, t, cb)
    r["them"]["doc_cau"] = {"loc": y["loc"], "y_dinh": y["y_dinh"], "goi_model": bool(y.get("da_goi_model")), "da_bo": y.get("da_bo", [])}
    return r


def _xu_ly(yc, y, t, cb):
    ma = _chon_ma(y, t)
    if ma is None:
        n = len(t["ds"])
        return ket_qua("dat", f"Danh sách vừa rồi chỉ có {n} tin." if n else "Chưa có danh sách nào để chọn theo số thứ tự. Bạn cho biết mã tin (ví dụ HN-017) hoặc tìm trước.", "thieu_thong_tin", canh_bao=cb)
    if y.get("chi_vao") and not ma:
        return ket_qua("dat", "Bạn đang nói tới tin nào? Hãy cho biết mã tin hoặc số thứ tự trong danh sách.", "thieu_thong_tin", canh_bao=cb)
    if y["y_dinh"] == "so_sanh" and not ma:
        ma = t["ds"][:4] if not y["loc"] else []
    if ma and re.search(r"\b(?:giong|tuong tu|nhu|gan giong|cung tam|cung kieu)\b", kho.bo_dau(yc["tin"])) and re.search(r"\b(?:tim|co|con|xem|them|muon|can nao|nhung can|cac can|goi y)\b", kho.bo_dau(yc["tin"])) and kho.lay(ma[:1]):
        return _giong(yc, y, t, cb, ma[0])
    if ma:
        return _theo_ma(yc, y, t, cb, ma)
    if y["y_dinh"] == "tu_van":
        return ket_qua("dat", KHONG_TU_VAN + " Bạn cho biết mã tin để xem chi tiết, hoặc hỏi thống kê giá theo quận.", canh_bao=cb)
    if y["y_dinh"] == "chi_tiet" and not y["loc"] and not y["tuong_doi"]:
        if t["chon"] or t["ds"]:
            return _theo_ma(yc, y, t, cb, [t["chon"] or t["ds"][0]])
        return ket_qua("dat", "Bạn muốn xem tin nào? Hãy cho biết mã tin, ví dụ HN-017.", "thieu_thong_tin", canh_bao=cb)
    if y["y_dinh"] == "khac" and not y["loc"]:
        return ket_qua("dat", "Phần này nằm ngoài dữ liệu nhà đất tôi có. " + GIUP, "thieu_thong_tin", canh_bao=cb)
    if y.get("xem_them"):
        return _xem_them(yc, t, cb)
    loc = dict(y["loc"])
    phu = loc and t["loc"] and not ({"quan", "quan_tru", "khu", "bo", "gan", "loai", "can", "muc_dich"} & set(loc)) and not re.search(r"\b(tìm|mua|cần|muốn|tim|muon)\b", yc["tin"].lower())
    if y["noi_tiep"] or phu:
        nen = {k: v for k, v in t["loc"].items() if k not in ("sap_xep", "ma")}
        for k in y["bo"]:
            nen = _bo_khoa(nen, k)
            if k == "quan":
                nen = {x: v for x, v in nen.items() if x not in ("khu", "bo", "gan")}
        loc = _gop(nen, loc)
        if y.get("trong_ds") and t["ds"]:
            loc = {**y["loc"], "ma": t["ds"]}
    if y["tuong_doi"]:
        loc, loi = _tuong_doi(loc, y["tuong_doi"], t)
        if loi:
            return ket_qua("dat", loi, "thieu_thong_tin", canh_bao=cb)
    if y["y_dinh"] == "thong_ke":
        return _thong_ke(yc, y, t, cb, loc)
    if not loc or set(loc) <= {"muc_dich", "loai"} and loc.get("loai", kho.NHA) == kho.NHA and not re.search(r"\b(?:tat ca|het|toan bo|liet ke|danh sach|cac|nhung|bao nhieu)\b", kho.bo_dau(yc["tin"])):
        _ghi_phien(yc, loc=loc, ds=t["ds"], chon=t["chon"], con=t.get("con", []))
        return ket_qua("dat", "Khách muốn khu vực nào, tầm bao nhiêu tiền? Bạn cho biết thêm khoảng giá, khu vực hoặc loại nhà đất để tôi tìm. " + GIUP, "thieu_thong_tin", canh_bao=cb)
    return _tim(yc, y, cb, loc)


def _tuong_doi(loc, td, t):
    k, cot, nho = {"re_hon": ("gia", "gia_tu", True), "dat_hon": ("gia", "gia_den", False), "rong_hon": ("dt", "dt_den", False), "nho_hon": ("dt", "dt_tu", True)}[td]
    v = [b[cot] or b[cot.replace("den", "tu")] for b in kho.lay([t["chon"]] if t["chon"] else t["ds"])]
    v = [x for x in v if x]
    if not v:
        return loc, "Chưa có căn nào nêu " + ("giá" if k == "gia" else "diện tích") + " để làm mốc so. Bạn cho biết con số cụ thể nhé."
    loc = _bo_khoa(loc, k)
    loc.update({k + "_den": min(v), k + "_den_ho": True} if nho else {k + "_tu": max(v), k + "_tu_ho": True})
    return {**loc, "sap_xep": {"re_hon": "gia_giam", "dat_hon": "gia_tang", "rong_hon": "dt_tang", "nho_hon": "dt_giam"}[td]}, None


def _theo_ma(yc, y, t, cb, ma):
    ds = kho.lay(ma)
    la = [m for m in ma if m not in {b["ma_bds"] for b in ds}]
    if la:
        cb.append("Không có tin mang mã " + ", ".join(la))
    if not ds:
        return ket_qua("dat", f"Không có tin mang mã {', '.join(ma)}. Mã có dạng HN-001 hoặc VSC-01.", "khong_co", canh_bao=cb)
    if len(ds) > 4:
        cb.append("Chỉ so được tối đa 4 căn một lần; đã lấy 4 căn đầu.")
        ds = ds[:4]
    if y["y_dinh"] == "so_sanh" and len(ds) == 1:
        return ket_qua("dat", "Cần ít nhất hai căn để so sánh. Bạn cho biết thêm mã hoặc số thứ tự.", "thieu_thong_tin", canh_bao=cb)
    vi_tri = {b["ma_bds"]: (t["ds"].index(b["ma_bds"]) + 1 if b["ma_bds"] in t["ds"] else None) for b in ds}
    if None in vi_tri.values():
        vi_tri, dsm = {b["ma_bds"]: i for i, b in enumerate(ds, 1)}, [b["ma_bds"] for b in ds]
    else:
        dsm = t["ds"]
    _ghi_phien(yc, loc=t["loc"], ds=dsm, chon=ds[0]["ma_bds"] if len(ds) == 1 else None, con=t.get("con", []) if dsm is t["ds"] else [])
    them = {"ma": [b["ma_bds"] for b in ds]}
    if len(ds) == 1:
        chu = chu_chi_tiet(ds[0], vi_tri[ds[0]["ma_bds"]]) + ("\n" + chu_gioi_thieu(ds[0]) if yc.get("gioi_thieu") else "")
    else:
        chu, them["bang"] = _so_sanh(ds, vi_tri)
    if y["y_dinh"] == "tu_van":
        chu = KHONG_TU_VAN + "\n\n" + chu
    return ket_qua("dat", chu, nguon=[nguon(b, vi_tri[b["ma_bds"]]) for b in ds], canh_bao=cb, phieu={"bds": [ban_phieu(b) for b in ds]}, them=them)


def _so_sanh(ds, vt):
    hang = [("Giá", hien_gia), ("Diện tích", dien_tich), ("Đơn giá", lambda b: hien_don_gia(b) or "chưa tính được"), ("Quận", noi_o), ("Loại", lambda b: LOAI[b["loai"]]),
            ("Số tầng", lambda b: so_vn(b["so_tang"]) if b["so_tang"] else "chưa nêu"), ("Phòng", lambda b: phong(b) or "chưa nêu"), ("Thang máy", lambda b: {1: "có", 0: "không có sẵn"}.get(b["thang_may"], "chưa nêu")),
            ("Pháp lý", lambda b: PHAP_LY[b["phap_ly"]])]
    ten = {b["ma_bds"]: f"{b['ma_bds']} [B{vt[b['ma_bds']]}]" for b in ds}
    d = ["So sánh " + ", ".join(f"{ten[b['ma_bds']]} {b['tieu_de']}" for b in ds)]
    d += [f"- {t}: " + " | ".join(f"{b['ma_bds']}: {f(b)}" for b in ds) for t, f in hang]
    ket = []
    for ten_so, f, don in (("Giá", lambda b: b["gia_vnd"], tien), ("Diện tích", lambda b: b["dt_m2"], lambda x: so_vn(x) + " m²"),
                           ("Đơn giá", lambda b: b["gia_vnd"] / b["dt_m2"] if b["gia_vnd"] and b["dt_m2"] else None, lambda x: so_vn(x / TRIEU, 1) + " triệu/m²")):
        co = sorted(((f(b), b["ma_bds"]) for b in ds if f(b)), key=lambda x: x[0])
        if len(co) == len(ds):
            a, z = co[0], co[-1]
            ket.append(f"{ten_so}: bằng nhau, {don(a[0])}" if a[0] == z[0] else f"{ten_so} {'nhỏ' if ten_so == 'Diện tích' else 'thấp'} nhất là {a[1]}, {'lớn' if ten_so == 'Diện tích' else 'cao'} nhất là {z[1]}, chênh {don(z[0] - a[0])} ({so_vn((z[0] / a[0] - 1) * 100, 1)}% so với {a[1]})")
        else:
            ket.append(f"{ten_so}: chưa so chính xác được vì {', '.join(b['ma_bds'] for b in ds if not f(b))} không nêu một con số rõ ràng")
    if any(b["muc_dich"] == "thue" for b in ds) and any(b["muc_dich"] == "ban" for b in ds):
        ket.append("Có tin cho thuê lẫn tin bán, giá hai loại không so với nhau được")
    d += ["Khác biệt:"] + [f"- {x}" for x in ket]
    lu = [f"- {b['ma_bds']}: {x}" for b in ds for x in b["canh_bao"] + [c for c in b["co"] if c.startswith("Nghi trùng")]]
    return "\n".join(d + (["Cần lưu ý:"] + lu if lu else [])), [{"muc": t, **{b["ma_bds"]: f(b) for b in ds}} for t, f in hang]


def _dong(b, i):
    s = f"{i}. [B{i}] {b['ma_bds']} – {b['tieu_de']}\n   {dong_tom_tat(b)}"
    ly_do = [f"chưa nêu {VI.get(k, k)}" if m == 1 else CO_THE.get(k, VI.get(k, k)) for k, m in b.get("vi", [])]
    if b.get("lech"):
        s += f"\n   So với {b.get('so_voi', 'yêu cầu')}: " + ", ".join(x for _, _, x in b["lech"])
    if ly_do:
        s += "\n   Chưa chắc vì: " + "; ".join(ly_do)
    lu = (["TIN CHO THUÊ, không phải bán"] if b["muc_dich"] == "thue" else []) + [c for c in b["co"] if c.startswith("Nghi trùng")]
    if b["phap_ly"] in ("vi_bang", "dat_o_mot_phan", "hdmb") or "thế chấp" in " ".join(b["canh_bao"]):
        lu.append(next((x for x in b["canh_bao"] if "thế chấp" in x), b["canh_bao"][0]))
    return s + ("\n   Lưu ý: " + "; ".join(lu) if lu else "")


def _tim(yc, y, cb, loc):
    kq, chi_can_ho = kho.tim(loc), False
    noi = {k: loc[k] for k in ("quan", "khu", "bo") if loc.get(k)}
    if noi and loc.get("loai") == kho.NHA and not any(kq[n] for n in ("khop", "co_the", "thieu")) and not any(kho.tim({**noi, "loai": kho.NHA})[n] for n in ("khop", "co_the", "thieu")):
        loc2 = {**loc, "loai": ["chung_cu"]}
        kq2 = kho.tim(loc2)
        if any(kq2[n] for n in ("khop", "co_the", "thieu")):
            kq, loc, chi_can_ho = kq2, loc2, True
    khop, co_the, thieu = kq["khop"], kq["co_the"], kq["thieu"]
    sx = loc.get("sap_xep")
    khong_xep = 0
    if sx:
        cot = "dt_tu" if sx.startswith("dt") else "don_gia_tu" if sx.startswith("don") else "gia_tu"
        khong_xep = sum(not b[cot] for b in khop)
        khop = [b for b in khop if b[cot]]
    them = {"ma_khop": [b["ma_bds"] for b in khop], "ma_co_the": [b["ma_bds"] for b in co_the], "ma_thieu": [b["ma_bds"] for b in thieu], "dieu_kien": kq["dk"], "loc": loc}
    trung = [b["ma_bds"] for b in khop if b["trung_het"]]
    gon = lambda ds: [b for b in ds if not b["trung_het"]]
    khop, co_the, thieu = gon(khop), gon(co_the), gon(thieu)
    n = y["so_luong"]
    a = khop[:n or 5]
    b_ = [] if n and a else co_the[:3 if a else 5]
    c = [] if n and a else thieu[:3 if a or b_ else 5]
    hien = a + b_ + c
    dk = "; ".join(kq["dk"]) or "không có điều kiện"
    dem = f"{len(khop)} tin khớp" + (f" (không tính {len(trung)} tin đăng trùng: {', '.join(trung)})" if trung else "")
    d = (["Nơi này chỉ có tin căn hộ chung cư, không có nhà riêng, nên tôi hiện căn hộ."] if chi_can_ho else []) + [f"Tìm theo: {dk}."]
    if khop:
        d.append((f"Hiện {len(a)} trong " if len(khop) > len(a) else "Có ") + dem + ":")
    else:
        d.append("Không có tin nào khớp chắc chắn.")
    i = 0
    for tieu_de, ds, tong in (("", a, 0), ("Có thể phù hợp, cần hỏi lại người đăng", b_, len(co_the)),
                              ("Chưa nêu giá, có thể phù hợp" if thieu and all(("gia", 1) in b["vi"] for b in thieu) else "Tin chưa nêu đủ thông tin, có thể phù hợp", c, len(thieu))):
        if ds and tieu_de:
            d.append(f"\n{tieu_de} ({len(ds)}/{tong} tin):")
        for b in ds:
            i += 1
            d.append(_dong(b, i))
    if n and a and (co_the or thieu):
        d.append(f"Ngoài ra có {len(co_the)} tin chưa chắc và {len(thieu)} tin chưa nêu đủ thông tin, chưa xếp hạng cùng.")
    if khong_xep:
        d.append(f"{khong_xep} tin khớp nhưng không nêu {'diện tích' if sx.startswith('dt') else 'giá'} nên không xếp hạng được.")
    sat, sai = ([], None) if n and a else kho.tim_gan(loc)
    m = 3 if len(khop) >= 3 else 5
    if sat:
        d.append(f"\nSát điều kiện, lệch trong {round(sai * 100)}% ({len(sat[:m])}/{len(sat)} tin):")
        for b in sat[:m]:
            i += 1
            d.append(_dong(b, i))
        hien = hien + sat[:m]
    them["ma_sat"] = [b["ma_bds"] for b in sat]
    if not hien and not n:
        nhom = kho.gan_nhat(loc)
        if nhom:
            d[-1] = "Không có căn nào khớp" + (", kể cả khi cho lệch 25%" if sai else "") + ". Các căn gần nhất:"
        for ten, ds in nhom:
            d.append(f"\n{ten}:")
            for b in ds:
                i += 1
                d.append(_dong(b, i))
            hien = hien + ds
        them["ma_gan_nhat"] = [b["ma_bds"] for b in hien]
    if not hien:
        goi_y = kho.goi_y_noi(loc)
        if goi_y:
            d.append("\nNếu nới điều kiện:\n" + "\n".join(f"- {x}" for x in goi_y))
            them["goi_y"] = goi_y
    them["ma_gan"] = gan = kho.chi_o_gan(loc)
    if gan:
        d.append(f"\nKhông tính {len(gan)} tin chỉ ở gần hoặc có nhắc tới {', '.join(loc.get('khu') or ['Vinhomes Smart City'])}: {', '.join(gan)}.")
    da = {b["ma_bds"] for b in hien}
    con = [b["ma_bds"] for b in khop + co_the + thieu + sat if b["ma_bds"] not in da]
    if con:
        d.append(f"\nCòn {len(con)} tin, nhắn \"xem thêm\" để xem tiếp.")
    _ghi_phien(yc, loc=loc, ds=[b["ma_bds"] for b in hien], chon=None, con=con)
    return ket_qua("dat", "\n".join(d), "ok" if hien else "khong_co", [nguon(b, i) for i, b in enumerate(hien, 1)], cb, {"bds": [ban_phieu(b) for b in hien]}, them=them)


def _giong(yc, y, t, cb, ma):
    g, (ds, sai, thieu) = kho.lay([ma])[0], kho.giong(ma, y["loc"])
    cb = [c for c in cb if not c.startswith("Tôi hiện toàn bộ")]
    ds = [{**b, "so_voi": ma} for b in ds]
    if thieu:
        cb.append(f"{ma} không nêu một con số rõ ràng về {' và '.join(thieu)} nên không so được phần đó.")
    if not ds:
        return ket_qua("dat", f"Không có tin nào cùng loại với {ma} mà giá và diện tích lệch trong 25%." if sai else f"{ma} không nêu rõ giá và diện tích nên tôi chưa tìm căn giống được.", "khong_co", canh_bao=cb, them={"ma_sat": []})
    hien = ds[:8]
    d = [f"Giống {ma} ({dong_tom_tat(g)}): cùng loại {LOAI[g['loai']].lower()}, giá và diện tích lệch trong {round(sai * 100)}%. Hiện {len(hien)} trong {len(ds)} tin, cùng quận xếp trước:"]
    d += [_dong(b, i) for i, b in enumerate(hien, 1)]
    _ghi_phien(yc, loc=t["loc"], ds=[b["ma_bds"] for b in hien], chon=None, con=[])
    return ket_qua("dat", "\n".join(d), nguon=[nguon(b, i) for i, b in enumerate(hien, 1)], canh_bao=cb, phieu={"bds": [ban_phieu(b) for b in hien]}, them={"ma_sat": [b["ma_bds"] for b in ds], "giong": ma})


def _xem_them(yc, t, cb):
    if not t.get("con"):
        return ket_qua("dat", "Không còn tin nào khác trong lần tìm vừa rồi.", "khong_co", canh_bao=cb)
    moi, dau = t["con"][:8], len(t["ds"])
    vi = {b["ma_bds"]: b for n in ("khop", "co_the", "thieu") for b in kho.tim(t["loc"])[n]}
    vi.update({b["ma_bds"]: b for b in kho.tim_gan(t["loc"])[0] if b["ma_bds"] not in vi})
    ds = [vi[m] for m in moi]
    _ghi_phien(yc, loc=t["loc"], ds=t["ds"] + moi, chon=None, con=t["con"][8:])
    d = [_dong(b, i) for i, b in enumerate(ds, dau + 1)] + ([f"\nCòn {len(t['con']) - 8} tin nữa."] if len(t["con"]) > 8 else [])
    return ket_qua("dat", "\n".join(d), nguon=[nguon(b, i) for i, b in enumerate(ds, dau + 1)], canh_bao=cb, phieu={"bds": [ban_phieu(b) for b in ds]}, them={"ma": moi})


def _thong_ke(yc, y, t, cb, loc):
    loc = {k: v for k, v in loc.items() if k != "sap_xep"}
    if loc.get("muc_dich") == "thue":
        return ket_qua("dat", f"Chưa đủ dữ liệu để thống kê giá thuê. Các tin cho thuê đang có: {', '.join(b['ma_bds'] for b in kho.tim({'muc_dich': 'thue'})['khop'])}.", "khong_co", canh_bao=cb)
    r = kho.thong_ke(loc, y["chi_so"], y["nhom"])
    ten = {"gia": "Giá bán", "don_gia": "Đơn giá", "dien_tich": "Diện tích"}[y["chi_so"]]
    f = {"gia": tien, "don_gia": lambda v: so_vn(v / TRIEU, 1) + " triệu/m²", "dien_tich": lambda v: so_vn(v) + " m²"}[y["chi_so"]]
    if not r["dong"]:
        return ket_qua("dat", f"Không có tin nào đủ số liệu để tính. Điều kiện: {'; '.join(r['dk'])}.", "khong_co", canh_bao=cb, them=r)
    d = [f"{ten}, {'; '.join(r['dk'])}. Tính trên {r['dung']} trong {r['tong']} tin."]
    d += [f"- {x['nhom'] + ' (' + str(x['so_tin']) + ' tin): ' if x['nhom'] else ''}trung bình {f(x['trung_binh'])}, ở giữa {f(x['trung_vi'])}, thấp nhất {f(x['thap_nhat'])} ({x['ma_thap']}), cao nhất {f(x['cao_nhat'])} ({x['ma_cao']})" for x in r["dong"]]
    if r["bo_qua"]:
        d.append(f"Không tính {len(r['bo_qua'])} tin vì không nêu một con số rõ ràng" + (f": {', '.join(r['bo_qua'])}." if len(r["bo_qua"]) <= 12 else "."))
    if r["trung"]:
        d.append(f"Bỏ {', '.join(r['trung'])} vì đăng trùng hệt tin khác.")
    doi = [b["ma_bds"] for b in kho.lay(r["ma_dung"]) if set(b["nghi_trung"]) & set(r["ma_dung"])]
    if doi:
        d.append(f"{', '.join(doi)} cùng một địa chỉ nhưng khác giá, tất cả đều được tính.")
    if any(x["so_tin"] < 3 for x in r["dong"]):
        d.append("Nhóm dưới 3 tin thì con số trung bình chỉ để tham khảo.")
    if not loc.get("loai") and not loc.get("bo") and y["nhom"] != "loai":
        d.append("Con số gộp nhiều loại nhà đất; muốn sát hơn hãy hỏi theo từng loại.")
    d.append("Đây là giá rao trong bộ tin này, không phải giá giao dịch hay giá thị trường.")
    _ghi_phien(yc, loc=loc, ds=t["ds"], chon=None, con=[])
    return ket_qua("dat", "\n".join(d), canh_bao=cb, them={**r, "chi_so": y["chi_so"], "loc": loc})


_SO = {f"{k}_{d}" for k in ("gia", "thue", "don_gia", "dt", "ngu", "tang", "wc", "mt") for d in ("tu", "den")}


def kiem_loc(loc):
    r = {}
    for k, v in (loc or {}).items():
        if v in (None, "", []):
            continue
        ok = (isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 if k in _SO else set(v) <= set(LOAI) if k in ("loai", "loai_tru") else set(v) <= set(QUAN) if k in ("quan", "quan_tru")
              else v in PHAP_LY or v == "chua_co_so" if k == "phap_ly" else v in ("ban", "thue") if k == "muc_dich" else v in ("HN", "VSC") if k == "bo" else isinstance(v, bool) if k in ("thang_may", "o_to", "khai_thac")
              else v in kho.SAP_XEP if k == "sap_xep" else isinstance(v, str) if k == "can" else isinstance(v, list) and all(isinstance(x, str) for x in v) if k in ("khu", "gan", "tu_khoa") else False)
        if not ok:
            raise ValueError(f"Bộ lọc không hợp lệ: {k}")
        r[k] = v
    return r


def bo_loc_co_san():
    dem = lambda c: {x["v"]: x["n"] for x in kho.hoi(f"SELECT {c} v, COUNT(*) n FROM bds WHERE {c} IS NOT NULL GROUP BY {c} ORDER BY n DESC")}
    g = kho.hoi("SELECT MIN(gia_tu) a, MAX(gia_den) b, MIN(dt_tu) c, MAX(dt_den) d FROM bds")[0]
    return {"quan": dem("COALESCE(quan, quan_suy_luan)"), "loai": [{"ma": k, "ten": LOAI[k], "so_tin": n} for k, n in dem("loai").items()],
            "phap_ly": [{"ma": k, "ten": PHAP_LY[k], "so_tin": n} for k, n in dem("phap_ly").items()], "muc_dich": dem("muc_dich"), "gia_vnd": [g["a"], g["b"]], "dt_m2": [g["c"], g["d"]],
            "sap_xep": list(kho.SAP_XEP), "ngay_tai": kho.ngay_tai()}


def danh_sach(loc=None, trang=1, moi_trang=20):
    kq = kho.tim(kiem_loc(loc))
    ds = [(n, b) for n in ("khop", "co_the", "thieu") for b in kq[n]]
    moi_trang = max(1, min(int(moi_trang), 100))
    dau = (max(1, int(trang)) - 1) * moi_trang
    return {"tong": {n: len(kq[n]) for n in ("khop", "co_the", "thieu")}, "trang": max(1, int(trang)), "dieu_kien": kq["dk"],
            "dong": [{**ban_phieu(b), "nhom": n, "quan": noi_o(b), "muc_dich": b["muc_dich"], "gia_hien": hien_gia(b), "dien_tich_hien": dien_tich(b), "don_gia_hien": hien_don_gia(b), "so_tang": b["so_tang"],
                      "phong_hien": phong(b), "nghi_trung": b["nghi_trung"]} for n, b in ds[dau:dau + moi_trang]]}


def chi_tiet(ma):
    ds = kho.lay([ma])
    if not ds:
        return None
    b = ds[0]
    return {**ban_phieu(b), "chu": chu_chi_tiet(b), "quan": noi_o(b), "muc_dich": b["muc_dich"], "gia_hien": hien_gia(b), "dien_tich_hien": dien_tich(b), "don_gia_hien": hien_don_gia(b), "nghi_trung": b["nghi_trung"],
            "thieu": b["thieu"], "chu_goc": b["chu_goc"], "nguon": nguon(b, 1)}
