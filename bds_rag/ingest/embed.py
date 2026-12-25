import hashlib
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import DEVICE, EMBED_MODEL, QDRANT_URL

CH = os.path.join(ROOT, "data", "chunks")
LO = 32
INDEX = {"hoso": {"ma_kh": "keyword", "ds_ma_kh": "keyword", "stage": "integer", "loai_giay": "keyword",
                  "tranche": "keyword", "sha256": "keyword", "required": "keyword", "co_pii": "bool",
                  "loai_pii": "keyword", "da_phat_sinh": "bool"},
         "luat": {"van_ban_id": "keyword", "so_hieu": "keyword", "dieu": "keyword", "loai_van_ban": "keyword",
                  "chuong": "keyword", "phan": "keyword", "co_pii": "bool"}}


def _hash(t):
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]


def tao_kho(cl, ten):
    from qdrant_client import models as m
    if not cl.collection_exists(ten):
        cl.create_collection(ten, vectors_config={"dense": m.VectorParams(size=1024, distance=m.Distance.COSINE)},
                             sparse_vectors_config={"sparse": m.SparseVectorParams(modifier=None)})
    co = (cl.get_collection(ten).payload_schema or {})
    for f, kieu in INDEX[ten].items():
        if f not in co:
            cl.create_payload_index(ten, f, field_schema=kieu)


def co_san(cl, ten):
    ids, off = {}, None
    while True:
        pts, off = cl.scroll(ten, limit=1000, offset=off, with_payload=["text_hash", "payload_hash"],
                             with_vectors=False)
        for p in pts:
            ids[str(p.id)] = ((p.payload or {}).get("text_hash"), (p.payload or {}).get("payload_hash"))
        if off is None:
            return ids


def nap(ten, model, cl):
    from qdrant_client import models as m
    tao_kho(cl, ten)
    rows = [json.loads(l) for l in open(os.path.join(CH, ten + ".jsonl"), encoding="utf-8")]
    for r in rows:
        r["text_hash"] = _hash(r["text"])
        r["payload_hash"] = _hash(json.dumps({k: v for k, v in r.items() if k not in ("id", "text_hash")},
                                             ensure_ascii=False, sort_keys=True))
    cu = co_san(cl, ten)
    moi = {r["id"] for r in rows}
    thua = [i for i in cu if i not in moi]
    if thua:
        cl.delete(ten, points_selector=m.PointIdsList(points=thua))
    todo = [r for r in rows if (cu.get(r["id"]) or (None,))[0] != r["text_hash"]]
    sua = [r for r in rows if r["id"] in cu and cu[r["id"]][0] == r["text_hash"] and cu[r["id"]][1] != r["payload_hash"]]
    for i in range(0, len(sua), 500):
        cl.batch_update_points(ten, update_operations=[
            m.OverwritePayloadOperation(overwrite_payload=m.SetPayload(
                payload={k: v for k, v in r.items() if k != "id"}, points=[r["id"]]))
            for r in sua[i:i + 500]])
    print(f"{ten}: cập nhật thông tin đi kèm {len(sua)} điểm (không nhúng lại)", flush=True)
    todo.sort(key=lambda r: len(r["text"]))
    print(f"{ten}: {len(rows)} đoạn, đã có {len(rows) - len(todo)}, cần nhúng {len(todo)}, xóa thừa {len(thua)}",
          flush=True)
    t0, t_nhung = time.time(), 0.0
    for i in range(0, len(todo), LO):
        lo = todo[i:i + LO]
        t1 = time.time()
        out = model.encode([r["text"] for r in lo], batch_size=LO, max_length=2048,
                           return_dense=True, return_sparse=True, return_colbert_vecs=False)
        t_nhung += time.time() - t1
        pts = []
        for r, dv, sp in zip(lo, out["dense_vecs"], out["lexical_weights"]):
            payload = {k: v for k, v in r.items() if k not in ("id",)}
            pts.append(m.PointStruct(id=r["id"], payload=payload, vector={
                "dense": dv.tolist(),
                "sparse": m.SparseVector(indices=[int(k) for k in sp], values=[float(v) for v in sp.values()])}))
        cl.upsert(ten, points=pts, wait=False)
        if (i // LO) % 50 == 0:
            print(f"  {i + len(lo)}/{len(todo)}  {time.time() - t0:.0f}s", flush=True)
    tong = time.time() - t0
    return {"kho": ten, "so_doan": len(rows), "da_nhung": len(todo), "cap_nhat_payload": len(sua), "xoa": len(thua), "giay_tong": round(tong, 1),
            "giay_nhung_gpu": round(t_nhung, 1), "doan_moi_giay": round(len(todo) / tong, 1) if todo else None}


def main():
    import torch
    from FlagEmbedding import BGEM3FlagModel
    from qdrant_client import QdrantClient
    kho = sys.argv[1:] or ["luat", "hoso"]
    cl = QdrantClient(url=QDRANT_URL, timeout=120)
    t = time.time()
    model = BGEM3FlagModel(EMBED_MODEL, use_fp16=True, devices=[DEVICE + ":0" if DEVICE == "cuda" else DEVICE])
    nap_model = round(time.time() - t, 1)
    kq = {"ngay": time.strftime("%d/%m/%Y %H:%M"), "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
          "nap_mo_hinh_giay": nap_model, "kho": [nap(k, model, cl) for k in kho]}
    for k in kho:
        kq.setdefault("so_diem", {})[k] = cl.count(k, exact=True).count
    p = os.path.join(CH, "thoi_gian_nhung.json")
    lich_su = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []
    lich_su.append(kq)
    json.dump(lich_su, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(kq, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
