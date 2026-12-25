import json
import re

from luat_rag.kho import NGUON, THU_MUC, kd


def bo_cau():
    d = json.loads((THU_MUC / "bo_thu.json").read_text(encoding="utf-8"))
    ra = [{"ma": c["ma"], "tin": c["tin"], "phieu": c.get("phieu") or {}, "can": c["can"], "phai_co": c["phai_co"], "cam": c["cam"],
           "mong": "khong_co" if c.get("khong_tra_loi") else "ok"} for c in d["cau"]]
    f = THU_MUC / "bo_ca_kho.json"
    ra += [{**c, "phieu": {}, "mong": "ok"} for c in json.loads(f.read_text(encoding="utf-8"))["cau"]] if f.exists() else []
    vb = {v["so_hieu"]: v["id"] for v in json.loads((THU_MUC / "du_lieu/danh_muc.json").read_text(encoding="utf-8"))["van_ban"].values()}
    for r in map(json.loads, open(NGUON / "legal_benchmark_50.jsonl", encoding="utf-8")):
        dan = {c["chunk_id"]: f"{vb[c['document_number']]}|{c['article']}|{c['clause']}" for c in r["gold_citations"]}
        ra.append({"ma": "B" + r["question_id"][-3:], "tin": r["question"], "phieu": {}, "can": [[dan[c] for c in n] for n in r["gold_evidence_groups"]],
                   "phai_co": [[kd(p)] for p in r.get("required_phrases") or []], "cam": [],
                   "mong": "thieu_thong_tin" if r["expected_status"] == "needs_clarification" else "ok"})
    return ra


def _khop(can, x, vb):
    v, d, k = can.split("|")
    return vb.get(x["so_hieu"]) == v and d in ("*", str(x["dieu"])) and (k == "*" or x["khoan"] == k)


def cham(r, cau, vb):
    than = r["tra_loi"].split("\n\nCăn cứ:")[0].split("\n\nLưu ý:")[0]
    than = re.sub(r"(?m)^ *Trích \[L\d+\]: .*$", "", than)
    than = re.sub(r"(?m)^\d+\. .*\?$", "", than)
    s = re.sub(r"\s+", " ", kd(than))
    luat = r["phieu"].get("luat") or []
    d = {"trang_thai": r["trang_thai"] == cau["mong"],
         "can_cu": sum(any(_khop(c, x, vb) for c in n for x in luat) for n in cau["can"]), "can_cu_tong": len(cau["can"]),
         "y": sum(any(kd(p) in s for p in n) for n in cau["phai_co"]), "y_tong": len(cau["phai_co"]),
         "cam": [p for p in cau["cam"] if re.search(p, s)], "bo": len(r["them"].get("bo") or [])}
    d["dat"] = d["trang_thai"] and d["can_cu"] == d["can_cu_tong"] and d["y"] == d["y_tong"] and not d["cam"]
    return d
