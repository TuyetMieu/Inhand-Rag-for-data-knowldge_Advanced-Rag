import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pandas as pd

from rag import llm, ngu_canh
from rag import tim_kiem as T

KQ = os.path.join(ROOT, "eval", "ket_qua")
CAU_HINH = "ABCDEFG"
DO_THI = {"E": "thang", "F": "grade", "G": "day_du"}
RE_KH = re.compile(r"\bKH\d{3}\b")
GIU_DOC = ("collection", "ma_kh", "ds_ma_kh", "ten_giay", "van_ban_id", "dieu", "so_hieu", "stt", "lien_ke_cua")
TOP_LUU = 10


def doc_cau_hoi():
    df = pd.read_excel(os.path.join(ROOT, "eval", "questions.xlsx"), dtype=str).fillna("")
    for c in ("chua_biet", "can_hoi_lai", "da_dung_chinh"):
        df[c] = df[c].str.lower().isin(["true", "1"])
    return df.to_dict("records")


def _tim_AD(ch, cau):
    if ch == "A":
        from eval.naive import tim
        return tim(cau, 5)
    ma = RE_KH.findall(cau)
    loc = {"ma_kh": ma} if ma else {}
    if ch == "B":
        ds = T.tim("hoso", cau, chi_dense=True, top=8, **loc) + T.tim("luat", cau, chi_dense=True, top=8)
        return sorted(ds, key=lambda d: -d["diem_rrf"])[:8]
    ds = T.tim("hoso", cau, **loc) + T.tim("luat", cau)
    if ch == "C":
        return sorted(ds, key=lambda d: -d["diem_rrf"])[:8]
    return T.mo_rong(T.rerank(cau, sorted(ds, key=lambda d: -d["diem_rrf"])))


def _chay_AD(ch, cau):
    from config import NGAY_CHOT_DU_LIEU
    from rag.nodes.b4_sinh import finalize, generate
    docs = _tim_AD(ch, cau)
    st = {"question": cau, "rewritten": cau, "docs": docs, "db_results": [], "tat_ca_cau_con": [],
          "ngay_tham_chieu": NGAY_CHOT_DU_LIEU, "che_do": "thang", "check": {}}
    st.update(generate(st))
    st.update(finalize(st))
    return st


_APP = {}


def _chay_EG(ch, cau, phien):
    from rag.graph import dung_do_thi, hoi
    if ch not in _APP:
        _APP[ch] = dung_do_thi(DO_THI[ch])
    return hoi(_APP[ch], cau, thread_id=f"{ch}_{phien}", che_do=DO_THI[ch])


def _gon_doc(d):
    return {**{k: d.get(k) for k in GIU_DOC}, "id": d.get("id"), "text": d.get("text", "")}


def llm_song(cho=600):
    import subprocess
    import urllib.request
    from config import LLM_BASE_URL

    def _ok():
        try:
            u = LLM_BASE_URL.split("/v1")[0].rstrip("/") + "/health"
            return urllib.request.urlopen(u, timeout=5).status == 200
        except Exception:
            return False
    if _ok():
        return True
    print("!! LLM không trả lời -> bật lại llama-server (cấu hình E)", flush=True)
    subprocess.run([sys.executable, "-X", "utf8", "-m", "tools.chay_llm"], cwd=ROOT, timeout=cho)
    return _ok()


def hong(r):
    return bool(r.get("loi")) or (r.get("answer") or "").startswith("[Không sinh được câu trả lời")


def chay_mot(ch, q):
    for _ in range(3):
        r = _chay_mot(ch, q)
        if not hong(r):
            return r
        if not llm_song():
            break
    return r


def _chay_mot(ch, q):
    n = len(llm.THONG_KE)
    t0 = time.time()
    try:
        st = _chay_AD(ch, q["cau_hoi"]) if ch in "ABCD" else _chay_EG(ch, q["cau_hoi"], q["phien"])
        loi = None
    except Exception as e:
        st, loi = {}, f"{type(e).__name__}: {e}"
    giay = time.time() - t0
    tk = llm.THONG_KE[n:]
    docs = ngu_canh.xep_doan(st.get("docs") or []) if ch not in "ABC" else (st.get("docs") or [])
    khoi, bang = ngu_canh.dung(st) if st else ("", {})
    trich = []
    for c in st.get("citations") or []:
        b = bang.get(c.get("ma"), {})
        if b.get("loai") == "db":
            trich.append({"ma": c["ma"], "loai": "db", "ham": b.get("ham"), "args": b.get("args")})
        elif "doan" in b:
            trich.append({"ma": c["ma"], "loai": b["loai"], **_gon_doc(b["doan"])})
    return {"id": q["id"], "cau_hinh": ch, "phien": q["phien"], "cau_hoi": q["cau_hoi"],
            "answer": st.get("answer") or "", "final": st.get("final") or "", "clarify": st.get("clarify"),
            "trich": trich, "docs": [_gon_doc(d) for d in docs[:TOP_LUU]],
            "so_doan": len(docs), "db": [{"ham": r.get("ham"), "args": r.get("args")} for r in st.get("db_results") or []],
            "khoi": khoi, "check": st.get("check"), "retrieval_loops": st.get("retrieval_loops") or 0,
            "answer_loops": st.get("answer_loops") or 0, "giay": round(giay, 1), "so_lan_llm": len(tk),
            "token_vao": sum(x["vao"] or 0 for x in tk), "token_ra": sum(x["ra"] or 0 for x in tk), "loi": loi}


def doc_kq(ch):
    p = os.path.join(KQ, ch + ".jsonl")
    return {json.loads(x)["id"]: json.loads(x) for x in open(p, encoding="utf-8")} if os.path.exists(p) else {}


def chay_cau_hinh(ch, cau):
    os.makedirs(KQ, exist_ok=True)
    co = doc_kq(ch)
    phien = {}
    for q in cau:
        phien.setdefault(q["phien"], []).append(q)
    t0 = time.time()
    for ten, qs in phien.items():
        if all(q["id"] in co and not hong(co[q["id"]]) for q in qs):
            continue
        for q in qs:
            co[q["id"]] = r = chay_mot(ch, q)
            print(f"[{ch}] {q['id']} {r['giay']:.0f}s {r['so_lan_llm']} LLM"
                  + (f" LỖI {r['loi']}" if r["loi"] else ""), flush=True)
        with open(os.path.join(KQ, ch + ".jsonl"), "w", encoding="utf-8") as f:
            for q in cau:
                if q["id"] in co:
                    f.write(json.dumps(co[q["id"]], ensure_ascii=False) + "\n")
    print(f"== {ch} xong: {len(co)}/{len(cau)} câu, {time.time() - t0:.0f}s", flush=True)


def main():
    ds = [x for x in sys.argv[1:] if x in CAU_HINH] or list(CAU_HINH)
    if "--naive" in sys.argv:
        from eval.naive import nap
        print(nap(), flush=True)
    cau = doc_cau_hoi()
    for ch in ds:
        chay_cau_hinh(ch, cau)


if __name__ == "__main__":
    main()
