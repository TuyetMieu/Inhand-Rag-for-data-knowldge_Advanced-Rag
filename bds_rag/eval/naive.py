import collections
import json
import os
import sys
import time
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

KHO = "naive"
CAT, CHONG = 1000, 200
NS = uuid.UUID("6b1f7c1e-5a0e-4c55-9a43-6f1d2b7e9a01")
GIU_HOSO = ("ma_kh", "ds_ma_kh", "ten_giay", "stage", "tranche", "duong_dan", "sha256", "da_phat_sinh", "loai_giay")
GIU_LUAT = ("van_ban_id", "ten_van_ban", "so_hieu", "file", "loai_van_ban", "hieu_luc_tu", "het_hieu_luc")


def _than(t):
    return t.split("\n", 1)[1] if t.startswith("[") and "\n" in t else t


def cat_naive():
    out = []
    for ten, khoa, giu in (("hoso", "sha256", GIU_HOSO), ("luat", "van_ban_id", GIU_LUAT)):
        nhom = collections.defaultdict(list)
        for x in open(os.path.join(ROOT, "data", "chunks", ten + ".jsonl"), encoding="utf-8"):
            d = json.loads(x)
            nhom[d[khoa]].append(d)
        for k, ds in nhom.items():
            ds.sort(key=lambda d: d.get("stt", 0))
            van = "\n".join(_than(d["text"]) for d in ds)
            meta = {f: ds[0].get(f) for f in giu}
            i, n = 0, 0
            while i < len(van):
                doan = van[i:i + CAT]
                out.append(dict(meta, collection=ten, id=str(uuid.uuid5(NS, f"{ten}|{k}|{n}")), stt=n,
                                text=doan))
                n += 1
                if i + CAT >= len(van):
                    break
                i += CAT - CHONG
    return out


def nap():
    from qdrant_client import models as m

    from rag import tim_kiem as T
    cl = T._qd()
    if not cl.collection_exists(KHO):
        cl.create_collection(KHO, vectors_config={"dense": m.VectorParams(size=1024, distance=m.Distance.COSINE)})
    rows = cat_naive()
    co, off = set(), None
    while True:
        pts, off = cl.scroll(KHO, limit=2000, offset=off, with_payload=False, with_vectors=False)
        co |= {str(p.id) for p in pts}
        if off is None:
            break
    todo = sorted([r for r in rows if r["id"] not in co], key=lambda r: len(r["text"]))
    print(f"naive: {len(rows)} đoạn, đã có {len(co)}, cần nhúng {len(todo)}", flush=True)
    t0 = time.time()
    for i in range(0, len(todo), 32):
        lo = todo[i:i + 32]
        with T._KHOA_GPU:
            dv = T._bge().encode([r["text"] for r in lo], batch_size=32, max_length=1024, return_dense=True,
                                 return_sparse=False, return_colbert_vecs=False)["dense_vecs"]
        cl.upsert(KHO, points=[m.PointStruct(id=r["id"], payload={k: v for k, v in r.items() if k != "id"},
                                             vector={"dense": v.tolist()}) for r, v in zip(lo, dv)], wait=False)
        if (i // 32) % 100 == 0:
            print(f"  {i + len(lo)}/{len(todo)}  {time.time() - t0:.0f}s", flush=True)
    print(f"xong naive: {time.time() - t0:.0f}s", flush=True)
    return {"so_doan": len(rows), "da_nhung": len(todo), "giay": round(time.time() - t0)}


def tim(cau, top=5):
    from rag import tim_kiem as T
    dv, _, _ = T.ma_hoa(cau)
    r = T._qd().query_points(KHO, query=dv, using="dense", limit=top, with_payload=True)
    return [dict(p.payload, id=str(p.id), diem_rrf=round(p.score, 4)) for p in r.points]


if __name__ == "__main__":
    print(nap())
