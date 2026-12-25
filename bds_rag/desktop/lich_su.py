import datetime as dt
import json
import os
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "data", "hang_doi.sqlite")


def _cn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    cn = sqlite3.connect(DB, timeout=30)
    cn.row_factory = sqlite3.Row
    cn.execute("CREATE TABLE IF NOT EXISTS tro_chuyen (phien TEXT PRIMARY KEY, tieu_de TEXT, tao_luc TEXT, "
               "cap_nhat TEXT)")
    cn.execute("CREATE TABLE IF NOT EXISTS tin_nhan (id INTEGER PRIMARY KEY AUTOINCREMENT, phien TEXT, vai TEXT, "
               "noi_dung TEXT, luc TEXT)")
    return cn


def _bay_gio():
    return dt.datetime.now().isoformat(timespec="seconds")


def ghi(phien, vai, noi_dung, tieu_de=None):
    with _cn() as cn:
        cn.execute("INSERT INTO tro_chuyen (phien, tieu_de, tao_luc, cap_nhat) VALUES (?, ?, ?, ?) "
                   "ON CONFLICT(phien) DO UPDATE SET cap_nhat = excluded.cap_nhat",
                   (phien, (tieu_de or "Cuộc trò chuyện")[:80], _bay_gio(), _bay_gio()))
        cn.execute("INSERT INTO tin_nhan (phien, vai, noi_dung, luc) VALUES (?, ?, ?, ?)",
                   (phien, vai, json.dumps(noi_dung, ensure_ascii=False, default=str), _bay_gio()))


def gan_day(n=30):
    with _cn() as cn:
        return [dict(r) for r in cn.execute("SELECT * FROM tro_chuyen ORDER BY cap_nhat DESC LIMIT ?", (n,))]


def doc(phien):
    with _cn() as cn:
        return [(r["vai"], json.loads(r["noi_dung"]))
                for r in cn.execute("SELECT vai, noi_dung FROM tin_nhan WHERE phien = ? ORDER BY id", (phien,))]


def xoa(phien):
    with _cn() as cn:
        cn.execute("DELETE FROM tin_nhan WHERE phien = ?", (phien,))
        cn.execute("DELETE FROM tro_chuyen WHERE phien = ?", (phien,))
