import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

NA = "[chưa có dữ liệu]"
G = {1: "Giai đoạn 1-Giữ chỗ và đặt cọc", 2: "Giai đoạn 2-Kí Hợp Đồng mua bán",
     3: "Giai đoạn 3-Thanh toán theo tiến độ", 4: "Giai đoạn 4- Giai đoạn bàn giao", 5: "Giai đoạn 5 - Nhận Sổ hồng"}


def _doc(c, tieu_de, so=None, dia_diem_ngay=None, can_cu=(), muc=(), ky=("ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B"), nhan=None):
    from tools.sinh_ho_so import NGAY_SINH
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(13)
    nhan = nhan or f"TÌNH HUỐNG {c['th'].get('_tinh_huong', '')}"
    p = d.add_paragraph(f"[{c['ma_kh']} · HỒ SƠ MÔ PHỎNG · {nhan} · SINH TỰ ĐỘNG {NGAY_SINH}]")
    p.runs[0].font.size = Pt(8)
    for t, b in [("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", True), ("Độc lập - Tự do - Hạnh phúc", True), ("----------------", False)]:
        q = d.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.add_run(t).bold = b
    if dia_diem_ngay:
        q = d.add_paragraph(dia_diem_ngay)
        q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    q = d.add_paragraph()
    q.alignment = WD_ALIGN_PARAGRAPH.CENTER
    q.add_run(tieu_de.upper()).bold = True
    if so:
        q = d.add_paragraph(f"Số: {so}")
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for cc in can_cu:
        d.add_paragraph(cc).runs[0].italic = True
    for h, lines in muc:
        if h:
            d.add_paragraph().add_run(h).bold = True
        for ln in lines:
            d.add_paragraph(ln)
    if ky:
        t = d.add_table(rows=2, cols=len(ky))
        for i, k in enumerate(ky):
            t.cell(0, i).paragraphs[0].add_run(k).bold = True
            t.cell(0, i).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            t.cell(1, i).text = "(Ký, ghi rõ họ tên)"
            t.cell(1, i).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    return d


def _ngay(s):
    try:
        dd, mm, yy = s.split("/")
        return f"ngày {dd} tháng {mm} năm {yy}"
    except Exception:
        return NA


def _so_ngay(v):
    import re
    m = re.search(r"[Ss]ố ([^\s;,]+) ngày (\d{2}/\d{2}/\d{4})", v or "")
    return (m.group(1), m.group(2)) if m else (NA, NA)


def kh_block(c, ten=None, cccd=None, dia_chi=None):
    return [f"Ông/Bà: {ten or c['ten']}", f"CCCD số: {cccd or c['cccd']}",
            f"Địa chỉ thường trú: {dia_chi or c['dia_chi']}"]


def cdt_block(c):
    return [f"{c['cdt']}", f"Đại diện: Ông {c['cdt_dai_dien']} – Chức vụ: {c['cdt_chuc_vu']}",
            f"Địa chỉ: {c['cdt_dia_chi']}", f"Điện thoại: {c['cdt_sdt']}"]


def can_info(c):
    return (f"{c['loai_can']} {c['loai_hinh']} mã {c['ma_can']}, phân khu {c['phan_khu']}, {c['truc']}, dự án {c['du_an']}")


def b01(c):
    t = c["th"]
    so_cn, ngay_cn = _so_ngay(t.get("Văn bản thỏa thuận phân chia tài sản chung"))
    so_mb, ngay_mb = _so_ngay(t.get("Văn bản chấp thuận của MBBank"))
    vc = f"{c['vo_chong'] or NA} (CCCD {c['cccd_vc'] or NA})"
    th = "TH-B01-Ly hôn sau khi ký HĐMB"
    out = []
    out.append((f"{G[2]}/{th}/Quyết định công nhận thuận tình ly hôn.docx", _doc(
        c, "Quyết định công nhận thuận tình ly hôn và sự thỏa thuận của các đương sự",
        so=t.get("Số quyết định công nhận thuận tình ly hôn"),
        dia_diem_ngay=f"Hải Phòng, {_ngay(t.get('Ngày quyết định'))}",
        can_cu=["Căn cứ Luật Hôn nhân và gia đình số 52/2014/QH13 (văn bản hợp nhất 121/VBHN-VPQH năm 2025);",
                "Căn cứ biên bản hòa giải đoàn tụ không thành và sự tự nguyện ly hôn của các đương sự;"],
        muc=[("TÒA ÁN", [t.get("Cơ quan giải quyết", NA)]),
             ("QUYẾT ĐỊNH", [f"1. Công nhận sự thuận tình ly hôn giữa bà {c['ten']} (CCCD {c['cccd']}) và ông {vc}.",
                             f"2. Về quan hệ hôn nhân: Giấy chứng nhận kết hôn số {c['so_dkkh'] or NA} ngày {c['ngay_dkkh']} chấm dứt hiệu lực kể từ ngày quyết định có hiệu lực.",
                             "3. Về tài sản chung: các đương sự tự thỏa thuận phân chia bằng văn bản có công chứng, trong đó có quyền và nghĩa vụ theo "
                             f"Hợp đồng mua bán {c['so_hdmb']} ngày {c['ngay_hdmb']} đối với {can_info(c)}.",
                             "4. Quyết định có hiệu lực pháp luật ngay và không bị kháng cáo, kháng nghị theo thủ tục phúc thẩm."])],
        ky=("THẨM PHÁN",))))
    out.append((f"{G[2]}/{th}/Văn bản thỏa thuận phân chia tài sản chung.docx", _doc(
        c, "Văn bản thỏa thuận phân chia tài sản chung của vợ chồng sau ly hôn", so=so_cn,
        dia_diem_ngay=f"Hải Phòng, {_ngay(ngay_cn)}",
        can_cu=["Căn cứ Bộ luật Dân sự năm 2015;", "Căn cứ Luật Hôn nhân và gia đình số 52/2014/QH13;",
                f"Căn cứ Quyết định số {t.get('Số quyết định công nhận thuận tình ly hôn', NA)} ngày {t.get('Ngày quyết định', NA)};"],
        muc=[("BÊN A", kh_block(c)), ("BÊN B", [f"Ông: {c['vo_chong'] or NA}", f"CCCD số: {c['cccd_vc'] or NA}"]),
             ("ĐIỀU 1. TÀI SẢN CHUNG ĐƯỢC PHÂN CHIA",
              [f"Toàn bộ quyền và nghĩa vụ của bên mua theo Hợp đồng mua bán {c['so_hdmb']} ký ngày {c['ngay_hdmb']} với {c['cdt']} đối với {can_info(c)}; giá trị hợp đồng {c['gia_hdmb_txt']} đồng."]),
             ("ĐIỀU 2. KẾT QUẢ PHÂN CHIA",
              [f"{t.get('Kết quả', NA)}.",
               f"Bên A thanh toán cho Bên B khoản chênh lệch: {t.get('Khoản thanh toán chênh lệch cho Lê Ngọc Tuấn', NA)}.",
               f"Bên A tiếp tục thực hiện nghĩa vụ trả nợ khoản vay tại {c['ngan_hang'] or NA} gắn với căn nhà."]),
             ("ĐIỀU 3. CAM KẾT",
              ["Hai bên cam kết thỏa thuận hoàn toàn tự nguyện; Bên B không còn quyền, nghĩa vụ đối với hợp đồng mua bán nêu trên sau khi chủ đầu tư ký phụ lục thay đổi bên mua.",
               f"Văn bản được công chứng tại {t.get('Văn bản thỏa thuận phân chia tài sản chung', NA).split(' tại ')[-1]}."])],
        ky=("BÊN A", "BÊN B", "CÔNG CHỨNG VIÊN"))))
    out.append((f"{G[2]}/{th}/Văn bản chấp thuận của ngân hàng.docx", _doc(
        c, "Văn bản chấp thuận thay đổi bên vay và bên bảo đảm", so=so_mb,
        dia_diem_ngay=f"Hải Phòng, {_ngay(ngay_mb)}",
        muc=[("Kính gửi", [f"Bà {c['ten']}; ông {c['vo_chong'] or NA}; {c['cdt']}"]),
             ("", [f"Căn cứ hồ sơ đề nghị của khách hàng và Quyết định số {t.get('Số quyết định công nhận thuận tình ly hôn', NA)}, {c['ngan_hang'] or NA} chấp thuận:",
                   f"1. {t.get('Nội dung chấp thuận', NA)}.",
                   f"2. Dư nợ chuyển giao: {t.get('Dư nợ tại ngày 02/04/2027', NA)}; khoản vay theo hợp đồng ban đầu {c['tien_vay_txt']} đồng.",
                   f"3. Ký {t.get('Hợp đồng thế chấp sửa đổi', NA)}.",
                   "4. Chủ đầu tư tiếp tục phong tỏa và chuyển Giấy chứng nhận cho ngân hàng theo thỏa thuận ba bên."])],
        ky=(f"ĐẠI DIỆN {str(c['ngan_hang'] or 'NGÂN HÀNG').upper()}",))))
    pl = t.get("Phụ lục đổi bên mua", NA)
    out.append((f"{G[2]}/{th}/Phụ lục hợp đồng thay đổi bên mua.docx", _doc(
        c, f"Phụ lục hợp đồng mua bán số {c['so_hdmb']}", so=pl.split(" ngày")[0],
        dia_diem_ngay=f"Hà Nội, {_ngay(_so_ngay('Số x ' + pl[pl.find('ngày'):pl.find(':')])[1] if 'ngày' in pl else NA)}",
        muc=[("BÊN BÁN", cdt_block(c)), ("BÊN MUA (sau thay đổi)", kh_block(c)),
             ("ĐIỀU 1. NỘI DUNG THAY ĐỔI", [pl.split(": ", 1)[-1] + ".",
                                            f"Căn cứ: Quyết định số {t.get('Số quyết định công nhận thuận tình ly hôn', NA)} và văn bản thỏa thuận phân chia tài sản chung số {so_cn}."]),
             ("ĐIỀU 2. HIỆU LỰC", ["Các điều khoản khác của hợp đồng giữ nguyên. Giấy chứng nhận được cấp cho "
                                    f"{t.get('Người đứng tên', NA)}."])],
        ky=("BÊN BÁN", "BÊN MUA"))))
    return out


def _tien(v):
    return f"{int(round(v)):,}".replace(",", ".") + " đồng" if v not in (None, "") else NA


def mau_tu_soan(rel, c):
    from tools.doi_chieu import plain
    p = plain(rel)
    c = dict(c)
    c.setdefault("th", {})
    global _NHAN
    _NHAN = "SOẠN TỪ EXCEL (mẫu Form Data là văn bản của dự án khác)"
    hd = f"Hợp đồng mua bán số {c['so_hdmb']} ký ngày {c['ngay_hdmb']}"
    if "thong bao ban giao" in p:
        dot_bg = c["dot"][3] if len(c["dot"]) > 3 else None
        return _doc(c, f"Thông báo bàn giao {c['loai_can'].lower()}", dia_diem_ngay=f"Hà Nội, ngày {NA}",
                    can_cu=[f"Căn cứ {hd} giữa {c['cdt']} và Quý khách hàng;"],
                    muc=[("Kính gửi", [f"Quý khách hàng: {c['ten']} – CCCD {c['cccd']}", f"Địa chỉ liên hệ: {c['dia_chi']}", f"Điện thoại: {c['sdt']}"]),
                         ("1. Sản phẩm bàn giao", [can_info(c) + f"; diện tích xây dựng {c['dtxd']} m²."]),
                         ("2. Thời gian bàn giao dự kiến", [f"Ngày {c['ngay_bg_du_kien']}. Quý khách vui lòng liên hệ ban quản lý dự án để đặt lịch nhận bàn giao."]),
                         ("3. Nghĩa vụ thanh toán đợt bàn giao", [f"Số tiền: {_tien(dot_bg)} theo lịch thanh toán: {c['lich'] or NA}.",
                                                                  f"Tài khoản nhận tiền: {c['cdt_tk']}."]),
                         ("4. Giấy tờ mang theo", ["CCCD bản gốc; văn bản ủy quyền (nếu nhận thay); chứng từ thanh toán các đợt."])],
                    ky=(f"ĐẠI DIỆN {str(c['cdt']).upper()}",), nhan=_NHAN)
    if "quyet dinh bo nhiem" in p:
        return _doc(c, f"Quyết định về việc bổ nhiệm {c['cdt_chuc_vu']}", so=NA, dia_diem_ngay=f"Hà Nội, ngày {NA}",
                    can_cu=["Căn cứ Luật Doanh nghiệp số 59/2020/QH14;", f"Căn cứ Điều lệ tổ chức và hoạt động của {c['cdt']};",
                            f"Căn cứ Nghị quyết của Hội đồng quản trị số {NA};"],
                    muc=[("Điều 1", [f"Bổ nhiệm Ông {c['cdt_dai_dien']} giữ chức vụ {c['cdt_chuc_vu']} {c['cdt']}.",
                                     f"Ngày sinh: {NA}; CCCD số: {NA}."]),
                         ("Điều 2", [f"Ông {c['cdt_dai_dien']} là người đại diện theo pháp luật, có thẩm quyền ký hợp đồng mua bán, đặt cọc, thanh lý và các văn bản giao dịch bất động sản tại dự án {c['du_an']} nhân danh {c['cdt']}.",
                                     f"Nhiệm kỳ: {NA}."]),
                         ("Điều 3", [f"Quyết định có hiệu lực kể từ ngày ký. Trụ sở: {c['cdt_dia_chi']}."])],
                    ky=("TM. HỘI ĐỒNG QUẢN TRỊ",), nhan=_NHAN)
    if "dang ki ket hon" in p or "dang ky ket hon" in p:
        if not c.get("vo_chong"):
            return None
        return _doc(c, "Giấy chứng nhận kết hôn (bản sao lưu hồ sơ)", so=c.get("so_dkkh") or NA,
                    muc=[("", [f"Họ, chữ đệm, tên người vợ/người chồng thứ nhất: {c['ten']} – CCCD {c['cccd']}",
                               f"Họ, chữ đệm, tên người vợ/người chồng thứ hai: {c['vo_chong']} – CCCD {c.get('cccd_vc') or NA}",
                               f"Ngày đăng ký: {c.get('ngay_dkkh') or NA}", f"Nơi đăng ký: {NA}"])],
                    ky=("NGƯỜI KÝ GIẤY CHỨNG NHẬN KẾT HÔN",), nhan=_NHAN)
    if "giai ngan" in p:
        return _doc(c, "Giấy đề nghị giải ngân", dia_diem_ngay=f"Hà Nội, ngày {NA}",
                    muc=[("Kính gửi", [str(c.get("ngan_hang") or NA)]),
                         ("", [f"Bên vay: {c['ten']} – CCCD {c['cccd']}", f"Khoản vay: {_tien(c.get('tien_vay'))} để thanh toán {hd}.",
                               f"Số tiền đề nghị giải ngân lần này: {NA}", f"Bên thụ hưởng: {c['cdt']} – tài khoản {c['cdt_tk']}"])],
                    ky=("BÊN VAY",), nhan=_NHAN)
    if "kiem tra hien trang" in p:
        return _doc(c, "Biên bản kiểm tra hiện trạng nhà, đất", dia_diem_ngay=f"Hà Nội, ngày {c['ngay_bg']}",
                    muc=[("Sản phẩm", [can_info(c), f"Diện tích đất: {c.get('dt_dat') or NA} m²; diện tích xây dựng: {c.get('dtxd') or NA} m²."]),
                         ("Kết quả kiểm tra", [f"Hiện trạng kết cấu, hoàn thiện, hạ tầng: {NA}", f"Tồn tại cần khắc phục: {NA}"])],
                    ky=("ĐẠI DIỆN CHỦ ĐẦU TƯ", "KHÁCH HÀNG"), nhan=_NHAN)
    return None


def _ct(v):
    import re
    m = re.search(r"số ([^\s;,]+) ngày (\d{2}/\d{2}/\d{4})(?: tại ([^;]+))?", v or "")
    return (m.group(1), m.group(2), (m.group(3) or NA).strip()) if m else (NA, NA, NA)


def b02(c):
    t, th = c["th"], "TH-B02-Chuyển nhượng hợp đồng mua bán"
    so, ngay, noi = _ct(t.get("Văn bản chuyển nhượng hợp đồng"))
    so_xn, ngay_xn = _so_ngay("Số " + str(t.get("Văn bản xác nhận chuyển nhượng", "")).replace(" ngày", " ngày", 1))
    ben_nhan = [f"Ông: {t.get('Họ và tên', NA)} – giới tính {t.get('Giới tính', NA)}, sinh ngày {t.get('Ngày sinh', NA)}",
                f"CCCD số: {t.get('CCCD', NA)}, cấp ngày {t.get('Ngày cấp CCCD', NA)} tại {t.get('Nơi cấp CCCD', NA)}",
                f"Địa chỉ thường trú: {t.get('Địa chỉ thường trú', NA)}", f"Điện thoại: {t.get('Số điện thoại', NA)}"]
    base = f"{G[3]}/{th}"
    return [
        (f"{base}/Văn bản chuyển nhượng hợp đồng mua bán nhà ở hình thành trong tương lai.docx", _doc(
            c, "Văn bản chuyển nhượng hợp đồng mua bán nhà ở hình thành trong tương lai", so=so,
            dia_diem_ngay=f"Hà Nội, {_ngay(ngay)}",
            can_cu=["Căn cứ Bộ luật Dân sự năm 2015;", "Căn cứ Luật Kinh doanh bất động sản số 29/2023/QH15 (quy định về chuyển nhượng hợp đồng mua bán nhà ở hình thành trong tương lai);",
                    f"Căn cứ Hợp đồng mua bán số {c['so_hdmb']} ký ngày {c['ngay_hdmb']} giữa {c['cdt']} và bà {c['ten']};"],
            muc=[("BÊN CHUYỂN NHƯỢNG (BÊN A)", kh_block(c)), ("BÊN NHẬN CHUYỂN NHƯỢNG (BÊN B)", ben_nhan),
                 ("ĐIỀU 1. ĐỐI TƯỢNG CHUYỂN NHƯỢNG", [f"Toàn bộ quyền và nghĩa vụ của bên mua theo hợp đồng {c['so_hdmb']} đối với {can_info(c)}; diện tích sàn {c['dtxd']} m²; giá trị hợp đồng {c['gia_hdmb_txt']} đồng.",
                                                      "Tại thời điểm chuyển nhượng, nhà ở chưa bàn giao và chưa nộp hồ sơ đề nghị cấp Giấy chứng nhận."]),
                 ("ĐIỀU 2. GIÁ CHUYỂN NHƯỢNG VÀ THANH TOÁN", [f"Số tiền Bên A đã thanh toán cho chủ đầu tư (đợt 1–2): {t.get('Số tiền bên chuyển nhượng đã trả chủ đầu tư (đợt 1–2)', NA)}.",
                                                              f"Giá chuyển nhượng: {t.get('Giá chuyển nhượng', NA)}.",
                                                              f"Bên B tiếp tục thanh toán cho chủ đầu tư các đợt còn lại (đợt 3–5) theo hợp đồng mua bán."]),
                 ("ĐIỀU 3. NGHĨA VỤ THUẾ, PHÍ", [f"Bên A nộp thuế thu nhập cá nhân: {t.get('Thuế TNCN 2% trên giá chuyển nhượng', NA)}."]),
                 ("ĐIỀU 4. XÁC NHẬN CỦA CHỦ ĐẦU TƯ", [f"Văn bản này có hiệu lực đối với chủ đầu tư sau khi được chủ đầu tư xác nhận ({t.get('Văn bản xác nhận chuyển nhượng', NA)}).",
                                                      f"Văn bản được công chứng tại {noi}."])],
            ky=("BÊN A", "BÊN B", "CÔNG CHỨNG VIÊN"))),
        (f"{base}/Tờ khai thuế thu nhập cá nhân chuyển nhượng hợp đồng.docx", _doc(
            c, "Tờ khai thuế thu nhập cá nhân đối với thu nhập từ chuyển nhượng bất động sản",
            dia_diem_ngay=f"Hà Nội, ngày {str(t.get('Thuế TNCN 2% trên giá chuyển nhượng', '')).split('tờ khai ngày ')[-1].split(',')[0] or NA}",
            can_cu=["Căn cứ Luật Thuế thu nhập cá nhân số 109/2025/QH15 và văn bản hướng dẫn;"],
            muc=[("Người nộp thuế", kh_block(c)), ("Thông tin chuyển nhượng",
                  [f"Loại: chuyển nhượng hợp đồng mua bán nhà ở hình thành trong tương lai – {can_info(c)}",
                   f"Văn bản chuyển nhượng: số {so} ngày {ngay}", f"Giá chuyển nhượng: {t.get('Giá chuyển nhượng', NA)}",
                   f"Thuế suất: 2% trên giá chuyển nhượng", f"Số thuế phải nộp: {t.get('Thuế TNCN 2% trên giá chuyển nhượng', NA)}"])],
            ky=("NGƯỜI NỘP THUẾ",))),
        (f"{base}/Văn bản xác nhận chuyển nhượng của chủ đầu tư.docx", _doc(
            c, "Văn bản xác nhận chuyển nhượng hợp đồng mua bán", so=str(t.get("Văn bản xác nhận chuyển nhượng", NA)).split(" ngày")[0],
            dia_diem_ngay=f"Hà Nội, {_ngay(str(t.get('Văn bản xác nhận chuyển nhượng', '')).split(' ngày ')[-1])}",
            muc=[("Chủ đầu tư", cdt_block(c)),
                 ("", [f"Xác nhận việc bà {c['ten']} chuyển nhượng hợp đồng {c['so_hdmb']} cho ông {t.get('Họ và tên', NA)} theo văn bản công chứng số {so} ngày {ngay}.",
                       f"Kể từ ngày xác nhận, ông {t.get('Họ và tên', NA)} là bên mua, kế thừa toàn bộ quyền và nghĩa vụ; các đợt 3–5 do {t.get('Bên thanh toán đợt 3–5', NA)} thanh toán.",
                       f"Bên nhận bàn giao và đứng tên Giấy chứng nhận: {t.get('Bên nhận bàn giao và đứng tên Giấy chứng nhận', NA)}.",
                       "Chủ đầu tư đã thu hồi bản gốc hợp đồng mua bán của bên chuyển nhượng và đã kiểm tra chứng từ nộp thuế thu nhập cá nhân."])],
            ky=(f"ĐẠI DIỆN {str(c['cdt']).upper()}",))),
    ]


def b03(c):
    t, base = c["th"], f"{G[5]}/TH-B03-Tất toán vay trước hạn và giải chấp"
    nh = c.get("ngan_hang") or NA
    return [
        (f"{base}/Đề nghị tất toán khoản vay trước hạn.docx", _doc(
            c, "Giấy đề nghị tất toán khoản vay trước hạn", dia_diem_ngay=f"Đà Nẵng, {_ngay(t.get('Ngày đề nghị tất toán'))}",
            muc=[("Kính gửi", [nh]), ("Bên vay", kh_block(c)),
                 ("Nội dung", [f"Hợp đồng tín dụng: {t.get('Hợp đồng tín dụng', NA)}; số tiền vay {c['tien_vay_txt']} đồng.",
                               f"Tài sản bảo đảm: quyền tài sản phát sinh từ hợp đồng mua bán {c['so_hdmb']} ({can_info(c)}) theo {t.get('Hợp đồng thế chấp quyền tài sản phát sinh từ HĐMB', NA)}.",
                               f"Đề nghị tất toán toàn bộ dư nợ vào ngày {t.get('Ngày tất toán', NA)} và giải chấp tài sản bảo đảm để làm thủ tục cấp Giấy chứng nhận."])],
            ky=("BÊN VAY",))),
        (f"{base}/Văn bản xác nhận tất toán và giải chấp.docx", _doc(
            c, "Văn bản xác nhận tất toán khoản vay và giải chấp tài sản bảo đảm",
            so=str(t.get("Văn bản xác nhận tất toán và giải chấp của Techcombank", NA)).replace("Số ", "").split(" ngày")[0],
            dia_diem_ngay=f"Đà Nẵng, {_ngay(str(t.get('Văn bản xác nhận tất toán và giải chấp của Techcombank', '')).split(' ngày ')[-1])}",
            muc=[("Kính gửi", [f"Ông {c['ten']}; {c['cdt']}"]),
                 ("", [f"{nh} xác nhận khách hàng đã tất toán ngày {t.get('Ngày tất toán', NA)}:",
                       f"- Dư nợ gốc: {t.get('Dư nợ gốc tại ngày tất toán', NA)}", f"- Lãi đến ngày tất toán: {t.get('Lãi đến ngày tất toán', NA)}",
                       f"- Phí trả nợ trước hạn: {t.get('Phí trả nợ trước hạn (1% dư nợ gốc)', NA)}", f"- Tổng số tiền đã thu: {t.get('Tổng số tiền tất toán', NA)}",
                       f"{nh} đồng ý giải chấp quyền tài sản phát sinh từ hợp đồng mua bán {c['so_hdmb']} và sẽ yêu cầu xóa đăng ký thế chấp ({t.get('Đăng ký thế chấp', NA)}).",
                       "Chủ đầu tư được giao Giấy chứng nhận trực tiếp cho khách hàng, không phải chuyển cho ngân hàng."])],
            ky=(f"ĐẠI DIỆN {nh.upper()}",))),
        (f"{base}/Phiếu yêu cầu xóa đăng ký thế chấp.docx", _doc(
            c, "Phiếu yêu cầu xóa đăng ký biện pháp bảo đảm", dia_diem_ngay=f"Đà Nẵng, {_ngay(t.get('Nộp đơn xóa đăng ký thế chấp'))}",
            can_cu=["Căn cứ Nghị định số 99/2022/NĐ-CP ngày 30/11/2022 của Chính phủ về đăng ký biện pháp bảo đảm;"],
            muc=[("Kính gửi", ["Trung tâm Đăng ký giao dịch, tài sản tại Đà Nẵng"]),
                 ("Bên bảo đảm", kh_block(c)), ("Bên nhận bảo đảm", [nh]),
                 ("Nội dung yêu cầu", [f"Xóa đăng ký thế chấp quyền tài sản phát sinh từ hợp đồng mua bán {c['so_hdmb']} đã đăng ký: {t.get('Đăng ký thế chấp', NA)}.",
                                       "Căn cứ xóa: nghĩa vụ được bảo đảm đã chấm dứt do bên vay tất toán toàn bộ khoản vay.",
                                       f"Kết quả: hoàn tất xóa đăng ký ngày {t.get('Hoàn tất xóa đăng ký', NA)}."])],
            ky=("NGƯỜI YÊU CẦU",))),
    ]


def b04(c):
    t, base = c["th"], f"{G[4]}/TH-B04-Chấm dứt ủy quyền"
    so, ngay, noi = _ct(t.get("Văn bản hủy bỏ hợp đồng ủy quyền"))
    uq = [f"Ông/Bà: {c.get('nguoi_uq') or NA}", f"CCCD số: {c.get('cccd_uq') or NA}"]
    return [
        (f"{base}/Văn bản hủy bỏ hợp đồng ủy quyền.docx", _doc(
            c, "Văn bản thỏa thuận hủy bỏ hợp đồng ủy quyền", so=so, dia_diem_ngay=f"Hà Nội, {_ngay(ngay)}",
            can_cu=["Căn cứ Bộ luật Dân sự năm 2015 (quy định về hợp đồng ủy quyền và đơn phương chấm dứt, hủy bỏ hợp đồng);", "Căn cứ Luật Công chứng;"],
            muc=[("BÊN ỦY QUYỀN", kh_block(c)), ("BÊN ĐƯỢC ỦY QUYỀN", uq),
                 ("NỘI DUNG", [f"Hai bên thỏa thuận hủy bỏ hợp đồng ủy quyền {t.get('Hợp đồng ủy quyền', NA)} kể từ ngày ký văn bản này.",
                               f"Lý do: {t.get('Lý do', NA)}.",
                               "Bên được ủy quyền bàn giao lại toàn bộ giấy tờ đã nhận và không còn quyền ký kết, nhận bàn giao hay nộp hồ sơ thay bên ủy quyền.",
                               f"Văn bản được công chứng tại {noi}."])],
            ky=("BÊN ỦY QUYỀN", "BÊN ĐƯỢC ỦY QUYỀN", "CÔNG CHỨNG VIÊN"))),
        (f"{base}/Thông báo chấm dứt ủy quyền gửi chủ đầu tư.docx", _doc(
            c, "Thông báo chấm dứt ủy quyền", so=str(t.get("Thông báo chấm dứt ủy quyền gửi chủ đầu tư", NA)).split(" ngày")[0],
            dia_diem_ngay=f"Hà Nội, {_ngay(str(t.get('Thông báo chấm dứt ủy quyền gửi chủ đầu tư', '')).split(' ngày ')[-1])}",
            muc=[("Kính gửi", [c["cdt"]]),
                 ("", [f"Tôi là {c['ten']}, bên mua theo hợp đồng {c['so_hdmb']} ({can_info(c)}).",
                       f"Hợp đồng ủy quyền với ông/bà {c.get('nguoi_uq') or NA} đã bị hủy bỏ theo văn bản công chứng số {so} ngày {ngay}.",
                       f"Từ nay, {t.get('Người ký biên bản bàn giao và hồ sơ cấp Giấy chứng nhận', NA)} trực tiếp ký biên bản bàn giao và hồ sơ cấp Giấy chứng nhận. Đề nghị chủ đầu tư không tiếp nhận văn bản do người được ủy quyền cũ ký."])],
            ky=("NGƯỜI THÔNG BÁO",))),
        (f"{base}/Xác nhận của chủ đầu tư về việc chấm dứt ủy quyền.docx", _doc(
            c, "Văn bản xác nhận tiếp nhận thông báo chấm dứt ủy quyền", dia_diem_ngay=f"Hà Nội, {_ngay(t.get('Chủ đầu tư xác nhận'))}",
            muc=[("Chủ đầu tư", cdt_block(c)),
                 ("", [f"Đã tiếp nhận thông báo {t.get('Thông báo chấm dứt ủy quyền gửi chủ đầu tư', NA)} của bà {c['ten']}.",
                       "Đã cập nhật hồ sơ khách hàng: chấm dứt tư cách người được ủy quyền; lịch bàn giao gửi trực tiếp cho khách hàng."])],
            ky=(f"ĐẠI DIỆN {str(c['cdt']).upper()}",))),
    ]


def b05(c):
    t, base = c["th"], f"{G[4]}/TH-B05-Chênh lệch diện tích khi bàn giao"
    bb = str(t.get("Biên bản đo đạc", NA))
    pl = str(t.get("Phụ lục điều chỉnh giá", NA))
    return [
        (f"{base}/Biên bản đo đạc diện tích thực tế.docx", _doc(
            c, "Biên bản đo đạc diện tích thực tế", dia_diem_ngay=f"Hà Nội, {_ngay(bb.split('Ngày ')[-1].split(',')[0])}",
            muc=[("Thành phần", [f"Đại diện chủ đầu tư: {c['cdt']}", f"Khách hàng: {c['ten']} – CCCD {c['cccd']}", f"Đơn vị đo: {bb.split('đơn vị đo: ')[-1]}"]),
                 ("Kết quả", [f"Sản phẩm: {can_info(c)}", f"Diện tích xây dựng theo hợp đồng: {t.get('DTXD theo hợp đồng (m²)', NA)} m²",
                              f"Diện tích xây dựng đo thực tế: {t.get('DTXD đo thực tế (m²)', NA)} m²", f"Chênh lệch: {t.get('Chênh lệch', NA)}",
                              f"Ngưỡng chênh lệch không điều chỉnh giá theo hợp đồng: {t.get('Ngưỡng không điều chỉnh giá theo hợp đồng', NA)} – vượt ngưỡng, phải quyết toán."])],
            ky=("ĐẠI DIỆN CHỦ ĐẦU TƯ", "KHÁCH HÀNG", "ĐƠN VỊ ĐO"))),
        (f"{base}/Bảng quyết toán chênh lệch diện tích.docx", _doc(
            c, "Bảng quyết toán giá trị chênh lệch diện tích",
            muc=[("", [f"Hợp đồng: {c['so_hdmb']} – giá trị {c['gia_hdmb_txt']} đồng",
                       f"Đơn giá điều chỉnh: {t.get('Đơn giá điều chỉnh (Đơn giá TTS/m²)', NA)}",
                       f"Diện tích chênh lệch: {t.get('Chênh lệch', NA)}", f"Số tiền giảm: {t.get('Số tiền giảm', NA)}",
                       f"Giá trị hợp đồng sau điều chỉnh: {t.get('Giá trị HĐMB sau điều chỉnh', NA)}", f"Cấn trừ: {t.get('Cấn trừ', NA)}"])],
            ky=("NGƯỜI LẬP", "KẾ TOÁN TRƯỞNG"))),
        (f"{base}/Phụ lục điều chỉnh giá theo diện tích thực tế.docx", _doc(
            c, f"Phụ lục hợp đồng mua bán số {c['so_hdmb']}", so=pl.split(" ngày")[0],
            dia_diem_ngay=f"Hà Nội, {_ngay(pl.split(' ngày ')[-1])}",
            can_cu=["Căn cứ Luật Nhà ở số 27/2023/QH15;", "Căn cứ điều khoản về diện tích và điều chỉnh giá của hợp đồng mua bán;"],
            muc=[("BÊN BÁN", cdt_block(c)), ("BÊN MUA", kh_block(c)),
                 ("ĐIỀU 1", [f"Diện tích ghi trên Giấy chứng nhận: {t.get('Diện tích ghi trên Giấy chứng nhận', NA)}."]),
                 ("ĐIỀU 2", [f"Giá trị hợp đồng giảm {t.get('Số tiền giảm', NA)}, còn {t.get('Giá trị HĐMB sau điều chỉnh', NA)}.", f"{t.get('Cấn trừ', NA)}."])],
            ky=("BÊN BÁN", "BÊN MUA"))),
        (f"{base}/Thông báo điều chỉnh giá gửi ngân hàng.docx", _doc(
            c, "Thông báo điều chỉnh giá trị hợp đồng mua bán", dia_diem_ngay=f"Hà Nội, {_ngay(str(t.get('Thông báo cho MBBank', '')).split(' ngày ')[-1])}",
            muc=[("Kính gửi", [str(c.get("ngan_hang") or NA)]),
                 ("", [f"{c['cdt']} thông báo hợp đồng {c['so_hdmb']} của khách hàng {c['ten']} được điều chỉnh theo {pl}.",
                       f"Giá trị sau điều chỉnh: {t.get('Giá trị HĐMB sau điều chỉnh', NA)}. Đề nghị ngân hàng rà soát số tiền giải ngân còn lại cho phù hợp."])],
            ky=(f"ĐẠI DIỆN {str(c['cdt']).upper()}",))),
    ]


def b06(c):
    t, base = c["th"], f"{G[1]}/TH-B06-Người Việt Nam định cư ở nước ngoài"
    return [
        (f"{base}/Hợp đồng ủy quyền chứng nhận tại cơ quan đại diện.docx", _doc(
            c, "Hợp đồng ủy quyền", so=c.get("so_uq") or NA, dia_diem_ngay=f"Sydney, Úc, ngày 20 tháng 07 năm 2026",
            can_cu=["Căn cứ Bộ luật Dân sự năm 2015;", "Căn cứ Luật Công chứng (công chứng tại cơ quan đại diện ngoại giao, cơ quan đại diện lãnh sự của Việt Nam ở nước ngoài);"],
            muc=[("BÊN ỦY QUYỀN", [f"Bà: {c['ten']} – quốc tịch {t.get('Quốc tịch', NA)}", f"Hộ chiếu: {t.get('Hộ chiếu Việt Nam', NA)}",
                                   f"CCCD số: {c['cccd']}", f"Nơi cư trú hiện nay: {t.get('Nơi cư trú', NA)}"]),
                 ("BÊN ĐƯỢC ỦY QUYỀN", [f"Bà/Ông: {c.get('nguoi_uq') or NA} – CCCD {c.get('cccd_uq') or NA}"]),
                 ("PHẠM VI ỦY QUYỀN", [f"{t.get('Phạm vi ủy quyền', NA)} đối với {can_info(c)}."]),
                 ("THỜI HẠN", [str(t.get("Thời hạn ủy quyền", NA))]),
                 ("CHỨNG NHẬN", [str(t.get("Cơ quan chứng nhận", NA))])],
            ky=("BÊN ỦY QUYỀN", "VIÊN CHỨC LÃNH SỰ"))),
        (f"{base}/Phiếu thông tin người mua là người Việt Nam định cư ở nước ngoài.docx", _doc(
            c, "Phiếu thông tin người mua là người Việt Nam định cư ở nước ngoài", dia_diem_ngay=f"Hà Nội, {_ngay(c['ngay_giu_cho'])}",
            muc=[("Thông tin nhân thân", [f"Họ và tên: {c['ten']}", f"Quốc tịch: {t.get('Quốc tịch', NA)}", f"Hộ chiếu: {t.get('Hộ chiếu Việt Nam', NA)}",
                                          f"Nơi cư trú: {t.get('Nơi cư trú', NA)}", f"Giấy tờ cư trú ở nước ngoài: {t.get('Giấy tờ cư trú ở nước ngoài', NA)}"]),
                 ("Thanh toán", [f"Nguồn tiền: {t.get('Nguồn tiền', NA)}"]),
                 ("Đại diện giao dịch tại Việt Nam", [f"{c.get('nguoi_uq') or NA} theo hợp đồng ủy quyền {c.get('so_uq') or NA}"])],
            ky=("KHÁCH HÀNG/NGƯỜI ĐƯỢC ỦY QUYỀN", "NHÂN VIÊN TIẾP NHẬN"))),
        (f"{base}/Phiếu kiểm tra điều kiện được sở hữu nhà ở.docx", _doc(
            c, "Phiếu kiểm tra điều kiện được sở hữu nhà ở tại Việt Nam",
            can_cu=["Căn cứ Luật Nhà ở số 27/2023/QH15;", "Căn cứ Luật Đất đai số 31/2024/QH15;"],
            muc=[("Kết quả kiểm tra", [f"Người mua: {c['ten']} – người Việt Nam định cư ở nước ngoài, quốc tịch {t.get('Quốc tịch', NA)}.",
                                       "Là công dân Việt Nam nên được sở hữu nhà ở như công dân trong nước; không áp dụng hạn chế về số lượng và thời hạn sở hữu của người nước ngoài.",
                                       f"Giấy tờ đối chiếu: hộ chiếu Việt Nam ({t.get('Hộ chiếu Việt Nam', NA)}), CCCD {c['cccd']}.",
                                       f"Văn bản ủy quyền: {t.get('Cơ quan chứng nhận', NA)}.", "Kết luận: đủ điều kiện ký hợp đồng mua bán."])],
            ky=("NGƯỜI KIỂM TRA", "TRƯỞNG BỘ PHẬN PHÁP CHẾ"))),
    ]


def b07(c):
    t, base = c["th"], f"{G[5]}/TH-B07-Bên mua qua đời và thừa kế"
    so, ngay, noi = _ct(t.get("Văn bản thỏa thuận phân chia di sản"))
    hk1, hk2 = str(t.get("Người thừa kế hàng thứ nhất 1", NA)), str(t.get("Người thừa kế hàng thứ nhất 2", NA))
    return [
        (f"{base}/Trích lục khai tử.docx", _doc(
            c, "Trích lục khai tử (bản sao lưu hồ sơ)", so=str(t.get("Trích lục khai tử", NA)).replace("Số ", "").split(" ngày")[0],
            muc=[("", [f"Họ, chữ đệm, tên người đã chết: {c['ten']}", f"Ngày sinh: {c['ngay_sinh']}", f"CCCD số: {c['cccd']}",
                       f"Ngày chết: {t.get('Ngày mất', NA)}", f"Nơi đăng ký khai tử: {NA}",
                       f"Ngày cấp trích lục: {str(t.get('Trích lục khai tử', '')).split(' ngày ')[-1]}"])],
            ky=("NGƯỜI KÝ TRÍCH LỤC",))),
        (f"{base}/Thông báo chấm dứt ủy quyền do bên ủy quyền chết.docx", _doc(
            c, "Thông báo về việc chấm dứt đại diện theo ủy quyền", dia_diem_ngay=f"Hà Nội, ngày {NA}",
            can_cu=["Căn cứ Bộ luật Dân sự năm 2015 (đại diện theo ủy quyền chấm dứt khi người được đại diện là cá nhân chết);"],
            muc=[("Kính gửi", [f"Ông/Bà {c.get('nguoi_uq') or NA} (CCCD {c.get('cccd_uq') or NA})"]),
                 ("", [f"{c['cdt']} thông báo: hợp đồng ủy quyền {c.get('so_uq') or NA} {str(t.get('Hợp đồng ủy quyền UQ/29/2026/HP với Nguyễn Gia Châu', NA)).lower()}.",
                       "Chủ đầu tư không tiếp nhận văn bản, yêu cầu do người được ủy quyền ký kể từ ngày này; mọi giao dịch tiếp theo thực hiện với người thừa kế hợp pháp."])],
            ky=(f"ĐẠI DIỆN {str(c['cdt']).upper()}",))),
        (f"{base}/Văn bản thỏa thuận phân chia di sản.docx", _doc(
            c, "Văn bản thỏa thuận phân chia di sản thừa kế", so=so, dia_diem_ngay=f"Hà Nội, {_ngay(ngay)}",
            can_cu=["Căn cứ Bộ luật Dân sự năm 2015 (phần thừa kế);", "Căn cứ Luật Công chứng;",
                    f"Căn cứ trích lục khai tử {t.get('Trích lục khai tử', NA)};"],
            muc=[("NGƯỜI ĐỂ LẠI DI SẢN", [f"Bà {c['ten']}, sinh ngày {c['ngay_sinh']}, CCCD {c['cccd']}, chết ngày {t.get('Ngày mất', NA)}; không để lại di chúc."]),
                 ("NHỮNG NGƯỜI THỪA KẾ THEO PHÁP LUẬT (HÀNG THỨ NHẤT)", [hk1, hk2, f"Cha của người để lại di sản: {t.get('Cha của bên mua', NA)}."]),
                 ("DI SẢN", [f"Quyền và nghĩa vụ của bên mua theo hợp đồng {c['so_hdmb']} ngày {c['ngay_hdmb']} với {c['cdt']} đối với {can_info(c)}."]),
                 ("THỎA THUẬN", [str(t.get("Văn bản thỏa thuận phân chia di sản", NA)).split("; ", 1)[-1] + ".",
                                 f"Việc niêm yết đã thực hiện: {t.get('Niêm yết thỏa thuận phân chia di sản', NA)}; không có khiếu nại.",
                                 f"Thuế, lệ phí: {t.get('Thuế TNCN và lệ phí trước bạ', NA)}.", f"Văn bản được công chứng tại {noi}."])],
            ky=("NGƯỜI THỪA KẾ", "NGƯỜI THỪA KẾ", "CÔNG CHỨNG VIÊN"))),
        (f"{base}/Văn bản xác nhận người kế thừa hợp đồng.docx", _doc(
            c, "Văn bản xác nhận người kế thừa quyền và nghĩa vụ hợp đồng mua bán", dia_diem_ngay=f"Hà Nội, {_ngay(t.get('Văn bản xác nhận người kế thừa hợp đồng'))}",
            muc=[("Chủ đầu tư", cdt_block(c)),
                 ("", [f"Căn cứ văn bản thỏa thuận phân chia di sản số {so} ngày {ngay}, xác nhận {t.get('Người đứng tên', NA)} kế thừa toàn bộ quyền và nghĩa vụ của bên mua theo hợp đồng {c['so_hdmb']}.",
                       f"Hồ sơ cấp Giấy chứng nhận đã nộp: {t.get('Hồ sơ đã nộp ngày 24/01/2028', NA)}.",
                       f"Giấy chứng nhận được cấp cho: {t.get('Người đứng tên', NA)}."])],
            ky=(f"ĐẠI DIỆN {str(c['cdt']).upper()}", "NGƯỜI KẾ THỪA"))),
    ]



def sinh(kh, c):
    c = dict(c)
    c["gia_hdmb_txt"] = f"{int(round(c['gia_hdmb'])):,}".replace(",", ".") if c.get("gia_hdmb") else NA
    c["tien_vay_txt"] = f"{int(round(c['tien_vay'])):,}".replace(",", ".") if c.get("tien_vay") else NA
    fn = {"KH022": b01, "KH023": b02, "KH024": b03, "KH025": b04, "KH027": b05, "KH028": b06, "KH029": b07}.get(kh)
    return fn(c) if fn else []
