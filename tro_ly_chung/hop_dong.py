TRO_LY = ("luat", "dat", "ho_so")
TRANG_THAI = ("ok", "thieu_thong_tin", "khong_co", "loi")
KHOA_PHIEU = {"bds": list, "ma_kh": str, "giay": list, "luat": list, "tai_lieu": list}


def ket_qua(tro_ly, tra_loi, trang_thai="ok", nguon=(), canh_bao=(), phieu=None, tep=(), them=None):
    r = {"tro_ly": tro_ly, "trang_thai": trang_thai, "tra_loi": tra_loi, "nguon": list(nguon), "canh_bao": list(canh_bao),
         "phieu": dict(phieu or {}), "tep": [str(x) for x in tep], "them": dict(them or {})}
    kiem(r)
    return r


def kiem(r):
    if r["tro_ly"] not in TRO_LY or r["trang_thai"] not in TRANG_THAI or not isinstance(r["tra_loi"], str) or not r["tra_loi"].strip():
        raise ValueError("Kết quả trợ lý sai chuẩn: tro_ly, trang_thai hoặc tra_loi")
    for x in r["nguon"]:
        if not {"ma", "tieu_de", "trich", "vi_tri"} <= set(x):
            raise ValueError(f"Nguồn thiếu khóa: {x}")
    for k, v in r["phieu"].items():
        if k not in KHOA_PHIEU or v is not None and not isinstance(v, KHOA_PHIEU[k]):
            raise ValueError(f"Phiếu chung sai khóa hoặc kiểu: {k}")
    return r
