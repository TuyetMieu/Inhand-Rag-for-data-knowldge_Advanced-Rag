import datetime as dt
import json
import os
import re
import sqlite3
import sys
import threading
import time
import traceback
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

DB = os.path.join(ROOT, "data", "hang_doi.sqlite")
TAM = os.path.join(ROOT, "data", "tai_len")
_KHOA = threading.Lock()
COT = ("id", "tao_luc", "cap_nhat_luc", "nguon", "phien", "ten_file", "duong_dan_tam", "trang_thai", "nguon_chu",
       "tin_cay", "khoi", "truong", "ket_qua", "loi")


def _cn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    cn = sqlite3.connect(DB, timeout=30, check_same_thread=False)
    cn.row_factory = sqlite3.Row
    cn.execute("""CREATE TABLE IF NOT EXISTS viec (id TEXT PRIMARY KEY, tao_luc TEXT, cap_nhat_luc TEXT, nguon TEXT,
                  phien TEXT, ten_file TEXT, duong_dan_tam TEXT, trang_thai TEXT, nguon_chu TEXT, tin_cay REAL,
                  khoi TEXT, truong TEXT, ket_qua TEXT, loi TEXT)""")
    return cn


def _bay_gio():
    return dt.datetime.now().isoformat(timespec="seconds")


def _dong(r):
    if r is None:
        return None
    d = dict(r)
    for k in ("khoi", "truong", "ket_qua"):
        d[k] = json.loads(d[k]) if d.get(k) else None
    return d


def them(du_lieu, ten_file, nguon="trang3", phien=None):
    vid = uuid.uuid4().hex[:12]
    thu_muc = os.path.join(TAM, vid)
    os.makedirs(thu_muc, exist_ok=True)
    p = os.path.join(thu_muc, os.path.basename(ten_file))
    with open(p, "wb") as f:
        f.write(du_lieu)
    with _KHOA, _cn() as cn:
        cn.execute("INSERT INTO viec (id, tao_luc, cap_nhat_luc, nguon, phien, ten_file, duong_dan_tam, trang_thai) "
                   "VALUES (?,?,?,?,?,?,?,?)", (vid, _bay_gio(), _bay_gio(), nguon, phien, ten_file, p, "cho_xu_ly"))
    return vid


def cap_nhat(vid, **kw):
    for k in ("khoi", "truong", "ket_qua"):
        if k in kw and not isinstance(kw[k], str) and kw[k] is not None:
            kw[k] = json.dumps(kw[k], ensure_ascii=False)
    kw["cap_nhat_luc"] = _bay_gio()
    with _KHOA, _cn() as cn:
        cn.execute(f"UPDATE viec SET {', '.join(k + ' = ?' for k in kw)} WHERE id = ?", (*kw.values(), vid))


def lay(vid):
    with _cn() as cn:
        return _dong(cn.execute("SELECT * FROM viec WHERE id = ?", (vid,)).fetchone())


def ds(trang_thai=None, phien=None):
    sql, a = "SELECT * FROM viec WHERE 1=1", []
    if trang_thai:
        sql += f" AND trang_thai IN ({','.join('?' * len(trang_thai))})"
        a += list(trang_thai)
    if phien:
        sql += " AND phien = ?"
        a.append(phien)
    with _cn() as cn:
        return [_dong(r) for r in cn.execute(sql + " ORDER BY tao_luc DESC", a).fetchall()]


def duyet(vid, truong, khoi):
    cap_nhat(vid, trang_thai="cho_nap", truong=truong, khoi=khoi)


def tu_choi(vid, ly_do=""):
    cap_nhat(vid, trang_thai="tu_choi", loi=ly_do or None)


def go_bo(vid):
    from ingest.nap_bo_sung import go_bo as _go
    v = lay(vid)
    _go((v["ket_qua"] or {})["sha256"])
    cap_nhat(vid, trang_thai="da_go", loi="Đã gỡ khỏi kho")


RE_KH = re.compile(r"\bKH\d{3}\b")
RE_NGAY = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/])")
RE_NGAY_CHU = re.compile(r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.I)
RE_TIEN = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3}){2,})(?![\d.,]\d)")
RE_SO_HD = re.compile(r"\b(?:HĐ|HD|GC|HĐC|HĐMB|HĐTD|HĐTC|PT|BB)[A-ZĐ]*-?\d{2,4}/\d{4}/[A-ZĐ-]+\b")
RE_LAI = re.compile(r"\d+(?:,\d+)?\s?%/năm")


def _khong_dau(x):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", x.upper()) if unicodedata.category(c) != "Mn").replace("Đ", "D")


def doan_truong(chu, ten_file):
    from db import truy_van as q
    tr = {}
    kh = RE_KH.findall(chu) or RE_KH.findall(ten_file)
    if kh:
        tr["ma_kh"] = max(set(kh), key=kh.count)
    else:
        khach = q._q("SELECT ma_kh, ho_ten FROM khach_hang")
        co = [k["ma_kh"] for k in khach if k["ho_ten"].lower() in chu.lower()]
        if len(co) == 1:
            tr["ma_kh"] = co[0]
    m = RE_NGAY_CHU.search(chu) or RE_NGAY.search(chu)
    if m:
        try:
            tr["ngay_giay"] = dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            pass
    tien = sorted({int(x.replace(".", "")) for x in RE_TIEN.findall(chu)}, reverse=True)
    if tien:
        tr["so_tien_lon_nhat"] = tien[0]
    hd = RE_SO_HD.findall(chu)
    if hd:
        tr["so_hop_dong"] = hd[0]
    ls = RE_LAI.findall(chu)
    if ls:
        tr["lai_suat"] = ls[0]
    tieu_de = next((x.strip() for x in chu.splitlines()[:15]
                    if 2 <= len(x.split()) <= 20 and x.strip() == x.strip().upper() and re.search(r"[A-ZĐ]", x)
                    and not re.match(r"\s*(?:[IVX]+|\d+)[.)]\s", x)
                    and not x.strip().startswith("[")
                    and "CONG HOA" not in _khong_dau(x) and "DOC LAP" not in _khong_dau(x)), None)
    tr["ten_giay"] = (tieu_de.capitalize() if tieu_de else os.path.splitext(os.path.basename(ten_file))[0])[:80]
    return tr


def _xu_ly(v):
    from ingest.nap_bo_sung import da_co, sha256_file, trich_chu
    cap_nhat(v["id"], trang_thai="dang_xu_ly")
    trung = da_co(sha256_file(v["duong_dan_tam"]))
    if trung:
        cap_nhat(v["id"], trang_thai="loi", loi=f"Giấy này đã có trong kho ({trung[0]}: {trung[1]})")
        return
    kq = trich_chu(v["duong_dan_tam"])
    chu = "\n".join(k["text"] for k in kq["khoi"])
    if not chu.strip():
        cap_nhat(v["id"], trang_thai="loi", nguon_chu=kq["nguon_chu"], loi="Không đọc được chữ nào trong file")
        return
    cap_nhat(v["id"], trang_thai="cho_duyet", nguon_chu=kq["nguon_chu"], tin_cay=kq["tin_cay"], khoi=kq["khoi"],
             truong=doan_truong(chu, v["ten_file"]))


def _nap(v):
    from ingest.nap_bo_sung import duyet as nap_duyet
    cap_nhat(v["id"], trang_thai="dang_nap")
    t = v["truong"] or {}
    rec = nap_duyet(v["duong_dan_tam"], t["ma_kh"], t.get("ten_giay") or v["ten_file"], t.get("giai_doan"),
                    t.get("dot"), t.get("ngay_giay"), v["khoi"], v["nguon_chu"] or "lop_chu")
    cap_nhat(v["id"], trang_thai="da_nap", ket_qua=rec)


def _vong_lap():
    while True:
        try:
            for trang_thai, f in (("cho_nap", _nap), ("cho_xu_ly", _xu_ly)):
                for v in reversed(ds([trang_thai])):
                    try:
                        f(v)
                    except Exception as e:
                        cap_nhat(v["id"], trang_thai="loi", loi=f"{type(e).__name__}: {e}"[:500])
                        traceback.print_exc()
        except Exception:
            traceback.print_exc()
        time.sleep(1.5)


def khoi_dong():
    with _KHOA, _cn() as cn:
        cn.execute("UPDATE viec SET trang_thai = 'cho_xu_ly' WHERE trang_thai = 'dang_xu_ly'")
        cn.execute("UPDATE viec SET trang_thai = 'cho_nap' WHERE trang_thai = 'dang_nap'")
    t = threading.Thread(target=_vong_lap, name="hang_doi_tai_lieu", daemon=True)
    t.start()
    return t
