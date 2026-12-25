import hashlib
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from dien_ho_so.nhap_tai_lieu import doc_chu, doi_chieu, kho
from dien_ho_so.nhap_tai_lieu.doc_chu import DaHuy, LoiFile
from dien_ho_so.nhap_tai_lieu.truong import LOAI, NHAN, trich

from config import long_path
from db import truy_van as q

TEP_CUNG_LUC = 4


def _doc(b, ten, tien_do=None, huy=None):
    d = doc_chu.doc_bytes(b, ten, tien_do, huy)
    if tien_do:
        tien_do("Đang tách thông tin và đối chiếu", 0.97)
    r = trich(d["dong"], ten, qr=d["qr"])
    d["muc"] = doi_chieu.xet(r["muc"], r["loai"], "\n".join(x[2] for x in d["dong"]))
    return d


def nhan_file(ds_duong_dan, tien_do=None, huy=None):
    ds, khoa = [str(p) for p in ds_duong_dan], threading.Lock()
    dang = {}

    def mot(iv):
        i, p = iv
        ten = os.path.basename(p)
        ra = {"ten": ten, "duong_dan": p, "trang_thai": "loi", "ma": None, "loi": None, "canh_bao": [], "trung_voi": None}

        def bao(buoc, ti_le):
            if tien_do:
                tien_do({"tep": ten, "thu_tu": i + 1, "tong": len(ds), "buoc": buoc, "ti_le": round(min(1.0, ti_le), 3)})
        try:
            if doc_chu.bi_huy(huy):
                raise DaHuy
            bao("Đang kiểm tra file", 0.0)
            if not os.path.isfile(long_path(p)):
                raise LoiFile("Không tìm thấy file này")
            if os.path.getsize(long_path(p)) > doc_chu.TOI_DA_MB * 2 ** 20:
                raise LoiFile(f"File vượt mức {doc_chu.TOI_DA_MB} MB")
            with open(long_path(p), "rb") as f:
                b = f.read()
            sha = hashlib.sha256(b).hexdigest()
            with khoa:
                truoc = dang.setdefault(sha, i)
            if truoc != i:
                return {**ra, "trang_thai": "trung", "loi": f"Trùng với file {os.path.basename(ds[truoc])} trong cùng lượt này", "trung_voi": {"nguon": "luot_nay", "ten": os.path.basename(ds[truoc])}}
            cu = kho.co(sha)
            if cu:
                return {**ra, "trang_thai": "trung", "ma": cu["ma"], "trung_voi": {"nguon": "kho", "ma": cu["ma"], "ten": cu["ten"]},
                        "loi": f"File này đã đưa vào trước đó ({cu['ma']} – {cu['ten']}, {'đã duyệt' if cu['trang_thai'] == 'da_duyet' else 'đang chờ duyệt'})"}
            goc = q._q("SELECT ma_kh, duong_dan FROM tai_lieu WHERE sha256 = %s LIMIT 1", sha)
            if goc:
                return {**ra, "trang_thai": "trung", "trung_voi": {"nguon": "ho_so_goc", "ma_kh": goc[0]["ma_kh"], "ten": goc[0]["duong_dan"].split("/")[-1]},
                        "loi": f"File này đã có sẵn trong hồ sơ gốc của {goc[0]['ma_kh']}: {goc[0]['duong_dan'].split('/')[-1]}"}
            d = _doc(b, ten, bao, huy)
            if doc_chu.bi_huy(huy):
                raise DaHuy
            ma, moi = kho.them(ten, p, sha, d["kieu"], b, d)
            bao("Xong, chờ bạn duyệt" if moi else "File trùng", 1.0)
            if not moi:
                return {**ra, "trang_thai": "trung", "ma": ma, "loi": f"File này đã đưa vào trước đó ({ma})", "trung_voi": {"nguon": "kho", "ma": ma, "ten": ten}}
            return {**ra, "trang_thai": "cho_duyet", "ma": ma, "canh_bao": d["canh_bao"]}
        except DaHuy:
            return {**ra, "trang_thai": "huy", "loi": "Đã hủy, chưa lưu gì"}
        except LoiFile as e:
            bao("Không nhận được", 1.0)
            return {**ra, "loi": str(e)}
        except PermissionError:
            return {**ra, "loi": "Không có quyền đọc file, hoặc file đang mở ở chương trình khác"}
        except Exception as e:
            return {**ra, "loi": f"Chưa xử lý được file này ({type(e).__name__})"}
    if not ds:
        return []
    with ThreadPoolExecutor(min(TEP_CUNG_LUC, len(ds))) as ex:
        return list(ex.map(mot, enumerate(ds)))


def _tom_tat(r):
    m = r["du_lieu"].get("muc", [])
    v = {x["khoa"]: x["gia_tri"] for x in m if x["trang_thai"] != "bo"}
    return {"ma": r["ma"], "ten": r["ten"], "trang_thai": r["trang_thai"], "kieu": r["kieu"], "loai": r["loai"], "ten_loai": LOAI.get(r["loai"], ("Giấy tờ khác",))[0], "ma_kh": r["ma_kh"],
            "khach": v.get("ho_ten"), "ngay_giay": r["ngay_giay"], "so_trang": len(r["du_lieu"].get("trang", [])), "con_hoi": sum(x["trang_thai"] == "can_hoi" for x in m),
            "tao_luc": r["tao_luc"], "duyet_luc": r["duyet_luc"], "duong_dan": r["duong_dan"]}


def ds_cho_duyet():
    return [_tom_tat(r) for r in kho.ds("cho_duyet")]


def ds_da_duyet(ma_kh=None):
    return [_tom_tat(r) for r in kho.ds("da_duyet", ma_kh)]


def xem(ma):
    r = kho.lay(ma)
    chu = {}
    for t, _, s, _ in r["du_lieu"].get("dong", []):
        chu.setdefault(t, []).append(s)
    muc = [{k: x.get(k) for k in ("khoa", "nhan", "gia_tri", "hien", "trang_thai", "ly_do", "csdl", "ho_so", "khac_csdl", "tin_cay", "trang", "dong", "trich")} for x in r["du_lieu"].get("muc", [])]
    return {**_tom_tat(r), "muc": muc, "canh_bao": r["du_lieu"].get("canh_bao", []), "trang": [{k: t[k] for k in ("trang", "nguon", "tin_cay")} for t in r["du_lieu"].get("trang", [])], "chu": [{"trang": t, "chu": "\n".join(s)} for t, s in chu.items()],
            "khoa_them": {k: n for k, n in NHAN.items() if k not in {x["khoa"] for x in muc}}}


def _dang_cho(ma):
    r = kho.lay(ma)
    if r["trang_thai"] != "cho_duyet":
        raise ValueError(f"{r['ma']} {'đã duyệt' if r['trang_thai'] == 'da_duyet' else 'đã bị từ chối'}, không sửa được nữa")
    return r


def sua_muc(ma, khoa, gia_tri):
    r = _dang_cho(ma)
    d = r["du_lieu"]
    chu = "\n".join(x[2] for x in d["dong"])
    x = next((x for x in d["muc"] if x["khoa"] == khoa), None)
    if gia_tri is None:
        if khoa in ("ma_kh", "loai"):
            raise ValueError("Mục này bắt buộc phải có" + (". Nếu là khách chưa có trong hệ thống thì ghi \"Khách mới\"" if khoa == "ma_kh" else ""))
        if x:
            x["trang_thai"] = "bo"
    else:
        v = doi_chieu.hop_le(khoa, gia_tri)
        if x is None:
            x = {"khoa": khoa, "nhan": NHAN[khoa], "gia_tri": None, "trang": None, "dong": None, "trich": "", "tin_cay": 100, "ghi_chu": None}
            d["muc"].append(x)
            d["muc"].sort(key=lambda y: list(NHAN).index(y["khoa"]))
        doi = v != x["gia_tri"]
        x.update(trang_thai="da_sua" if doi else "da_xac_nhan", gia_tri=v)
        if doi and khoa in ("ma_kh", "loai"):
            giu = {y["khoa"]: y for y in d["muc"] if y["trang_thai"] in ("da_sua", "da_xac_nhan", "bo")}
            if khoa == "ma_kh":
                moi = {y["khoa"]: y for y in trich(d["dong"], r["ten"], "" if v == "Khách mới" else v, d["qr"])["muc"]}
                d["muc"] = sorted({**moi, **giu}.values(), key=lambda y: list(NHAN).index(y["khoa"]))
    loai = next(y["gia_tri"] for y in d["muc"] if y["khoa"] == "loai")
    doi_chieu.xet(d["muc"], loai, chu)
    kho.ghi(r["ma"], d)
    return xem(r["ma"])


def duyet(ma):
    r = _dang_cho(ma)
    m = r["du_lieu"]["muc"]
    con = [{k: x[k] for k in ("khoa", "nhan", "hien", "ly_do")} for x in m if x["trang_thai"] == "can_hoi"]
    if con:
        return {"ok": False, "ma": r["ma"], "con_hoi": con, "loi": f"Còn {len(con)} mục cần bạn trả lời: " + ", ".join(x["nhan"] for x in con)}
    kho.duyet(r["ma"], LOAI.get(r["loai"], LOAI["khac"])[0])
    return {"ok": True, "ma": r["ma"], "con_hoi": [], "loi": None}


def tu_choi(ma):
    r = _dang_cho(ma)
    kho.bo(r["ma"])
    return {"ok": True, "ma": r["ma"]}


def go_bo(ma):
    r = kho.lay(ma)
    if r["trang_thai"] != "da_duyet":
        raise ValueError(f"{r['ma']} chưa được duyệt")
    kho.bo(r["ma"])
    return {"ok": True, "ma": r["ma"]}


KHOA_DIEN = {"ho_ten": "mua.ho_ten", "ngay_sinh": "mua.ngay_sinh", "gioi_tinh": "mua.gioi_tinh", "cccd": "mua.cccd", "ngay_cap": "mua.ngay_cap", "noi_cap": "mua.noi_cap", "dia_chi": "mua.dia_chi",
             "dia_chi_lh": "mua.dia_chi_lh", "sdt": "mua.sdt", "email": "mua.email", "hon_nhan": "mua.hon_nhan", "vo_chong": "vc.ho_ten", "cccd_vo_chong": "vc.cccd", "ma_can": "sp.ma_can"}
SO_HD = {"HĐMB": "hd.so", "HĐC": "hd.so_dc", "HĐĐC": "hd.so_dc", "GC": "hd.so_gc"}
TIEN_NGAY = {"dat_coc": ("dc.tien", "dc.ngay"), "phieu_thu": ("dc.tien", None), "da_nhan_coc": ("dc.tien", None), "hdmb": ("hd.gia", "hd.ngay"), "giu_cho": ("gc.tien", "gc.tu")}


def cho_dien(ma_kh=None, ho_ten=None, hom_nay=None):
    from dien_ho_so import cau_hinh
    from dien_ho_so.gom_du_lieu import ngay_vn
    hom_nay, ra = hom_nay or cau_hinh.hom_nay(), {}
    if not ma_kh and not ho_ten:
        return ra
    ds = [r for r in kho.ds("da_duyet", ma_kh) if ma_kh or not r["ma_kh"] and any(
        x["khoa"] == "ho_ten" and x["trang_thai"] != "bo" and doi_chieu.khoa_chu(x["gia_tri"]) == doi_chieu.khoa_chu(ho_ten) for x in r["du_lieu"]["muc"])]
    ds.sort(key=lambda r: (ngay_vn(r["ngay_giay"]).isoformat() if r["ngay_giay"] else "", r["duyet_luc"]), reverse=True)
    for r in ds:
        m = {x["khoa"]: x for x in r["du_lieu"]["muc"] if x["trang_thai"] != "bo" and x["gia_tri"] is not None}
        ky = "ngay_giay" in m and ngay_vn(m["ngay_giay"]["gia_tri"]) <= hom_nay
        cap = [(KHOA_DIEN[k], m[k]) for k in KHOA_DIEN if k in m]
        tien, ngay = TIEN_NGAY.get(r["loai"], (None, None))
        if ky and tien:
            so = SO_HD.get(str(m.get("so_hop_dong", {}).get("gia_tri", "")).split("-")[0])
            cap += [(k, m[g]) for k, g in ((so, "so_hop_dong"), (tien, "so_tien"), (ngay, "ngay_giay")) if k and g in m]
        for k, x in cap:
            ra.setdefault(k, []).append({"gia_tri": x["gia_tri"], "nguon": f"Tài liệu bạn đưa vào: {r['ten']}" + (f", trang {x['trang']}" if x["trang"] else "")})
    if ma_kh:
        from dien_ho_so import khach_moi
        for k, v in khach_moi.day_du(ma_kh).items():
            if k in KHOA_DIEN:
                ra.setdefault(KHOA_DIEN[k], []).append({"gia_tri": v, "nguon": "Bạn nhắn khi tạo khách: " + ma_kh})
    return ra


if __name__ == "__main__":
    for p in sys.argv[1:]:
        try:
            with open(long_path(p), "rb") as f:
                d = _doc(f.read(), os.path.basename(p))
        except LoiFile as e:
            print(f"{p}: {e}")
            continue
        print(f"{p}\n  " + "; ".join(d["canh_bao"]))
        for x in d["muc"]:
            print(f"  {'HỎI' if x['trang_thai'] == 'can_hoi' else '   '} {x['nhan']:22} {x['hien']} (trang {x['trang']}, {x['tin_cay']})" + (f" – {x['ly_do']}" if x["ly_do"] else ""))
