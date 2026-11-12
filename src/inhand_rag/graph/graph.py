"""Đồ thị LangGraph của pipeline trả lời.

    understand ─┬─ ngoai_pham_vi ─► out_of_scope ─► END
                └─► retrieve ─► rerank ─► expand ─► legal_checks ─► answer ─┬─ đủ căn cứ ─► verify ─► END
                       ▲                                     ├─ thiếu, lần 1 ─► rewrite ─┐
                       └─────────────────────────────────────┼───────────────────────────┘
                                                             └─ thiếu, lần 2 ─► refuse ─► END
    (cạnh điều kiện sau answer là bước chấm context, nodes.grade; legal_checks: quy tắc do code tính)

    from inhand_rag.graph import ask
    out = ask("Đợt 2 khách KH002 phải thanh toán bao nhiêu?")
    out["answer"], out["citations"], out["timing"]
"""
from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from inhand_rag.graph import nodes as N


@lru_cache(maxsize=1)
def build():
    g = StateGraph(N.State)
    for name in ("understand", "retrieve", "rerank", "expand", "legal_checks", "answer", "rewrite", "verify", "refuse", "out_of_scope"):
        g.add_node(name, getattr(N, name))
    g.add_edge(START, "understand")
    g.add_conditional_edges("understand", lambda s: "out_of_scope" if s["nguon"] == "ngoai_pham_vi" else "retrieve",
                            ["out_of_scope", "retrieve"])
    g.add_edge("retrieve", "rerank")
    g.add_edge("rerank", "expand")
    g.add_edge("expand", "legal_checks")
    g.add_edge("legal_checks", "answer")
    g.add_conditional_edges("answer", N.grade, ["verify", "rewrite", "refuse"])
    g.add_edge("rewrite", "retrieve")
    for name in ("verify", "refuse", "out_of_scope"):
        g.add_edge(name, END)
    return g.compile()


def _start(question: str, history: list[dict] | None, ma_ho_so: str | None) -> dict:
    s = {"question": question, "history": history or [], "timing": {}, "rewrites": 0}
    if ma_ho_so:
        s["ma_mac_dinh"] = ma_ho_so
    return s


def ask(question: str, history: list[dict] | None = None, ma_ho_so: str | None = None) -> dict:
    """Chạy cả đồ thị cho một câu hỏi; trả về state cuối (answer, citations, contexts, timing...)."""
    return build().invoke(_start(question, history, ma_ho_so))


def ask_steps(question: str, history: list[dict] | None = None, ma_ho_so: str | None = None):
    """Như ask nhưng trả từng bước: yield (tên node, state đến lúc đó); bước cuối là state đầy đủ."""
    state = _start(question, history, ma_ho_so)
    for upd in build().stream(state, stream_mode="updates"):
        for node, out in upd.items():
            state.update(out or {})
            yield node, state
