import os
import time

from rag import llm

THU_MUC_PROMPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompts")
_P = {}


def prompt(ten, **gia_tri):
    if ten not in _P:
        _P[ten] = open(os.path.join(THU_MUC_PROMPT, ten + ".md"), encoding="utf-8").read()
    s = _P[ten]
    for k, v in gia_tri.items():
        s = s.replace("{{" + k + "}}", "" if v is None else str(v))
    return s


def goi_llm(nhan, he_thong, nguoi_dung, **kw):
    n = len(llm.THONG_KE)
    t0 = time.time()
    kq = llm.chat(he_thong, nguoi_dung, nhan=nhan, **kw)
    tk = llm.THONG_KE[n:]
    vao = sum(x["vao"] or 0 for x in tk)
    ra = sum(x["ra"] or 0 for x in tk)
    return kq, f"{nhan}: LLM {time.time() - t0:.1f}s, {vao} token vào, {ra} token ra" + (
        f", {len(tk)} lần gọi" if len(tk) > 1 else "")
