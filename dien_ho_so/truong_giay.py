def _nguoi(ma, ten, csdl=()):
    k = {"ho_ten": "Họ tên", "ngay_sinh": "Ngày sinh", "nam_sinh": "Năm sinh", "gioi_tinh": "Giới tính", "cccd": "Số CCCD", "ngay_cap": "Ngày cấp CCCD",
         "noi_cap": "Nơi cấp CCCD", "cap": "Ngày cấp/nơi cấp CCCD", "dia_chi": "Địa chỉ thường trú", "dia_chi_lh": "Địa chỉ liên hệ/nơi ở",
         "sdt": "Điện thoại", "email": "Email", "lien_he": "Điện thoại/Email"}
    return {f"{ma}.{a}": (f"{b} {ten}", "csdl" if a in csdl else "hoi") for a, b in k.items()}


def _ngay(ma, ten, nguon):
    return {f"{ma}{h}": (f"{ten}{c}", nguon) for h, c in [("", ""), (".d", " – ngày"), (".m", " – tháng"), (".y", " – năm"), (".yy", " – 2 số cuối của năm")]}


T = {
    **_nguoi("mua", "bên mua", ("ho_ten", "gioi_tinh", "noi_cap")),
    **_nguoi("vc", "vợ/chồng", ("ho_ten",)), **_nguoi("dsh", "người đồng sở hữu"), **_nguoi("ban2", "người đồng sở hữu bên bán"), **_nguoi("uq", "người được ủy quyền", ("ho_ten",)),
    "mua.ma_kh": ("Mã khách hàng", "csdl"), "mua.hon_nhan": ("Tình trạng hôn nhân", "csdl"), "mua.chuc_vu": ("Chức vụ bên mua (nếu là tổ chức)", "hoi"),
    **{f"ban.{a}": (b, "cdt") for a, b in {
        "ten": "Tên chủ đầu tư/bên bán", "mst": "Mã số doanh nghiệp bên bán", "mst_ngay": "Ngày cấp mã số DN bên bán", "mst_noi": "Nơi cấp mã số DN bên bán",
        "dia_chi": "Trụ sở bên bán", "sdt": "Điện thoại bên bán", "email": "Email bên bán", "lien_he": "Điện thoại/Email bên bán", "dai_dien": "Người đại diện bên bán",
        "chuc_vu": "Chức vụ người đại diện bên bán", "can_cu": "Căn cứ đại diện/ủy quyền bên bán", "dd_ngay_sinh": "Ngày sinh người đại diện bên bán",
        "dd_cccd": "CCCD người đại diện bên bán", "dd_ngay_cap": "Ngày cấp CCCD người đại diện bên bán", "dd_noi_cap": "Nơi cấp CCCD người đại diện bên bán",
        "tk_ten": "Chủ tài khoản bên bán", "tk": "Số tài khoản bên bán", "nh": "Ngân hàng bên bán", "nh_cn": "Chi nhánh ngân hàng bên bán"}.items()},
    **{f"sp.{a}": (b, "csdl") for a, b in {
        "ma_can": "Mã căn", "du_an": "Tên dự án", "phan_khu": "Phân khu/khu", "loai": "Loại sản phẩm", "vi_tri": "Vị trí (phân khu, trục đường)", "dt_dat": "Diện tích đất",
        "dt_san": "Diện tích sàn xây dựng (DTXD)", "tcbg": "Tiêu chuẩn bàn giao", "gia_goc": "Giá niêm yết trước VAT", "vat": "Tiền VAT", "kpbt": "Kinh phí bảo trì"}.items()},
    **{f"sp.{a}": (b, "hoi") for a, b in {
        "dia_chi": "Địa chỉ nhà đất", "dia_chi_da": "Địa chỉ dự án", "toa": "Tòa/Block", "tang": "Tầng/khu", "so_can": "Số căn/lô", "dt_nen": "Diện tích xây dựng (nền)",
        "dt_tt": "Diện tích thông thủy/sử dụng", "dt_vuon": "Diện tích sân/vườn", "dt_rieng": "Diện tích đất sử dụng riêng", "dt_chung": "Diện tích đất sử dụng chung",
        "huong": "Hướng cửa chính", "huong_bc": "Hướng ban công/sân", "so_tang": "Số tầng/số phòng", "ket_cau": "Kết cấu/cấp công trình", "noi_that": "Nội thất, trang thiết bị kèm theo",
        "quy_hoach": "Thông tin quy hoạch", "do_xe": "Chỗ để xe", "rieng": "Phần sử dụng riêng", "chung": "Phần sở hữu chung", "tai_san_kem": "Tài sản/công trình kèm theo"}.items()},
    "sp.dt_gia": ("Diện tích tính giá", "csdl"), "sp.don_gia": ("Đơn giá mỗi m²", "tinh"), "sp.vat_tl": ("Tỷ lệ VAT", "hoi"), "sp.kpbt_tl": ("Tỷ lệ phí bảo trì", "tinh"),
    "sp.gia_dat": ("Giá trị quyền sử dụng đất", "hoi"), "sp.gia_xd": ("Giá trị phần xây dựng", "hoi"), "sp.thue_phi": ("Tổng thuế, VAT, phí", "tinh"),
    **{f"gcn.{a}": (b, "hoi") for a, b in {
        "so": "Số Giấy chứng nhận", "vao_so": "Số vào sổ GCN", "co_quan": "Cơ quan cấp GCN", "thua": "Thửa đất số", "to": "Tờ bản đồ số", "muc_dich": "Mục đích sử dụng đất",
        "thoi_han": "Thời hạn sử dụng đất", "nguon_goc": "Nguồn gốc sử dụng đất", "hinh_thuc": "Hình thức sử dụng đất", "han_che": "Hạn chế quyền/ghi chú pháp lý",
        "nha_o": "Thông tin nhà ở trên GCN", "dt": "Diện tích ghi trên GCN", "dt_chu": "Diện tích ghi trên GCN bằng chữ"}.items()},
    **_ngay("gcn.ngay_cap", "Ngày cấp GCN", "hoi"),
    **{f"hd.{a}": (b, "csdl") for a, b in {"so_gc": "Số phiếu giữ chỗ", "so_dc": "Số hợp đồng đặt cọc", "so": "Số HĐMB", "gia": "Giá trị HĐMB"}.items()},
    **{f"hd.{a}": (b, "tinh") for a, b in {"gia_chu": "Giá trị HĐMB bằng chữ", "gia_cuoi_chu": "Giá trị thanh toán bằng chữ", "so_trang": "Số trang", "so_ban": "Số bản lập",
                                           "so_ban_a": "Số bản bên A giữ", "so_ban_b": "Số bản bên B giữ", "so_ban_moi": "Số bản mỗi bên giữ"}.items()},
    **{f"hd.{a}": (b, "hoi") for a, b in {"uu_dai": "Chiết khấu/ưu đãi", "uu_dai_tien": "Tổng tiền ưu đãi", "gia_sau": "Giá sau ưu đãi", "gia_cuoi": "Tổng giá trị thanh toán",
                                          "hieu_luc": "Thời điểm hiệu lực hợp đồng", "dieu_khoan": "Nội dung hai bên thỏa thuận", "ma_pl": "Mã phụ lục", "phap_khac": "Phí khác"}.items()},
    **{f"ud{i}.{a}": (f"Ưu đãi {i} – {b}", "hoi") for i in range(1, 5) for a, b in {"ten": "nội dung", "tl": "tỷ lệ", "tien": "số tiền", "dk": "điều kiện/ghi chú"}.items()},
    **_ngay("hd.ngay", "Ngày ký HĐMB", "csdl"), **_ngay("dc.ngay", "Ngày ký đặt cọc", "csdl"), **_ngay("gc.tu", "Giữ chỗ từ ngày", "csdl"), **_ngay("gc.den", "Giữ chỗ đến ngày", "hoi"),
    **_ngay("dc.den", "Đặt cọc đến ngày", "hoi"), **_ngay("uq.tu", "Ủy quyền từ ngày", "hoi"), **_ngay("uq.den", "Ủy quyền đến ngày", "hoi"),
    **_ngay("lap", "Ngày lập giấy", "hoi"), "dia_diem": ("Nơi lập giấy", "hoi"), "so_giay": ("Số văn bản", "nv"),
    "gc.tien": ("Tiền giữ chỗ", "csdl"), "gc.tien_chu": ("Tiền giữ chỗ bằng chữ", "tinh"), "gc.han_nop": ("Hạn nộp tiền giữ chỗ", "hoi"), "gc.dk_hoan": ("Điều kiện hoàn tiền giữ chỗ", "hoi"),
    "dc.tien": ("Tiền đặt cọc", "csdl"), "dc.tien_chu": ("Tiền đặt cọc bằng chữ", "tinh"), "dc.han_ky": ("Hạn chót ký HĐMB", "hoi"), "dc.muc_dich": ("Mục đích đặt cọc", "tinh"),
    "dc.ly_do": ("Lý do nộp tiền", "tinh"), "dc.gio_nop": ("Thời điểm giao nhận tiền", "hoi"),
    "dc.thoi_han": ("Thời hạn đặt cọc", "tinh"), "tra.tien": ("Số tiền giao lần này", "hoi"), "tra.tien_chu": ("Số tiền giao lần này bằng chữ", "tinh"),
    "sp.mo_ta": ("Nhà đất mua bán", "tinh"), "sp.goi": ("Cách gọi tài sản trong hợp đồng", "tinh"), "sp.goi_quyen": ("Quyền được chuyển nhượng", "tinh"), "ban.goi": ("Cách gọi bên nhận cọc", "tinh"),
    "tt.so_dot": ("Số đợt thanh toán", "csdl"),
    **{f"tt{i}.{a}": (f"Đợt {i} – {b}", s) for i in range(1, 7) for a, b, s in [
        ("moc", "thời điểm/điều kiện", "hoi"), ("tl", "tỷ lệ", "csdl"), ("tien", "số tiền", "csdl"), ("chu", "số tiền bằng chữ", "tinh"), ("da", "đã thanh toán", "csdl"),
        ("con", "còn lại", "tinh"), ("gc", "ghi chú", "nv")]},
    **{f"tt.{a}": (b, "tinh") for a, b in {"da_nop": "Tổng tiền đã thanh toán", "con_lai": "Tiền còn phải thanh toán", "tl_da": "Tỷ lệ đã thanh toán", "tong": "Tổng tiền phải trả các đợt",
                                           "phat_sinh": "Tổng tiền đã phát sinh phải thu"}.items()},
    "tt.khac": ("Khoản đã thanh toán khác", "hoi"),
    "tb.dot": ("Đợt được thông báo", "hoi"), "tb.moc": ("Mốc phát sinh của đợt", "hoi"), "tb.tl": ("Tỷ lệ của đợt", "csdl"), "tb.tien": ("Số tiền của đợt", "csdl"),
    "tb.tien_chu": ("Số tiền của đợt bằng chữ", "tinh"), "tb.khau_tru": ("Tiền cọc được khấu trừ", "hoi"), "tb.uu_dai": ("Ưu đãi trừ trong đợt", "hoi"), "tb.con": ("Số tiền thực còn phải nộp của đợt", "tinh"),
    "tb.gio": ("Hạn nộp – giờ", "hoi"), "tb.phut": ("Hạn nộp – phút", "hoi"), **_ngay("tb.han", "Hạn nộp", "hoi"), "tb.no_sau": ("Công nợ còn lại sau đợt này", "tinh"),
    "vay.nh": ("Ngân hàng cho vay", "csdl"), "vay.tien": ("Số tiền vay", "csdl"), "vay.tu_co": ("Vốn tự có", "tinh"),
    **_ngay("bg.ngay", "Ngày bàn giao", "csdl"), "bg.dia_diem": ("Nơi bàn giao", "hoi"), "bg.dieu_kien": ("Điều kiện bàn giao", "hoi"), "bg.gio": ("Khung giờ bàn giao", "hoi"),
    "bg.ho_so": ("Hồ sơ cần mang/kèm theo", "hoi"), "bg.bao_hanh": ("Thời hạn bảo hành/sửa chữa", "hoi"),
    "bd.noi_nop": ("Văn phòng đăng ký đất đai nơi nộp", "hoi"), "bd.noi_dung": ("Nội dung biến động", "hoi"), "bd.kem": ("Giấy tờ nộp kèm", "tinh"),
    "vay.tien_chu": ("Số tiền vay bằng chữ", "tinh"), "vay.tl": ("Tỷ lệ vay trên giá mua", "tinh"), "tsr.tai_san": ("Tài sản riêng được cam kết", "hoi"), "mua.quoc_tich": ("Quốc tịch bên mua", "hoi"),
    **{f"kv.{a}": (b, "hoi") for a, b in {"dong_vay": "Người đồng vay", "quan_he": "Quan hệ của người đồng vay", "don_vi": "Nơi làm việc", "chuc_vu": "Vị trí công việc", "thu_nhap": "Thu nhập mỗi tháng",
                                          "tn_khac": "Nguồn thu nhập khác", "tong_tn": "Tổng thu nhập gia đình mỗi tháng", "chi_phi": "Chi phí mỗi tháng", "no_cu": "Khoản vay đang có", "tra_no": "Tiền trả nợ mỗi tháng", "nam": "Thời hạn vay (năm)"}.items()},
    **{f"mg.{a}": (b, "hoi") for a, b in {"ten": "Tên bên môi giới", "cccd": "Mã số thuế/CCCD bên môi giới", "dia_chi": "Địa chỉ bên môi giới", "sdt": "Điện thoại bên môi giới", "email": "Email bên môi giới", "tk": "Số tài khoản bên môi giới",
                                          "nh": "Ngân hàng bên môi giới", "dai_dien": "Người đại diện bên môi giới", "chuc_vu": "Chức vụ người đại diện bên môi giới", "chung_chi": "Chứng chỉ môi giới", "phi_tl": "Tỷ lệ phí môi giới (%)", "phi": "Phí môi giới cố định"}.items()},
    **_ngay("mg.tu", "Hợp đồng môi giới từ ngày", "hoi"), **_ngay("mg.den", "Hợp đồng môi giới đến ngày", "hoi"),
    **{f"sc.{a}{i}": (f"{b} {i}", "hoi") for i in (1, 2) for a, b in {"muc": "Hạng mục hỏng", "tt": "Tình trạng hỏng", "nn": "Nguyên nhân hỏng"}.items()}, **_ngay("sc.han", "Hạn sửa xong", "hoi"),
    "huy.tra": ("Số tiền trả lại khi hủy cọc", "hoi"), "huy.tra_chu": ("Số tiền trả lại bằng chữ", "tinh"), "huy.han": ("Hạn trả tiền khi hủy cọc", "hoi"),
    "thue.gia": ("Tiền thuê mỗi tháng", "hoi"), "thue.gia_chu": ("Tiền thuê bằng chữ", "tinh"), "thue.coc": ("Tiền đặt cọc thuê nhà", "hoi"), "thue.tu": ("Thuê từ ngày", "hoi"), "thue.den": ("Thuê đến ngày", "hoi"), "thue.ky": ("Kỳ trả tiền thuê (mấy tháng một lần)", "hoi"),
    "gh.tien": ("Số tiền xin gia hạn", "hoi"), "gh.tien_chu": ("Số tiền xin gia hạn bằng chữ", "tinh"), "gh.han_cu": ("Hạn trả tiền hiện tại", "hoi"), "gh.han_moi": ("Hạn trả tiền đề nghị", "hoi"),
    "nv.ghi": ("Nhân viên ghi khi làm việc", "nv"), "nv.ten": ("Nhân viên phụ trách", "nv"), "nv.sdt": ("Điện thoại nhân viên phụ trách", "nv"), "nv.email": ("Email nhân viên phụ trách", "nv"),
    "nv.bo_phan": ("Bộ phận phụ trách", "nv"), "nv.thu_tien": ("Người nhận tiền", "nv"), "nv.chung_tu": ("Số chứng từ", "nv"), **_ngay("nv.ngay", "Ngày trên chứng từ/ghi nhận", "nv"),
    **{f"xem{i}.{a}": (f"Căn thứ {i} – {b}", "nv") for i in range(1, 5) for a, b in {"du_an": "dự án/địa chỉ", "ma": "mã căn", "loai": "loại", "dt": "diện tích (m²)", "gia": "giá dự kiến", "tt": "trạng thái", "gc": "ghi chú"}.items()},
    **_ngay("xem.ngay", "Ngày xem nhà", "hoi"), "kh.ngan_sach": ("Ngân sách của khách", "hoi"), "kh.uu_tien": ("Căn khách ưu tiên", "nv"),
    "khac": ("Chỉ ghi khi chọn mục Khác/nếu có", "nv"), "huong_dan": ("Dấu … trong lời hướng dẫn, không điền", "nv"),
}
NGUON = {"csdl": "Có trong CSDL", "hoi": "Hồ sơ khách, thiếu thì hỏi", "tinh": "Code tính", "cdt": "Chủ đầu tư, khai một lần", "nv": "Nhân viên ghi"}
