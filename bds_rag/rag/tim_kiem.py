import datetime as dt
import os
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DEVICE, EMBED_MODEL, NGAY_CHOT_DU_LIEU, QDRANT_URL, RERANK_MODEL

TOP_TIM = 50
TOP_GIU = 8
K_GOP = 60
_M = {}
_KHOA_GPU = threading.Lock()


def _qd():
    if "qd" not in _M:
        from qdrant_client import QdrantClient
        _M["qd"] = QdrantClient(url=QDRANT_URL.replace("//localhost", "//127.0.0.1"), timeout=60)
    return _M["qd"]


def _bge():
    if "bge" not in _M:
        from FlagEmbedding import BGEM3FlagModel
        _M["bge"] = BGEM3FlagModel(EMBED_MODEL, use_fp16=True, devices=[DEVICE + ":0" if DEVICE == "cuda" else DEVICE])
    return _M["bge"]


def _rr():
    if "rr" not in _M:
        from FlagEmbedding import FlagReranker
        _M["rr"] = FlagReranker(RERANK_MODEL, use_fp16=True, devices=[DEVICE + ":0" if DEVICE == "cuda" else DEVICE])
    return _M["rr"]


def _registry():
    if "reg" not in _M:
        import yaml
        _M["reg"] = yaml.safe_load(open(os.path.join(ROOT, "registry_luat.yaml"), encoding="utf-8"))
    return _M["reg"]


def _d(x):
    if x in (None, ""):
        return None
    return x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x)[:10])


def van_ban_dung_duoc(ngay_ap_dung=None):
    reg = _registry()
    d = _d(ngay_ap_dung) or _d(NGAY_CHOT_DU_LIEU)
    out = {}
    for v in reg["van_ban"]:
        tu, het = _d(v.get("hieu_luc_tu")), _d(v.get("het_hieu_luc"))
        if (tu and tu > d) or (het and het <= d):
            continue
        out[v["id"]] = None
    return out, d


def van_ban_chua_co(ngay_ap_dung=None):
    reg = _registry()
    d = _d(ngay_ap_dung) or _d(NGAY_CHOT_DU_LIEU)
    cu = {v["id"]: v for v in reg["van_ban"]}
    out = []
    for c in reg.get("chua_co", []):
        if _d(c.get("hieu_luc_tu")) and _d(c["hieu_luc_tu"]) <= d:
            v = cu.get(c.get("thay_the"), {})
            out.append(f"{c['ten']} {c['so_hieu']} (hiệu lực từ {_d(c['hieu_luc_tu']):%d/%m/%Y}), thay "
                       f"{v.get('ten', '')} {v.get('so_hieu', '')} đã hết hiệu lực".replace("  ", " "))
    return out


def ma_hoa(text):
    with _KHOA_GPU:
        o = _bge().encode([text], batch_size=1, max_length=512, return_dense=True, return_sparse=True,
                          return_colbert_vecs=False)
    sp = o["lexical_weights"][0]
    return o["dense_vecs"][0].tolist(), [int(k) for k in sp], [float(v) for v in sp.values()]


def tim(kho, cau, ma_kh=None, stage=None, tranche=None, ngay_ap_dung=None, du_kien=False, top=TOP_TIM,
        chi_dense=False):
    from qdrant_client import models as m
    dk = []
    if kho == "hoso":
        if ma_kh:
            ds = [ma_kh] if isinstance(ma_kh, str) else list(ma_kh)
            dk.append(m.FieldCondition(key="ds_ma_kh", match=m.MatchAny(any=ds)))
        if stage not in (None, ""):
            dk.append(m.FieldCondition(key="stage", match=m.MatchValue(value=int(stage))))
        if tranche not in (None, ""):
            dk.append(m.FieldCondition(key="tranche", match=m.MatchValue(value=str(tranche))))
        if not du_kien:
            dk.append(m.FieldCondition(key="da_phat_sinh", match=m.MatchValue(value=True)))
    else:
        dung_duoc, _ = van_ban_dung_duoc(ngay_ap_dung)
        dk.append(m.FieldCondition(key="van_ban_id", match=m.MatchAny(any=list(dung_duoc))))
    flt = m.Filter(must=dk) if dk else None
    dv, si, sv = ma_hoa(cau)
    if chi_dense:
        r = _qd().query_points(kho, query=dv, using="dense", limit=top, query_filter=flt, with_payload=True)
        return [dict(p.payload, id=str(p.id), diem_rrf=round(p.score, 4)) for p in r.points]
    r = _qd().query_points(
        kho, prefetch=[m.Prefetch(query=dv, using="dense", limit=top * 2, filter=flt),
                       m.Prefetch(query=m.SparseVector(indices=si, values=sv), using="sparse", limit=top * 2, filter=flt)],
        query=m.FusionQuery(fusion=m.Fusion.RRF), limit=top, with_payload=True)
    out = []
    for p in r.points:
        x = dict(p.payload)
        x.update(id=str(p.id), diem_rrf=round(p.score, 4))
        out.append(x)
    return out


def rerank(cau, docs, top=TOP_GIU):
    if not docs:
        return []
    with _KHOA_GPU:
        lo = _rr().compute_score([[cau, d["text"]] for d in docs], normalize=False, batch_size=16, max_length=1024)
    lo = [lo] if isinstance(lo, (int, float)) else lo
    for i, (d, l) in enumerate(zip(docs, lo)):
        d["hang_tim"], d["diem_rerank"] = i + 1, round(float(l), 2)
    for i, d in enumerate(sorted(docs, key=lambda d: -d["diem_rerank"])):
        d["hang_rerank"] = i + 1
    for d in docs:
        d["diem_gop"] = round(1 / (K_GOP + d["hang_tim"]) + 1 / (K_GOP + d["hang_rerank"]), 5)
    return sorted(docs, key=lambda d: -d["diem_gop"])[:top]


def _pid(*parts):
    import uuid
    from ingest.chunk import NS
    return str(uuid.uuid5(NS, "|".join(map(str, parts))))


def mo_rong(docs, ke=2):
    co = {d["id"] for d in docs}
    can = {}
    for d in docs:
        if d.get("collection") == "luat":
            if not d.get("dieu"):
                continue
            for k in range(1, ke + 1):
                for n in (d["stt"] - k, d["stt"] + k):
                    can.setdefault(_pid("luat", d["van_ban_id"], n), d)
        elif d.get("sha256") is not None and d.get("so_doan", 1) > 1:
            for n in (d["stt"] - 1, d["stt"] + 1):
                if 0 <= n < d["so_doan"]:
                    can.setdefault(_pid("hoso", d["sha256"], n), d)
    can = {i: d for i, d in can.items() if i not in co}
    them = []
    for kho in ("luat", "hoso"):
        ids = [i for i, d in can.items() if d.get("collection") == kho]
        if not ids:
            continue
        for p in _qd().retrieve(kho, ids=ids, with_payload=True):
            goc = can[str(p.id)]
            x = dict(p.payload)
            if kho == "luat" and x.get("dieu") != goc.get("dieu"):
                continue
            x.update(id=str(p.id), lien_ke_cua=goc["id"])
            them.append(x)
    return docs + sorted(them, key=lambda x: (x["lien_ke_cua"], x.get("stt", 0)))


def tim_day_du(kho, cau, **kw):
    t0 = time.time()
    a = tim(kho, cau, **kw)
    t1 = time.time()
    b = rerank(cau, a)
    t2 = time.time()
    c = mo_rong(b)
    return c, {"tim_s": round(t1 - t0, 2), "rerank_s": round(t2 - t1, 2), "mo_rong_s": round(time.time() - t2, 2),
               "so_tim": len(a), "so_giu": len(b), "so_sau_mo_rong": len(c)}
