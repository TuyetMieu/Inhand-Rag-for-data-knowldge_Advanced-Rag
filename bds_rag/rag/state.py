from typing import Annotated, Literal, Optional, TypedDict

XOA = {"_xoa": True}


def noi(cu, moi):
    if isinstance(moi, dict) and moi.get("_xoa"):
        return []
    return (cu or []) + (moi or [])


def gop_doan(cu, moi):
    if isinstance(moi, dict) and moi.get("_xoa"):
        return []
    co = {d["id"] for d in (cu or [])}
    out = list(cu or [])
    for d in moi or []:
        if d["id"] not in co:
            co.add(d["id"])
            out.append(d)
    return out


class SubQuery(TypedDict, total=False):
    id: str
    text: str
    tool: Literal["db", "hoso", "luat"]
    ham: str
    args: dict
    filters: dict


class RAGState(TypedDict, total=False):
    question: str
    history: Annotated[list, noi]
    che_do: Literal["thang", "day_du"]
    ngay_tham_chieu: str
    rewritten: str
    khach: list
    plan: list
    tat_ca_cau_con: Annotated[list, noi]
    lan_tim: int
    ung_vien: Annotated[list, noi]
    db_results: Annotated[list, noi]
    docs: Annotated[list, gop_doan]
    grade: Literal["du", "thieu", ""]
    missing: list
    answer: str
    citations: list
    check: dict
    clarify: Optional[str]
    retrieval_loops: int
    answer_loops: int
    tai_lieu_tam: list
    final: str
    trace: Annotated[list, noi]
