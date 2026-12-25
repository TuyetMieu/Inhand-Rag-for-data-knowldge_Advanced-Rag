import json
import os

from config import NGAY_CHOT_DU_LIEU

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(ROOT, "data", "cai_dat.json")
MAC_DINH = {
    "ngay_tham_chieu": NGAY_CHOT_DU_LIEU,
    "so_ngay_canh_bao": 30,
    "che_do_mac_dinh": "day_du",
    "toi_da_tim_lai": 2,
    "toi_da_sinh_lai": 2,
}
MO_TA = {
    "ngay_tham_chieu": "Ngày tham chiếu khi hỏi đáp (\"hôm nay\" để tính hạn, ngày áp dụng luật mặc định)",
    "so_ngay_canh_bao": "Số ngày cảnh báo mặc định ở trang Tiến độ",
    "che_do_mac_dinh": "Chế độ đồ thị mặc định khi hỏi đáp (day_du / thang)",
    "toi_da_tim_lai": "Số vòng tìm lại tối đa khi nguồn chưa đủ",
    "toi_da_sinh_lai": "Số lần sinh lại tối đa khi tự kiểm thấy lỗi",
}


def lay():
    d = dict(MAC_DINH)
    if os.path.exists(FILE):
        try:
            d.update({k: v for k, v in json.load(open(FILE, encoding="utf-8")).items() if k in MAC_DINH})
        except (OSError, ValueError):
            pass
    return d


def luu(moi):
    d = lay()
    d.update({k: v for k, v in moi.items() if k in MAC_DINH})
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tam = FILE + ".tam"
    json.dump(d, open(tam, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tam, FILE)
    return d
