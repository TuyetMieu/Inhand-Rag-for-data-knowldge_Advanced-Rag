import collections
import datetime as dt
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from dien_ho_so.cau_hinh import BDS_RAG, DU_LIEU, GOC
from dien_ho_so.nhap_tai_lieu import doc_chu, doi_chieu
from dien_ho_so.nhap_tai_lieu.truong import trich

from ingest.ocr_bench import SO, _lev, _norm

BENCH, DEMO = BDS_RAG / "data" / "ocr_bench", BDS_RAG / "demo" / "bo_thu_ocr"
DEMO_MA = {"KH015": "01", "KH036": "03", "KH028": "08", "KH026": "06", "KH001": "KH001"}
HOM_NAY = dt.date(2026, 12, 24)


def _bo(s):
    return re.sub(r"\W+", " ", str(s).lower()).strip()


def _dap_an(f, bo):
    if bo != "demo":
        return "\n".join(json.loads((BENCH / "dap_an" / f"{f.stem}.json").read_text(encoding="utf-8")))
    g = f.with_suffix(".dap_an.txt")
    g = g if g.exists() else next(iter(f.parent.glob(f.stem + "*.dap_an.txt")), None)
    return re.sub(r"(?m)^=== ?Trang.*$", "", g.read_text(encoding="utf-8")) if g else None


def mot(bf):
    bo, f = bf
    t0 = time.time()
    d = doc_chu.doc_file(str(f))
    chu = "\n".join(x[2] for x in d["dong"])
    r = trich(d["dong"], "tai_lieu" + f.suffix, qr=d["qr"])
    muc = doi_chieu.xet(r["muc"], r["loai"], chu, HOM_NAY)
    ra = {"bo": bo, "file": f.name, "trang": len(d["trang"]), "giay": round(time.time() - t0, 1), "loi": []}
    g = _dap_an(f, bo)
    if g:
        a, b = _norm(g), _norm(chu)
        ta, tb = collections.Counter(a.split()), collections.Counter(b.split())
        sa, sb = collections.Counter(SO.findall(a)), collections.Counter(SO.findall(b))
        ra.update(cer=_lev(a, b), dai=len(a), tu=sum(ta.values()), tu_dung=sum((ta & tb).values()), so=sum(sa.values()), so_dung=sum((sa & sb).values()))
    gold = json.loads((GOC / "bo_thu_ocr.json").read_text(encoding="utf-8"))[DEMO_MA[re.search(r"KH\d{3}", f.name)[0]] if bo == "demo" else f.stem]
    m = {x["khoa"]: x for x in muc}
    c = collections.Counter()
    for k, v in gold.items():
        if k == "khong_cham":
            continue
        x = m.get(k)
        kq = "thieu" if x is None or x["gia_tri"] is None else "dung" if _bo(x["gia_tri"]) == _bo(v) else "sai"
        c["can"] += 1
        c[kq] += 1
        if kq == "sai" and x["trang_thai"] == "tin":
            c["sai_khong_hoi"] += 1
        if kq == "dung":
            c["hoi_thua" if x["trang_thai"] == "can_hoi" and not x["khac_csdl"] and "sau hôm nay" not in (x["ly_do"] or "") else "yen"] += 1
        if kq != "dung":
            ra["loi"].append(f"{kq}{' KHÔNG HỎI' if x and kq == 'sai' and x['trang_thai'] == 'tin' else ''}: {k} đúng là {v!r}, đọc ra {x and x['gia_tri']!r}")
    for k, x in m.items():
        if k not in gold and k not in gold.get("khong_cham", []) and x["gia_tri"] is not None:
            c["thua"] += 1
            ra["loi"].append(f"thừa: {k} = {x['gia_tri']!r} ({x['trang_thai']})")
    return {**ra, "truong": dict(c)}


def main():
    ds = [(b, f) for b in ("sach", "gia_scan") for f in sorted((BENCH / b).glob("*.pdf"))] + [("demo", f) for f in sorted(DEMO.iterdir()) if f.suffix in (".pdf", ".jpg", ".png")]
    t0 = time.time()
    with ThreadPoolExecutor(8) as ex:
        kq = list(ex.map(mot, ds))
    tong = {}
    for b in ("sach", "gia_scan", "demo"):
        x = [r for r in kq if r["bo"] == b]
        y = [r for r in x if "cer" in r]
        c = sum((collections.Counter(r["truong"]) for r in x), collections.Counter())
        s = lambda k: sum(r[k] for r in y)
        tong[b] = {"file": len(x), "trang": sum(r["trang"] for r in x), "file_co_dap_an_chu": len(y), "CER_%": round(100 * s("cer") / s("dai"), 2), "tu_dung_%": round(100 * s("tu_dung") / s("tu"), 2),
                   "so_dung_%": round(100 * s("so_dung") / s("so"), 2), **{k: c[k] for k in ("can", "dung", "sai", "thieu", "thua", "sai_khong_hoi", "hoi_thua")}}
        print(b, tong[b])
    for r in kq:
        for e in r["loi"]:
            print(f"  {r['bo']}/{r['file']}: {e}")
    print(f"{len(ds)} file, {time.time() - t0:.1f} giây")
    if "--ghi" in sys.argv:
        (DU_LIEU / "do_ocr.json").write_text(json.dumps({"tong": tong, "tung_file": kq}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
