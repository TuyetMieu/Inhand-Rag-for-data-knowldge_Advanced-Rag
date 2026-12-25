import contextlib
import datetime as dt
import json
import os
import re
import shutil
import sqlite3
import threading

from dien_ho_so import cau_hinh

_KHOA = threading.RLock()


@contextlib.contextmanager
def cn():
    g = cau_hinh.KHO_TAI_LIEU
    g.mkdir(parents=True, exist_ok=True)
    with _KHOA:
        c = sqlite3.connect(g / "tai_lieu.sqlite", timeout=30)
        c.row_factory = sqlite3.Row
        try:
            c.execute("""CREATE TABLE IF NOT EXISTS tai_lieu (so INTEGER PRIMARY KEY AUTOINCREMENT, ma TEXT UNIQUE, ten TEXT, goc TEXT, sha256 TEXT, kieu TEXT, trang_thai TEXT,
                         ma_kh TEXT, loai TEXT, ngay_giay TEXT, tep TEXT, tao_luc TEXT, duyet_luc TEXT, du_lieu TEXT)""")
            with c:
                yield c
        finally:
            c.close()


def luc():
    return dt.datetime.now().isoformat(timespec="seconds")


def _dong(r):
    d = dict(r)
    d["du_lieu"] = json.loads(d["du_lieu"]) if d["du_lieu"] else {}
    d["duong_dan"] = str(cau_hinh.KHO_TAI_LIEU / d["tep"]) if d["tep"] else None
    return d


def co(sha):
    if not (cau_hinh.KHO_TAI_LIEU / "tai_lieu.sqlite").exists():
        return None
    with cn() as c:
        r = c.execute("SELECT * FROM tai_lieu WHERE sha256 = ? AND trang_thai IN ('cho_duyet', 'da_duyet')", (sha,)).fetchone()
    return _dong(r) if r else None


def them(ten, goc, sha, kieu, noi_dung, du_lieu):
    with cn() as c:
        r = c.execute("SELECT ma FROM tai_lieu WHERE sha256 = ? AND trang_thai IN ('cho_duyet', 'da_duyet')", (sha,)).fetchone()
        if r:
            return r["ma"], False
        so = c.execute("INSERT INTO tai_lieu (ten, goc, sha256, kieu, trang_thai, tao_luc) VALUES (?,?,?,?,'cho_duyet',?)", (ten, goc, sha, kieu, luc())).lastrowid
        ma = f"TL{so:04d}"
        tep = f"cho_duyet/{ma}{os.path.splitext(ten)[1].lower()[:6]}"
        p = cau_hinh.KHO_TAI_LIEU / tep
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(noi_dung)
        c.execute("UPDATE tai_lieu SET ma = ?, tep = ? WHERE so = ?", (ma, tep, so))
        _ghi(c, ma, du_lieu)
    return ma, True


def _ghi(c, ma, d):
    m = {x["khoa"]: x["gia_tri"] for x in d["muc"] if x.get("trang_thai") != "bo"}
    kh = m.get("ma_kh")
    c.execute("UPDATE tai_lieu SET du_lieu = ?, ma_kh = ?, loai = ?, ngay_giay = ? WHERE ma = ?",
              (json.dumps(d, ensure_ascii=False), kh if re.fullmatch(r"KH\d{3}", str(kh)) else None, m.get("loai"), m.get("ngay_giay"), ma))


def ghi(ma, d):
    with cn() as c:
        _ghi(c, ma, d)


def lay(ma):
    with cn() as c:
        r = c.execute("SELECT * FROM tai_lieu WHERE ma = ?", (str(ma).strip().upper(),)).fetchone()
    if not r:
        raise LookupError(f"Không có tài liệu {ma}")
    return _dong(r)


def ds(trang_thai=None, ma_kh=None):
    if not (cau_hinh.KHO_TAI_LIEU / "tai_lieu.sqlite").exists():
        return []
    dk, a = ["1=1"], []
    if trang_thai:
        dk.append("trang_thai = ?")
        a.append(trang_thai)
    if ma_kh:
        dk.append("ma_kh = ?")
        a.append(ma_kh)
    with cn() as c:
        return [_dong(r) for r in c.execute(f"SELECT * FROM tai_lieu WHERE {' AND '.join(dk)} ORDER BY so DESC", a).fetchall()]


def duyet(ma, ten_ngan):
    with cn() as c:
        r = _dong(c.execute("SELECT * FROM tai_lieu WHERE ma = ?", (ma,)).fetchone())
        s = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", ten_ngan).strip(" .")[:60].strip(" .") or "tai lieu"
        tep = f"da_duyet/{r['ma_kh'] or 'KHACHMOI'}/{ma}_{s}{os.path.splitext(r['tep'])[1]}"
        p = cau_hinh.KHO_TAI_LIEU / tep
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(r["duong_dan"], p)
        c.execute("UPDATE tai_lieu SET trang_thai = 'da_duyet', tep = ?, duyet_luc = ? WHERE ma = ?", (tep, luc(), ma))
    os.remove(r["duong_dan"])


def bo(ma):
    r = lay(ma)
    with cn() as c:
        c.execute("UPDATE tai_lieu SET trang_thai = 'tu_choi', tep = NULL, du_lieu = NULL, duyet_luc = ? WHERE ma = ?", (luc(), r["ma"]))
    if r["duong_dan"] and os.path.exists(r["duong_dan"]):
        os.remove(r["duong_dan"])
