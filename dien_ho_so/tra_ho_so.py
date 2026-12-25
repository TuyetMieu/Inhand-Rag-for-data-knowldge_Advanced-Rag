import collections
import datetime as dt
import functools
import json
import re
import sys
import unicodedata

from dien_ho_so.cau_hinh import BDS_RAG
from dien_ho_so.doc_tin_nhan import kd

KHO = BDS_RAG / "data" / "chunks" / "hoso.jsonl"
TOI_THIEU, TY_LE = 2, 0.7
NGAY = r"(\d{1,2}/\d{1,2}/\d{4})"
HET = r"(?=\t| {2,}|\n|;|$)"
NGUOI = {
    "ngay_sinh": rf"(?:ngày sinh|sinh ngày|ngày, tháng, năm sinh|ngày tháng năm sinh)[^:\n\d]{{0,40}}:?\s*{NGAY}",
    "cccd": r"(?:cccd|cmnd|căn cước|hộ chiếu)[^\n\d]{0,60}(\d{12})(?!\d)",
    "dia_chi": rf"(?:địa chỉ thường trú|hộ khẩu thường trú|nơi thường trú|thường trú tại)[^:\n]{{0,25}}:\s*([^\n\t;]{{8,160}}?){HET}",
    "dia_chi_lh": rf"(?:nơi ở hiện tại|địa chỉ liên hệ|chỗ ở hiện nay)[^:\n]{{0,15}}:\s*([^\n\t;]{{8,160}}?){HET}",
    "sdt": r"(?:điện thoại|sđt)[^:\n]{0,30}:\s*(0\d{9})(?!\d)",
    "email": r"(?:email|thư điện tử)[^:\n]{0,25}:\s*([\w.+-]+@[\w-]+(?:\.[\w-]+)+)",
}
DAT = {
    "gcn.thua": r"thửa(?: đất)?(?: số)?\s*:?\s*(\d{1,5})(?!\d|[.,/]\d)",
    "gcn.to": r"tờ(?: bản đồ)?(?: số)?\s*:?\s*(\d{1,4})(?!\d|[.,/]\d)",
    "sp.dia_chi": rf"địa chỉ (?:bất động sản|thửa đất|nhà đất)[^:\n]{{0,15}}:\s*([^\n\t;]{{8,180}}?){HET}",
    "gcn.muc_dich": rf"mục đích sử dụng(?: đất)?\s*:\s*(đất [^\n\t;.]{{4,80}}?)(?=\s+\d+\.\d|\.|\t| {{2,}}|\n|;|$)",
    "gcn.thoi_han": rf"thời hạn sử dụng(?: đất)?\s*:\s*([^\n\t;.]{{4,60}}?)(?=\s+\d+\.\d|\.|\t| {{2,}}|\n|;|$)",
    "gcn.nguon_goc": rf"nguồn gốc sử dụng(?: đất)?\s*:\s*([^\n\t;.]{{8,120}}?)(?=\s+\d+\.\d|\.|\t| {{2,}}|\n|;|$)",
}
TEN = re.compile(r"(?:họ và tên|họ tên|họ, chữ đệm|ông/bà|người đại diện|đại diện|tên tổ chức|bên (?:bán|mua|a|b)\b|vợ/chồng|đồng sở hữu|người được ủy quyền)[^:\n]{0,60}:\s*([^\n\t;,]{4,70})", re.I)
RAC = re.compile(r"chưa có|chờ|\.{3,}|…|_{3,}|\[|□|☐|☑|☒|theo hđmb|đối chiếu|mô phỏng", re.I)


@functools.lru_cache(maxsize=8)
def giay_cua(ma_kh):
    g = {}
    for dong in open(KHO, encoding="utf-8"):
        if f'"ma_kh": "{ma_kh}"' not in dong:
            continue
        x = json.loads(dong)
        if x["ds_ma_kh"] != [ma_kh] or not x["da_phat_sinh"]:
            continue
        g.setdefault(x["sha256"], []).append(x)
    ra = []
    for ds in g.values():
        ds.sort(key=lambda x: x["stt"])
        n = ds[0]["ngay_giay"]
        ra.append({"ten": ds[0]["ten_giay"], "duong_dan": ds[0]["duong_dan"][0], "ngay": dt.datetime.strptime(n, "%d/%m/%Y").date() if n else None,
                   "chu": unicodedata.normalize("NFC", "\n".join(re.sub(r"^\[[^\n]*\]\n", "", x["text"]) for x in ds))})
    return ra


def _chu(chu, vi_tri, ten):
    truoc = chu[max(0, vi_tri - 600):vi_tri]
    cuoi, ai = -1, None
    for vai, t in ten.items():
        for m in re.finditer(re.escape(t), truoc, re.I):
            if m.start() > cuoi:
                cuoi, ai = m.start(), vai
    for m in TEN.finditer(truoc):
        if m.start(1) > cuoi and not any(t.lower() in m[1].lower() for t in ten.values()):
            cuoi, ai = m.start(1), None
    return ai


def _khop_che(so, che):
    if not che:
        return True
    a, b = che.split("*")[0], che.split("*")[-1]
    return len(so) == len(che) and so.startswith(a) and so.endswith(b)


def _chon(phieu):
    theo, goc = collections.defaultdict(dict), collections.defaultdict(collections.Counter)
    for v, g in phieu:
        k = re.sub(r"\W+", " ", kd(v)).strip()
        theo[k][g["duong_dan"]] = g
        goc[k][v] += 1
    if not theo:
        return None, [], None
    tong = len({d for x in theo.values() for d in x})
    xep = sorted(theo, key=lambda k: -len(theo[k]))
    k = xep[0]
    v = goc[k].most_common(1)[0][0]
    if len(theo[k]) >= TOI_THIEU and len(theo[k]) / tong >= TY_LE:
        return v, list(theo[k].values()), None
    if len(xep) == 1:
        return None, [], f"hồ sơ chỉ có 1 giấy ghi: {v} ({list(theo[k].values())[0]['ten']})"
    return None, [], "hồ sơ ghi khác nhau: " + "; ".join(f"{goc[x].most_common(1)[0][0]} ({len(theo[x])} giấy)" for x in xep[:3])


def tra(ma_kh, ho_ten, vo_chong=None, che=None, lap=None):
    che = che or {}
    ten = {"mua": unicodedata.normalize("NFC", ho_ten), **({"vc": unicodedata.normalize("NFC", vo_chong)} if vo_chong else {})}
    ds = giay_cua(ma_kh)
    phieu = collections.defaultdict(list)
    for g in ds:
        chu = g["chu"]
        for truong, mau in NGUOI.items():
            for m in re.finditer(mau, chu, re.I):
                v = m[1].strip(" .,")
                ai = _chu(chu, m.start(), ten)
                if not ai or RAC.search(v):
                    continue
                k = f"{ai}.{truong}"
                if truong in ("cccd", "sdt") and not _khop_che(v, che.get(k)):
                    continue
                phieu[k].append((v, g))
        if lap is None or (g["ngay"] and g["ngay"] <= lap):
            for k, mau in DAT.items():
                for m in re.finditer(mau, chu, re.I):
                    v = m[1].strip(" .,-:")
                    if v and not RAC.search(v):
                        phieu[k].append((v, g))
    ra = {}
    for k, p in phieu.items():
        v, giay, ly = _chon(p)
        ra[k] = {"gia_tri": v, "giay": [x["duong_dan"] for x in giay], "ten": [x["ten"] for x in giay], "ly_do": ly}
    for ai in ten:
        so = ra.get(f"{ai}.cccd", {}).get("gia_tri")
        if so:
            p = [(m[1], g) for g in ds for m in re.finditer(so + rf"[^\d]{{0,60}}?(?:cấp ngày|ngày cấp|cấp)[^\d\n]{{0,12}}{NGAY}", g["chu"], re.I)]
            v, giay, ly = _chon(p)
            if p:
                ra[f"{ai}.ngay_cap"] = {"gia_tri": v, "giay": [x["duong_dan"] for x in giay], "ten": [x["ten"] for x in giay], "ly_do": ly}
    return ra


def tra_khach(ma_kh, lap=None):
    from db import truy_van as q
    k = q._q("SELECT * FROM khach_hang WHERE ma_kh = %s", ma_kh)
    if not k:
        raise LookupError(f"Không có khách {ma_kh}")
    k = k[0]
    return tra(ma_kh, k["ho_ten"], k["ho_ten_vo_chong"], {"mua.cccd": k["cccd_che"], "mua.sdt": k["sdt_che"], "vc.cccd": k["cccd_vo_chong_che"]}, lap)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Cách dùng: python -m dien_ho_so.tra_ho_so KH001")
    for k, x in sorted(tra_khach(sys.argv[1].upper()).items()):
        print(f"{k:16} {x['gia_tri'] or '–':50} {len(x['giay'])} giấy" + (f" | {x['ly_do']}" if x["ly_do"] else ""))
