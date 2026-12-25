import collections
import datetime as dt
import re
import sys

import openpyxl

from dien_ho_so.cau_hinh import GOC
from dien_ho_so.doc_tin_nhan import kd
from dien_ho_so.tra_ho_so import DAT, tra_khach

COT = {"mua.ngay_sinh": "Ngày sinh", "mua.cccd": "CCCD", "mua.ngay_cap": "Ngày cấp CCCD", "mua.dia_chi": "Địa chỉ thường trú", "mua.sdt": "SĐT", "mua.email": "Email",
       "vc.cccd": "CCCD vợ/chồng"}
ep = lambda s: re.sub(r"\W+", " ", kd(s)).strip()


def dap_an():
    ws = openpyxl.load_workbook(GOC.parent / "dataset/Data/Du_lieu_mau_100_final.xlsx", read_only=True, data_only=True)["TT_Khách"]
    r = [x for x in ws.iter_rows(values_only=True) if any(x)]
    i = next(i for i, x in enumerate(r) if x[0] == "Mã KH")
    return {x[0]: dict(zip(r[i], x)) for x in r[i + 1:] if re.fullmatch(r"KH\d{3}", str(x[0]))}


def main():
    da = dap_an()
    c, sai, dat = collections.defaultdict(collections.Counter), [], collections.Counter()
    for kh, d in da.items():
        ra = tra_khach(kh)
        for k, cot in COT.items():
            v = d[cot]
            if v in (None, ""):
                if ra.get(k, {}).get("gia_tri"):
                    c[k]["thừa"] += 1
                    sai.append((kh, k, None, ra[k]["gia_tri"], len(ra[k]["giay"])))
                continue
            v = f"{v:%d/%m/%Y}" if isinstance(v, dt.datetime) else str(v)
            x = ra.get(k, {"gia_tri": None, "ly_do": "không thấy trong hồ sơ"})
            t = "để trống" if x["gia_tri"] is None else "đúng" if ep(x["gia_tri"]) == ep(v) else "SAI"
            c[k][t] += 1
            if t != "đúng":
                sai.append((kh, k, v, x["gia_tri"], x.get("ly_do") or len(x["giay"])))
        for k in DAT:
            dat[k] += bool(ra.get(k, {}).get("gia_tri"))
    for k in COT:
        print(k, dict(c[k]))
    print("thửa đất (không có đáp án, chỉ đếm số khách tìm được):", dict(dat))
    for x in sai[:60 if "--het" in sys.argv else 25]:
        print("  ", x)


if __name__ == "__main__":
    main()
