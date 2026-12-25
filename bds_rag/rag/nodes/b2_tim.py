import time

from db import truy_van as q
from rag import tim_kiem as T


def tool_db(p):
    sq = p["sq"]
    t0 = time.time()
    r = {"sq_id": sq["id"], "ham": sq["ham"], "args": sq["args"]}
    try:
        r["ket_qua"] = getattr(q, sq["ham"])(**sq["args"])
        ghi = "ok"
    except Exception as e:
        r["loi"] = f"{type(e).__name__}: {e}"
        ghi = r["loi"]
    return {"db_results": [r], "trace": [f"tool_db {sq['id']}: {sq['ham']}({sq['args']}) {ghi} {time.time() - t0:.2f}s"]}


def _tim(kho, p, **loc):
    sq = p["sq"]
    t0 = time.time()
    ds = T.tim(kho, sq["text"], **loc)
    for d in ds:
        d.update(sq_id=sq["id"], cau_tim=sq["text"], lan_tim=p["lan_tim"])
    return {"ung_vien": ds, "trace": [f"tool_{kho} {sq['id']}: {len(ds)} đoạn {time.time() - t0:.2f}s lọc={loc}"]}


def tool_hoso(p):
    f = p["sq"].get("filters") or {}
    return _tim("hoso", p, ma_kh=f.get("ma_kh"), stage=f.get("stage"), tranche=f.get("tranche"),
                du_kien=bool(f.get("du_kien")))


def tool_luat(p):
    f = p["sq"].get("filters") or {}
    return _tim("luat", p, ngay_ap_dung=f.get("ngay_ap_dung"))
