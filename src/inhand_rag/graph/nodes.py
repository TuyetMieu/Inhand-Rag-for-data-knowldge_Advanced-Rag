"""Các node của đồ thị trả lời (xem graph.py để biết thứ tự).

① understand  LLM phân loại nguồn (hoso / luat / ca_hai / ngoai_pham_vi), viết câu hỏi độc lập
               và truy vấn pháp lý riêng cho collection luat.
② retrieve    hybrid (vector + BM25, RRF) trên Qdrant, lọc theo mã hồ sơ; câu hỏi nêu thẳng
               "Điều N Luật X" thì lấy đúng Điều đó (citation.lookup) và ghim lên đầu.
③ rerank      jina-reranker-v3.5 trên GPU, giữ 6 (hoặc 4 mỗi nguồn khi hỏi cả hai).
④ expand      đổi chunk con thành chunk cha, gắn mã trích dẫn, cắt theo ngân sách ký tự.
⑤ answer      LLM trả lời, mỗi ý kèm [mã nguồn]; tài liệu không đủ thì trả câu "Không đủ căn cứ…".
⑥ grade       (cạnh điều kiện sau answer) không đủ căn cứ thì rewrite truy vấn, tìm lại (tối đa 1 lần),
               vẫn không đủ thì từ chối. Bản đầu chấm bằng một lượt LLM riêng trước answer, tốn 3,7 s mỗi
               câu (đọc lại toàn bộ tài liệu), nên gộp vào answer.
⑦ verify      code kiểm từng dòng: mã nguồn không có trong tài liệu, hoặc nêu "Điều N" mà trích Điều khác,
               thì bỏ dòng đó; dòng cuối bị cắt do hết token cũng bỏ.
"""
from __future__ import annotations

import json
import os
import re
import time
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from typing import TypedDict

from inhand_rag import llm
from inhand_rag.graph import prompts as P
from inhand_rag.retrieve import citation, parent
from inhand_rag.retrieve.hybrid import INSTRUCT, search
from inhand_rag.retrieve.rerank import CANDIDATES

ROOT = Path(__file__).resolve().parents[3]
EMBED_MODEL = os.environ.get("EMBED_MODEL", "microsoft/harrier-oss-v1-0.6b")
MA_HO_SO = os.environ.get("MA_HO_SO", "KH002")  # hồ sơ mặc định khi câu hỏi không nêu mã
TOP_N = 6  # số chunk giữ sau rerank khi hỏi một nguồn
TOP_N_EACH = 4  # mỗi nguồn khi hỏi cả hai
# Granite chạy với num_ctx 6144 (llm.LLM_NUM_CTX). Đo 12/11/2026: tiếng Việt khoảng 2 ký tự/token
# (14.000 ký tự đã thành 8.323 token). 9.000 ký tự ~4.500 token, chừa ~1.600 cho prompt và câu trả lời.
MAX_CONTEXT_CHARS = int(os.environ.get("MAX_CONTEXT_CHARS", "9000"))
# Mặc định TẮT rerank khi trả lời. Đo 12/11/2026 (15 câu, Granite trọn GPU): reranker trên CPU thêm 8,9 s
# mỗi câu (trung vị 22,9 s so với 14,7 s) mà số câu trích đúng nguồn vàng như nhau (7/15). GPU 8 GB không
# đủ chỗ cho reranker cạnh Granite. Bật lại: RERANK=on (CPU) hoặc thêm RERANK_DEVICE=cuda trên GPU lớn hơn.
USE_RERANK = os.environ.get("RERANK", "off") == "on"
ANSWER_MAX_TOKENS = 350  # Granite sinh ~47 token/s trên RTX 5070 Laptop: 350 token ~7,5 s
# Từ thường ngày -> từ trong văn bản luật, áp vào truy vấn luật (LLM đôi khi vẫn giữ từ thường ngày).
LEGAL_TERMS = {
    "sổ hồng": "giấy chứng nhận quyền sử dụng đất, quyền sở hữu nhà ở",
    "sổ đỏ": "giấy chứng nhận quyền sử dụng đất",
    "nhà đang xây": "nhà ở hình thành trong tương lai",
}
RE_HOI_MAU = re.compile(r"\b(mẫu|phụ lục)\b", re.I)
MAX_REWRITES = 1
# App gán hàm nhận từng mẩu chữ của bước answer để hiện bản nháp trong lúc sinh (app chỉ hỏi một câu một lúc).
ON_TOKEN = None
SOURCES = {"hoso": ("hoso",), "luat": ("luat",), "ca_hai": ("hoso", "luat")}
RE_MA_HO_SO = re.compile(r"\bKH\d{3,}\b")


class State(TypedDict, total=False):
    question: str
    history: list[dict]  # các lượt trước: {"role": "user" | "assistant", "content": str}
    nguon: str
    cau_hoi: str
    ma_ho_so: str
    ma_mac_dinh: str  # hồ sơ đang chọn trong app, dùng khi câu hỏi không nêu mã
    queries: dict[str, str]  # truy vấn theo collection
    hits: dict[str, list[dict]]
    pinned: list[dict]
    ranked: dict[str, list[dict]]
    contexts: list[dict]
    rewrites: int
    raw_answer: str
    truncated: bool  # câu trả lời bị cắt vì hết max_tokens
    rule_results: list[dict]  # kết quả quy tắc đưa vào ngữ cảnh (rules/legal_checks.py)
    answer: str
    citations: list[dict]
    removed: list[str]
    timing: dict[str, float]


@lru_cache(maxsize=1)
def resources() -> SimpleNamespace:
    """Nạp model một lần. Nạp Granite vào VRAM TRƯỚC: Ollama chia lớp GPU/CPU theo VRAM trống lúc nạp,
    nạp sau model khác thì Granite bị đẩy một phần sang CPU. Embedding và reranker mặc định chạy CPU."""
    os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "huggingface"))
    os.environ.setdefault("HF_HUB_OFFLINE", "1")  # model đã tải sẵn, không gọi mạng
    llm_info = llm.warm_up()
    import torch
    from sentence_transformers import SentenceTransformer

    from inhand_rag.index.qdrant_store import client
    from inhand_rag.retrieve.rerank import Reranker

    emb = SentenceTransformer(EMBED_MODEL, device=os.environ.get("EMBED_DEVICE", "cpu"),
                              model_kwargs={"torch_dtype": torch.float32})
    return SimpleNamespace(emb=emb, cl=client(), rr=Reranker() if USE_RERANK else None, llm_info=llm_info)


def timed(name: str):
    """Cộng thời gian chạy node (ms) vào state["timing"]; node chạy lại (sau rewrite) thì cộng dồn."""
    def deco(fn):
        def run(state: State) -> dict:
            t = time.perf_counter()
            out = fn(state) or {}
            timing = dict(state.get("timing") or {})
            timing[name] = timing.get(name, 0.0) + 1000 * (time.perf_counter() - t)
            return {**out, "timing": timing}
        run.__name__ = fn.__name__
        return run
    return deco


def _json(text: str) -> dict:
    try:
        d = json.loads(text)
        return d if isinstance(d, dict) else {}
    except json.JSONDecodeError:
        return {}


def _ask_json(user: str, schema: dict, max_tokens: int = 300) -> dict:
    r = llm.chat([{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": user}],
                 fmt=schema, max_tokens=max_tokens)
    return _json(r.text)


# ① ------------------------------------------------------------------------------------------------
@timed("understand")
def understand(state: State) -> dict:
    q = state["question"].strip()
    hist = "\n".join("%s: %s" % ("Nhân viên" if m["role"] == "user" else "Trợ lý", m["content"][:500])
                     for m in (state.get("history") or [])[-4:])
    user = P.UNDERSTAND + ("\nHỘI THOẠI TRƯỚC:\n%s\n" % hist if hist else "") + "\nCÂU HỎI MỚI: " + q
    d = _ask_json(user, P.UNDERSTAND_SCHEMA)
    nguon = d.get("nguon") if d.get("nguon") in ("hoso", "luat", "ca_hai", "ngoai_pham_vi") else "ca_hai"
    cau_hoi = (d.get("cau_hoi_doc_lap") or "").strip() or q
    if citation.parse_citation(q) and nguon in ("hoso", "ngoai_pham_vi"):
        nguon = "ca_hai" if nguon == "hoso" else "luat"  # nêu thẳng Điều/Luật thì chắc chắn cần luật
    m = RE_MA_HO_SO.search(cau_hoi) or RE_MA_HO_SO.search(q)
    queries = {}
    if nguon in ("hoso", "ca_hai"):
        queries["hoso"] = cau_hoi
    if nguon in ("luat", "ca_hai"):
        ql = (d.get("truy_van_luat") or "").strip() or cau_hoi
        for word, term in LEGAL_TERMS.items():
            ql = re.sub(word, term, ql, flags=re.I)
        queries["luat"] = ql
    return {"nguon": nguon, "cau_hoi": cau_hoi, "ma_ho_so": m.group(0) if m else (state.get("ma_mac_dinh") or MA_HO_SO),
            "queries": queries, "rewrites": state.get("rewrites", 0)}


# ② ------------------------------------------------------------------------------------------------
@timed("retrieve")
def retrieve(state: State) -> dict:
    r = resources()
    srcs = list(state["queries"])
    # Embed mọi truy vấn trong một lượt (CPU): hai lượt riêng tốn ~3,5 s mỗi câu hỏi hai nguồn.
    vecs = r.emb.encode([INSTRUCT[s] + state["queries"][s] for s in srcs], normalize_embeddings=True)
    hits = {}
    for src, vec in zip(srcs, vecs):
        q = state["queries"][src]
        flt = {"ma_ho_so": state["ma_ho_so"]} if src == "hoso" else None
        found = search(r.cl, r.emb, src, q, k=CANDIDATES + 10, flt=flt, dense=vec.tolist())
        if src == "luat" and not RE_HOI_MAU.search(state["question"]):
            # Phụ lục nghị định là mẫu hợp đồng, câu chữ giống hồ sơ nên lấn át điều luật: bỏ trừ khi hỏi về mẫu.
            found = [h for h in found if h.get("dieu") is not None]
        hits[src] = found[:CANDIDATES]
    pinned = citation.lookup(state["question"]) if "luat" in hits else []
    return {"hits": hits, "pinned": pinned}


# ③ ------------------------------------------------------------------------------------------------
@timed("rerank")
def rerank(state: State) -> dict:
    r = resources()
    top = TOP_N if len(state["hits"]) == 1 else TOP_N_EACH
    ranked = {}
    for src, hits in state["hits"].items():
        out = r.rr.rerank(state["queries"][src], hits, top_n=top) if r.rr else hits[:top]
        if src == "luat" and state.get("pinned"):
            pin_ids = {p["id"] for p in state["pinned"]}
            out = (state["pinned"] + [h for h in out if h["id"] not in pin_ids])[:max(top, len(state["pinned"]))]
        ranked[src] = out
    return {"ranked": ranked}


# ④ ------------------------------------------------------------------------------------------------
RE_LUAT_KEY = re.compile(r"^(.+?-(?:D\d+|PL))(?=-|#|$)")
RE_HOSO_KEY = re.compile(r"^([A-Z]+\d+-[A-Z]+\d*-\d+)")


def cite_key(src: str, item: dict) -> str:
    """Mã trích dẫn: hồ sơ theo mã tài liệu (KH002-G1-011), luật theo Điều (LKDBDS-2023-D25)."""
    if src == "hoso":
        return item.get("doc_id") or item["id"]
    m = RE_LUAT_KEY.match(item["id"])
    return m.group(1) if m else item["id"].split("#")[0]


def cite_label(src: str, item: dict) -> str:
    if src == "hoso":
        return "%s – %s" % (item.get("doc_id", ""), item.get("title", ""))
    vb = "%s %s" % (item.get("ten_van_ban", ""), item.get("so_hieu", ""))
    if item.get("dieu") is None:
        return "%s, Phụ lục" % vb
    return "%s, Điều %s. %s" % (vb, item["dieu"], item.get("tieu_de_dieu", ""))


@timed("expand")
def expand(state: State) -> dict:
    ranked = state["ranked"]
    budget = MAX_CONTEXT_CHARS // max(1, len(ranked))
    contexts = []
    for src, hits in ranked.items():
        left = budget
        for it in parent.expand(src, hits):
            if left < 400:
                break
            text = it["text"][:left]
            left -= len(text)
            extra = " (hiệu lực từ %s)" % it["ngay_hieu_luc"] if src == "luat" and it.get("ngay_hieu_luc") else ""
            contexts.append({"src": src, "key": cite_key(src, it), "label": cite_label(src, it) + extra,
                             "vi_tri": it.get("vi_tri", ""), "text": text, "cat_bot": len(text) < len(it["text"]),
                             "child_ids": it.get("child_ids", [])})
    return {"contexts": contexts}


# ④b ------------------------------------------------------------------------------------------------
@timed("legal_checks")
def legal_checks(state: State) -> dict:
    """Quy tắc liên quan câu hỏi (rules/legal_checks.py, code tính) đưa lên đầu ngữ cảnh, kèm khoản luật làm
    căn cứ nếu truy hồi chưa lấy được Điều đó. LLM chép kết luận và số liệu, không tự tính."""
    from inhand_rag.rules import legal_checks as LC

    try:
        results = LC.select(LC.run(state["ma_ho_so"]), state["question"] + " " + state.get("cau_hoi", ""))
    except FileNotFoundError:  # hồ sơ chưa có manifest/SQLite
        return {"rule_results": []}
    contexts = list(state["contexts"])
    front, have = [], set()
    for r in results:
        front.append({"src": "quy_tac", "key": r.key, "label": "Kết quả kiểm tra %s (code tính): %s" % (r.id, r.ten),
                      "vi_tri": "", "text": r.to_text(), "cat_bot": False, "child_ids": []})
        for c in r.can_cu:
            if not c["key"] or c["key"] in have:
                continue
            have.add(c["key"])
            found = next((x for x in contexts if x["key"] == c["key"]), None)
            if found:  # truy hồi đã lấy Điều này: đưa lên đầu để không bị cắt khi giữ ngân sách
                contexts.remove(found)
                front.append(found)
            else:
                front.append({"src": "luat", "key": c["key"], "label": c["label"], "vi_tri": "",
                              "text": _khoan_text(c["key"], c["label"]) or c.get("trich", ""),
                              "cat_bot": False, "child_ids": []})
    contexts = front + contexts
    while len(contexts) > len(front) and sum(len(c["text"]) for c in contexts) > MAX_CONTEXT_CHARS:
        contexts.pop()  # bỏ đoạn truy hồi xếp cuối để giữ ngân sách
    return {"contexts": contexts, "rule_results": [r.to_dict() for r in results]}


def _khoan_text(key: str, label: str) -> str:
    """Văn bản đúng khoản ghi trong nhãn căn cứ ("... Điều 25 khoản 1"), không thì cả Điều (cắt 2.500 ký tự)."""
    vb, dieu = key.rsplit("-D", 1)
    m = re.search(r"khoản (\d+)", label)
    try:
        dieu_tab, chunks = citation._load(str(ROOT / "data" / "luat"))
    except FileNotFoundError:
        return ""
    if m:
        parts = chunks.get((vb, int(dieu), int(m.group(1))), [])
        if parts:
            return "\n".join(p["text"] for p in parts)
    d = dieu_tab.get(key)
    return d["text"][:2500] if d else ""


def context_block(contexts: list[dict]) -> str:
    return "\n\n".join("[%s] %s\n%s" % (c["key"], c["label"], c["text"]) for c in contexts)


# ⑥ grade: cạnh điều kiện sau answer ----------------------------------------------------------------
def grade(state: State) -> str:
    if P.NOT_ENOUGH.rstrip(".") not in state.get("raw_answer", "") or state.get("rule_results"):
        return "verify"  # có kết quả quy tắc do code tính thì vẫn trả lời bằng kết quả đó
    return "rewrite" if state.get("rewrites", 0) < MAX_REWRITES else "refuse"


@timed("rewrite")
def rewrite(state: State) -> dict:
    qs = state["queries"]
    d = _ask_json(P.REWRITE.format(question=state["cau_hoi"], q_hoso=qs.get("hoso", ""), q_luat=qs.get("luat", ""),
                                   tim_thay=", ".join(c["label"] for c in state.get("contexts", [])) or "không có"),
                  P.REWRITE_SCHEMA)
    new = {}
    for src, key in (("hoso", "truy_van_hoso"), ("luat", "truy_van_luat")):
        if src in qs:
            new[src] = (d.get(key) or "").strip() or qs[src]
    return {"queries": new, "rewrites": state.get("rewrites", 0) + 1}


# ⑥ ------------------------------------------------------------------------------------------------
@timed("answer")
def answer(state: State) -> dict:
    contexts = state["contexts"]
    if not contexts:
        return {"raw_answer": P.NOT_ENOUGH, "truncated": False}
    while True:
        user = "TÀI LIỆU:\n%s\n\n%s" % (context_block(contexts), P.ANSWER.format(question=state["cau_hoi"]))
        try:
            r = llm.chat([{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": user}],
                         max_tokens=ANSWER_MAX_TOKENS, on_token=ON_TOKEN)
            return {"raw_answer": r.text, "truncated": r.done_reason == "length", "contexts": contexts}
        except llm.LLMError as e:
            if "context size" not in str(e) or len(contexts) <= 1:
                raise
            contexts = contexts[:-1]  # vẫn quá dài: bỏ đoạn xếp hạng thấp nhất rồi thử lại


def refuse(state: State) -> dict:
    return {"answer": P.NOT_ENOUGH, "citations": [], "removed": []}


def out_of_scope(state: State) -> dict:
    return {"answer": P.OUT_OF_SCOPE, "citations": [], "removed": []}


# ⑦ ------------------------------------------------------------------------------------------------
RE_CITE = re.compile(r"\[([^\[\]]+)\]")
RE_DIEU_NAMED = re.compile(r"Điều\s+(\d+)")
RE_DOC_KEY = re.compile(r"\b[A-Z]{2}\d{3}-(?:G\d|QL)-\d{3}\b")
RE_EMPTY_PAREN = re.compile(r"\(\s*[,;]?\s*\)")
RE_LOOSE_SEP = re.compile(r"(?:\s*[,;])+\s*([.;]|$)|(?<=\])(?:\s*[,;]){2,}")  # ", , ;" còn lại sau khi gỡ mã
RE_RESTATE = re.compile(r"code tính|kết luận|kết quả kiểm tra", re.I)
RE_LUAT_TEXT = re.compile(r"^([A-Z0-9]+-\d{4})\s*(?:-D|,?\s*Điều\s*)(\d+)", re.I)


# Kiểm số liệu: số tiền/CCCD/tài khoản (>= 5 chữ số) và ngày trong câu trả lời phải có trong tài liệu
RE_BIG_NUM = re.compile(r"(?<![\w.,/])(\d{1,3}(?:\.\d{3})+|\d{5,})(?![\w%]|[.,]\d|/\d)")
RE_DATE = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")
RE_UNIT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(triệu|tỷ|tỉ)\b", re.I)
RE_DATA_VALUE = re.compile(r"\s*([A-ZÀ-Ỹ][\wÀ-ỹ]*(?: [A-ZÀ-Ỹ][\wÀ-ỹ]*){1,4}):.*?dữ liệu khách hàng ghi (\d{6,})")
UNIT = {"triệu": 10**6, "tỷ": 10**9, "tỉ": 10**9}


def numbers_in(text: str) -> set[str]:
    """Số đã chuẩn hóa: '3.038.686.489' -> '3038686489', '150 triệu' -> '150000000', '5/12/2027' -> '5/12/2027'."""
    out = {m.group(1).replace(".", "") for m in RE_BIG_NUM.finditer(text)}
    out |= {"%d/%d/%s" % (int(d), int(mo), y) for d, mo, y in RE_DATE.findall(text)}
    for n, u in RE_UNIT.findall(text):
        out.add(str(round(float(n.replace(",", ".")) * UNIT[u.lower()])))
    return out


def ungrounded_numbers(line: str, source: set[str]) -> list[str]:
    return sorted(n for n in numbers_in(RE_CITE.sub(" ", line)) if n not in source)


def rule_data_values(rules: list[dict]) -> dict[str, str]:
    """{tên người: giá trị trong dữ liệu khách hàng} mà code quy tắc đã đọc (vd R13: CCCD)."""
    out = {}
    for r in rules:
        for seg in re.split(r"(?<=\d)\.\s+", r.get("chi_tiet", "")):
            m = RE_DATA_VALUE.match(seg)
            if m:
                out[m.group(1)] = m.group(2)
    return out


def contradicts_rule(line: str, data_values: dict[str, str]) -> bool:
    """Dòng nói 'dữ liệu khách hàng ... ghi X' cho một người, mà X khác giá trị code đã đọc."""
    if "dữ liệu khách hàng" not in line.lower():
        return False
    nums = {n for n in numbers_in(line) if "/" not in n}
    return any(name in line and nums and val not in nums for name, val in data_values.items())


def normalize_cite(raw: str) -> str:
    """Đưa các cách viết thường gặp về mã chuẩn: KH002-G1-011-P2 -> KH002-G1-011,
    LKDBDS-2023-D25-K1 / "LKDBDS-2023 Điều 25" -> LKDBDS-2023-D25."""
    s = raw.strip()
    m = RE_LUAT_TEXT.match(s)
    if m:
        return "%s-D%s" % (m.group(1).upper(), m.group(2))
    m = RE_LUAT_KEY.match(s)
    if m:
        return m.group(1)
    m = RE_HOSO_KEY.match(s)
    return m.group(1) if m else s


KET_QUA_VI = {"dat": "ĐẠT", "vi_pham": "VI PHẠM", "thieu": "THIẾU", "lech": "LỆCH", "chua_kiem": "CHƯA KIỂM TỰ ĐỘNG"}


def rule_lines(rule_results: list[dict]) -> list[str]:
    """Kết luận của quy tắc do code viết thẳng vào câu trả lời (LLM chép lại hay sai hoặc viết ngược)."""
    out = []
    for r in rule_results:
        laws = "".join("[%s]" % c["key"] for c in r["can_cu"] if c["key"])
        if r["ket_qua"] == "chua_kiem":  # chưa kiểm tự động: nêu nhận xét chuyên gia thay cho kết luận
            if r.get("nhan_xet_chuyen_gia"):
                out.append("- **Lưu ý** – %s: %s [%s]%s" % (r["ten"], r["nhan_xet_chuyen_gia"], r["key"], laws))
            continue
        out.append("- **%s** – %s: %s [%s]%s" % (KET_QUA_VI.get(r["ket_qua"], r["ket_qua"]), r["ten"],
                                                r["chi_tiet"], r["key"], laws))
    return out


@timed("verify")
def verify(state: State) -> dict:
    allowed = {}
    for c in state["contexts"]:
        allowed.setdefault(c["key"], c)
    rules = state.get("rule_results") or []
    rule_docs = []  # tài liệu hồ sơ mà code đã đọc để ra kết luận: được phép trích dù không nằm trong ngữ cảnh
    for r in rules:
        for d in r.get("tai_lieu", []) + RE_DOC_KEY.findall(r["chi_tiet"] + " " + r.get("nhan_xet_chuyen_gia", "")):
            if d not in allowed:
                allowed[d] = {"src": "hoso", "key": d, "label": "%s – căn cứ của kết quả %s" % (d, r["id"]),
                              "vi_tri": ""}
            if d not in rule_docs:
                rule_docs.append(d)
    kept, removed, used = [], [], []
    source = numbers_in("\n".join([state.get("question", ""), state.get("cau_hoi", "")]
                                  + [c["label"] + "\n" + c["text"] for c in state["contexts"]]
                                  + [r.get("chi_tiet", "") + " " + r.get("nhan_xet_chuyen_gia", "") for r in rules]))
    data_values = rule_data_values(rules)
    raw = state.get("raw_answer", "")
    lines = [] if P.NOT_ENOUGH.rstrip(".") in raw else [x for x in raw.splitlines() if x.strip()]
    if state.get("truncated") and lines:
        removed.append(lines.pop())  # dòng cuối dở dang vì hết token
    for line in lines:
        cites = [x for m in RE_CITE.finditer(line) for x in re.split(r"[,;]", m.group(1)) if x.strip()]
        keys = [normalize_cite(x) for x in cites]
        if not keys:
            removed.append(line)  # ý không ghi nguồn thì không kiểm được
            continue
        if not re.sub(r"[\W_]+", "", RE_CITE.sub("", line)):
            removed.append(line)  # dòng chỉ có mã nguồn, không có nội dung
            continue
        if rules and all(k.startswith("KQ-") for k in keys) and RE_RESTATE.search(line):
            removed.append(line)  # nhắc lại kết luận mà code đã in ở đầu câu trả lời
            continue
        bad = [k for k in keys if k not in allowed]
        good = [k for k in keys if k in allowed]
        if bad and not good:
            removed.append(line)  # mọi mã nguồn đều không có trong tài liệu
            continue
        if bad:  # còn mã đúng: chỉ gỡ mã sai khỏi dòng
            line = RE_CITE.sub(lambda m: "" if all(normalize_cite(x) not in allowed
                                                   for x in re.split(r"[,;]", m.group(1)) if x.strip()) else m.group(0),
                               line).rstrip()
            line = RE_EMPTY_PAREN.sub("", line)
            line = RE_LOOSE_SEP.sub(lambda m: m.group(1) or "", line).rstrip(" ,;")
            removed.append("(gỡ mã nguồn không có trong tài liệu: %s)" % ", ".join(bad))
        dieu_cited = {k.rsplit("-D", 1)[1] for k in good if allowed[k]["src"] == "luat" and "-D" in k}
        dieu_named = set(RE_DIEU_NAMED.findall(line))
        if dieu_cited and dieu_named and not dieu_named & dieu_cited:
            removed.append(line)  # nêu "Điều 25" nhưng trích mã của Điều khác
            continue
        missing = ungrounded_numbers(line, source)
        if missing:
            removed.append("%s  (số không có trong tài liệu: %s)" % (line, ", ".join(missing)))
            continue
        if contradicts_rule(line, data_values):
            removed.append("%s  (trái với dữ liệu khách hàng mà code đã đọc)" % line)
            continue
        kept.append(line)
        used += [k for k in dict.fromkeys(good) if k not in used]
    head = rule_lines(rules)
    for r in rules:
        used = [k for k in [r["key"]] + [c["key"] for c in r["can_cu"] if c["key"] in allowed] if k not in used] + used
    if not kept and not head:
        return {"answer": P.NOT_ENOUGH, "citations": [], "removed": removed}
    text = "\n".join(head + (["", "Giải thích:"] if head and kept else []) + kept).strip()
    if any(allowed[k]["src"] == "luat" for k in used if k in allowed):
        text += "\n\n_" + P.LEGAL_NOTE + "_"
    cits = [{"key": k, "src": allowed[k]["src"], "label": allowed[k]["label"], "vi_tri": allowed[k]["vi_tri"]}
            for k in used if k in allowed]
    seen = {c["key"] for c in cits}
    for d in rule_docs:
        if d not in seen:
            seen.add(d)
            cits.append({k: allowed[d][k] for k in ("key", "src", "label", "vi_tri")})
    return {"answer": text, "citations": cits, "removed": removed}
