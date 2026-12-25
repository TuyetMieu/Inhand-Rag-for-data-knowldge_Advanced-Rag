import json
import re
import threading

from dien_ho_so import khach_moi as K

BANG = """
CREATE TABLE IF NOT EXISTS giay_khach (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ma_kh       text NOT NULL,
  giay        text NOT NULL,
  ten         text NOT NULL,
  ma_can      text NOT NULL DEFAULT '',
  buoc        text,
  phien_ban   int  NOT NULL,
  trang_thai  text NOT NULL CHECK (trang_thai IN ('nhap', 'da_luu', 'da_bo')),
  o_dien      int  NOT NULL,
  o_trong     int  NOT NULL,
  noi_dung    jsonb NOT NULL,
  day_du      bytea NOT NULL,
  ma_xac_nhan text NOT NULL,
  tep         text,
  luc         timestamptz NOT NULL DEFAULT now(),
  cap_nhat    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (ma_kh, giay, ma_can, phien_ban)
);
CREATE TABLE IF NOT EXISTS buoc_khach (
  ma_kh  text PRIMARY KEY,
  buoc   text NOT NULL,
  ma_can text,
  luc    timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE giay_khach IS 'App tạo: giấy tờ đã soạn cho từng khách, mỗi lần sửa một phiên bản';
COMMENT ON TABLE buoc_khach IS 'App tạo: bước mua nhà khách đang làm';
"""
TRANG_THAI = {"nhap": "bản nháp", "da_luu": "đã lưu file Word", "da_bo": "đã bỏ"}
_XONG, _KHOA = set(), threading.Lock()
_CHE = re.compile(r"cccd|sdt|mst|\.tk$")
_BO = re.compile(r"ngay_sinh|nam_sinh|dia_chi|email|lien_he")


def tao_bang(cn):
    noi = K._DUONG[0]
    with _KHOA:
        if noi is None and noi in _XONG:
            return
        if cn.execute("SELECT count(*) AS n FROM pg_tables WHERE schemaname = %s AND tablename IN ('giay_khach', 'buoc_khach')", (noi or "public",)).fetchone()["n"] < 2:
            cn.execute(f"SET LOCAL search_path = {noi or 'public'}")
            cn.execute(BANG)
            cn.execute(f"SET LOCAL search_path = {noi + ', ' if noi else ''}public")
        _XONG.add(noi)


def _che(k, v):
    if v is None:
        return None
    if _BO.search(k):
        return "(đã nhập, không hiện)"
    so = re.sub(r"\D", "", str(v))
    if _CHE.search(k) or len(so) in (9, 10, 12) and re.fullmatch(r"[\d .\-]+", str(v)) and not re.search(r"tien|gia", k):
        return K.che(so) if len(so) >= 8 else "***"
    return v


def _rut(p):
    return [{"khoa": m["khoa"], "nhan": m["nhan"], "gia_tri": _che(m["khoa"], m["gia_tri"]), "nguon": m["nguon"], "trang_thai": m["trang_thai"]} for m in p["muc"] if m["trang_thai"] in ("co", "hoi_lai") and not m["khoa"].startswith("than.")]


def _nd(p):
    sua = [o for x in p.get("sua") or [] for o in x["op"]]
    return {m["khoa"]: m["gia_tri"] for m in p["muc"] if m["trang_thai"] in ("co", "hoi_lai")} | ({"sua": sua} if sua else {})


def luu(ds, buoc=None, can=None, trang_thai="nhap", tep=()):
    ds = [p for p in ds if p.get("ma_kh")]
    if not ds:
        return []
    import psycopg
    ra, ma_can = [], (can or {}).get("ma_bds") or ""
    with K._ket_noi() as cn:
        tao_bang(cn)
        for p in ds:
            cn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"{p['ma_kh']}|{p['giay']}|{ma_can}",))
            cu = cn.execute("SELECT id, phien_ban, trang_thai, day_du FROM giay_khach WHERE ma_kh = %s AND giay = %s AND ma_can = %s ORDER BY phien_ban DESC LIMIT 1", (p["ma_kh"], p["giay"], ma_can)).fetchone()
            f = next((str(t) for t in tep if p["id"] in str(t)), None)
            giong = cu and cu["trang_thai"] != "da_bo" and _nd(_mo(cu["day_du"])["p"]) == _nd(p)
            if giong and (trang_thai == "nhap" or cu["trang_thai"] == trang_thai and not f):
                ra.append((cu["id"], cu["phien_ban"]))
                continue
            if giong or trang_thai == "da_bo" and cu and cu["trang_thai"] == "nhap":
                cn.execute("UPDATE giay_khach SET trang_thai = %s, tep = COALESCE(%s, tep), cap_nhat = now() WHERE id = %s", (trang_thai, f, cu["id"]))
                ra.append((cu["id"], cu["phien_ban"]))
                continue
            if trang_thai == "da_bo":
                continue
            day = K._dpapi("CryptProtectData", json.dumps({"p": p, "can": can, "buoc": buoc}, ensure_ascii=False, default=str).encode("utf-8"))
            r = cn.execute("INSERT INTO giay_khach (ma_kh, giay, ten, ma_can, buoc, phien_ban, trang_thai, o_dien, o_trong, noi_dung, day_du, ma_xac_nhan, tep) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id, phien_ban",
                           (p["ma_kh"], p["giay"], p["ten"], ma_can, buoc, (cu["phien_ban"] if cu else 0) + 1, trang_thai, len(p["o"]), p["o_trong"], psycopg.types.json.Jsonb(_rut(p)), day, p["ma_xac_nhan"], f)).fetchone()
            ra.append((r["id"], r["phien_ban"]))
    return ra


def _mo(b):
    return json.loads(K._dpapi("CryptUnprotectData", bytes(b)))


def dat_buoc(ma_kh, buoc, ma_can=None):
    with K._ket_noi() as cn:
        tao_bang(cn)
        cn.execute("INSERT INTO buoc_khach (ma_kh, buoc, ma_can) VALUES (%s, %s, %s) ON CONFLICT (ma_kh) DO UPDATE SET buoc = EXCLUDED.buoc, ma_can = COALESCE(EXCLUDED.ma_can, buoc_khach.ma_can), luc = now() "
                   "WHERE (buoc_khach.buoc, buoc_khach.ma_can) IS DISTINCT FROM (EXCLUDED.buoc, COALESCE(EXCLUDED.ma_can, buoc_khach.ma_can))", (ma_kh, buoc, ma_can))


def _doc(sql, *a):
    with K._ket_noi() as cn:
        tao_bang(cn)
        return cn.execute(sql, a).fetchall()


def buoc(ma_kh):
    r = _doc("SELECT buoc, ma_can, luc FROM buoc_khach WHERE ma_kh = %s", ma_kh)
    return r[0] if r else None


_COT = "id, ma_kh, giay, ten, ma_can, buoc, phien_ban, trang_thai, o_dien, o_trong, tep, cap_nhat"


def ds_giay(ma_kh):
    return _doc(f"SELECT * FROM (SELECT DISTINCT ON (giay, ma_can) {_COT} FROM giay_khach WHERE ma_kh = %s ORDER BY giay, ma_can, phien_ban DESC) x ORDER BY cap_nhat DESC, id DESC", ma_kh)


def cac_ban(ma_kh, giay, ma_can=""):
    return _doc(f"SELECT {_COT} FROM giay_khach WHERE ma_kh = %s AND giay = %s AND ma_can = %s ORDER BY phien_ban DESC", ma_kh, giay, ma_can or "")


def ds_khach():
    return _doc("SELECT x.ma_kh, k.ho_ten, b.buoc, b.ma_can, x.so_giay, GREATEST(x.luc, b.luc) AS luc FROM (SELECT ma_kh, count(DISTINCT (giay, ma_can)) FILTER (WHERE giay IS NOT NULL) AS so_giay, max(luc) AS luc FROM "
                "(SELECT ma_kh, giay, ma_can, cap_nhat AS luc FROM giay_khach UNION ALL SELECT ma_kh, NULL, NULL, luc FROM buoc_khach) y GROUP BY ma_kh) x "
                "LEFT JOIN khach_hang k USING (ma_kh) LEFT JOIN buoc_khach b USING (ma_kh) ORDER BY luc DESC")


def lay(id_):
    r = _doc(f"SELECT {_COT}, day_du FROM giay_khach WHERE id = %s", int(id_))
    if not r:
        raise LookupError(f"Không có giấy số {id_} trong sổ")
    x = r[0]
    try:
        return {**x, **{k: v for k, v in _mo(x.pop("day_du")).items() if k in ("p", "can")}}
    except OSError as e:
        raise LookupError("Giấy này được lưu bằng tài khoản Windows khác nên không mở ra sửa được ở đây") from e
