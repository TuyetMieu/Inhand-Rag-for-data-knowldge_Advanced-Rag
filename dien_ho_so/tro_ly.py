import datetime as dt
import re
import sys
from typing import Optional, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from dien_ho_so import cau_hinh
from dien_ho_so.de_cu import NHOM, de_cu, de_cu_khach_moi, ho_so_khach, theo_thu_tu
from dien_ho_so import tu_soan
from dien_ho_so.dien import KhongDien, ban_do, dat_sua, ghi_bang, soan, xuat
from dien_ho_so.doc_tin_nhan import LoiModel, doc_tin, goi_model, kd
from dien_ho_so.mau_kho import CHUA_NOI
from dien_ho_so.gom_du_lieu import HOM_NAY, TIEN, la_ngay


TEN_GIAY = [
    ("huy_coc", r"(?:bien ban|van ban|thoa thuan|giay|hop dong|don)(?: \w+){0,4} (?:huy|cham dut|thanh ly)(?: \w+){0,4} coc|(?:huy|cham dut|thanh ly) (?:thoa thuan|hop dong) (?:dat )?coc"),
    ("uq_ban", r"(?:giay|van ban|hop dong) uy quyen(?: \w+){0,4} (?:chu nha|chu dat|ben ban|nguoi ban|ban nha|ban dat|ban can)"), ("uy_quyen", r"(?:giay|van ban|hop dong) uy quyen"),
    ("thue_nha", r"(?:hop dong|hd) (?:cho )?thue(?: (?:nha|can ho|phong|chung cu|can))?(?: o)?"), ("moi_gioi", r"(?:hop dong|hd) (?:\w+ )?moi gioi"),
    ("pl_dieu_chinh", r"phu luc (?:\w+ ){0,2}dieu chinh (?:\w+ ){0,3}(?:thanh toan|tien do)(?: thanh toan)?"), ("pl_sua_doi", r"phu luc (?:\w+ ){0,3}(?:sua doi|bo sung|dieu chinh)(?:,? bo sung)?(?: hop dong(?: mua ban)?)?"),
    ("dong_y_vc", r"(?:van ban|giay|cam ket)(?: \w+){0,3} dong y(?: \w+){0,4} (?:vo|chong)|(?:van ban|giay)(?: \w+){0,2} (?:vo|chong|vo chong) dong y"), ("cam_ket_tsr", r"(?:cam ket|van ban|giay)(?: \w+){0,4} tai san rieng"),
    ("don_gia_han", r"(?:don|giay|cong van|de nghi|van ban)(?: \w+){0,5} (?:gia han|gian no|khat no|lui (?:\w+ )?(?:han|ngay)(?: tra| dong| nop| thanh toan))(?: thanh toan| tra tien| dong tien)?"), ("tb_nhac_tt", r"(?:thong bao|thu|giay|cong van)(?: \w+){0,2} (?:nhac(?: no| thanh toan| dong tien| nop tien)?|(?:thanh toan )?qua han)\b(?: thanh toan)?"),
    ("dan_khach", r"(?:bien ban|giay|phieu)(?: \w+){0,3} (?:dan khach|xem nha|xem can)(?: (?:di )?xem (?:nha|can))?"), ("phieu_tu_van", r"phieu tu van(?: san pham)?"),
    ("xac_nhan_vc", r"(?:van ban|giay)(?: \w+){0,2} xac nhan(?: \w+){0,2} (?:vo|chong|nguoi con lai)\b"), ("xac_nhan_tien", r"(?:giay|phieu) xac nhan (?:da )?(?:nhan |chuyen )?tien(?! (?:dat )?coc)"),
    ("tb_nhan_nha", r"(?:thong bao|thu moi|giay moi)(?: \w+){0,2} (?:ban giao|nhan nha)(?: nha| can ho)?"), ("bg_thiet_bi", r"(?:bien ban |phieu )?(?:giao nhan|ban giao) (?:\w+ ){0,3}(?:thiet bi|chia khoa|noi that|do dac)(?: va (?:chia khoa|thiet bi))?"),
    ("thu_tu_van", r"(?:thu|ban|email|van ban|tai lieu) tu van|\b(?:thu|email) (?:gui |cho )+(?:khach|anh|chi|co|chu)\b(?=.*(?:tom tat|luu y|gioi thieu|thong tin|tu van|can nay|can nha))"), ("phieu_vay", r"(?:phieu|don)(?: \w+){0,5} vay(?: von| ngan hang| tien)?"), ("giao_nhan_hd", r"giao nhan hop dong"),
    ("hoan_thanh_sua", r"(?:bien ban|giay|phieu)(?: \w+){0,2} (?:hoan thanh|nghiem thu|da)(?: \w+){0,2} sua(?: chua)?"), ("yeu_cau_sua", r"(?:bien ban|giay|phieu|don)(?: \w+){0,3} sua chua"),
    ("pl_tien_do", r"phu luc (?:\w+ )?tien do(?: thanh toan)?"), ("pl_gia_ban", r"phu luc (?:\w+ )?gia(?: ban)?"),
    ("pl_san_pham", r"phu luc (?:\w+ ){0,2}(?:san pham|thong tin can|can ho)"), ("phieu_thong_tin", r"phieu thong tin(?: khach(?: hang)?)?"),
    ("kiem_tra_trung", r"phieu (?:kiem tra|xac nhan can) (?:\w+ ){0,3}trung"), ("da_nhan_coc", r"xac nhan (?:da )?nhan (?:du )?(?:tien )?(?:dat )?coc"),
    ("giao_nhan_tien", r"(?:giay |bien ban |phieu )?(?:giao nhan|bien nhan|nhan) tien(?! (?:dat )?coc)"),
    ("phieu_thu", r"phieu thu(?! nhan)(?: tien)?(?: dat)?(?: coc)?|bien nhan (?:tien )?(?:dat )?coc"),
    ("giu_cho", r"(?:thoa thuan|phieu|giay|hop dong) giu cho"), ("dat_coc", r"(?:thoa thuan|hop dong|hd|giay) dat coc"),
    ("thong_bao_thanh_toan", r"thong bao (?:thanh toan|nop tien|dong tien)"),
    ("du_dk_ban_giao", r"(?:du )?dieu kien ban giao"), ("ban_giao", r"bien ban (?:kiem tra,? )?(?:nghiem thu )?(?:va )?ban giao(?! giay chung nhan| so| gcn)"),
    ("giao_nhan_gcn", r"(?:giao nhan|ban giao) (?:giay chung nhan|gcn|so hong|so do)"), ("dang_ky_bien_dong", r"(?:don )?dang ky bien dong|don sang ten"),
    ("hdmb", r"(?:lap|lam|dien|soan|xuat|tao|viet|them|can|xin|gui|cho xem) (?:(?!ky )\w+ ){0,3}?(?:hop dong mua ban|hdmb)"),
]
MOC = [("nhan_gcn", r"nhan (?:so|gcn|giay chung nhan)"), ("nop_ho_so_sang_ten", r"sang ten"), ("ban_giao", r"ban giao"), ("ky_hdmb", r"hop dong mua ban|hdmb"),
       ("dat_coc", r"dat coc|\bcoc\b"), ("giu_cho", r"giu cho")]
THEM = [("tai_san_rieng", r"tai san rieng"), ("dong_so_huu", r"dong so huu|dung ten chung"), ("doanh_nghiep", r"doanh nghiep|cong ty (?:mua|dung ten)"),
        ("vay", r"\bvay\b"), ("moi_gioi", r"moi gioi"), ("uy_quyen", r"uy quyen"), ("chung_cu", r"chung cu|can ho"), ("thap_tang", r"biet thu|lien ke|shophouse")]


class TrangThai(TypedDict, total=False):
    tin: str
    hom_nay: str
    y_dinh: str
    ma_kh: Optional[str]
    giay: list
    doc: dict
    tin_dot: str
    dat: dict
    dat_moi: dict
    phieu: list
    rieng: dict
    goi_y: list
    mua_lai: Optional[dict]
    giay_ro: Optional[list]
    than: dict
    than_ro: Optional[dict]
    sua_doc: dict
    sua_ro: Optional[dict]
    lam_moi: Optional[list]
    yc_sua: Optional[dict]
    ghi: list
    loi_de_cu: str
    tep: list
    tra_loi: str


def tim_giay(tin):
    s, ra = kd(tin), []
    for ma, mau in TEN_GIAY:
        if re.search(mau, s):
            ra.append(ma)
            s = re.sub(mau, " ", s)
    return ra


def _ngay(s):
    return dt.date.fromisoformat(s["hom_nay"])


RIENG = ("so_tien", "ngay_ky")
CAU_HOI = r"\?|\b(?:gi|nao|bao nhieu|khi nao)\b"


def _tach(doc):
    ch = lambda co: {"truong": {k: v for k, v in doc["truong"].items() if (k in RIENG) == co}, "suy_ra": {k: v for k, v in doc["suy_ra"].items() if (k in RIENG) == co},
                     "can_xac_nhan": [x for x in doc["can_xac_nhan"] if (x["khoa"] in RIENG) == co]}
    return ch(False), ch(True)


def _ghep(a, b):
    return {"truong": {**a["truong"], **b["truong"]}, "suy_ra": {**a["suy_ra"], **b["suy_ra"]}, "can_xac_nhan": a["can_xac_nhan"] + b["can_xac_nhan"]}


def dong_ngay(phieu):
    ng = {p["ten"]: (x["gia_tri"], x["nguon"] == HOM_NAY) for p in phieu for x in p["muc"] if x["khoa"] == "lap" and x["trang_thai"] == "co"}
    if not ng:
        return ""
    viet = lambda x: x[0] + (" (hôm nay)" if x[1] else "")
    return "Ngày lập giấy: " + (viet(next(iter(ng.values()))) if len(set(ng.values())) == 1 else "; ".join(f"{t} {viet(x)}" for t, x in ng.items())) + "."


def nut_doc_tin(goi):
    def f(s):
        xoa = {"phieu": [], "tep": [], "tra_loi": "", "dat_moi": {}, "goi_y": [], "loi_de_cu": "", "ghi": [], "yc_sua": None}
        try:
            d = doc_tin(s["tin"], _ngay(s), goi)
        except LoiModel as e:
            return {**xoa, "phieu": s.get("phieu") or [], "y_dinh": "loi", "tra_loi": f"Chưa đọc được tin nhắn: {e}"}
        t = dict(d["truong"])
        cu = s.get("doc") or {"truong": {}, "suy_ra": {}, "can_xac_nhan": []}
        ma, giay_noi = t.pop("ma_kh", None), list(s.get("giay_ro") or []) or [g for g in tim_giay(s["tin"]) if g not in CHUA_NOI]
        if not giay_noi and t.get("giay"):
            giay_noi = [t["giay"]]
        t.pop("giay", None)
        ten_cu, ten_moi = cu["truong"].get("ho_ten"), t.get("ho_ten")
        doi = (ma and ma != s.get("ma_kh")) or (not ma and not s.get("ma_kh") and ten_cu and ten_moi and kd(ten_cu) != kd(ten_moi)) \
            or (not ma and s.get("ma_kh") and re.search(r"khach moi", kd(s["tin"])))
        ma_ra = ma if doi or ma else s.get("ma_kh")
        if doi:
            cu, giay_cu, dat, tin_dot, rieng = {"truong": {}, "suy_ra": {}, "can_xac_nhan": []}, [], {}, "", {}
        else:
            rieng = dict(s.get("rieng") or {})
            giay_cu, dat, tin_dot = s.get("giay") or [], s.get("dat") or {}, s.get("tin_dot") or ""
        dang_soan = bool(s.get("phieu")) and not doi
        y = d["y_dinh"]
        if y in ("hoi_dap", "de_cu") and giay_noi and not re.search(CAU_HOI, kd(s["tin"])):
            y = "dien_giay"
        if y != "dien_giay" and not doi:
            giay_noi = []
        if dang_soan and giay_noi and set(giay_noi) != set(giay_cu):
            chung, r0 = _tach(cu)
            for x in giay_cu:
                if x not in giay_noi:
                    rieng.setdefault(x, r0)
            quay_lai = next((x for x in giay_noi if x in giay_cu), None)
            cu = _ghep(chung, rieng.get(quay_lai, r0)) if quay_lai else chung
            for x in giay_noi:
                rieng.pop(x, None)
            giay_noi = giay_cu + [x for x in giay_noi if x not in giay_cu]
        elif giay_noi and set(giay_noi) != set(giay_cu):
            cu = {"truong": {k: v for k, v in cu["truong"].items() if k not in ("so_tien", "ngay_ky")}, "suy_ra": cu["suy_ra"],
                  "can_xac_nhan": [x for x in cu["can_xac_nhan"] if x["khoa"] not in ("so_tien", "ngay_ky")]}
            dat, rieng = {}, {}
            tin_dot = ""
        moi = {x["khoa"] for x in d["can_xac_nhan"]}
        doc = {"truong": {**{k: v for k, v in cu["truong"].items() if k not in moi}, **t},
               "suy_ra": {**{k: v for k, v in cu["suy_ra"].items() if k not in t}, **d["suy_ra"]},
               "can_xac_nhan": [x for x in cu["can_xac_nhan"] if x["khoa"] not in t and x["khoa"] not in moi] + d["can_xac_nhan"]}
        than = {k: v for k, v in ((s.get("than") or {}) if dang_soan else {}).items() if k not in (s.get("lam_moi") or [])}
        sua_doc = {k: v for k, v in ((s.get("sua_doc") or {}) if dang_soan else {}).items() if k not in (s.get("lam_moi") or [])}
        return {**xoa, "than": {**than, **(s.get("than_ro") or {})}, "sua_doc": {**sua_doc, **(s.get("sua_ro") or {})}, "phieu": s["phieu"] if dang_soan and y != "dien_giay" else [], "rieng": rieng, "y_dinh": y, "ma_kh": ma_ra, "giay": giay_noi or giay_cu, "doc": doc, "dat": dat,
                "tin_dot": s["tin"] if re.search(r"\bdot (?:so )?\d\b", kd(s["tin"])) else tin_dot}
    return f


def _de_cu(s):
    c = kd(s["tin"])
    them = {k for k, m in THEM if re.search(m, c)}
    moc = next((k for k, m in MOC if re.search(m, c)), None)
    if s.get("ma_kh"):
        k = de_cu(s["ma_kh"], _ngay(s), them)
        if moc and moc != k["moc"] and s["y_dinh"] == "de_cu":
            _, dk = ho_so_khach(s["ma_kh"], _ngay(s))
            m = de_cu_khach_moi(moc, dk | them)
            k = {**k, **{x: m[x] for x in ("moc", "ten_moc", "giai_doan", "dot", "bat_buoc", "theo_truong_hop", "bo_sung", "can_xem_lai_mau")},
                 "luu_y": k["luu_y"] + [f"Đang xem mốc bạn hỏi; mốc hiện tại của khách là {k['ten_moc']}."]}
        return k
    hn = s["doc"]["truong"].get("hon_nhan")
    return de_cu_khach_moi(moc or "giu_cho", them | ({"ket_hon"} if hn == "Đã kết hôn" else {"doc_than"} if hn else set()))


def nut_de_cu(s):
    try:
        k = _de_cu(s)
    except LookupError as e:
        return {"tra_loi": str(e)}
    d = [f"{k['ma_kh'] or 'Khách mới'}{' – ' + k['ho_ten'] if k['ho_ten'] else ''}. Giai đoạn: {k['ten_moc']}" + (f", đợt thanh toán {k['dot']}" if k["dot"] else "")]
    if k["tam_dung"]:
        d.append("TẠM DỪNG: chưa được điền giấy cho khách này.")
    d += ["Lưu ý: " + x for x in k["luu_y"]]
    ds = theo_thu_tu(k)
    dong = lambda x: f"  - {x['ten']}" + (" (đã có)" if x["da_co"] else "") + (" (mẫu đang khóa, chờ pháp chế sửa)" if x["khoa_dien"] else " (tôi điền được)" if x["ma_ban_do"] else "")
    for nhom, ten in NHOM:
        g = [dong(x) for n, x in ds if n == nhom and not x["ve_tien"]]
        d += [f"{ten}:"] + g if g else []
    g = [dong(x) + (" – bắt buộc" if n == "bat_buoc" else "") for n, x in ds if x["ve_tien"]]
    d += ["Hồ sơ về tiền (làm sau):"] + g if g else []
    if not any(k[n] for n in ("bat_buoc", "theo_truong_hop", "bo_sung")):
        d.append("Không còn giấy nào phải làm.")
    duoc = [(n, x) for n, x in ds if x["ma_ban_do"] and not x["khoa_dien"] and not x["da_co"]]
    dang = {p["giay"] for p in s.get("phieu") or []}
    phai = {x["ma_ban_do"] for n, x in duoc if n == "bat_buoc"}
    goi_y = [] if k["tam_dung"] else [{"giay": x, "ten": ban_do(x)["ten"], **({"bat_buoc": True} if x in phai else {})} for x in dict.fromkeys(x["ma_ban_do"] for _, x in duoc) if x not in dang]
    d += [("Nhắn “soạn đi” để tôi làm các giấy bắt buộc, hoặc" if any(x.get("bat_buoc") for x in goi_y) else "Nhắn “soạn đi” hoặc") + " bấm vào tên giấy. Chưa bảo thì tôi chưa làm file."] if goi_y else []
    return {"tra_loi": "\n".join(d), "goi_y": goi_y}


def nut_soan(s):
    giay, d = list(s.get("giay") or []), [s["loi_de_cu"], "Tôi đã soạn sẵn:"] if s.get("loi_de_cu") else []
    chung, _ = _tach(s["doc"])
    dat = {**(s.get("dat") or {}), **(s.get("dat_moi") or {})}
    try:
        if not giay:
            k = _de_cu(s)
            giay = [x["ma_ban_do"] for _, x in theo_thu_tu(k) if x["ma_ban_do"] and not x["khoa_dien"] and not x["da_co"]]
            giay = list(dict.fromkeys(giay))
            if k["tam_dung"] or not giay:
                return {"phieu": [], "tra_loi": "\n".join([f"Giai đoạn {k['ten_moc']}: chưa có giấy nào tôi điền được."] + k["luu_y"] + ["Bạn cho biết tên giấy cần điền."] * (not k["tam_dung"]))}
            d.append(f"Bạn chưa nói rõ giấy nào nên tôi soạn các giấy của giai đoạn {k['ten_moc']}.")
        phieu, than, ghi, bc = [], dict(s.get("than") or {}), [], tu_soan.BOI_CANH.get()
        than, dat = tu_soan.ghi_doan(than, dat)
        if s.get("yc_sua") and s["yc_sua"]["giay"] in than:
            than[s["yc_sua"]["giay"]], ghi = tu_soan.sua_than(s["yc_sua"]["giay"], than[s["yc_sua"]["giay"]], {**(bc or {}), "tin": s["yc_sua"]["tin"]}, _ngay(s))
        for g in giay:
            if g not in than and (g in tu_soan.KHUNG or g in tu_soan.O_MAU):
                if g in tu_soan.KHUNG:
                    than[g], o, x = tu_soan.viet(g, bc, _ngay(s))
                    ghi += x
                else:
                    than[g], o = {}, tu_soan.doc_o(g, bc, _ngay(s))
                dat = {**o, **dat}
            try:
                p = soan(g, s.get("ma_kh"), s.get("tin_dot") or s["tin"], dat, _ngay(s), _ghep(chung, s["rieng"][g]) if g in (s.get("rieng") or {}) else s["doc"], s.get("mua_lai"), than.get(g))
            except KhongDien as e:
                d.append(f"Không điền được: {e}")
                continue
            except ValueError as e:
                return {"dat_moi": {}, "tra_loi": f"Giá trị nhập chưa đúng, chưa ghi nhận: {e}"}
            dat_sua(p, (s.get("sua_doc") or {}).get(g))
            ghi_bang(p)
            phieu.append(p)
    except LookupError as e:
        return {"phieu": [], "tra_loi": str(e)}
    for p in phieu:
        hoi = [x for x in p["muc"] if x["trang_thai"] == "hoi_lai"]
        thieu = [x for x in p["muc"] if x["trang_thai"] == "thieu"]
        d.append(f"{p['ten']} – {p['ma_kh'] or 'khách mới'} {p['khach'] or ''}: điền {len(p['o'])} ô, để trống {p['o_trong']} ô. Bảng xác nhận: ket_qua/{p['id']}.html")
        d += [f"  PHẢI XÁC NHẬN {x['nhan']} [{x['khoa']}] = {x['gia_tri']}: {x['ly_do']}" for x in hoi]
        dau = ("lap", "gc.tien", "dc.tien", "tb.dot", "gc.", "dc.", "tb.", "tra.", "ban.dai", "ban.dd_cccd", "gcn.so", "bg.", "dia_diem", "mua.")
        hang = lambda x: next((i for i, a in enumerate(dau) if x["khoa"].startswith(a)), None)
        can = sorted((x for x in thieu if hang(x) is not None), key=hang)
        if can:
            d.append("  Còn thiếu: " + "; ".join(f"{x['nhan']} [{x['khoa']}]" + (f" ({x['ly_do']})" if x["ly_do"] else "") for x in can[:8]) + (f"; và {len(thieu) - min(len(can), 8)} mục khác trong bảng" if len(thieu) > min(len(can), 8) else ""))
    if dong_ngay(phieu):
        d.append(dong_ngay(phieu))
    return {"phieu": phieu, "giay": [p["giay"] for p in phieu] or giay, "loi_de_cu": "", "dat": dat, "dat_moi": {}, "than": than, "yc_sua": None, "ghi": ghi, "tra_loi": "\n".join(d)}


def nut_cho_duyet(s):
    r = interrupt({"tra_loi": s["tra_loi"], "phieu": [{"id": p["id"], "ma_xac_nhan": p["ma_xac_nhan"]} for p in s["phieu"]]})
    if r.get("viec") == "bo_sung":
        return Command(goto="soan", update={"dat_moi": r.get("dat", {}), "goi_y": [], **({"mua_lai": r["mua_lai"]} if r.get("mua_lai") else {})})
    if r.get("viec") == "sua_than":
        return Command(goto="soan", update={"yc_sua": r["sua"], "goi_y": [], **({"mua_lai": r["mua_lai"]} if r.get("mua_lai") else {})})
    if r.get("viec") == "sua_doc":
        return Command(goto="soan", update={"sua_doc": r["sua"], "goi_y": [], **({"mua_lai": r["mua_lai"]} if r.get("mua_lai") else {})})
    if r.get("viec") == "bo_giay":
        con = [p["giay"] for p in s["phieu"] if p["giay"] not in r["giay"]]
        if con:
            return Command(goto="soan", update={"giay": con, "goi_y": []})
    if r.get("viec") == "dong_y":
        return Command(goto="xuat", update={"goi_y": []})
    return Command(goto=END, update={"phieu": [], "goi_y": [], "tra_loi": "Đã hủy, chưa tạo file nào."})


def nut_xuat(s):
    d, tep = [], []
    for p in s["phieu"]:
        try:
            f = xuat(p, p["ma_xac_nhan"])
            tep.append(str(f))
            d.append(f"Đã tạo {p['ten']}: {f}")
        except KhongDien as e:
            d.append(f"Chưa tạo {p['ten']}: {e}")
    return {"tep": tep, "phieu": [p for p in s["phieu"] if not any(p["id"] in t for t in tep)], "tra_loi": "\n".join(d)}


def nut_ngoai(s):
    return {"tra_loi": "Câu này thuộc phần hỏi đáp (luật, tiến độ, số tiền), không phải đề cử hay điền giấy. Hãy hỏi ở trợ lý hỏi đáp của bds_rag."}


def dung(goi=goi_model):
    g = StateGraph(TrangThai)
    g.add_node("doc_tin", nut_doc_tin(goi))
    g.add_node("de_cu", nut_de_cu)
    g.add_node("soan", nut_soan)
    g.add_node("cho_duyet", nut_cho_duyet, destinations=("soan", "xuat", END))
    g.add_node("xuat", nut_xuat)
    g.add_node("ngoai_pham_vi", nut_ngoai)
    g.add_edge(START, "doc_tin")
    g.add_conditional_edges("doc_tin", lambda s: {"de_cu": "de_cu", "dien_giay": "soan", "loi": "cho_duyet" if s.get("phieu") else END}.get(s["y_dinh"], "ngoai_pham_vi"),
                            ["de_cu", "soan", "ngoai_pham_vi", "cho_duyet", END])
    g.add_conditional_edges("soan", lambda s: "cho_duyet" if s["phieu"] else END, ["cho_duyet", END])
    con_nhap = lambda s: "cho_duyet" if s.get("phieu") else END
    g.add_conditional_edges("de_cu", lambda s: "soan" if s["y_dinh"] == "dien_giay" else con_nhap(s), ["soan", "cho_duyet", END])
    g.add_conditional_edges("ngoai_pham_vi", con_nhap, ["cho_duyet", END])
    g.add_conditional_edges("xuat", con_nhap, ["cho_duyet", END])
    return g.compile(checkpointer=InMemorySaver())


DONG_Y = r"(?:toi )?(?:dong y|xac nhan|duyet|ok|oke|xuat(?: file| word| di)?)(?: xuat)?(?: nhe| di| nha)?[.! ]*"
HUY = r"(?:huy|thoi|bo qua|khong xuat)(?: di| nhe)?[.! ]*"


def sua_theo_nhan(phieu, tin):
    ra = {}
    for cau in re.split(r"[;\n]", tin):
        if not cau.strip():
            continue
        m = re.fullmatch(r"\s*(?:(?:sửa|đổi|điền|cập nhật|ghi|thêm)\s+(?:lại\s+)?)?(.+?)\s*(?:\bthành\b|\blà\b|:|=)\s*(.+?)[.\s]*", cau, re.I)
        if not m:
            return {}
        n, v = kd(m[1]).strip(), m[2]
        ds = {x["khoa"]: kd(x["nhan"]) for p in phieu for x in p["muc"] if not (x["nguon"] or "").startswith("Tính") and not x["khoa"].startswith("than.")}
        khop = [k for k, t in ds.items() if t == n] or [k for k, t in ds.items() if " " in n and re.search(rf"\b{re.escape(n)}\b", t)]
        if len(khop) == 1 and TIEN.match(khop[0]) and (t := re.fullmatch(r"(\d{1,4}(?:[.,]\d{1,2})?)\s*(triệu|tr|tỷ|tỉ)(?:\s*(?:đồng|vnđ|đ))?", v, re.I)):
            v = str(round(float(t[1].replace(",", ".")) * (10 ** 6 if t[2].lower().startswith("tr") else 10 ** 9)))
        if len(khop) != 1 or la_ngay(khop[0]) and not re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", v) or TIEN.match(khop[0]) and not re.fullmatch(r"[\d.\s]+(?:đồng|vnđ|đ)?", v, re.I):
            return {}
        ra[khop[0]] = v
    return ra


def _dang_cho(app, cfg):
    return any(t.interrupts for t in app.get_state(cfg).tasks)


def xuat_nhap(app, phien):
    cfg = {"configurable": {"thread_id": phien}}
    return dict(app.get_state(cfg).values) if _dang_cho(app, cfg) else None


def nap_nhap(app, phien, gia_tri):
    cfg = {"configurable": {"thread_id": phien}, "recursion_limit": 40}
    app.checkpointer.delete_thread(phien)
    if gia_tri and gia_tri.get("phieu"):
        app.update_state(cfg, gia_tri, as_node="soan")
        app.invoke(None, cfg)
    return _dang_cho(app, cfg)


def gui(app, tin, phien="mac_dinh", hom_nay=None, viec=None, dat=None, giay=None, mua_lai=None, than=None, lam_moi=None, sua=None, sua_ro=None):
    cfg = {"configurable": {"thread_id": phien}, "recursion_limit": 40}
    cho = _dang_cho(app, cfg)
    cap = dict(re.findall(r"^\s*([a-z]\w*(?:\.\w+)?)\s*=\s*(.+?)\s*$", tin, re.M))
    vao = {"tin": tin, "hom_nay": str(hom_nay or cau_hinh.hom_nay()), "giay_ro": giay, "mua_lai": mua_lai, "than_ro": than, "lam_moi": lam_moi, "sua_ro": sua_ro}
    if giay:
        pass
    elif viec:
        if not cho:
            return {"tra_loi": "Hiện không có phiếu nào đang chờ duyệt.", "cho_duyet": False, "tep": [], "phieu": [], "doc": {}, "goi_y": []}
        vao = Command(resume={"viec": viec, "dat": dat or {}, "mua_lai": mua_lai, "sua": sua})
    elif cho and re.fullmatch(DONG_Y, kd(tin).strip()):
        vao = Command(resume={"viec": "dong_y"})
    elif cho and re.fullmatch(HUY, kd(tin).strip()):
        vao = Command(resume={"viec": "huy"})
    elif cho and re.match(r"(?:bo|xoa|khong can|khong lam) ", kd(tin).strip()) and set(tim_giay(tin)) & {p["giay"] for p in app.get_state(cfg).values["phieu"]}:
        vao = Command(resume={"viec": "bo_giay", "giay": tim_giay(tin)})
    elif cho and (theo := sua_theo_nhan(app.get_state(cfg).values["phieu"], tin)):
        vao = Command(resume={"viec": "bo_sung", "dat": theo})
    elif cho and cap and len(cap) == len([x for x in tin.splitlines() if x.strip()]):
        vao = Command(resume={"viec": "bo_sung", "dat": cap})
    elif not cho and re.fullmatch(f"{DONG_Y}|{HUY}", kd(tin).strip()):
        return {"tra_loi": "Hiện không có phiếu nào đang chờ duyệt.", "cho_duyet": False, "tep": [], "phieu": [], "doc": {}, "goi_y": []}
    s = app.invoke(vao, cfg)
    return {"ghi": s.get("ghi") or [], "tra_loi": s.get("tra_loi", ""), "cho_duyet": _dang_cho(app, cfg), "tep": s.get("tep") or [], "phieu": s.get("phieu") or [], "doc": s.get("doc") or {},
            "goi_y": s.get("goi_y") or []}


def main():
    ten = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv[:-1] else None
    from dien_ho_so.doc_tin_nhan import mo_hinh
    try:
        m = mo_hinh(ten)
    except LoiModel as e:
        raise SystemExit(str(e))
    app = dung(lambda tin, n: goi_model(tin, n, ten))
    print(f"Trợ lý hồ sơ – {m['ten']}. Hôm nay {cau_hinh.hom_nay():%d/%m/%Y}; giai đoạn của khách tính tới hôm nay. Gõ 'thoát' để dừng."
          + " Chỉ nhắn dữ liệu giả lập: tin nhắn được gửi lên mạng.")
    while True:
        try:
            tin = input("\nBạn: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if kd(tin) in ("thoat", "exit", "quit"):
            break
        if tin:
            r = gui(app, tin)
            print("\n" + r["tra_loi"] + ("\n→ Xem bảng xác nhận rồi gõ: đồng ý | hủy | khóa=giá trị để bổ sung" if r["cho_duyet"] else ""))


if __name__ == "__main__":
    main()
