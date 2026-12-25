import re
import unicodedata

from dien_ho_so.doc_tin_nhan import kd

_BAN = r"\b(?:chu (?:nha|dat|so|can|ho)|ben ban|nguoi ban|nguoi dung ten)\b"
_THAY = (r"\b(?:giao|nho|de) (?:lai )?(?:cho )?(?:con (?:trai|gai)|em (?:trai|gai)|anh (?:trai)|chi (?:gai)|vo|chong|bo|me|chau) (?:\w+ )?(?:lam|lo|dung ten|di ky|ky) (?:\w+ ){0,2}(?:giay to|thu tuc|giay)\b|\b(?:ky|di|lam|dung ra|nhan)(?: \w+){0,2} (?:thay|ho|dum)\b|\buy quyen\b|\b(?:ban|dang|o|di) (?:\w+ ){0,3}(?:nuoc ngoai|cong tac xa)\b|\bkhong (?:ve|ra|den|toi|di) (?:\w+ ){0,2}(?:duoc|kip|ky)\b")

BANG = {
    "ky_thay_mua": ("người mua nhờ người khác làm thay", _THAY, None,
        [("uy_quyen", "người ký thay phải có văn bản ghi rõ được làm những việc gì")], "CCCD của người được ủy quyền", []),
    "ky_thay_ban": ("chủ nhà nhờ người khác bán thay", _THAY, None,
        [("uq_ban", "dùng khi chủ nhà chưa làm ủy quyền, để họ xem và ra công chứng")], "bản gốc giấy ủy quyền có công chứng (nếu đã làm), CCCD của chủ nhà và của người ký thay", []),
    "vay": ("mua có vay ngân hàng", r"\bvay\b|\bgiai ngan\b|\btra gop\b", r"\bkhong (?:can |phai |muon )?vay\b|\bchu (?:nha|dat) (?:\w+ ){0,3}vay\b|\bchay\b",
        [("phieu_vay", "gửi ngân hàng để biết sớm vay được bao nhiêu")], "giấy chứng minh thu nhập, sao kê lương; thông báo đồng ý cho vay do ngân hàng cấp, nên có trước khi cọc số tiền lớn", []),
    "vo_chong": ("giao dịch liên quan tài sản vợ chồng", r"\b(?:vo|chong)(?: \w+){0,3} (?:khong|chua|ko) (?:\w+ ){0,2}(?:dong y|biet|ky|chiu|co mat|ra|den|ve)\b|\b(?:mot minh|chi) (?:\w+ ){0,3}(?:vo|chong|dung ten|ky)\b|\btai san chung\b|\b(?:vo|chong)(?: \w+){0,3} (?:dung ten|ban|vang mat)\b", r"\bdoc than\b",
        [], "giấy đăng ký kết hôn, CCCD của cả hai vợ chồng", [("văn bản đồng ý của vợ/chồng về tài sản chung", "dong_y_vc", "mẫu gần nhất là “Văn bản xác nhận của vợ/chồng” nhưng viết cho tài sản riêng, không dùng thay được")]),
    "tai_san_rieng": ("nhà là tài sản riêng của một người", r"\btai san rieng\b|\btien rieng\b|\bmua rieng\b|\bkhong (?:muon|cho|de|can) (?:\w+ )?(?:vo|chong) (?:\w+ )?(?:dung ten|co ten|co phan)\b", None,
        [("cam_ket_tsr", "xác nhận người kia không có phần trong nhà này"), ("xac_nhan_vc", "vợ hoặc chồng đồng ý cho người mua đứng tên một mình")], "giấy đăng ký kết hôn, chứng từ nguồn tiền riêng", []),
    "thua_ke": ("nhà là di sản hoặc có nhiều người cùng sở hữu", r"\bthua ke\b|\bdi san\b|\bdi chuc\b|\b(?:bo|me|ong|ba|cha)(?: \w+){0,3} (?:de lai|qua doi|da mat)\b|\bdong (?:so huu|thua ke)\b|\b(?:may|ca|cac) anh (?:chi )?em\b", None,
        [], "văn bản khai nhận hoặc thỏa thuận chia di sản có công chứng; chữ ký hoặc ủy quyền của mọi người có quyền", [("văn bản khai nhận di sản", None, "phòng công chứng lập")]),
    "huy_coc": ("chấm dứt đặt cọc", r"\b(?:huy|rut|cham dut|bo|doi lai|tra lai|lay lai|hoan(?: lai)?|thanh ly) (?:lai )?(?:tien |viec |hop dong )?(?:dat )?coc\b|\bcoc\b.*\b(?:khong (?:mua|ban) nua|doi y)\b|\b(?:doi y|khong (?:mua|ban) nua)\b.*\bcoc\b", None,
        [("giao_nhan_tien", "ký khi tiền cọc được trả lại")], "hợp đồng đặt cọc đã ký", [("biên bản chấm dứt đặt cọc", "huy_coc", "")]),
    "tra_cham": ("chậm hoặc xin lùi hạn trả tiền", r"\b(?:tra|dong|nop|thanh toan|chuyen) (?:\w+ ){0,2}(?:cham|tre|muon)\b|\b(?:cham|tre|qua) (?:han|tien do|thanh toan|dong tien|tra)\b|\bgia han\b|\b(?:chua|khong) (?:\w+ ){0,2}(?:du|kip|xoay) (?:\w+ ){0,2}(?:tien|tra|dong|nop)\b|\b(?:lui|khat|hoan) (?:\w+ ){0,2}(?:han|no|thanh toan|ngay tra)\b", r"\bgia han (?:thue|the|visa|hop dong thue)\b",
        [("don_gia_han", "xin lùi hạn bằng văn bản trước khi quá hạn"), ("pl_dieu_chinh", "ghi lịch trả mới khi chủ đầu tư đã đồng ý"), ("tb_nhac_tt", "dùng khi bạn đứng phía bên bán")], "", []),
    "moi_gioi": ("giao dịch qua môi giới", r"\bqua (?:\w+ )?moi gioi\b|\b(?:phi|hoa hong|tien) (?:\w+ )?moi gioi\b|\bhoa hong\b", None,
        [("moi_gioi", "ghi rõ phí, ai trả và khi nào trả")], "", []),
    "loi_nha": ("nhà có lỗi, cần sửa", r"\b(?:tham|dot|nut|ro|bong troc|hong|hu|mop|cong venh)(?: \w+){0,2} (?:tran|tuong|nuoc|san|cua|ong|dien|gach|nha|son)\b|\b(?:tran|tuong|san|cua|ong nuoc|gach|son|toilet|nha ve sinh)(?: \w+){0,2} (?:bi )?(?:tham|dot|nut|ro|bong|hong|hu|mop|venh)\b|\bbao hanh\b", None,
        [("yeu_cau_sua", "ghi chỗ hỏng và hạn sửa, có chữ ký hai bên"), ("hoan_thanh_sua", "ký khi đã sửa xong")], "", []),
    "thue_nha": ("thuê nhà để ở", r"\bthue (?:nha|can|phong|chung cu|lai)\b|\bcho thue\b|\bthue (?:\w+ ){0,3}(?:thang|nam)\b", r"\btim\b|\bthue (?:thu nhap|truoc ba|tncn)\b|\bdong tien\b",
        [("bg_thiet_bi", "ghi hiện trạng nhà và đồ đạc, tránh tranh cãi khi trả nhà")], "giấy chứng nhận và CCCD của chủ nhà", [("hợp đồng thuê nhà ở", "thue_nha", "")]),
    "sua_hd": ("đổi nội dung hợp đồng đã ký", r"\b(?:sua|doi|them|bo sung|dieu chinh)(?: \w+){0,4} (?:hop dong|dieu khoan)\b(?=.*\b(?:da ky|ky roi|cu)\b)|\b(?:da ky|ky (?:\w+ ){0,3}roi)\b.*\b(?:sua|doi|them|bo sung|dieu chinh)\b", None,
        [], "hợp đồng đã ký", [("phụ lục sửa đổi, bổ sung hợp đồng", "pl_sua_doi", "kho chỉ có phụ lục điều chỉnh thanh toán của chủ đầu tư")]),
}

BUOC_ML = {
    "tim_nha": ([("phieu_thong_tin", "ghi thông tin khách để các giấy sau dùng lại")], ""),
    "xem_nha": ([("phieu_tu_van", "ghi các căn đã giới thiệu và nhu cầu của khách"), ("dan_khach", "khách ký sau buổi xem, xác nhận ai là người dẫn khách")], ""),
    "dat_coc": ([("dat_coc", "ghi giá, hạn ký và cách xử lý khi một bên đổi ý"), ("phieu_thu", "chứng minh đã giao tiền cọc")],
                "Giấy chứng nhận (sổ đỏ, sổ hồng) bản gốc để xem tên chủ và có đang thế chấp không; CCCD của mọi người đứng tên; giấy tờ hôn nhân"),
    "ky_hd": ([("hdmb", "bản nháp để hai bên xem trước khi ra phòng công chứng")], "Giấy chứng nhận bản gốc; CCCD và giấy tờ hôn nhân; vợ chồng cùng sở hữu thì cùng ký"),
    "thanh_toan": ([("giao_nhan_tien", "mỗi lần trả tiền hai bên ký một bản"), ("xac_nhan_tien", "đối chiếu tiền đã vào tài khoản bên bán")], "chữ ký của đúng người đứng tên nhận tiền; bạn giữ chứng từ chuyển khoản"),
    "nhan_nha": ([("ban_giao", "ghi hiện trạng, chỉ số điện nước lúc nhận"), ("dang_ky_bien_dong", "nộp để sang tên sổ")], "chìa khóa, hợp đồng đã công chứng và Giấy chứng nhận bản gốc"),
}


def xet(tin):
    goc = unicodedata.normalize("NFC", tin)
    goc = re.sub(r"(?i)\bvậy\b", "thế", unicodedata.normalize("NFC", str(goc)))
    s, ra = kd(goc), {}
    for ma, (_, mau, tru, *_) in BANG.items():
        m = re.search(mau, kd(re.sub(r"thấy", "xxxx", goc, flags=re.I)) if ma.startswith("ky_thay") else s)
        if not m or tru and re.search(tru, s):
            continue
        if ma.startswith("ky_thay"):
            ban = re.findall(_BAN + r"|\b(?:khach|ben mua|nguoi mua|toi|minh)\b", s[:m.end()])
            if (bool(ban) and bool(re.search(_BAN, ban[-1]))) != (ma == "ky_thay_ban"):
                continue
        ra[ma] = goc[m.start():m.end()] if len(goc) == len(s) else ""
    return ra


def ten_trich(ds):
    return "; ".join(BANG[m][0] + (f" (“{t}”)" if t else "") for m, t in ds.items())


def giay(ds, ml=False):
    ra = {}
    for m in ds:
        for ma, ly in BANG[m][3]:
            if not (ml and ma == "pl_dieu_chinh"):
                ra.setdefault(ma, ly)
    return list(ra.items())


def nhac(ds):
    co = "; ".join(dict.fromkeys(BANG[m][4] for m in ds if BANG[m][4]))
    ra = [f"Cần có sẵn: {co}."] if co else []
    for m in ds:
        for ten, ma, ghi in BANG[m][5]:
            ra.append(f"Kho không có mẫu {ten}" + (f" ({ghi})" if ghi else "") + (f". Cần thì nhắn “soạn {ten}”, tôi soạn theo dàn ý." if ma else "."))
    return ra


def soan_rieng(ds):
    return [ma for m in ds for _, ma, _ in BANG[m][5] if ma]
