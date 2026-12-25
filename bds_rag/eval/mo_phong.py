import collections
import json
import os
import re
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rag import llm, ngu_canh
from rag import tim_kiem as T

OUT = os.path.join(ROOT, "eval", "mo_phong.json")
CAU_DO_THI = [
    ("D1", "p1", "KH001 đóng cọc vậy có đúng luật không?"),
    ("D2", "p1", "Còn KH002 thì sao?"),
    ("D3", "p2", "CĐT được thu tối đa bao nhiêu phần trăm giá trị hợp đồng trước khi bàn giao nhà?"),
    ("D4", "p3", "Khách Vy đã đóng đến đợt mấy rồi?"),
]
CAU_TIM = [
    {"ma": "R1", "kho": "luat", "cau": "mức tiền đặt cọc tối đa khi bán nhà ở hình thành trong tương lai",
     "dung": ("luat_kdbds_2023", "không quá 5% giá bán"), "loc": {"ngay_ap_dung": "2025-03-10"}},
    {"ma": "R2", "kho": "hoso", "cau": "KH001 số tiền đặt cọc trong hợp đồng đặt cọc",
     "dung": ("KH001", "Hợp đồng đặt cọc"), "loc": {"ma_kh": "KH001"}},
]


def _cat(s, n=220):
    s = (s or "").replace("\n", " ⏎ ")
    return s if len(s) <= n else s[:n] + "…"


def _than(t):
    return t.split("\n", 1)[1] if t.startswith("[") and "\n" in t else t


def tk_do_dai(xs):
    xs = sorted(xs)
    bins = [0, 200, 400, 600, 800, 1000, 1200, 1400, 1600, 1800, 2200, 10 ** 9]
    return {"so_doan": len(xs), "tb": round(statistics.mean(xs)), "trung_vi": round(statistics.median(xs)),
            "nho_nhat": xs[0], "lon_nhat": xs[-1],
            "phan_bo": [{"tu": a, "den": b, "so": sum(1 for x in xs if a <= x < b)} for a, b in zip(bins, bins[1:])]}


def mo_phong_chunking():
    from eval.naive import CAT, CHONG, cat_naive
    hs = [json.loads(x) for x in open(os.path.join(ROOT, "data", "chunks", "hoso.jsonl"), encoding="utf-8")]
    lu = [json.loads(x) for x in open(os.path.join(ROOT, "data", "chunks", "luat.jsonl"), encoding="utf-8")]
    nv = cat_naive()
    out = {"cau_truc": {"hoso": tk_do_dai([len(_than(d["text"])) for d in hs]),
                        "luat": tk_do_dai([len(_than(d["text"])) for d in lu])},
           "naive": {"hoso": tk_do_dai([len(d["text"]) for d in nv if d["collection"] == "hoso"]),
                     "luat": tk_do_dai([len(d["text"]) for d in nv if d["collection"] == "luat"]),
                     "cat": CAT, "chong": CHONG}}
    cap = collections.Counter()
    for d in lu:
        cap["ngoài Điều (căn cứ, phụ lục)" if not d.get("dieu") else "theo khoản/điểm" if d.get("khoan")
            else "nguyên Điều"] += 1
    out["luat_theo_cap"] = dict(cap)
    out["luat_theo_van_ban"] = collections.Counter(d["van_ban_id"] for d in lu).most_common()
    gom = collections.Counter()
    for d in hs:
        gom["cắt theo Điều (hợp đồng)" if (d.get("muc") or "").startswith("Điều") else
            "sheet/bảng theo dòng" if (d.get("muc") or "").startswith("sheet") else
            "giấy dài cắt theo mục/độ dài (phần i/n)" if d.get("muc") else "giấy ngắn giữ nguyên 1 đoạn"] += 1
    out["hoso_theo_cach"] = dict(gom)
    out["hoso_co_pii"] = sum(1 for d in hs if d.get("co_pii"))
    out["hoso_da_phat_sinh"] = sum(1 for d in hs if d.get("da_phat_sinh"))
    vd = [d for d in hs if d.get("ma_kh") == "KH001" and "đặt cọc" in (d.get("ten_giay") or "").lower()
          and (d.get("ten_giay") or "").lower().startswith("hợp đồng")]
    sha = vd[0]["sha256"] if vd else hs[0]["sha256"]
    ct = sorted([d for d in hs if d["sha256"] == sha], key=lambda d: d["stt"])
    nvd = [d for d in nv if d.get("sha256") == sha]
    out["vi_du_hoso"] = {
        "ten": ct[0]["ten_giay"], "duong_dan": ct[0]["duong_dan"][0] if isinstance(ct[0]["duong_dan"], list) else ct[0]["duong_dan"],
        "cau_truc": [{"stt": d["stt"], "muc": d.get("muc"), "do_dai": len(_than(d["text"])),
                      "dong_ngu_canh": d["text"].split("\n", 1)[0], "dau": _cat(_than(d["text"]), 160),
                      "cuoi": _cat(_than(d["text"])[-90:], 90)} for d in ct],
        "naive": [{"stt": d["stt"], "do_dai": len(d["text"]), "dau": _cat(d["text"], 160), "cuoi": _cat(d["text"][-90:], 90)}
                  for d in nvd],
        "payload_mau": {k: v for k, v in ct[0].items() if k != "text"}}
    ct = sorted([d for d in lu if d["van_ban_id"] == "luat_kdbds_2023" and str(d.get("dieu")) == "23"],
                key=lambda d: d["stt"])
    nvd = [d for d in nv if d.get("van_ban_id") == "luat_kdbds_2023" and "Điều 23" in d["text"]]
    out["vi_du_luat"] = {
        "cau_truc": [{"stt": d["stt"], "khoan": d.get("khoan"), "do_dai": len(_than(d["text"])),
                      "dong_ngu_canh": d["text"].split("\n", 1)[0], "dau": _cat(_than(d["text"]), 200)} for d in ct],
        "naive": [{"stt": d["stt"], "do_dai": len(d["text"]), "dau": _cat(d["text"], 200),
                   "co_dieu_khac": sorted(set(re.findall(r"Điều (\d+)\.", d["text"])) - {"23"})} for d in nvd],
        "payload_mau": {k: v for k, v in ct[0].items() if k != "text"} if ct else {}}
    return out


def _dung(c, d):
    a, cum = c["dung"]
    if c["kho"] == "luat":
        return d.get("van_ban_id") == a and cum.lower() in (d.get("text") or "").lower()
    return a in (d.get("ds_ma_kh") or [d.get("ma_kh")]) and cum.lower() in (d.get("ten_giay") or "").lower()


def _gon(c, d, i):
    return {"hang": i + 1, "diem": d.get("diem_rrf"), "dung": _dung(c, d),
            "nhan": (f"{d.get('van_ban_id')} Điều {d.get('dieu')}" if c["kho"] == "luat" or d.get("collection") == "luat"
                     else f"{d.get('ma_kh')} – {d.get('ten_giay')}"), "text": _cat(_than(d.get("text") or ""), 150)}


def _sparse(kho, cau, flt, top):
    from qdrant_client import models as m
    _, si, sv = T.ma_hoa(cau)
    r = T._qd().query_points(kho, query=m.SparseVector(indices=si, values=sv), using="sparse", limit=top,
                             query_filter=flt, with_payload=True)
    return [dict(p.payload, id=str(p.id), diem_rrf=round(p.score, 4)) for p in r.points]


def _loc(c):
    from qdrant_client import models as m
    if c["kho"] == "hoso":
        return m.Filter(must=[m.FieldCondition(key="ds_ma_kh", match=m.MatchAny(any=[c["loc"]["ma_kh"]])),
                              m.FieldCondition(key="da_phat_sinh", match=m.MatchValue(value=True))])
    dd, _ = T.van_ban_dung_duoc(c["loc"]["ngay_ap_dung"])
    return m.Filter(must=[m.FieldCondition(key="van_ban_id", match=m.MatchAny(any=list(dd)))])


def mo_phong_tim():
    from eval.naive import tim as tim_naive
    out = []
    for c in CAU_TIM:
        kw = {"ma_kh": c["loc"]["ma_kh"]} if c["kho"] == "hoso" else {"ngay_ap_dung": c["loc"]["ngay_ap_dung"]}
        t = {}
        t0 = time.time()
        t["dense_khong_loc"] = T._qd().query_points(c["kho"], query=T.ma_hoa(c["cau"])[0], using="dense", limit=10,
                                                    with_payload=True).points
        t["dense_khong_loc"] = [dict(p.payload, id=str(p.id), diem_rrf=round(p.score, 4)) for p in t["dense_khong_loc"]]
        t["dense"] = T.tim(c["kho"], c["cau"], chi_dense=True, top=10, **kw)
        t["sparse"] = _sparse(c["kho"], c["cau"], _loc(c), 10)
        lai50 = T.tim(c["kho"], c["cau"], **kw)
        t["lai_rrf"] = lai50[:10]
        if T._qd().collection_exists("naive"):
            t["naive"] = tim_naive(c["cau"], 10)
        r = {"ma": c["ma"], "kho": c["kho"], "cau": c["cau"], "loc": c["loc"], "dau_hieu_dung": c["dung"],
             "giay_tim": round(time.time() - t0, 2),
             "ket_qua": {k: [_gon(c, d, i) for i, d in enumerate(v)] for k, v in t.items()},
             "naive_chua_nap": "naive" not in t}
        t0 = time.time()
        rr = T.rerank(c["cau"], [dict(d) for d in lai50], top=50)
        r["giay_rerank"] = round(time.time() - t0, 2)
        r["rerank"] = [{"hang_tim": d["hang_tim"], "hang_rerank": d["hang_rerank"], "diem_rerank": d["diem_rerank"],
                        "diem_gop": d["diem_gop"], "hang_gop": i + 1, "dung": _dung(c, d), **{k: v for k, v in _gon(c, d, i).items()
                                                                                    if k in ("nhan", "text")}}
                       for i, d in enumerate(rr)]
        giu = T.rerank(c["cau"], [dict(d) for d in lai50])
        mr = T.mo_rong(giu)
        r["mo_rong"] = {"giu": len(giu), "sau_mo_rong": len(mr),
                        "them": [{"nhan": _gon(c, d, 0)["nhan"], "stt": d.get("stt"), "lien_ke_cua": d.get("lien_ke_cua")}
                                 for d in mr if d.get("lien_ke_cua")]}
        out.append(r)
    return out


def mo_phong_tim_ca_bo():
    from eval.metrics import cham_code
    from eval.run_eval import _tim_AD, doc_cau_hoi
    out = []
    for q in doc_cau_hoi():
        dong = {"id": q["id"], "nhom": q["nhom"], "cau": q["cau_hoi"], "nguon_dung": q["nguon_dung"]}
        for ch in "BCD":
            t0 = time.time()
            docs = _tim_AD(ch, q["cau_hoi"])
            c = cham_code(q, {"docs": docs[:10], "db": [], "answer": "", "trich": []})
            dong[ch] = {"hit5": c.get("hit5"), "mrr10": c.get("mrr10"), "du_nguon10": c.get("du_nguon10"),
                        "giay": round(time.time() - t0, 2),
                        "top3": [_cat(f"{d.get('ma_kh') or d.get('van_ban_id')} – "
                                      f"{d.get('ten_giay') or ('Điều ' + str(d.get('dieu')))}", 70) for d in docs[:3]]}
        out.append(dong)
    return out


def _gon_gia_tri(nut, v):
    o = {}
    for k, x in (v or {}).items():
        if k in ("trace",):
            continue
        if k in ("ung_vien", "docs", "db_results", "tat_ca_cau_con") and not isinstance(x, list):
            o[k] = "(xóa giá trị lượt trước)"
            continue
        if k == "ung_vien":
            o[k] = {"so": len(x), "dau": [{"sq": d.get("sq_id"), "diem_rrf": d.get("diem_rrf"),
                                           "hang_tim": d.get("hang_tim"), "hang_rerank": d.get("hang_rerank"),
                                           "diem_rerank": d.get("diem_rerank"), "diem_gop": d.get("diem_gop"),
                                           "nhan": (f"{d.get('van_ban_id')} Điều {d.get('dieu')}" if d.get("collection") == "luat"
                                                    else f"{d.get('ma_kh')} – {d.get('ten_giay')}"),
                                           "text": _cat(_than(d.get("text") or ""), 120)} for d in x[:8]]}
        elif k == "docs":
            o[k] = {"so": len(x), "lien_ke": sum(1 for d in x if d.get("lien_ke_cua"))}
        elif k == "db_results":
            o[k] = [{"ham": r.get("ham"), "args": r.get("args"), "ket_qua": _cat(json.dumps(r.get("ket_qua"), ensure_ascii=False,
                                                                                            default=str), 600),
                     "loi": r.get("loi")} for r in x]
        elif isinstance(x, str):
            o[k] = x if k in ("answer", "final", "rewritten", "clarify") else _cat(x, 400)
        elif isinstance(x, (list, dict)):
            o[k] = json.loads(_cat(json.dumps(x, ensure_ascii=False, default=str), 100000))
        else:
            o[k] = x
    return o


def mo_phong_do_thi():
    from rag.graph import dung_do_thi, hoi_tung_buoc
    app = dung_do_thi("day_du")
    out = {"mermaid": app.get_graph().draw_mermaid(), "cau": []}
    for ma, phien, cau in CAU_DO_THI:
        n0, t0, buoc, cuoi = len(llm.THONG_KE), time.time(), [], {}
        tr = time.time()
        for loai, nut, v in hoi_tung_buoc(app, cau, thread_id="mp_" + phien, che_do="day_du"):
            if loai == "buoc":
                buoc.append({"nut": nut, "giay": round(time.time() - tr, 2), "luc": round(time.time() - t0, 1),
                             "trace": (v or {}).get("trace") or [], "ra": _gon_gia_tri(nut, v)})
                tr = time.time()
            else:
                cuoi = v
        khoi, bang = ngu_canh.dung(cuoi) if cuoi.get("docs") or cuoi.get("db_results") else ("", {})
        tk = llm.THONG_KE[n0:]
        out["cau"].append({"ma": ma, "phien": phien, "cau": cau, "giay": round(time.time() - t0, 1),
                           "goi_llm": [{"nhan": x["nhan"], "giay": x["giay"], "vao": x["vao"], "ra": x["ra"]} for x in tk],
                           "buoc": buoc, "final": cuoi.get("final"), "check": cuoi.get("check"),
                           "khoi_nguon": {"do_dai": len(khoi), "dau": khoi[:2500],
                                          "bang_ma": {k: {kk: vv for kk, vv in b.items() if kk in ("loai", "nhan", "ham", "args")}
                                                      for k, b in bang.items()}}})
        print(f"{ma} {out['cau'][-1]['giay']}s {len(tk)} LLM", flush=True)
    return out


def mo_phong_danh_gia():
    from eval.metrics import cham
    from eval.run_eval import doc_cau_hoi, doc_kq
    rows = cham("B", True)
    kq, cau = doc_kq("B"), {q["id"]: q for q in doc_cau_hoi()}
    for r in rows:
        q, k = cau[r["id"]], kq[r["id"]]
        r.update(cau_hoi=q["cau_hoi"], dap_an=q["dap_an"], so_lieu=q["so_lieu_then_chot"], nguon_dung=q["nguon_dung"],
                 tra_loi=_cat(k["answer"], 500), nguon_top=[_cat(f"{d.get('ma_kh') or d.get('van_ban_id')} – "
                                                               f"{d.get('ten_giay') or ('Điều ' + str(d.get('dieu')))}", 80)
                                                          for d in k["docs"][:5]])
    return rows


def main():
    out = {"luc": time.strftime("%d/%m/%Y %H:%M")}
    chi = set(sys.argv[1:])
    if chi and os.path.exists(OUT):
        out = dict(json.load(open(OUT, encoding="utf-8")), luc=out["luc"])
    for ten, f in (("chunking", mo_phong_chunking), ("tim", mo_phong_tim), ("tim_ca_bo", mo_phong_tim_ca_bo),
                   ("danh_gia", mo_phong_danh_gia),
                   ("do_thi", mo_phong_do_thi)):
        if chi and ten not in chi:
            continue
        t0 = time.time()
        out[ten] = f()
        print(f"== {ten} xong {time.time() - t0:.0f}s", flush=True)
        json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print("Đã ghi", OUT)


if __name__ == "__main__":
    main()
