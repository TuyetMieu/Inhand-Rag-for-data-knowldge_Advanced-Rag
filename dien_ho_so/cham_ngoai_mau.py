import collections
import datetime as dt
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from dien_ho_so.cau_hinh import BDS_RAG
from dien_ho_so.kiem_tra_ho_so import COT, dap_an, ep
from dien_ho_so.nhap_tai_lieu import doc_chu, doi_chieu
from dien_ho_so.nhap_tai_lieu.truong import trich

from config import long_path
from db import truy_van as q

THU_MUC = {"phiếu thông tin": "phiếu thông tin khác hàng", "cccd": "cccd", "đặt cọc": "hồ sơ đặt cọc", "mua bán": "hợp đồng mua bán", "đã nhận cọc": "phiếu xác nhận đã nhận đủ tiền đặt cọc", "hôn nhân": "giấy xác nhận tình trạng hôn nhân",
           "biến động": "đơn đăng ký biến động đất đai, tài sản gắn liền với đất"}
KHOA = {"ngay_sinh": "mua.ngay_sinh", "cccd": "mua.cccd", "ngay_cap": "mua.ngay_cap", "dia_chi": "mua.dia_chi", "sdt": "mua.sdt", "email": "mua.email", "ho_ten": None}
HOM_NAY = dt.date(2026, 12, 24)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    da, rd, ds = dap_an(), random.Random(7), []
    for ten, loai in THU_MUC.items():
        r = q._q("SELECT ma_kh, duong_dan FROM tai_lieu WHERE loai_giay = %s AND duong_dan LIKE '%%.docx' ORDER BY id", loai)
        ds += [(ten, x) for x in rd.sample(r, min(n, len(r)))]

    def mot(t):
        ten, x = t
        try:
            d = doc_chu.doc_file(long_path(BDS_RAG.parent / "dataset" / x["duong_dan"]))
        except doc_chu.LoiFile as e:
            return ten, x, None, str(e)
        r = trich(d["dong"], "tai_lieu.docx")
        return ten, x, doi_chieu.xet(r["muc"], r["loai"], "\n".join(y[2] for y in d["dong"]), HOM_NAY), None
    with ThreadPoolExecutor(8) as ex:
        kq = list(ex.map(mot, ds))
    c, sai = collections.defaultdict(collections.Counter), []
    for ten, x, muc, loi in kq:
        if muc is None:
            c["file lỗi"][loi] += 1
            continue
        m = {y["khoa"]: y for y in muc if y["gia_tri"] is not None}
        t = "đúng" if m.get("ma_kh", {}).get("gia_tri") == x["ma_kh"] else "trống" if "ma_kh" not in m else "SAI"
        c["ma_kh"][t + (" không hỏi" if t == "SAI" and m["ma_kh"]["trang_thai"] == "tin" else "")] += 1
        for k, cot in KHOA.items():
            v = da[x["ma_kh"]].get(COT[cot]) if cot else next(z for z in q._q("SELECT ho_ten FROM khach_hang WHERE ma_kh = %s", x["ma_kh"]))["ho_ten"]
            if v in (None, "") or k not in m:
                c[k]["giấy không có hoặc không đọc được"] += 1
                continue
            v = f"{v:%d/%m/%Y}" if isinstance(v, dt.datetime) else str(v)
            t = "đúng" if ep(m[k]["gia_tri"]) == ep(v) else "khác Excel, có hỏi" if m[k]["trang_thai"] == "can_hoi" else "KHÁC EXCEL, KHÔNG HỎI"
            c[k][t] += 1
            if t.startswith("KHÁC"):
                sai.append((k, v, m[k]["gia_tri"], m[k]["trich"][:90], x["duong_dan"][-70:]))
    print(len(ds), "giấy")
    for k, v in c.items():
        print(k, dict(v))
    for x in sai[:40]:
        print("  ", x)


if __name__ == "__main__":
    main()
