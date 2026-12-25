import os
import re
import shutil

from dien_ho_so.ban_do import FORM, LP, MAU, tim_mau
from dien_ho_so.cau_hinh import GOC
from dien_ho_so.doc_tin_nhan import kd

_G3 = "Giai đoạn 3-Thanh toán theo tiến độ/TH-02-khách hàng thanh toán chậm/"
CHUA_NOI = {
    "don_gia_han": ("Đơn xin gia hạn", _G3 + "*/01-đơn xin gia hạn.docx", "mẫu viết cho người vay gửi ngân hàng: đổi “ngân hàng” thành bên bán, “nợ vay” thành số tiền mua nhà còn phải trả"),
    "tb_nhac_tt": ("Thông báo nhắc thanh toán", _G3 + "Thông báo nhắc thanh toán/01-Thông báo nhắc thanh toán..docx", "các chỗ trong ngoặc vuông phải tự thay bằng thông tin của khách"),
    "tb_nhan_nha": ("Thông báo bàn giao nhà", "Giai đoạn 4*/Giấy tờ dùng chung*/Thông báo bàn giao nhà/01-Thông báo bàn giao nhà.docx", "mẫu đã ghi sẵn tên công ty và khách khác: phải thay hết trước khi gửi"),
}
LUU_Y = {
    "uy_quyen": "mẫu viết cho bên bán, app đổi phần phạm vi sang bên mua",
    "xac_nhan_tien": "mẫu viết cho tài khoản chủ đầu tư; mua của cá nhân thì ghi tài khoản của chủ nhà",
    "giao_nhan_tien": "mẫu căn cứ vào hợp đồng đặt cọc; trả theo hợp đồng mua bán thì sửa số và tên hợp đồng",
}
KHONG_CAN_CAN = {"phieu_thong_tin", "phieu_tu_van", "dan_khach", "uy_quyen", "uq_ban", "xac_nhan_vc", "cam_ket_tsr", "phieu_vay", "moi_gioi"}


def _danh_muc(ma):
    from dien_ho_so.danh_muc import doc
    return next((x for x in doc() if x["id"] == ma), None)


def _tep(ma):
    if ma in MAU or ma in CHUA_NOI:
        return tim_mau((MAU.get(ma) or CHUA_NOI.get(ma))[1])
    x = _danh_muc(ma)
    if not x:
        raise LookupError(f"Kho không có mẫu {ma}")
    return LP + os.path.normpath(os.path.join(FORM, x["duong_dan"]))


def co(ma):
    return bool(ma) and (ma in MAU or ma in CHUA_NOI or bool(re.fullmatch(r"G\d-\d+", ma)))


def tra(ma):
    duong = _tep(ma)[len(LP + FORM) + 1:].replace("\\", "/")
    p = [x.strip() for x in duong.split("/")]
    ten = (MAU.get(ma) or CHUA_NOI.get(ma) or [None])[0] or _danh_muc(ma)["ten"]
    return {"giay": ma, "ten": ten[0].upper() + ten[1:], "noi": " › ".join([(re.match(r"Giai đoạn \d", p[0]) or [p[0]])[0], *p[1:]]), "duong_dan": duong,
            "luu_y": CHUA_NOI[ma][2] if ma in CHUA_NOI else LUU_Y.get(ma, ""), "dien_duoc": ma in MAU}


def dong(ds):
    ra = []
    for ma, ly in ds:
        x = tra(ma)
        ra.append(f"- {x['ten']}: {ly}." + (f" Lưu ý: {x['luu_y']}." if x["luu_y"] else "") + ("" if x["dien_duoc"] else " App mở bản trống để điền tay.") + f"\n  Kho: {x['noi']}")
    return ra


def tim_ten(ten):
    from dien_ho_so.danh_muc import doc
    chung = set("bien ban van giay phieu don to mau file word khach hang nha dat can ho bat dong san cua ve va cho mot cac".split())
    tu = lambda s: {w for w in re.findall(r"[a-z]+", kd(re.sub(r"_", " ", s)).replace("uy quyen", "uyquyen")) if w not in chung}
    a = tu(ten)
    diem = [(len(a & b) / len(a | b), x) for x in doc() if (b := tu(x["ten"])) and len(a & b) >= 2]
    tot = max(diem, key=lambda d: d[0], default=(0, None))
    return (tot[1]["ma_ban_do"] or tot[1]["id"]) if tot[0] >= 0.6 else None


def ban_trong(ma, thu_muc=None):
    goc = _tep(ma)
    dich = (thu_muc or GOC / "ket_qua") / "MAU_TRONG"
    dich.mkdir(parents=True, exist_ok=True)
    f = dich / f"{ma}_{os.path.basename(goc).strip()}"
    if not f.exists():
        shutil.copyfile(goc, f)
        os.chmod(f, 0o666)
    return str(f)
