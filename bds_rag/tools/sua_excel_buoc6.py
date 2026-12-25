import csv
import datetime
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.doi_chieu import XLSX, excel_rows

LOG = os.path.join(ROOT, "data", "nhat_ky_thay_doi_dataset.csv")
CACHE = os.path.join(ROOT, "data", "cache_text_hoso.json")
MOCK = "Dữ liệu mock bổ sung 14/12/2026 (Phần 1 bước 6)"


def bang_gia():
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, data_only=True, read_only=True)
    rows = [r for r in wb["Bang_gia_100_can"].iter_rows(values_only=True) if r and len(r) > 4]
    hdr = [str(h).replace("\n", " ") for h in rows[0]]
    return {r[3]: dict(zip(hdr, r)) for r in rows[1:] if r[3]}


def plan_changes():
    X = excel_rows()
    BG = bang_gia()
    C = json.load(open(CACHE, encoding="utf-8"))
    ch = []

    for i in range(3, 21):
        kh = f"KH{i:03d}"
        cnt = Counter()
        for rel, v in C.items():
            if rel.startswith(kh):
                cnt.update(re.findall(r"(?:định danh cá nhân|CCCD(?: số)?|Căn cước(?: công dân)?(?: số)?)[:\s]*([0-9]{12})", v["t"]))
        so = cnt.most_common(1)[0][0]
        cu = str(X[kh]["TT_Khách.CCCD"])
        assert so[-6:] == cu[-6:], (kh, so, cu)
        ch.append(("TT_Khách", kh, "CCCD", so, "Excel 11 chữ số; lấy số 12 chữ số ghi trên giấy tờ của khách"))

    def set_unit(kh, code, truc, cuoc_ty_le, ly_do, stt=None):
        b, x = BG[code], X[kh]
        hd = round(b["Giá bán gồm VAT và KPBT"])
        dt_dat = b["DT đất (m²)"] if isinstance(b["DT đất (m²)"], (int, float)) else None
        vals = {"Phân khu": b["Phân khu"], "Trục đường": truc, "STT căn": stt if stt is not None else b["STT"],
                "Mã căn": code, "Loại hình": b["Loại Hình"], "Loại căn": b["Loại căn"], "TCBG": b["TCBG"],
                "DT đất (m²)": dt_dat, "DTXD (m²)": b["DTXD (m²)"],
                "Giá bán trước VAT": b["Giá bán trước VAT"], "VAT": b["VAT"], "KPBT": b["KPBT"],
                "Giá bán gồm VAT và KPBT": b["Giá bán gồm VAT và KPBT"], "Giá TTS": b["Giá TTS"],
                "Đơn giá TTS/m²": b["Đơn giá TTS/m²"]}
        for k, v in vals.items():
            ch.append(("TT_Mua", kh, k, v, ly_do))
        ch.append(("TK_Giao dịch", kh, "Tiền đặt cọc", round(hd * cuoc_ty_le), ly_do))
        ch.append(("TK_Giao dịch", kh, "Giá trị HĐMB", hd, ly_do))
        tl = x["TK_Giao dịch.Tỷ lệ vay"] or 0
        if tl:
            ch.append(("TK_Giao dịch", kh, "Số tiền vay", round(hd * tl), ly_do))
        lich = str(x["TĐ_Thanh toán.Lịch áp dụng"])
        assert lich.startswith("Lịch cũ"), (kh, lich)
        cols = ["Đợt 1 - 20%", "Đợt 2 - 30% (KH026: 10%)", "Đợt 3 - 20% (lịch cũ 30%)",
                "Bàn giao - 25% (KH026: 45%; lịch cũ 10%)", "Nhận GCN - 5% (lịch cũ 10%)"]
        for c, p in zip(cols, [0.2, 0.3, 0.3, 0.1, 0.1]):
            ch.append(("TĐ_Thanh toán", kh, c, round(hd * p), ly_do))
        return lich

    lt = "theo hợp đồng trong hồ sơ Mock Data (Excel ghi căn trùng với khách khác)"
    for kh, code, truc in [("KH009", "NS3-04", "Đường Trường Sa"), ("KH012", "TN2-37", "Đường Trường Sa"),
                           ("KH018", "CT6-33", "Đường Cát Tường 6"), ("KH019", "CT4-11", "Đường Cát Tường 4")]:
        set_unit(kh, code, truc, 0.1, lt)
        ch.append(("TĐ_Thanh toán", kh, "Lịch áp dụng",
                   "Lịch cũ 20/30/30/10/10 – đã sửa theo hồ sơ Mock Data ngày 14/12/2026 (mã căn, giá trị HĐMB)", lt))
    ln = "căn cũ trùng căn của khách khác trong hồ sơ; chuyển sang căn còn trống trong Bang_gia_100_can"
    set_unit("KH022", "HG6-09", "Đường Hoàng Gia 6", 0.2, ln)
    set_unit("KH023", "TCO-3402", "Đường Trường Sa", 0.2, ln, stt=3402)
    return X, BG, ch


def fmt(n):
    return f"{round(n):,}".replace(",", ".")


def th_bo_sung(X, BG):
    hd22 = round(BG["HG6-09"]["Giá bán gồm VAT và KPBT"])
    hd23 = round(BG["TCO-3402"]["Giá bán gồm VAT và KPBT"])
    hd27 = round(X["KH027"]["TK_Giao dịch.Giá trị HĐMB"])
    dg27 = X["KH027"]["TT_Mua.Đơn giá TTS/m²"]
    dt27 = X["KH027"]["TT_Mua.DTXD (m²)"]
    da23 = round(hd23 * 0.5)
    gia_cn = da23 + 1_150_000_000
    no24 = 14_420_215_630
    lai24 = 98_640_000
    phi24 = round(no24 * 0.01)
    dt_tt = 374.2
    giam27 = round((dt27 - dt_tt) * dg27)
    dot4 = round(hd27 * 0.1)
    R = []

    def add(kh, th, nhom, truong, gt, ghi=""):
        R.append([kh, th, nhom, truong, gt, ghi or MOCK])

    cdt = "Lấy từ hồ sơ KH050 (Giai đoạn 1, hợp đồng đặt cọc) để thống nhất toàn bộ hồ sơ"
    for t, v in [("Người đại diện chủ đầu tư", "Phạm Văn Hùng"), ("Chức vụ người đại diện", "Tổng Giám đốc"),
                 ("Địa chỉ chủ đầu tư", "Số 7 đường Bằng Lăng 1, khu đô thị Vinhomes Riverside, phường Việt Hưng, Hà Nội"),
                 ("Điện thoại chủ đầu tư", "024 3974 9999"),
                 ("Tài khoản nhận tiền của chủ đầu tư", "1234 5678 9999 tại Ngân hàng TMCP Ngoại thương Việt Nam (Vietcombank) – Chi nhánh Thăng Long")]:
        add("CHUNG", "Thông tin chủ đầu tư", "Chủ đầu tư", t, v, cdt)
    vpcc = "Văn phòng công chứng Minh An (mô phỏng)"

    th = "TH-B01 Ly hôn sau khi ký HĐMB"
    for n, t, v in [
        ("Ly hôn", "Cơ quan giải quyết", "Tòa án nhân dân khu vực 1 – Hải Phòng"),
        ("Ly hôn", "Số quyết định công nhận thuận tình ly hôn", "125/2027/QĐST-HNGĐ"),
        ("Ly hôn", "Ngày quyết định", "15/03/2027"),
        ("Ly hôn", "Các bên", "Đặng Trà Hà và Lê Ngọc Tuấn (CCCD 011075789319)"),
        ("Chia tài sản", "Văn bản thỏa thuận phân chia tài sản chung", f"Công chứng số 1842/2027 ngày 22/03/2027 tại {vpcc}"),
        ("Chia tài sản", "Kết quả", "Đặng Trà Hà nhận toàn bộ quyền và nghĩa vụ theo HĐMB-022/2026/HP"),
        ("Chia tài sản", "Khoản thanh toán chênh lệch cho Lê Ngọc Tuấn", "3.500.000.000 đồng"),
        ("Ngân hàng", "Văn bản chấp thuận của MBBank", "Số 0458/2027/MB-HP ngày 02/04/2027"),
        ("Ngân hàng", "Nội dung chấp thuận", "Đặng Trà Hà là bên vay duy nhất; Lê Ngọc Tuấn rút khỏi tư cách đồng vay"),
        ("Ngân hàng", "Dư nợ tại ngày 02/04/2027", fmt(hd22 * 0.3) + " đồng"),
        ("Ngân hàng", "Hợp đồng thế chấp sửa đổi", "HĐTC-022/2026/MB-SĐ01 ngày 10/04/2027; đăng ký thay đổi ngày 15/04/2027"),
        ("Hợp đồng", "Phụ lục đổi bên mua", "PL-02/HĐMB-022/2026/HP ngày 10/04/2027: bên mua từ \"Đặng Trà Hà và Lê Ngọc Tuấn\" thành \"Đặng Trà Hà\""),
        ("Hợp đồng", "Tình trạng hôn nhân sau 15/03/2027", "Đã ly hôn"),
        ("Giấy chứng nhận", "Người đứng tên", "Đặng Trà Hà")]:
        add("KH022", th, n, t, v)

    th = "TH-B02 Chuyển nhượng hợp đồng mua bán trước bàn giao"
    for n, t, v in [
        ("Bên nhận chuyển nhượng", "Họ và tên", "Nguyễn Thế Bảo"),
        ("Bên nhận chuyển nhượng", "Giới tính", "Nam"),
        ("Bên nhận chuyển nhượng", "Ngày sinh", "12/05/1985"),
        ("Bên nhận chuyển nhượng", "CCCD", "001085334712"),
        ("Bên nhận chuyển nhượng", "Ngày cấp CCCD", "10/08/2021"),
        ("Bên nhận chuyển nhượng", "Nơi cấp CCCD", "Cục CSQLHC về TTXH"),
        ("Bên nhận chuyển nhượng", "Địa chỉ thường trú", "Số 21 ngõ 54 phố Lê Thanh Nghị, phường Bạch Mai, Hà Nội"),
        ("Bên nhận chuyển nhượng", "Số điện thoại", "0912448307"),
        ("Chuyển nhượng", "Văn bản chuyển nhượng hợp đồng", f"Công chứng số 2307/2027 ngày 12/05/2027 tại {vpcc}"),
        ("Chuyển nhượng", "Số tiền bên chuyển nhượng đã trả chủ đầu tư (đợt 1–2)", fmt(da23) + " đồng"),
        ("Chuyển nhượng", "Giá chuyển nhượng", fmt(gia_cn) + " đồng"),
        ("Thuế", "Thuế TNCN 2% trên giá chuyển nhượng", fmt(gia_cn * 0.02) + " đồng; tờ khai ngày 18/05/2027, nộp ngày 20/05/2027"),
        ("Chủ đầu tư", "Văn bản xác nhận chuyển nhượng", "XN-CN-023/2027 ngày 26/05/2027"),
        ("Sau chuyển nhượng", "Bên thanh toán đợt 3–5", "Nguyễn Thế Bảo"),
        ("Sau chuyển nhượng", "Bên nhận bàn giao và đứng tên Giấy chứng nhận", "Nguyễn Thế Bảo")]:
        add("KH023", th, n, t, v)

    th = "TH-B03 Tất toán vay trước hạn và giải chấp"
    for n, t, v in [
        ("Tín dụng", "Hợp đồng tín dụng", "HĐTD-024/2026/TCB ngày 05/07/2026, thời hạn 240 tháng"),
        ("Tín dụng", "Hợp đồng thế chấp quyền tài sản phát sinh từ HĐMB", "HĐTC-024/2026/TCB ngày 05/07/2026"),
        ("Tín dụng", "Đăng ký thế chấp", "Trung tâm Đăng ký giao dịch, tài sản tại Đà Nẵng, ngày 08/07/2026, số đơn 2607-DN-0451"),
        ("Tất toán", "Ngày đề nghị tất toán", "10/01/2028"),
        ("Tất toán", "Dư nợ gốc tại ngày tất toán", fmt(no24) + " đồng"),
        ("Tất toán", "Lãi đến ngày tất toán", fmt(lai24) + " đồng"),
        ("Tất toán", "Phí trả nợ trước hạn (1% dư nợ gốc)", fmt(phi24) + " đồng"),
        ("Tất toán", "Tổng số tiền tất toán", fmt(no24 + lai24 + phi24) + " đồng"),
        ("Tất toán", "Ngày tất toán", "15/01/2028"),
        ("Giải chấp", "Văn bản xác nhận tất toán và giải chấp của Techcombank", "Số 0091/2028/TCB-DN ngày 16/01/2028"),
        ("Giải chấp", "Nộp đơn xóa đăng ký thế chấp", "17/01/2028"),
        ("Giải chấp", "Hoàn tất xóa đăng ký", "18/01/2028"),
        ("Giấy chứng nhận", "Giao Giấy chứng nhận", "Giao trực tiếp cho Trần Hữu Việt, không qua ngân hàng")]:
        add("KH024", th, n, t, v)

    th = "TH-B04 Chấm dứt ủy quyền giữa chừng"
    for n, t, v in [
        ("Ủy quyền gốc", "Hợp đồng ủy quyền", f"UQ/25/2026/HP ngày 10/07/2026, công chứng tại {vpcc}"),
        ("Chấm dứt", "Lý do", "Bên ủy quyền về nước, tự thực hiện các bước còn lại"),
        ("Chấm dứt", "Văn bản hủy bỏ hợp đồng ủy quyền", f"Công chứng số 1956/2027 ngày 20/09/2027 tại {vpcc}; Phan Phương Hải cùng ký"),
        ("Chấm dứt", "Thông báo chấm dứt ủy quyền gửi chủ đầu tư", "TB-UQ-025/2027 ngày 22/09/2027"),
        ("Chấm dứt", "Chủ đầu tư xác nhận", "25/09/2027"),
        ("Sau chấm dứt", "Người ký biên bản bàn giao và hồ sơ cấp Giấy chứng nhận", "Lý Thanh Yến (tự ký)")]:
        add("KH025", th, n, t, v)

    th = "TH-B05 Chênh lệch diện tích khi bàn giao"
    for n, t, v in [
        ("Đo đạc", "DTXD theo hợp đồng (m²)", str(dt27).replace(".", ",")),
        ("Đo đạc", "DTXD đo thực tế (m²)", "374,2"),
        ("Đo đạc", "Chênh lệch", f"{dt_tt - dt27:+.1f} m² ({(dt_tt - dt27) / dt27 * 100:+.2f}%)".replace(".", ",")),
        ("Đo đạc", "Ngưỡng không điều chỉnh giá theo hợp đồng", "±2%"),
        ("Đo đạc", "Biên bản đo đạc", "Ngày 28/10/2027, đơn vị đo: Công ty TNHH Đo đạc Hưng Phát (mô phỏng)"),
        ("Quyết toán", "Đơn giá điều chỉnh (Đơn giá TTS/m²)", fmt(dg27) + " đồng/m²"),
        ("Quyết toán", "Số tiền giảm", fmt(giam27) + " đồng"),
        ("Quyết toán", "Phụ lục điều chỉnh giá", "PL-03/HĐMB-027/2026/HP ngày 05/11/2027"),
        ("Quyết toán", "Giá trị HĐMB sau điều chỉnh", fmt(hd27 - giam27) + " đồng"),
        ("Quyết toán", "Cấn trừ", f"Trừ hết đợt bàn giao {fmt(dot4)} đồng; phần còn lại {fmt(giam27 - dot4)} đồng trừ vào đợt nhận GCN"),
        ("Ngân hàng", "Thông báo cho MBBank", "Chủ đầu tư gửi phụ lục điều chỉnh giá cho MBBank ngày 06/11/2027"),
        ("Giấy chứng nhận", "Diện tích ghi trên Giấy chứng nhận", "374,2 m² sàn xây dựng")]:
        add("KH027", th, n, t, v)

    th = "TH-B06 Người Việt Nam định cư ở nước ngoài mua qua ủy quyền"
    for n, t, v in [
        ("Nhân thân", "Quốc tịch", "Việt Nam"),
        ("Nhân thân", "Nơi cư trú", "Melbourne, bang Victoria, Úc"),
        ("Nhân thân", "Hộ chiếu Việt Nam", "C8264015, cấp ngày 05/03/2024 tại Tổng Lãnh sự quán Việt Nam tại Sydney"),
        ("Nhân thân", "Giấy tờ cư trú ở nước ngoài", "Thị thực thường trú Úc"),
        ("Ủy quyền", "Hợp đồng ủy quyền", "UQ/28/2026/HP lập ngày 20/07/2026"),
        ("Ủy quyền", "Cơ quan chứng nhận", "Tổng Lãnh sự quán Việt Nam tại Sydney, số chứng nhận 0214/2026/TLSQ-SYD; do cơ quan đại diện Việt Nam chứng nhận nên không cần hợp pháp hóa lãnh sự"),
        ("Ủy quyền", "Phạm vi ủy quyền", "Ký thỏa thuận giữ chỗ, hợp đồng đặt cọc, HĐMB và phụ lục; thanh toán; nhận bàn giao; nộp hồ sơ và nhận Giấy chứng nhận"),
        ("Ủy quyền", "Thời hạn ủy quyền", "Đến khi nhận Giấy chứng nhận, tối đa 36 tháng"),
        ("Thanh toán", "Nguồn tiền", "Chuyển khoản VND từ tài khoản của Huỳnh Mai Uyên tại Vietcombank")]:
        add("KH028", th, n, t, v)

    th = "TH-B07 Bên mua qua đời trước khi nhận Giấy chứng nhận"
    for n, t, v in [
        ("Qua đời", "Ngày mất", "02/02/2028"),
        ("Qua đời", "Trích lục khai tử", "Số 18/2028/TLKT ngày 05/02/2028"),
        ("Ủy quyền", "Hợp đồng ủy quyền UQ/29/2026/HP với Nguyễn Gia Châu", "Chấm dứt từ 02/02/2028 do bên ủy quyền chết"),
        ("Thừa kế", "Người thừa kế hàng thứ nhất 1", "Trần Thị Lựu (mẹ), sinh 1947, CCCD 037147003318"),
        ("Thừa kế", "Người thừa kế hàng thứ nhất 2", "Đặng Minh Thư (con gái), sinh 1996, CCCD 037196004572"),
        ("Thừa kế", "Cha của bên mua", "Đã mất năm 2015"),
        ("Thừa kế", "Niêm yết thỏa thuận phân chia di sản", "Từ 01/03/2028 tại UBND phường nơi cư trú cuối cùng, 15 ngày"),
        ("Thừa kế", "Văn bản thỏa thuận phân chia di sản", f"Công chứng số 0533/2028 ngày 20/03/2028 tại {vpcc}; Đặng Minh Thư nhận toàn bộ quyền và nghĩa vụ theo HĐMB-029/2026/HP"),
        ("Chủ đầu tư", "Văn bản xác nhận người kế thừa hợp đồng", "Ngày 25/03/2028"),
        ("Giấy chứng nhận", "Hồ sơ đã nộp ngày 24/01/2028", "Rút lại và nộp lại cho người thừa kế ngày 28/03/2028"),
        ("Giấy chứng nhận", "Người đứng tên", "Đặng Minh Thư"),
        ("Thuế, phí", "Thuế TNCN và lệ phí trước bạ", "Miễn (thừa kế giữa mẹ đẻ và con đẻ)")]:
        add("KH029", th, n, t, v)
    return R


def _col_letter(j):
    s = ""
    while j:
        j, r = divmod(j - 1, 26)
        s = chr(65 + r) + s
    return s


def _col_num(letters):
    n = 0
    for ch_ in letters:
        n = n * 26 + ord(ch_) - 64
    return n


def _esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _cell_xml(ref, style, v):
    st = f' s="{style}"' if style else ""
    if v is None:
        return f'<c r="{ref}"{st}/>'
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f'<c r="{ref}"{st}><v>{repr(float(v)) if isinstance(v, float) and not v.is_integer() else int(v)}</v></c>'
    return f'<c r="{ref}"{st} t="inlineStr"><is><t xml:space="preserve">{_esc(str(v))}</t></is></c>'


def _old_value(cell_xml, shared):
    m = re.search(r"<v>([^<]*)</v>", cell_xml)
    if 't="s"' in cell_xml and m:
        return shared[int(m.group(1))]
    if "inlineStr" in cell_xml:
        return "".join(re.findall(r"<t[^>]*>([^<]*)</t>", cell_xml))
    return m.group(1) if m else None


def apply_xml(ch, R):
    import shutil
    import zipfile
    import openpyxl
    wbr = openpyxl.load_workbook(XLSX, read_only=True)
    z = zipfile.ZipFile(XLSX)
    files = {n: z.read(n) for n in z.namelist()}
    z.close()
    wbx = files["xl/workbook.xml"].decode()
    rels = files["xl/_rels/workbook.xml.rels"].decode()
    rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels)) | {
        a: b for b, a in re.findall(r'Target="([^"]+)"[^>]*Id="([^"]+)"', rels)}
    name2path = {n: "xl/" + rid2t[r].lstrip("/").replace("xl/", "") for n, r in
                 re.findall(r'<sheet [^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wbx)}
    sst = files["xl/sharedStrings.xml"].decode()
    shared = ["".join(re.findall(r"<t[^>]*>([^<]*)</t>", si)) for si in re.findall(r"<si>(.*?)</si>", sst, re.S)]
    now = datetime.datetime.now().isoformat(timespec="seconds")
    log = []
    pos = {}
    for s in {c[0] for c in ch}:
        ws = wbr[s]
        rows = list(ws.iter_rows(min_row=1, max_row=120, values_only=True))
        hdr = {str(h).replace("\n", " ").strip(): j + 1 for j, h in enumerate(rows[2]) if h}
        rowof = {r[0]: i + 1 for i, r in enumerate(rows) if r and r[0]}
        pos[s] = (hdr, rowof)
    for s in sorted({c[0] for c in ch}):
        path = name2path[s]
        x = files[path].decode()
        hdr, rowof = pos[s]
        for s2, kh, col, v, why in [c for c in ch if c[0] == s]:
            ref = f"{_col_letter(hdr[col])}{rowof[kh]}"
            m = re.search(rf'<c r="{ref}"(?: [^>]*)?(?:/>|>.*?</c>)', x, re.S)
            if m:
                old_xml = m.group(0)
                sm = re.search(r' s="(\d+)"', old_xml)
                old = _old_value(old_xml, shared)
                x = x[:m.start()] + _cell_xml(ref, sm.group(1) if sm else None, v) + x[m.end():]
            else:
                rm = re.search(rf'<row r="{rowof[kh]}"[^>]*>(.*?)</row>', x, re.S)
                cells = list(re.finditer(r'<c r="([A-Z]+)\d+"', rm.group(1)))
                ins = rm.end(1)
                for cm in cells:
                    if _col_num(cm.group(1)) > hdr[col]:
                        ins = rm.start(1) + cm.start()
                        break
                x = x[:ins] + _cell_xml(ref, None, v) + x[ins:]
                old = None
            log.append([now, kh, "sua_o_excel", f"Data/Du_lieu_mau_100_final.xlsx!{s}!{ref} ({col})",
                        f"{why}; cũ: {old} -> mới: {v}", ""])
        files[path] = x.encode()
    if "TH_bo_sung" in name2path:
        raise SystemExit("đã có sheet TH_bo_sung")
    data = [["Dữ liệu bổ sung cho 7 tình huống mới (KH022–KH029) và thông tin chủ đầu tư dùng chung"],
            [MOCK + ". Toàn bộ là dữ liệu mô phỏng, chỉ dùng cho dataset."],
            ["Mã KH", "Tình huống", "Nhóm thông tin", "Trường", "Giá trị", "Nguồn / ghi chú"]] + R
    rows_xml = "".join(
        f'<row r="{i}">' + "".join(_cell_xml(f"{_col_letter(j)}{i}", None, str(v)) for j, v in enumerate(r, 1)) + "</row>"
        for i, r in enumerate(data, 1))
    cols = "".join(f'<col min="{j}" max="{j}" width="{w}" customWidth="1"/>' for j, w in enumerate([9, 42, 24, 48, 70, 50], 1))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="3" topLeftCell="A4" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
             f'<cols>{cols}</cols><sheetData>{rows_xml}</sheetData></worksheet>')
    n = 1
    while f"xl/worksheets/sheet{n}.xml" in files:
        n += 1
    files[f"xl/worksheets/sheet{n}.xml"] = sheet.encode()
    rid = "rIdTHbs"
    files["xl/_rels/workbook.xml.rels"] = rels.replace(
        "</Relationships>",
        f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{n}.xml"/></Relationships>').encode()
    sid = max(int(v) for v in re.findall(r'sheetId="(\d+)"', wbx)) + 1
    files["xl/workbook.xml"] = wbx.replace(
        "</sheets>", f'<sheet state="visible" name="TH_bo_sung" sheetId="{sid}" r:id="{rid}"/></sheets>').encode()
    ct = files["[Content_Types].xml"].decode()
    files["[Content_Types].xml"] = ct.replace(
        "</Types>", f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>').encode()
    wbr.close()
    tmp = XLSX[:-5] + "_tmp.xlsx"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for k, v in files.items():
            zo.writestr(k, v)
    openpyxl.load_workbook(tmp, read_only=True).close()
    shutil.move(tmp, XLSX)
    log.append([now, "KH022-KH029", "them_sheet_excel", "Data/Du_lieu_mau_100_final.xlsx!TH_bo_sung",
                f"thêm {len(R)} dòng dữ liệu mock cho 7 tình huống mới (đã duyệt)", ""])
    return log


def main(apply):
    X, BG, ch = plan_changes()
    R = th_bo_sung(X, BG)
    print("ô cần sửa:", len(ch), "| dòng TH_bo_sung:", len(R))
    for s, kh, c, v, _ in ch[:3] + ch[-6:]:
        print("  ", s, kh, c, "->", v)
    if not apply:
        return
    log = apply_xml(ch, R)
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(log)
    print("đã ghi", len(log), "dòng nhật ký")


if __name__ == "__main__":
    main("--apply" in sys.argv)
