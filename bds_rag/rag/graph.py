import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from rag.nodes.b1_truoc_tim import bat_dau, clarify, dieu_phoi, plan, rewrite
from rag.nodes.b2_tim import tool_db, tool_hoso, tool_luat
from rag.nodes.b3_sau_tim import expand, grade, lap_tim, rerank, sau_grade
from rag.nodes.b4_sinh import check, finalize, generate, lam_lai, sau_check, sua_loi
from rag.state import RAGState


def dung_do_thi(che_do="day_du", bo_nho=True):
    g = StateGraph(RAGState)
    for ten, f in [("bat_dau", bat_dau), ("rewrite", rewrite), ("plan", plan), ("clarify", clarify),
                   ("tool_db", tool_db), ("tool_hoso", tool_hoso), ("tool_luat", tool_luat),
                   ("rerank", rerank), ("expand", expand), ("generate", generate), ("finalize", finalize)]:
        g.add_node(ten, f)
    g.add_edge(START, "bat_dau")
    g.add_edge("bat_dau", "rewrite")
    g.add_edge("rewrite", "plan")
    g.add_conditional_edges("plan", dieu_phoi, ["clarify", "tool_db", "tool_hoso", "tool_luat"])
    g.add_edge("clarify", END)
    for t in ("tool_db", "tool_hoso", "tool_luat"):
        g.add_edge(t, "rerank")
    g.add_edge("rerank", "expand")
    if che_do == "thang":
        g.add_edge("expand", "generate")
        g.add_edge("generate", "finalize")
    elif che_do == "grade":
        g.add_node("grade", grade)
        g.add_node("lap_tim", lap_tim)
        g.add_edge("expand", "grade")
        g.add_conditional_edges("grade", sau_grade, {"lap_tim": "lap_tim", "generate": "generate"})
        g.add_edge("lap_tim", "plan")
        g.add_edge("generate", "finalize")
    else:
        for ten, f in [("grade", grade), ("lap_tim", lap_tim), ("check", check), ("lam_lai", lam_lai),
                       ("sua_loi", sua_loi)]:
            g.add_node(ten, f)
        g.add_edge("expand", "grade")
        g.add_conditional_edges("grade", sau_grade, {"lap_tim": "lap_tim", "generate": "generate"})
        g.add_edge("lap_tim", "plan")
        g.add_edge("generate", "check")
        g.add_conditional_edges("check", sau_check,
                                {"sua_loi": "sua_loi", "lam_lai": "lam_lai", "finalize": "finalize"})
        g.add_edge("sua_loi", "generate")
        g.add_edge("lam_lai", "rewrite")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=InMemorySaver() if bo_nho else None)


def _vao(cau, che_do, ngay_tham_chieu, tai_lieu_tam=None):
    vao = {"question": cau, "che_do": che_do, "tai_lieu_tam": tai_lieu_tam or []}
    if ngay_tham_chieu:
        vao["ngay_tham_chieu"] = ngay_tham_chieu
    return vao


def hoi(app, cau, thread_id="mac_dinh", che_do="day_du", ngay_tham_chieu=None):
    return app.invoke(_vao(cau, che_do, ngay_tham_chieu),
                      config={"configurable": {"thread_id": thread_id}, "recursion_limit": 80})


def hoi_tung_buoc(app, cau, thread_id="mac_dinh", che_do="day_du", ngay_tham_chieu=None, tai_lieu_tam=None):
    cfg = {"configurable": {"thread_id": thread_id}, "recursion_limit": 80}
    for cap_nhat in app.stream(_vao(cau, che_do, ngay_tham_chieu, tai_lieu_tam), config=cfg, stream_mode="updates"):
        for nut, gia_tri in cap_nhat.items():
            yield "buoc", nut, gia_tri
    yield "xong", None, app.get_state(cfg).values
