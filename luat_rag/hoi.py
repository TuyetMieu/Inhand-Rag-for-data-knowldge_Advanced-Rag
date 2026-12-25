import datetime as dt
import re

from luat_rag.kho import kd

TEN_GOI = [
    (r"luat dat dai|\bldd\b", "luat_dat_dai_2024"), (r"luat nha o", "luat_nha_o_2023"), (r"luat (?:kinh doanh bat dong san|kdbds)", "luat_kdbds_2023"),
    (r"bo luat dan su|luat dan su|\bblds\b", "blds_2015"), (r"luat cong chung", "luat_cong_chung_2024"),
    (r"luat (?:thue )?(?:thu nhap ca nhan|tncn)", "luat_tncn_2025"), (r"luat hon nhan(?: (?:va|&) gia dinh)?|\bluat hngd\b", "luat_hngd_2014")]
SO_HIEU = re.compile(r"(?<![\d/])(\d{1,3}) ?/ ?((?:19|20)\d\d)(?: ?/ ?(qh ?\d+|nd ?- ?cp|tt ?- ?\w+|qd ?- ?\w+|nq ?- ?\w+))?(?![\d/])")
LOAI_TRUOC = re.compile(r"(?:nghi dinh|\bnd|luat|nghi quyet|\bnq|thong tu|\btt|van ban|\bso)(?: so)? ?$")
ND_NGAN = re.compile(r"\b(?:nghi dinh|nd) (?:so )?(\d{1,3})\b(?! ?/)")
SO_TIEP = r"(?: ?(?:,|va|den|-) ?(?:dieu )?\d{1,3}[a-z]?\b(?! ?(?:ty|ti|trieu|m2|ngay|nam|thang|%|/)))*"
DIEU = re.compile(r"\bdieu (\d{1,3}[a-z]?\b" + SO_TIEP + ")")
KHOAN = re.compile(r"\bkhoan (\d{1,2}[a-z]?\b(?! ?(?:ty|ti|trieu|m2|%))(?: ?(?:,|va) ?(?:khoan )?\d{1,2}\b(?! ?(?:ty|ti|trieu|m2|%|/)))*)")
NGUYEN_VAN = re.compile(r"\bnguyen van\b|^(?:(?:hay|xin|vui long|cho toi|cho minh) )*(?:trich|chep|xem|doc)\b|^noi dung (?:khoan|dieu)\b")
HIEU_LUC = re.compile(r"\b(?:con|het|co|da) (?:nguyen )?hieu luc\b|\bcon (?:duoc )?(?:ap dung|nguyen hieu luc)\b|\bhieu luc (?:tu|khi|den|ngay)\b|\bbi (?:sua doi|thay the|bai bo)\b")

TU_DOI_THUONG = [
    (r"\bvi bang\b", ["hợp đồng chuyển nhượng quyền sử dụng đất phải được công chứng hoặc chứng thực", "giao dịch dân sự vô hiệu do không tuân thủ quy định về hình thức"],
     "Dữ liệu chưa có văn bản riêng về vi bằng và thừa phát lại; câu trả lời chỉ dựa vào quy định chung về hình thức mua bán nhà đất."),
    (r"\b(?:giay|viet) tay\b", ["hợp đồng chuyển nhượng quyền sử dụng đất phải được công chứng hoặc chứng thực", "giao dịch dân sự vô hiệu do không tuân thủ quy định về hình thức"], None),
    (r"\b(?:so|so do|so hong) chung\b|\bchung so\b|\bdong so huu\b", ["nhóm người sử dụng đất có chung quyền sử dụng đất, thực hiện quyền đối với phần đất của mình, tách thửa"], None),
    (r"\bchua (?:len |co )?tho cu\b|\bdat (?:nong nghiep|vuon|trong cay|lua|trong lua)\b|\blen tho cu\b", ["chuyển mục đích sử dụng đất nông nghiệp sang đất ở phải được phép của cơ quan nhà nước có thẩm quyền"], None),
    (r"\bsang ten\b", ["đăng ký biến động khi chuyển nhượng quyền sử dụng đất, thời hạn đăng ký"], None),
    (r"\b(?:chua|khong) co (?:so|giay chung nhan)\b|\bchua (?:ra )?so\b", ["người sử dụng đất được chuyển nhượng khi có đủ các điều kiện: có Giấy chứng nhận, đất không có tranh chấp"], None),
    (r"\b(?:dat|tien|mat|den|boi thuong|phat) coc\b", ["đặt cọc để bảo đảm giao kết hoặc thực hiện hợp đồng, từ chối giao kết thì xử lý tài sản đặt cọc"], None),
    (r"\b(?:thue|truoc ba)\b.*\b(?:bo me|cha me|vo chong|con ruot|cho con|ong ba|anh em|thua ke|tang)\b|\b(?:bo me|cha me|vo chong|con ruot|cho con|ong ba|anh em|thua ke|tang)\b.*\b(?:thue thu nhap|truoc ba|thue tncn)\b",
     ["miễn lệ phí trước bạ nhà, đất nhận thừa kế hoặc quà tặng giữa vợ với chồng, cha đẻ, mẹ đẻ với con đẻ", "thu nhập được miễn thuế từ nhận quà tặng bất động sản giữa cha đẻ, mẹ đẻ với con đẻ"], None),
    (r"\bthue\b.*\b(?:ban|chuyen nhuong|sang ten|mua|tang cho)\b.*|\b(?:ban|chuyen nhuong|sang ten|mua)\b.*\bthue (?!nha|can|phong|mat)", ["thuế thu nhập cá nhân đối với thu nhập từ chuyển nhượng bất động sản, thuế suất"], None),
    (r"\btruoc ba\b|\b(?:phi|le phi|chi phi) sang ten\b", ["mức thu lệ phí trước bạ nhà, đất"], None),
    (r"\bhinh thanh trong tuong lai\b|\bchua xay xong\b|\bmo ban\b", ["điều kiện nhà ở hình thành trong tương lai được đưa vào kinh doanh, thanh toán trước khi bàn giao"], None),
    (r"\b(?:dang )?the chap\b|\bdang vay\b|\bcam ngan hang\b", ["quyền của bên thế chấp bán tài sản đang thế chấp phải được bên nhận thế chấp đồng ý"], None),
    (r"\btranh chap\b", ["người sử dụng đất được chuyển nhượng khi có đủ các điều kiện: có Giấy chứng nhận, đất không có tranh chấp"], None),
    (r"\bquy hoach\b", ["quyền của người sử dụng đất trong khu vực đã có kế hoạch sử dụng đất, quy hoạch"], None),
    (r"\bvo chong\b|\bly hon\b|\bvo hoac chong\b|\bca (?:vo|hai vo chong)\b", ["định đoạt tài sản chung của vợ chồng là bất động sản phải có thỏa thuận bằng văn bản"], None),
    (r"\buy quyen\b", ["thời hạn và phạm vi ủy quyền, hợp đồng ủy quyền"], None),
    (r"\bcong chung\b.*\b(?:o dau|noi khac|cho khac|tinh khac|khac tinh|bat ky)\b", ["thẩm quyền công chứng giao dịch về bất động sản trong phạm vi tỉnh nơi tổ chức hành nghề công chứng đặt trụ sở"], None),
    (r"\bnguoi nuoc ngoai\b|\bviet kieu\b", ["cá nhân nước ngoài sở hữu nhà ở tại Việt Nam"], None),
]


THAY = [(r"\b(?:sổ đỏ|sổ hồng)\b", "Giấy chứng nhận quyền sử dụng đất"), (r"\bchưa (?:lên |có )?thổ cư\b", "chưa phải đất ở"), (r"\bthổ cư\b", "đất ở"),
        (r"\bsang tên\b", "đăng ký biến động chuyển nhượng"), (r"\btiền cọc\b", "tài sản đặt cọc"), (r"\bnhà chưa xây xong\b|\bnhà đang xây\b", "nhà ở hình thành trong tương lai"),
        (r"\btrước bạ\b", "lệ phí trước bạ"), (r"\blệ phí lệ phí\b", "lệ phí"), (r"\bthuế TNCN\b", "thuế thu nhập cá nhân")]
CAN_MAU = re.compile(r"\b(?:mau|phu luc|to khai|don|bieu|trinh tu|thu tuc|ho so|hop dong)\b")


def loi_luat(cau):
    for a, b in THAY:
        cau = re.sub(a, b, cau, flags=re.I)
    return cau


def so_nhieu(s):
    return re.findall(r"\d+[a-z]?", s)


def doc_ngay(s, hom_nay):
    ds = {(int(y), int(m), int(d)) for d, m, y in re.findall(r"\b(\d{1,2})[/-](\d{1,2})[/-]((?:19|20)\d\d)\b", s)}
    ds |= {(int(y), int(m), int(d)) for d, m, y in re.findall(r"\bngay (\d{1,2}) thang (\d{1,2}) nam ((?:19|20)\d\d)\b", s)}
    if len(ds) > 1:
        return hom_nay, None, "Câu hỏi nêu nhiều ngày khác nhau. Bạn muốn xem quy định tại ngày nào?"
    if ds:
        try:
            return dt.date(*ds.pop()).isoformat(), None, None
        except ValueError:
            return hom_nay, None, "Ngày trong câu hỏi không có thật. Bạn kiểm tra lại ngày giúp tôi."
    if m := re.search(r"\bthang (\d{1,2}) ?(?:/|nam) ?((?:19|20)\d\d)\b", s):
        if 1 <= int(m[1]) <= 12:
            n = f"{m[2]}-{int(m[1]):02d}-01"
            return n, f"Câu hỏi chỉ nêu tháng nên tính theo ngày 01/{int(m[1]):02d}/{m[2]}.", None
    if m := re.search(r"\b(?:vao|hoi|trong|tu|tai|den) nam ((?:19|20)\d\d)\b", s):
        if m[1] != hom_nay[:4]:
            return f"{m[1]}-12-31", f"Câu hỏi chỉ nêu năm nên tính theo ngày 31/12/{m[1]}.", None
    return hom_nay, None, None


def doc_cau(tin, hom_nay, vb):
    s = kd(tin)
    ngay, ghi_chu, loi = doc_ngay(s, hom_nay)
    ra = {"ngay": ngay, "ghi_chu": ghi_chu, "loi": loi, "can": [], "vb_neu": [], "la": None,
          "nguyen_van": bool(NGUYEN_VAN.search(s.strip())), "hieu_luc": bool(HIEU_LUC.search(s))}
    theo_so = {}
    for k, v in vb.items():
        n, y = v["so_hieu"].split("/")[:2]
        theo_so[n, y] = k
        if "NĐ" in v["so_hieu"]:
            theo_so[n] = k
    sk = []
    for m in SO_HIEU.finditer(s):
        if not m[3] and not LOAI_TRUOC.search(s[:m.start()]):
            continue
        k = theo_so.get((m[1], m[2]))
        if not k or m[3] and kd(vb[k]["so_hieu"].split("/")[2])[:2] != m[3][:2]:
            ra["la"] = ra["la"] or tin[m.start():m.end()]
        else:
            sk.append((m.start(), m.end(), "vb", k))
    for m in ND_NGAN.finditer(s):
        k = theo_so.get(m[1])
        if k:
            sk.append((m.start(), m.end(), "vb", k))
        else:
            ra["la"] = ra["la"] or tin[m.start():m.end()]
    for mau, k in TEN_GOI:
        for m in re.finditer(mau, s):
            nam = re.match(r" (?:nam |so )?((?:19|20)\d\d)\b", s[m.end():])
            if nam and nam[1] != vb[k]["so_hieu"].split("/")[1]:
                ra["la"] = ra["la"] or tin[m.start():m.end() + nam.end()]
                continue
            sau = re.match(r"(?: so)? ?(\d{1,3}) ?/ ?((?:19|20)\d\d)", s[m.end():])
            if sau and (sau[1], sau[2]) != tuple(vb[k]["so_hieu"].split("/")[:2]):
                ra["loi"] = ra["loi"] or f"Tên văn bản và số hiệu không khớp: {vb[k]['ten'].rsplit(' ', 1)[0]} trong dữ liệu có số {vb[k]['so_hieu']}, còn câu hỏi ghi {sau[1]}/{sau[2]}. Bạn muốn hỏi văn bản nào?"
            sk.append((m.start(), m.end(), "vb", k))
    sk += [(m.start(), m.end(), "dieu", so_nhieu(m[1])) for m in DIEU.finditer(s)]
    sk += [(m.start(), m.end(), "khoan", so_nhieu(m[1])) for m in KHOAN.finditer(s)]
    sk.sort()
    ra["vb_neu"] = list(dict.fromkeys(x[3] for x in sk if x[2] == "vb"))
    dieu = [n for n, x in enumerate(sk) if x[2] == "dieu"]
    dung = set()
    for n in dieu:
        truoc = [x for x in sk[:n] if x[2] == "vb"]
        sau = [x for x in sk[n + 1:] if x[2] == "vb"]
        k = (sau or truoc[-1:] or [(0, 0, 0, None)])[0][3]
        khoan = []
        j = n - 1
        while j >= 0 and sk[j][2] == "khoan" and j not in dung:
            khoan = sk[j][3] + khoan
            dung.add(j)
            j -= 1
        if not khoan and n + 1 < len(sk) and sk[n + 1][2] == "khoan" and sk[n + 1][0] - sk[n][1] <= 3:
            khoan = sk[n + 1][3]
            dung.add(n + 1)
        for d in sk[n][3]:
            ra["can"] += [{"vb": k, "dieu": d, "khoan": h} for h in khoan or [None]]
    if ra["loi"] or ra["la"]:
        return ra
    if ra["can"] and any(c["vb"] is None for c in ra["can"]):
        ra["loi"] = f"Điều {ra['can'][0]['dieu']} của văn bản nào? Bạn cho biết tên hoặc số hiệu, ví dụ: Luật Đất đai, Luật Nhà ở, Bộ luật Dân sự, Nghị định 101/2024."
    elif not ra["can"] and any(x[2] == "khoan" for x in sk):
        ra["loi"] = "Bạn cho biết khoản này thuộc Điều nào, của văn bản nào."
    return ra


def tach_y(cau):
    p = [x.strip(" ,.?") for x in re.split(r"[?;]\s+|,\s+(?=\S)|\s+(?:và|còn)\s+(?=\S)", cau)]
    p = [x for x in p if len(x.split()) >= 5]
    return p[:3] if len(p) > 1 else []


def mo_rong(chu):
    s = re.sub(r"[_-]+", " ", kd(chu))
    q, cb = [], []
    for mau, them, canh in TU_DOI_THUONG:
        if re.search(mau, s):
            q += [t for t in them if t not in q]
            cb += [canh] if canh and canh not in cb else []
    return q[:5], cb
