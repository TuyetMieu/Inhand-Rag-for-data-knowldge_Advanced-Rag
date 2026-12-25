import time

from rag import ngu_canh
from rag import tim_kiem as T
from rag.nodes.chung import goi_llm, prompt

TOI_DA_VONG_TIM = 2


def toi_da_vong_tim():
    from rag.cai_dat import lay
    return int(lay().get("toi_da_tim_lai", TOI_DA_VONG_TIM))


def _moi(state):
    return [d for d in state.get("ung_vien") or [] if d.get("lan_tim") == state.get("lan_tim")]


def rerank(state):
    moi = _moi(state)
    if not moi:
        return {"trace": ["rerank: không có đoạn nào (chỉ có kết quả CSDL) -> bỏ qua"]}
    t0 = time.time()
    nhom = {}
    for d in moi:
        nhom.setdefault(d["sq_id"], []).append(d)
    giu = []
    for sq_id, ds in nhom.items():
        g = T.rerank(ds[0]["cau_tim"], [dict(d) for d in ds])
        for d in g:
            d["giu_sau_rerank"] = True
        giu += g
    return {"ung_vien": giu, "trace": [f"rerank: {len(moi)} -> {len(giu)} đoạn ({len(nhom)} câu hỏi con) "
                                       f"{time.time() - t0:.1f}s"]}


def expand(state):
    giu = [d for d in _moi(state) if d.get("giu_sau_rerank")]
    if not giu:
        return {"trace": ["expand: không có đoạn -> bỏ qua"]}
    t0 = time.time()
    ds = T.mo_rong(giu)
    goc = {d["id"]: d for d in giu}
    for d in ds:
        if d.get("lien_ke_cua"):
            g = goc.get(d["lien_ke_cua"], {})
            d.update(sq_id=g.get("sq_id"), cau_tim=g.get("cau_tim"), lan_tim=g.get("lan_tim"))
    return {"docs": ds, "trace": [f"expand: {len(giu)} -> {len(ds)} đoạn (thêm {len(ds) - len(giu)} đoạn liền kề) "
                                  f"{time.time() - t0:.2f}s"]}


def ds_cau_con(state):
    return "\n".join(f"- {s['id']} [{s['tool']}]: {s['text']}" for s in state.get("tat_ca_cau_con") or [])


def grade(state):
    khoi, _ = ngu_canh.dung(state)
    try:
        kq, vet = goi_llm("grade", ngu_canh_he_thong(khoi),
                          prompt("grade", CAU_HOI=state["rewritten"], CAU_CON=ds_cau_con(state)),
                          json_out=True, max_tokens=1000)
    except Exception as e:
        return {"grade": "du", "missing": [], "trace": [f"grade: LLM lỗi ({type(e).__name__}) -> coi là đủ"]}
    thieu = [f"{x.get('id')}: {x.get('thieu')}" for x in kq.get("danh_gia") or []
             if isinstance(x, dict) and x.get("du") is False and x.get("thieu")]
    g = "thieu" if thieu else "du"
    return {"grade": g, "missing": thieu, "trace": [f"{vet} -> {g}" + (f": {thieu}" if thieu else "")]}


def ngu_canh_he_thong(khoi):
    return prompt("he_thong", NGUON=khoi)


def sau_grade(state):
    if state.get("grade") == "thieu" and (state.get("retrieval_loops") or 0) < toi_da_vong_tim():
        return "lap_tim"
    return "generate"


def lap_tim(state):
    n = (state.get("retrieval_loops") or 0) + 1
    return {"retrieval_loops": n, "trace": [f"grade -> thiếu, tìm lại lần {n}/{toi_da_vong_tim()}"]}
