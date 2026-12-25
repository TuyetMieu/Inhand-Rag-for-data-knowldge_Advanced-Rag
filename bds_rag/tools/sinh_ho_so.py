import collections
import copy
import csv
import datetime
import os
import re
import sys

import zipfile

import docx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DATASET_DIR
from tools.doi_chieu import XLSX, cccd_text, excel_rows, fmt_date, plain
from tools.gen_metadata import stage_of

LP = "\\\\?\\"
FORM = os.path.join(str(DATASET_DIR), "Form Data")
MOCK = os.path.join(str(DATASET_DIR), "Mock Data")
LOG = os.path.join(ROOT, "data", "nhat_ky_thay_doi_dataset.csv")
NA = "[chưa có dữ liệu]"
NGAY_SINH = datetime.date.today().strftime("%d/%m/%Y")
GAP = re.compile(r"(?<![.…_])(?:…|\.{3,}+|_{3,}+)(?:[ \t\u00a0]*+(?:…|\.{2,}+|_{2,}+))*+")

_DV = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _ba_so(n, day_du):
    tr, ch, dv = n // 100, n // 10 % 10, n % 10
    out = []
    if day_du or tr:
        out += [_DV[tr], "trăm"]
    if ch == 0:
        if dv and (day_du or tr):
            out.append("lẻ")
    elif ch == 1:
        out.append("mười")
    else:
        out += [_DV[ch], "mươi"]
    if dv:
        if dv == 1 and ch > 1:
            out.append("mốt")
        elif dv == 5 and ch:
            out.append("lăm")
        elif dv == 4 and ch > 1:
            out.append("tư")
        else:
            out.append(_DV[dv])
    return out


def doc_so(n):
    n = int(round(n))
    if n == 0:
        return "Không đồng"
    units = ["", "nghìn", "triệu", "tỷ", "nghìn tỷ"]
    nhom = []
    while n:
        nhom.append(n % 1000)
        n //= 1000
    words = []
    for i in range(len(nhom) - 1, -1, -1):
        if nhom[i] == 0:
            continue
        words += _ba_so(nhom[i], day_du=i != len(nhom) - 1)
        if units[i]:
            words.append(units[i])
    s = " ".join(words) + " đồng"
    return s[0].upper() + s[1:]


def tien(n):
    return f"{int(round(n)):,}".replace(",", ".")


def load_th():
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, data_only=True, read_only=True)
    out = collections.defaultdict(dict)
    if "TH_bo_sung" not in wb.sheetnames:
        return out
    for r in list(wb["TH_bo_sung"].iter_rows(values_only=True))[3:]:
        if r and r[0]:
            out[r[0]][r[3]] = r[4]
            out[r[0]]["_tinh_huong"] = r[1]
    return out


def dstr(v):
    d = fmt_date(v)
    return d.strftime("%d/%m/%Y") if d else NA


def ctx_for(kh, X, TH):
    x = X[kh]
    g = lambda k: x.get(k)
    cdt = TH.get("CHUNG", {})
    c = {
        "ma_kh": kh, "ten": g("TT_Khách.Họ và tên"), "gioi_tinh": g("TT_Khách.Giới tính"),
        "ngay_sinh": dstr(g("TT_Khách.Ngày sinh")),
        "nam_sinh": str(fmt_date(g("TT_Khách.Ngày sinh")).year) if fmt_date(g("TT_Khách.Ngày sinh")) else NA,
        "cccd": cccd_text(g("TT_Khách.CCCD")) or NA, "ngay_cap": dstr(g("TT_Khách.Ngày cấp CCCD")),
        "noi_cap": g("TT_Khách.Nơi cấp CCCD") or NA, "dia_chi": g("TT_Khách.Địa chỉ thường trú") or NA,
        "sdt": str(g("TT_Khách.SĐT") or NA), "email": g("TT_Khách.Email") or NA,
        "hon_nhan": g("TT_Khách.Tình trạng hôn nhân") or NA,
        "vo_chong": g("TT_Khách.Họ tên vợ/chồng"), "cccd_vc": cccd_text(g("TT_Khách.CCCD vợ/chồng")),
        "so_dkkh": g("TT_Khách.Số ĐKKH"), "ngay_dkkh": dstr(g("TT_Khách.Ngày ĐKKH")),
        "uq": str(g("TT_Khách.Có ủy quyền?") or "").startswith("Có"),
        "nguoi_uq": g("TT_Khách.Người được ủy quyền"), "cccd_uq": cccd_text(g("TT_Khách.CCCD người được ủy quyền")),
        "so_uq": g("TT_Khách.Số văn bản ủy quyền"),
        "du_an": g("TT_Mua.Dự án"), "cdt": g("TT_Mua.Chủ đầu tư"), "phan_khu": g("TT_Mua.Phân khu"),
        "truc": g("TT_Mua.Trục đường"), "ma_can": g("TT_Mua.Mã căn"), "loai_hinh": g("TT_Mua.Loại hình"),
        "loai_can": g("TT_Mua.Loại căn"), "tcbg": g("TT_Mua.TCBG"),
        "dt_dat": g("TT_Mua.DT đất (m²)"), "dtxd": g("TT_Mua.DTXD (m²)"),
        "gia_truoc_vat": g("TT_Mua.Giá bán trước VAT"), "vat": g("TT_Mua.VAT"), "kpbt": g("TT_Mua.KPBT"),
        "ngay_giu_cho": dstr(g("TK_Giao dịch.Ngày giữ chỗ")), "so_giu_cho": g("TK_Giao dịch.Số phiếu giữ chỗ"),
        "tien_giu_cho": g("TK_Giao dịch.Tiền giữ chỗ"), "ngay_coc": dstr(g("TK_Giao dịch.Ngày đặt cọc")),
        "so_coc": g("TK_Giao dịch.Số HĐ đặt cọc"), "tien_coc": g("TK_Giao dịch.Tiền đặt cọc"),
        "ngay_hdmb": dstr(g("TK_Giao dịch.Ngày ký HĐMB")), "so_hdmb": g("TK_Giao dịch.Số HĐMB"),
        "gia_hdmb": g("TK_Giao dịch.Giá trị HĐMB"),
        "moi_gioi": str(g("TK_Giao dịch.Qua môi giới?") or "").startswith("Có"),
        "dai_ly": g("TK_Giao dịch.Đại lý"), "ten_mg": g("TK_Giao dịch.Môi giới"),
        "vay": str(g("TK_Giao dịch.Vay ngân hàng?") or "").startswith("Có"),
        "ngan_hang": g("TK_Giao dịch.Ngân hàng"), "tien_vay": g("TK_Giao dịch.Số tiền vay"),
        "ngay_bg_du_kien": dstr(g("Bàn giao.Ngày dự kiến bàn giao")), "ngay_bg": dstr(g("Bàn giao.Ngày bàn giao")),
        "so_dkbd": g("Bàn giao.Số hồ sơ đăng ký biến động"), "ngay_nop": dstr(g("Bàn giao.Ngày nộp hồ sơ sang tên")),
        "so_gcn": g("Bàn giao.Số GCN mới"), "ngay_gcn": dstr(g("Bàn giao.Ngày nhận GCN")),
        "dot": [g(k) for k in x if k.startswith("TĐ_Thanh toán.") and isinstance(g(k), (int, float))][:5],
        "lich": g("TĐ_Thanh toán.Lịch áp dụng"),
        "cdt_dai_dien": cdt.get("Người đại diện chủ đầu tư", NA), "cdt_chuc_vu": cdt.get("Chức vụ người đại diện", NA),
        "cdt_dia_chi": cdt.get("Địa chỉ chủ đầu tư", NA), "cdt_sdt": cdt.get("Điện thoại chủ đầu tư", NA),
        "cdt_tk": cdt.get("Tài khoản nhận tiền của chủ đầu tư", NA),
        "th": TH.get(kh, {}),
    }
    return c


VC_HEAD = re.compile(r"(NGƯỜI ĐỒNG SỞ HỮU|THÔNG TIN VỢ/CHỒNG|VỢ/CHỒNG CỦA|ĐỒNG SỞ HỮU)", re.I)
CDT_HEAD = re.compile(r"(BÊN NHẬN (?:ĐẶT )?CỌC|BÊN BÁN|CHỦ ĐẦU TƯ\s*:|ĐƠN VỊ NHẬN TIỀN|BÊN NHẬN TIỀN|ĐẠI DIỆN CHỦ ĐẦU TƯ)", re.I)
KH_HEAD = re.compile(r"(BÊN ĐẶT CỌC|BÊN MUA|KHÁCH HÀNG\s*:|NGƯỜI MUA|BÊN GIAO TIỀN|NGƯỜI NỘP TIỀN|THÔNG TIN KHÁCH HÀNG)", re.I)


def doc_kind(rel):
    p = plain("/".join(rel.split("/")[1:]))
    st = stage_of(rel.split("/")[0]) or 0
    if st == 1 and "giu cho" in p:
        return st, "giu_cho"
    if st == 1 and ("dat coc" in p or "dat co" in p):
        return st, "dat_coc"
    return st, {1: "gd1", 2: "hdmb", 3: "thanh_toan", 4: "ban_giao", 5: "gcn"}.get(st, "khac")


def doc_date(c, rel):
    st, k = doc_kind(rel)
    p = plain("/".join(rel.split("/")[1:]))
    if k == "giu_cho" or k == "gd1":
        return c["ngay_giu_cho"]
    if k == "dat_coc":
        return c["ngay_coc"]
    if k == "hdmb":
        return c["ngay_hdmb"]
    if k == "ban_giao":
        return NA if "thong bao ban giao" in p else c["ngay_bg"]
    if k == "gcn":
        return c["ngay_gcn"] if "giao nhan giay chung nhan" in p else c["ngay_nop"]
    return NA


def doc_number(c, rel):
    st, k = doc_kind(rel)
    if k == "dat_coc" and "hop dong" in plain(rel):
        return c["so_coc"]
    if k == "giu_cho":
        return c["so_giu_cho"]
    if k == "hdmb" and ("hop dong mua ban" in plain(rel) or "phu luc" in plain(rel)):
        return c["so_hdmb"]
    if k == "gcn" and "dang ky bien dong" in plain(rel):
        return c["so_dkbd"]
    return NA


def doc_money(c, rel):
    st, k = doc_kind(rel)
    p = plain(rel)
    if k == "giu_cho":
        return c["tien_giu_cho"]
    if k == "dat_coc":
        return c["tien_coc"]
    m = re.search(r"dot (\d)", p)
    if k == "thanh_toan" and m and int(m.group(1)) <= len(c["dot"]):
        return c["dot"][int(m.group(1)) - 1]
    if k == "hdmb":
        return c["gia_hdmb"]
    return None


def doc_noi_dung(c, rel):
    st, k = doc_kind(rel)
    if k == "dat_coc":
        return f"Nhận tiền đặt cọc theo hợp đồng đặt cọc {c['so_coc']} mua {c['loai_can'].lower()} {c['ma_can']}, dự án {c['du_an']}"
    if k == "giu_cho":
        return f"Nhận tiền giữ chỗ theo phiếu {c['so_giu_cho']} căn {c['ma_can']}"
    return NA


def value_for(label, party, c, rel, state):
    L = label.lower().strip(" :\t\u00a0-\u2013(").strip()
    L = re.sub(r"\s*\([^)]*\)\s*$", "", L).strip(" :")
    cd = party == "cdt"
    if "tích hợp" in L:
        return NA
    md = re.search(r"dot (\d)", plain(rel))
    if md and doc_kind(rel)[1] == "thanh_toan" and int(md.group(1)) <= len(c["dot"]):
        n = int(md.group(1)); v = c["dot"][n - 1]; g = c.get("gia_hdmb")
        if re.search(r"đợt số$", L):
            return str(n)
        if re.search(r"đợt thanh toán$", L):
            return f"Đợt {n}"
        if re.search(r"(giá trị làm căn cứ tính|tổng giá trị giao dịch( theo hồ sơ)?|giá trị hợp đồng)$", L):
            return tien(g) if g else NA
        if re.search(r"số tiền đã thanh toán trước đó$", L):
            return tien(sum(c["dot"][:n - 1]))
        if re.search(r"tỷ lệ thanh toán( của đợt)?$", L):
            return f"{v / g * 100:.0f}".replace(".", ",") if g else NA
        if re.search(r"số tiền phải (nộp|thu|thanh toán)( của)? đợt này$|số tiền (của )?đợt này$", L):
            return tien(v)
        if re.search(r"(tổng )?công nợ còn lại", L):
            return tien(g - sum(c["dot"][:n])) if g else NA
    if party == "vc":
        vc = [(r"(họ và tên|họ tên|ông/bà|ông \(bà\)|tên)$", c["vo_chong"]), (r"(cccd|cmnd|căn cước|hộ chiếu|định danh)(/?\s*số)?$", c["cccd_vc"]),
              (r"(địa chỉ thường trú|địa chỉ liên hệ|địa chỉ|nơi ở hiện tại)$", c["dia_chi"] if c["vo_chong"] else None)]
        for pat, v in vc:
            if re.search(pat, L):
                return v or NA
        return NA
    truoc = state.get("truoc", "")
    if re.search(r"(ngày cấp|cấp ngày|nơi cấp|cơ quan cấp)$", L) and re.search(r"giấy chứng nhận|gcn|quyền sử dụng|thửa", truoc[-120:].lower()):
        return NA
    if re.search(r"(đến hết ngày|chậm nhất vào ngày|đến ngày)$", L) and doc_kind(rel)[1] in ("dat_coc", "giu_cho"):
        return c["ngay_hdmb"]

    def money(v):
        if v in (None, ""):
            return NA
        state["tien"] = v
        return tien(v)

    rules = [
        (r"(bằng chữ|ghi bằng chữ)$", lambda: doc_so(state["tien"]) if state.get("tien") else NA),
        (r"(tên tổ chức/cá nhân|tên tổ chức)$", lambda: c["cdt"] if cd else c["ten"]),
        (r"(tài khoản nhận tiền)$", lambda: c["cdt_tk"].split(" tại ")[0] if (cd or "nhận" in L) else NA),
        (r"tình trạng hôn nhân$", lambda: c["hon_nhan"]),
        (r"(người đồng sở hữu/vợ/chồng|vợ/chồng|họ tên vợ/chồng)$", lambda: c["vo_chong"] or "Không có"),
        (r"(họ, chữ đệm và tên khai sinh|họ và tên/tên tổ chức|họ và tên|họ tên|tên khách hàng|ông/bà|ông \(bà\)|^ông$|^bà$|tên \(viết chữ in hoa\)|người nộp tiền|người nộp)$",
         lambda: c["cdt_dai_dien"] if cd else (c["ten"].upper() if "in hoa" in L else c["ten"])),
        (r"(sinh ngày|ngày sinh|ngày, tháng, năm sinh)$", lambda: NA if cd else c["ngay_sinh"]),
        (r"(sinh năm|năm sinh)$", lambda: NA if cd else c["nam_sinh"]),
        (r"giới tính$", lambda: NA if cd else c["gioi_tinh"]),
        (r"(mã số doanh nghiệp|mã số thuế)$", lambda: NA),
        (r"(số định danh cá nhân|cccd|căn cước công dân|căn cước|cmnd|hộ chiếu|giấy tờ pháp lý|chứng minh nhân dân 09 số)(/?\s*số)?$",
         lambda: NA if cd or "09 số" in L else c["cccd"]),
        (r"(ngày cấp|cấp ngày)$", lambda: NA if cd else c["ngay_cap"]),
        (r"(nơi cấp|cơ quan cấp)$", lambda: NA if cd else c["noi_cap"]),
        (r"quốc tịch$", lambda: "Việt Nam"),
        (r"(địa chỉ thường trú/trụ sở|địa chỉ trụ sở/thường trú|địa chỉ trụ sở chính|địa chỉ trụ sở|địa chỉ thường trú|nơi thường trú|hộ khẩu thường trú|địa chỉ liên hệ|địa chỉ liên lạc|nơi ở hiện tại|chỗ ở hiện tại|nơi cư trú|địa chỉ(\(1\))?)$",
         lambda: c["cdt_dia_chi"] if cd else c["dia_chi"]),
        (r"(số điện thoại|điện thoại|số thuê bao di động)$", lambda: c["cdt_sdt"] if cd else c["sdt"]),
        (r"(email|địa chỉ thư điện tử)$", lambda: NA if cd else c["email"]),
        (r"mã khách hàng$", lambda: c["ma_kh"]),
        (r"(mã giao dịch|số hợp đồng/mã giao dịch|mã hồ sơ|số hợp đồng)$", lambda: doc_number(c, rel)),
        (r"(tên dự án|dự án)$", lambda: c["du_an"]),
        (r"(mã căn/mã lô|mã căn|mã lô|mã sản phẩm|căn hộ số|căn số|lô số)$", lambda: c["ma_can"]),
        (r"phân khu$", lambda: c["phan_khu"]),
        (r"(diện tích xd \(chiếm đất\)|diện tích xây dựng|diện tích sàn|dtxd)$", lambda: f"{c['dtxd']} m²".replace(".", ",") if c["dtxd"] else NA),
        (r"(diện tích đất|diện tích)$", lambda: f"{c['dt_dat'] or c['dtxd']} m²".replace(".", ",") if (c["dt_dat"] or c["dtxd"]) else NA),
        (r"(loại sản phẩm|loại tài sản|loại hình)$", lambda: f"{c['loai_can']} – {c['loai_hinh']}"),
        (r"(chủ đầu tư/đơn vị phát hành|tên chủ đầu tư|chủ đầu tư|tên công ty|đơn vị nhận tiền|kính gửi)$", lambda: c["cdt"]),
        (r"(người đại diện theo pháp luật|người đại diện|đại diện)$", lambda: c["cdt_dai_dien"]),
        (r"(chức vụ|chức danh)$", lambda: c["cdt_chuc_vu"] if cd else NA),
        (r"(tài khoản số|số tài khoản|tài khoản)$", lambda: c["cdt_tk"].split(" tại ")[0] if cd else NA),
        (r"ngân hàng$", lambda: (c["cdt_tk"].split(" tại ")[-1].replace("Ngân hàng ", "", 1) if cd else ((c["ngan_hang"] or NA) if c["vay"] else NA))),
        (r"(vị trí)$", lambda: f"{c['ma_can']}, phân khu {c['phan_khu']}, {c['truc']}, dự án {c['du_an']}"),
        (r"(giá bán/giá trị hợp đồng|giá trị hợp đồng|giá bán|tổng giá trị|tổng giá|giá trị hđmb)$", lambda: money(c["gia_hdmb"])),
        (r"(tiền đặt cọc|số tiền đặt cọc|tiền cọc|tiền đặt cọc đã nộp)$", lambda: money(c["tien_coc"])),
        (r"tiền giữ chỗ$", lambda: money(c["tien_giu_cho"])),
        (r"(tên tôi là|người nhận tiền)$", lambda: c["cdt_dai_dien"]),
        (r"(có nhận của ông bà|có nhận của ông/bà|nhận của|người nộp tiền)$", lambda: c["ten"]),
        (r"(về việc|nội dung)$", lambda: doc_noi_dung(c, rel)),
        (r"(số tiền|tổng số tiền|số tiền thanh toán|số tiền là|(tiền|cọc|giá|đồng)[^:]{0,40}\slà)$", lambda: money(doc_money(c, rel))),
        (r"(số phát hành gcn|số vào sổ cấp gcn|số giấy chứng nhận)$", lambda: c["so_gcn"] if doc_kind(rel)[0] == 5 else NA),
        (r"(ngày cấp gcn)$", lambda: c["ngay_gcn"] if doc_kind(rel)[0] == 5 else NA),
        (r"^số$", lambda: doc_number(c, rel)),
        (r"(lập ngày|ngày lập|ngày)$", lambda: doc_date(c, rel)),
        (r"(, tại|tại)$", lambda: "Hà Nội" if state.get("vua_ngay") else NA),
    ]
    for pat, fn in rules:
        if re.search(pat, L):
            v = fn()
            state["vua_ngay"] = pat.startswith(r"(lập ngày")
            return str(v) if v not in (None, "") else NA
    state["vua_ngay"] = False
    return NA


DATE3 = re.compile(r"ngày(?:…|\.|_|\s)++tháng(?:…|\.|_|\s)++năm(?:\s*+20)?(?:…|\.|_|\s)++", re.I)
DATE_SL = re.compile(r"(?<![.…_])(?:…++|\.{2,}+|_{2,}+)\s*+/\s*+(?:…++|\.{2,}+|_{2,}+)\s*+/\s*+(?:20)?(?:…++|\.{2,}+|_{2,}+|\d{2,4})")


def fill_text(t, party, c, rel, state, left_label=""):
    if not GAP.search(t) and not DATE_SL.search(t):
        return t

    def _ngay(m):
        before = t[:m.start()].lower()[-25:]
        wide = t[:m.start()].lower()[-90:]
        if "sinh" in before:
            d = c["ngay_sinh"]
        elif "cấp" in before:
            d = c["ngay_cap"] if (party == "kh" and re.search(r"cccd|cmnd|căn cước|hộ chiếu|định danh", wide)) else NA
        elif re.search(r"đến hết|chậm nhất|hợp đồng mua bán", wide) and doc_kind(rel)[1] in ("dat_coc", "giu_cho"):
            d = c["ngay_hdmb"]
        else:
            d = doc_date(c, rel)
        if d == NA:
            return "ngày " + NA if m.group(0).lower().startswith("ngày") else NA
        dd, mm, yy = d.split("/")
        state["vua_ngay"] = True
        return f"ngày {dd} tháng {mm} năm {yy}" if m.group(0).lower().startswith("ngày") else d

    t = DATE3.sub(_ngay, t)
    t = DATE_SL.sub(_ngay, t)
    if not GAP.search(t):
        return t
    stripped = GAP.sub("", t).strip(" \t .:")
    if not stripped and not left_label:
        return NA
    out, last = [], 0
    for m in GAP.finditer(t):
        lab = t[last:m.start()]
        lab_s = re.sub(r"^[\d\.\)\-\s]+", "", lab.strip())[-45:]
        state["truoc"] = t[:m.start()]
        if not lab_s.strip() and last == 0 and left_label:
            lab_s = left_label
        if out and not re.sub(r"[\s.,;:/\-]", "", lab) and last:
            last = m.end()
            continue
        out.append(lab)
        v = value_for(lab_s, party, c, rel, state)
        nxt = t[m.end():m.end() + 3].lower()
        if v.endswith(" m²") and nxt.startswith("m"):
            v = v[:-3]
        if lab and not lab[-1].isspace() and lab[-1] in ":;,":
            v = " " + v
        if nxt[:1].isalpha():
            v = v + " "
        out.append(v)
        last = m.end()
    out.append(t[last:])
    return "".join(out)


def _text_runs(p):
    out = []
    for r in p._p.xpath("./w:r | ./w:hyperlink/w:r"):
        if r.xpath(".//w:drawing | .//w:pict | .//w:object") or any(e.tag.endswith("}AlternateContent") for e in r.iter()):
            continue
        if r.xpath("./w:t"):
            out.append(r)
    return out


def _ptext(p):
    return "".join("".join(t.text or "" for t in r.xpath("./w:t")) for r in _text_runs(p))


def set_para(p, new):
    runs = _text_runs(p)
    if not runs:
        return
    ts = runs[0].xpath("./w:t")
    ts[0].text = new
    ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    for t in ts[1:]:
        t.text = ""
    for r in runs[1:]:
        for t in r.xpath("./w:t"):
            t.text = ""


def iter_blocks(d):
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    for el in d.element.body.iterchildren():
        if el.tag.endswith("}p"):
            yield ("p", Paragraph(el, d))
        elif el.tag.endswith("}tbl"):
            yield ("t", Table(el, d))


def fill_doc(src, out, c, rel, marker=True):
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    src, out = os.path.normpath(src), os.path.normpath(out)
    d = docx.Document(LP + src)
    state = {"party": "kh"}
    roots = [d.element.body] + [x._element for s_ in d.sections for x in (s_.header, s_.footer)]
    for root in roots:
        for el in root.iter(qn("w:p")):
            p = Paragraph(el, d)
            left = ""
            tc = el.getparent()
            if tc is not None and tc.tag == qn("w:tc") and tc.index(el) == tc.index(tc.find(qn("w:p"))):
                prev = tc.getprevious()
                while prev is not None and prev.tag != qn("w:tc"):
                    prev = prev.getprevious()
                if prev is not None:
                    left = "".join(prev.itertext()).strip()[-45:]
            _fill_para(p, c, rel, state, left)
    if marker:
        first = d.paragraphs[0] if d.paragraphs else d.add_paragraph()
        mk = first.insert_paragraph_before(f"[{c['ma_kh']} · HỒ SƠ MÔ PHỎNG · SINH TỰ ĐỘNG TỪ MẪU FORM DATA + EXCEL, {NGAY_SINH}]")
        for r in mk.runs:
            r.font.size = docx.shared.Pt(8)
    os.makedirs(os.path.dirname(LP + out), exist_ok=True)
    d.save(LP + out)
    return d


def _fill_para(p, c, rel, state, left):
    t = _ptext(p)
    if len(t) < 90:
        if VC_HEAD.search(t) and not re.search(r"\w+\s*:\s*\S", t):
            state["party"] = "vc"
        elif CDT_HEAD.search(t):
            state["party"] = "cdt"
        elif KH_HEAD.search(t):
            state["party"] = "kh"
    new = fill_text(t, state["party"], c, rel, state, left)
    new = fill_tab_fields(new, state["party"], c, rel, state)
    if new != t:
        set_para(p, new)


TABF = re.compile(r"((?:^|\t|\s{2,})\s*(?:\d+\.\s*)?)([^:\t\n]{3,60}):([ \t\u00a0]*)(?=\t|$)")


def fill_tab_fields(t, party, c, rel, state):
    def rep_(m):
        v = value_for(m.group(2), party, c, rel, state)
        if v == NA:
            return m.group(0)
        return f"{m.group(1)}{m.group(2)}: {v}{m.group(3) if chr(9) in m.group(3) else ''}"
    return TABF.sub(rep_, t)


MAU_SAI = {"Giai đoạn 2-Kí Hợp Đồng mua bán/giấy tờ chung/14.Hồ sơ thẩm quyền người ký của chủ đầu tư/2.Quyết định bổ nhiệm/01-Quyết định bổ nhiệm.docx"}


def templates():
    out = collections.defaultdict(list)
    for dp, dn, fn in os.walk(LP + FORM):
        rel_dir = dp[len(LP + FORM) + 1:].replace("\\", "/")
        groups = {}
        for f in sorted(fn):
            if not f.lower().endswith(".docx") or f.startswith("~$") or f"{rel_dir}/{f}" in MAU_SAI:
                continue
            key = plain(re.sub(r"^\d+\s*[-_.]\s*", "", os.path.splitext(f)[0])).strip(" .")
            if key not in groups and zipfile.is_zipfile(os.path.join(dp, f)):
                groups[key] = f
        if groups:
            out[rel_dir] = list(groups.values())
    return out


def hop_truong_hop(rel_dir, c):
    p = plain(rel_dir)
    married = "ket hon" in plain(c["hon_nhan"])
    if "ch-00" in p:
        want = "ch-001" if married else "ch-002"
        return want in p
    if "mua qua mo gioi" in p or "khi mua qua moi gioi" in p:
        return c["moi_gioi"]
    if "vay ngan hang" in p or "ngan hang giai ngan" in p:
        return c["vay"]
    if "thanh toan cham" in p:
        return False
    if "giay to hon nhan" in p:
        if "ket hon" in p:
            return married
        if "doc than" in p or "tinh trang hon nhan" in p:
            return not married
        if "tai san rieng" in p:
            return False
        return True
    if "van ban uy quyen" in p and "ch-00" not in p:
        return c["uq"]
    if "bo sung rieng doi voi can ho chung cu" in p:
        return c["loai_can"] == "Chung cư"
    if "biet thu, lien ke" in p or "biet thu lien ke" in p:
        return c["loai_can"] != "Chung cư"
    if "ban giao" in p and stage_of(rel_dir.split("/")[0]) == 4:
        return bool(c["ngay_bg"] != NA)
    if stage_of(rel_dir.split("/")[0]) == 5:
        return bool(c["ngay_gcn"] != NA)
    return True


def out_name(f):
    return re.sub(r"^\d+\s*[-_.]\s*", "", f)


def log_rows(rows):
    with open(LOG, "a", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(rows)


def has_gaps(path):
    d = docx.Document(LP + os.path.normpath(path))
    t = "\n".join(p.text for p in d.paragraphs) + "\n".join(cl.text for tb in d.tables for r in tb.rows for cl in r.cells)
    return bool(GAP.search(t)) or "[" in t


def make_one(src, out, c, rel):
    from tools import tinh_huong
    if has_gaps(src) and "quyet dinh bo nhiem" not in plain(rel):
        fill_doc(src, out, c, rel)
        return "mau"
    d = tinh_huong.mau_tu_soan(rel, c)
    if d is None:
        return None
    os.makedirs(os.path.dirname(LP + os.path.normpath(out)), exist_ok=True)
    d.save(LP + os.path.normpath(out))
    return "tu_soan"


def dung_moi(kh):
    X, TH = excel_rows(), load_th()
    c = ctx_for(kh, X, TH)
    folder = os.path.join(MOCK, f"{kh}-{c['ten']}")
    if os.path.exists(LP + folder):
        raise SystemExit(f"đã có thư mục {folder}")
    now = datetime.datetime.now().isoformat(timespec="seconds")
    made, log = [], []
    for rel_dir, files in sorted(templates().items()):
        if not stage_of(rel_dir.split("/")[0]) or not hop_truong_hop(rel_dir, c):
            continue
        for f in files:
            rel = f"{rel_dir}/{out_name(f)}"
            how = make_one(os.path.join(FORM, rel_dir, f), os.path.join(folder, rel), c, rel)
            if not how:
                print("  bỏ qua (mẫu không có chỗ trống, chưa có cách soạn):", rel)
                continue
            made.append(rel)
            log.append([now, kh, "them_file", rel, (f"dựng hồ sơ mới từ mẫu Form Data/{rel_dir}/{f} + Excel" if how == "mau"
                        else f"soạn từ Excel (mẫu Form Data/{rel_dir}/{f} là văn bản của dự án khác, không có chỗ trống)"), ""])
    from tools import tinh_huong
    for rel, d in tinh_huong.sinh(kh, c):
        full = os.path.normpath(os.path.join(folder, rel))
        os.makedirs(os.path.dirname(LP + full), exist_ok=True)
        d.save(LP + full)
        made.append(rel)
        log.append([now, kh, "them_file", rel, f"giấy tình huống {c['th'].get('_tinh_huong')} từ sheet TH_bo_sung", ""])
    log_rows(log)
    return folder, made


def bo_sung(kh):
    X, TH = excel_rows(), load_th()
    c = ctx_for(kh, X, TH)
    folder = next(os.path.join(MOCK, d) for d in os.listdir(MOCK) if d.startswith(kh))
    stage_dirs = {stage_of(d): d for d in os.listdir(LP + folder) if stage_of(d)}
    thieu = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "doi_chieu_thieu.csv"), encoding="utf-8-sig")) if r["ma_kh"] == kh]
    T = templates()
    now = datetime.datetime.now().isoformat(timespec="seconds")
    made, log = [], []
    alias = {"cccd": "2.cccd", "vay von": "đơn đề nghị vay vốn", "doi soat": "biên bản đối soát tiền đặt cọc",
             "phiếu thu tiền đặt cọ": "phiếu thu tiền đặt cọ"}
    for r in thieu:
        st, want = int(r["giai_doan"]), alias.get(r["giay_thieu"], r["giay_thieu"])
        cands = [(d, f) for d, fs in T.items() for f in fs if stage_of(d.split("/")[0]) == st
                 and (plain(want) in plain(d) or plain(want) in plain(f))]
        if not cands:
            print("  không có mẫu cho", st, want)
            continue
        d, f = sorted(cands, key=lambda x: len(x[0]))[0]
        sub = "/".join(d.split("/")[1:])
        tgt_dir = os.path.join(folder, stage_dirs.get(st, d.split("/")[0]), sub)
        name = out_name(f)
        if os.path.exists(LP + os.path.join(tgt_dir, name)):
            name = "BS-" + name
        rel = f"{stage_dirs.get(st, d.split('/')[0])}/{sub}/{name}"
        how = make_one(os.path.join(FORM, d, f), os.path.join(tgt_dir, name), c, f"{d}/{name}")
        if not how:
            print("  bỏ qua (mẫu không có chỗ trống):", rel)
            continue
        made.append(rel)
        log.append([now, kh, "them_file", rel, f"bổ sung giấy thiếu ({r['giay_thieu']}) từ mẫu Form Data/{d}/{f} + Excel", ""])
    log_rows(log)
    return folder, made


if __name__ == "__main__":
    mode, kh = sys.argv[1], sys.argv[2]
    folder, made = (dung_moi if mode == "moi" else bo_sung)(kh)
    print(folder, len(made), "file")
    for m in made:
        print("  ", m)


DOT_DIR = "hồ sơ của từng đợt thanh toán"


def tao_dot(kh, xoa_phang=False):
    X, TH = excel_rows(), load_th()
    c = ctx_for(kh, X, TH)
    folder = next(os.path.join(MOCK, d) for d in os.listdir(MOCK) if d.startswith(kh))
    stage_dirs = {stage_of(d): d for d in os.listdir(LP + folder) if stage_of(d)}
    so_dot = min(len(c["dot"]), 3 + (4 in stage_dirs) + (5 in stage_dirs))
    form_stage = next(d for d in os.listdir(FORM) if stage_of(d) == 3)
    src_root = os.path.join(FORM, form_stage, DOT_DIR)
    tgt_root = os.path.join(folder, stage_dirs[3], DOT_DIR)
    now = datetime.datetime.now().isoformat(timespec="seconds")
    log, made = [], []
    if xoa_phang:
        for dp, dn, fn in os.walk(LP + tgt_root):
            if re.search(r"Đợt \d", dp):
                continue
            for f in fn:
                os.remove(os.path.join(dp, f))
                rel = os.path.relpath(os.path.join(dp, f)[len(LP):], folder)
                log.append([now, kh, "xoa_file", rel, "thay bằng bộ giấy tách theo từng đợt thanh toán", ""])
    for n in range(1, so_dot + 1):
        for dp, dn, fn in os.walk(LP + src_root):
            sub = os.path.relpath(dp[len(LP):], src_root)
            for f in sorted(fn):
                if not f.lower().endswith(".docx") or f.startswith("~$"):
                    continue
                parts = [form_stage, DOT_DIR, f"Đợt {n}"] + ([] if sub == "." else [sub]) + [f]
                rel = "/".join(parts)
                out = os.path.join(folder, stage_dirs[3], *parts[1:])
                if os.path.exists(LP + os.path.normpath(out)):
                    continue
                fill_doc(os.path.join(dp[len(LP):], f), out, c, rel)
                rel_out = "/".join([stage_dirs[3]] + parts[1:])
                made.append(rel_out)
                log.append([now, kh, "them_file", rel_out, f"hồ sơ thanh toán đợt {n} từ mẫu Form Data/{form_stage}/{DOT_DIR}/{'' if sub == '.' else sub + '/'}{f} + Excel (số tiền đợt {n})", ""])
    log_rows(log)
    print(folder, f"{so_dot} đợt,", len(made), "file")
    return made
