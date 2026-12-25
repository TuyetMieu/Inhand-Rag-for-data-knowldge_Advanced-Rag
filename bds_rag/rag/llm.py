import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import LLM_BASE_URL, LLM_MODEL

_CL = None
THONG_KE = []


def _cl():
    global _CL
    if _CL is None:
        from openai import OpenAI
        _CL = OpenAI(base_url=LLM_BASE_URL.replace("//localhost", "//127.0.0.1"), api_key="khong-can", timeout=600)
    return _CL


def _doc_json(s):
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s.strip())
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        m = re.search(r"[\[{].*[\]}]", s, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def chat(he_thong, nguoi_dung, json_out=False, max_tokens=1024, temperature=0.1, nhan="llm"):
    msgs = [{"role": "system", "content": he_thong}, {"role": "user", "content": nguoi_dung}]
    kw = {"response_format": {"type": "json_object"}} if json_out else {}
    for lan in range(2):
        t0 = time.time()
        r = _cl().chat.completions.create(model=LLM_MODEL, messages=msgs, max_tokens=max_tokens,
                                          temperature=temperature, **kw)
        s = r.choices[0].message.content or ""
        u = r.usage
        THONG_KE.append({"nhan": nhan, "giay": round(time.time() - t0, 2),
                         "vao": getattr(u, "prompt_tokens", None), "ra": getattr(u, "completion_tokens", None)})
        if not json_out:
            return s.strip()
        try:
            return _doc_json(s)
        except (json.JSONDecodeError, ValueError):
            if lan:
                raise
            msgs.append({"role": "assistant", "content": s})
            msgs.append({"role": "user", "content": "Trả lại đúng một đối tượng JSON hợp lệ, không thêm chữ nào khác."})
