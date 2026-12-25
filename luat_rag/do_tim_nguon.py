import json
import re
import statistics
import sys
import time

from luat_rag import tro_ly
from luat_rag.kho import NGUON, THU_MUC

NGAY = "2026-12-24"
KET_QUA = THU_MUC / "ket_qua"
BO_DAU = re.compile(r"^(?:Ngày [\d/]+, )?(?:theo|đối chiếu|trong)\b.*?\d{4}/(?:QH\d+|NĐ-CP),?\s*(?:tìm (?:cả )?(?:điều|quy định)(?: nói)? về\s*)?", re.I)
CAU_HINH = {"BM25": ("vec_de", True, False, False), "vector repo": ("vec_goc", False, True, False), "vector có tiêu đề": ("vec_de", False, True, False),
            "lai, vector repo": ("vec_goc", True, True, False), "lai, có tiêu đề": ("vec_de", True, True, False),
            "BM25 + Jina": ("vec_de", True, False, True), "lai, vector repo + Jina": ("vec_goc", True, True, True), "lai, có tiêu đề + Jina": ("vec_de", True, True, True)}


def doc(p):
    return [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]


def khoa(k, i):
    x = k.doan[i]
    return x["id"] if x["loai"] == "phu_luc" else (x["vb"], x["dieu"], x["khoan"])


def trung(k, i, can):
    a = khoa(k, i)
    if isinstance(can, str) or isinstance(a, str):
        return a == can
    return a[:2] == can[:2] and (can[2] in (None, "*", a[2]) or a[2] is None and k.doan[i]["loai"] == "dieu")


def tron(k, j, chu):
    return khoa_chu(k.doan[j]["chu"].split("\n", 1)[-1] if k.doan[j]["loai"] == "dieu" else k.doan[j]["chu"]) in khoa_chu(chu)


def khoa_chu(s):
    return re.sub(r"\W", "", s)


def cham_hang(k, xep, nhom):
    co = [any(trung(k, i, c) for i in xep[:5] for c in n) for n in nhom]
    dieu = any(trung(k, i, c if isinstance(c, str) else (*c[:2], "*")) for i in xep[:5] for n in nhom for c in n)
    h = next((r for r, i in enumerate(xep, 1) if any(trung(k, i, c) for n in nhom for c in n)), 0)
    return any(co), all(co), dieu, 1 / h if h else 0


def bo_cau(k):
    g = lambda ds: [[khoa(k, k.vi_tri[c]) for c in n] for n in ds]
    a = [(r["question_id"], BO_DAU.sub("", r["question"]), g(r["gold_evidence_groups"])) for r in doc(NGUON / "legal_benchmark_50.jsonl") if r["expected_status"] == "answerable"]
    b = []
    for r in doc(NGUON / "gold_questions_reviewed.jsonl"):
        q = BO_DAU.sub("", r["question"])
        if r["gold_evidence_groups"] and not re.search(r"\b[Đđ]iều \d|\b[Kk]hoản \d", q):
            b.append((r["question_id"], q, g(r["gold_evidence_groups"])))
    t = [(r["ma"], r["tin"], [[tuple(c.split("|")) for c in n] for n in r["can"]]) for r in json.loads((THU_MUC / "bo_thu.json").read_text(encoding="utf-8"))["cau"] if r["can"] and "phieu" not in r]
    return {"40 câu bỏ số Điều": a, "câu tự nhiên của repo": b, "tình huống tự viết": t}


def do_viet_lai():
    k, bo = tro_ly.kho(), bo_cau(tro_ly.kho())
    d, vl = json.loads((THU_MUC / "bo_thu.json").read_text(encoding="utf-8")), json.loads((KET_QUA / "viet_lai.json").read_text(encoding="utf-8"))
    for ten in ("kin", "kin2"):
        bo[ten] = [(r["ma"], r["tin"], [[tuple(c.split("|")) for c in n] for n in r["can"]]) for r in d[ten]]
    ra = {}
    for tb, ds in bo.items():
        for co in (False, True):
            if co and not all(m in vl for m, *_ in ds):
                continue
            sai = []
            for ma, q, can in ds:
                c = tro_ly.tim_can_cu(q, NGAY, None, (lambda _, m=ma: vl[m]) if co else None)
                if not all(any(trung(k, j, x) for n in c["nguon"] for j in n["js"] for x in nhom) for nhom in can):
                    sai.append(ma)
            ra.setdefault(tb, {})["có đổi lời" if co else "không đổi lời"] = {"so_cau": len(ds), "du_nhom": len(ds) - len(sai), "thieu": sai}
            print(f"{tb:24} {'có' if co else 'không'} đổi lời: đủ {len(ds) - len(sai)}/{len(ds)}  thiếu {sai}", flush=True)
    (KET_QUA / "doi_loi.json").write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding="utf-8")


def main(chi_c=False):
    KET_QUA.mkdir(exist_ok=True)
    print("nạp:", tro_ly.nap_san())
    k = tro_ly.kho()
    ra = {"ngay": NGAY, "so_sanh": {}, "50_cau": {}}
    dem, cham, tg = {}, [], []
    for r in doc(NGUON / "legal_benchmark_50.jsonl"):
        t = time.time()
        c = tro_ly.tim_can_cu(r["question"], NGAY)
        tg.append(time.time() - t)
        can = [[khoa(k, k.vi_tri[x]) for x in n] for n in r["gold_evidence_groups"]]
        js = [j for n in c["nguon"] for j in n["js"]]
        if can:
            dat = all(any(trung(k, j, x) for j in js for x in n) for n in can) and c["trang_thai"] == "ok"
        else:
            dat = c["trang_thai"] == "thieu_thong_tin"
        d = dem.setdefault(r["category"], [0, 0])
        d[0] += dat
        d[1] += 1
        if not dat:
            cham.append([r["question_id"], c["trang_thai"], c["loi"]])
    ra["50_cau"] = {"theo_nhom": dem, "dat": sum(d[0] for d in dem.values()), "sai": cham, "giay_trung_vi": round(statistics.median(tg), 3)}
    print("50 câu:", ra["50_cau"])
    bo, loc = bo_cau(k), k.con_hieu_luc(NGAY)
    for ten, (vec, bm, nghia, jina) in ({} if chi_c else CAU_HINH).items():
        k.nap_vec(vec)
        for tb, ds in bo.items():
            d, t = [], time.time()
            for ma, q, can in ds:
                d.append(cham_hang(k, k.tim(q, loc, bm=bm, nghia=nghia, jina=jina, top=20), can))
            n = len(ds)
            r = {"so_cau": n, "dung_khoan_5": sum(x[0] for x in d), "du_nhom_5": sum(x[1] for x in d), "dung_dieu_5": sum(x[2] for x in d),
                 "mrr": round(sum(x[3] for x in d) / n, 3), "ms_moi_cau": round((time.time() - t) / n * 1000), "truot": [ds[i][0] for i, x in enumerate(d) if not x[1]]}
            ra["so_sanh"].setdefault(tb, {})[ten] = r
            print(f"{tb:26} {ten:26} khoản@5 {r['dung_khoan_5']}/{n}  đủ nhóm@5 {r['du_nhom_5']}/{n}  Điều@5 {r['dung_dieu_5']}/{n}  MRR {r['mrr']}  {r['ms_moi_cau']} ms")
    tinh_huong = {r["ma"]: r for r in json.loads((THU_MUC / "bo_thu.json").read_text(encoding="utf-8"))["cau"]}
    bo["tình huống tự viết"] = [(m, r["tin"], [[tuple(c.split("|")) for c in n] for n in r["can"]]) for m, r in tinh_huong.items() if r["can"]]
    kin = json.loads((THU_MUC / "bo_thu.json").read_text(encoding="utf-8"))["kin"]
    bo["câu kín K"] = [(r["ma"], r["tin"], [[tuple(c.split("|")) for c in n] for n in r["can"]]) for r in kin]
    goc = dict(tro_ly.CAU_HINH)
    for ten in ("lai, vector repo", "lai, có tiêu đề", "BM25 + Jina", "lai, vector repo + Jina", "lai, có tiêu đề + Jina"):
        vec, bm, nghia, jina = CAU_HINH[ten]
        k.nap_vec(vec)
        tro_ly.CAU_HINH.update(bm=bm, nghia=nghia, jina=jina)
        for tb, ds in bo.items():
            sai, cat, chu, t = [], [], [], time.time()
            for ma, q, can in ds:
                c = tro_ly.tim_can_cu(q, NGAY, tinh_huong.get(ma, {}).get("phieu"))
                js = [j for n in c["nguon"] for j in n["js"]]
                chu.append(sum(len(n["chu"]) for n in c["nguon"]))
                if not all(any(trung(k, j, x) for j in js for x in n) for n in can):
                    sai.append(ma)
                elif not all(any(trung(k, j, x) and tron(k, j, nn["chu"]) for nn in c["nguon"] for j in nn["js"] for x in n) for n in can):
                    cat.append(ma)
            r = {"so_cau": len(ds), "du_nhom": len(ds) - len(sai), "thieu": sai, "bi_cat_bot": cat, "ky_tu_trung_vi": statistics.median(chu), "ms_moi_cau": round((time.time() - t) / len(ds) * 1000)}
            ra.setdefault("nguon_dua_model", {}).setdefault(tb, {})[ten] = r
            print(f"nguồn đưa model  {tb:24} {ten:26} đủ {r['du_nhom']}/{r['so_cau']}  {r['ky_tu_trung_vi']:.0f} ký tự  {r['ms_moi_cau']} ms  thiếu {[x[-3:] for x in sai]}  có nhưng bị cắt bớt {[x[-3:] for x in cat]}", flush=True)
    tro_ly.CAU_HINH.update(goc)
    k.nap_vec("vec_goc")
    if chi_c and (KET_QUA / "tim_nguon.json").exists():
        ra["so_sanh"] = json.loads((KET_QUA / "tim_nguon.json").read_text(encoding="utf-8"))["so_sanh"]
    (KET_QUA / "tim_nguon.json").write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    do_viet_lai() if "--doi_loi" in sys.argv else main("--chi_c" in sys.argv)
