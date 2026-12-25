import json
import os
import sqlite3
import sys
import time
from typing import Optional, TypedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

OCR = os.path.join(ROOT, "data", "ocr")
DB = os.path.join(ROOT, "data", "duyet_ocr.sqlite")
NGUONG = 80.0


class S(TypedDict, total=False):
    sha: str
    duong_dan: str
    so_trang: int
    tin_cay_tb: Optional[float]
    trang_thap: list
    mau: str
    so_lech: list
    da_loc: int
    chi_paddle: list
    trang_soat: int
    trang_rong: list
    ban_bam: str
    quyet_dinh: dict


def _doc(sha):
    return json.load(open(os.path.join(OCR, sha + ".json"), encoding="utf-8"))


def tom_tat(s: S):
    d = _doc(s["sha"])
    tc = [k["tin_cay"] for k in d["khoi"] if k.get("tin_cay") is not None and k["text"]]
    lech = [(k["trang"], x["tesseract"], x["paddle_gan_nhat"]) for k in d["khoi"]
            for x in (k.get("soat_so") or {}).get("lech", [])]
    soat = sum(1 for k in d["khoi"] if "soat_so" in k)
    thap = [(k["trang"], k["tin_cay"]) for k in d["khoi"] if k.get("tin_cay") is not None and k["tin_cay"] < NGUONG]
    from ingest.loc_rac import loc_khoi
    loc = [loc_khoi(k) for k in d["khoi"]]
    da_loc = sum(sum(x[1].values()) for x in loc)
    giua = loc[len(loc) // 2][0] if loc else ""
    return {"duong_dan": d["duong_dan"], "so_trang": len(d["khoi"]),
            "tin_cay_tb": round(sum(tc) / len(tc), 1) if tc else None, "trang_thap": thap, "mau": giua[:600],
            "so_lech": lech, "trang_soat": soat, "da_loc": da_loc,
            "chi_paddle": [(k["trang"], x) for k in d["khoi"] for x in (k.get("soat_so") or {}).get("chi_paddle", [])],
            "trang_rong": [k["trang"] for k in d["khoi"] if not k["text"]],
            "ban_bam": __import__("hashlib").sha1("".join(k["text"] for k in d["khoi"]).encode()).hexdigest()[:10]}


def cho_duyet(s: S):
    from langgraph.types import interrupt
    qd = interrupt({k: s[k] for k in ("duong_dan", "so_trang", "tin_cay_tb", "trang_thap", "mau", "so_lech", "chi_paddle", "da_loc",
                                      "trang_soat", "trang_rong", "ban_bam")})
    return {"quyet_dinh": qd}


def ghi(s: S):
    p = os.path.join(OCR, s["sha"] + ".json")
    d = json.load(open(p, encoding="utf-8"))
    d["duyet"] = dict(s["quyet_dinh"], ngay=time.strftime("%d/%m/%Y %H:%M"))
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    return {}


def do_thi():
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph
    g = StateGraph(S)
    g.add_node("tom_tat", tom_tat)
    g.add_node("cho_duyet", cho_duyet)
    g.add_node("ghi", ghi)
    g.add_edge(START, "tom_tat")
    g.add_edge("tom_tat", "cho_duyet")
    g.add_edge("cho_duyet", "ghi")
    g.add_edge("ghi", END)
    return g.compile(checkpointer=SqliteSaver(sqlite3.connect(DB, check_same_thread=False)))


def _cfg(sha):
    return {"configurable": {"thread_id": sha}}


def dang_cho(app):
    out = []
    for f in sorted(os.listdir(OCR)):
        if not f.endswith(".json"):
            continue
        sha = f[:-5]
        st = app.get_state(_cfg(sha))
        if st.next == ("cho_duyet",):
            out.append((sha, st.tasks[0].interrupts[0].value))
    return out


def bat_dau():
    app = do_thi()
    for f in sorted(os.listdir(OCR)):
        if not f.endswith(".json"):
            continue
        sha = f[:-5]
        if _doc(sha).get("duyet") or app.get_state(_cfg(sha)).next:
            continue
        app.invoke({"sha": sha}, _cfg(sha))
    cho = dang_cho(app)
    L = ["# Phiếu duyệt tài liệu OCR", "",
         "Chữ lấy từ Tesseract. Trang đăng ký doanh nghiệp và trang tin cậy thấp đã được PaddleOCR đọc lại để soát số; "
         "số hai công cụ đọc khác nhau được liệt kê (không tự sửa).",
         f"Trả lời: `python -m ingest.duyet tra_loi <sha|tat_ca> dong_y|tu_choi [ghi chú]`.", ""]
    nhom = {}
    for sha, v in cho:
        nhom.setdefault(v["ban_bam"], []).append((sha, v))
    for i, (_, ds) in enumerate(sorted(nhom.items(), key=lambda x: x[1][0][1]["duong_dan"]), 1):
        sha, v = ds[0]
        L += [f"## {i}. {v['duong_dan'].split('/')[-1]}" + (f"  (×{len(ds)} file nội dung OCR giống hệt)" if len(ds) > 1 else ""),
              f"- {v['so_trang']} trang/ảnh; độ tin cậy trung bình {v['tin_cay_tb']}"
              + (f"; trang không có chữ: {v['trang_rong']}" if v["trang_rong"] else ""),
              f"- trang tin cậy < {NGUONG:.0f}: {', '.join(f'tr.{t} ({c})' for t, c in v['trang_thap']) or 'không có'}",
              f"- soát số bằng PaddleOCR: {v['trang_soat']} trang; số lệch: "
              + (f"Tesseract ra {len(v['so_lech'])} dãy số PaddleOCR không thấy, ở các trang "
                 f"{sorted({t for t, _, _ in v['so_lech']})} – nghi là chữ rác sinh từ dòng chấm/ô trống, ví dụ "
                 + ", ".join(f"`{a}`" for _, a, _ in v["so_lech"][:3]) if v["so_lech"] else "không có")
              + ("; PaddleOCR thấy thêm: " + ", ".join(f"tr.{t} `{x}`" for t, x in v["chi_paddle"])
                 if v.get("chi_paddle") else ""),
              f"- bộ lọc chữ rác đã bỏ {v.get('da_loc', 0)} chỗ (dãy số giả, cụm rác, chuỗi 'nen nen'); đoạn mẫu bên dưới là chữ sau lọc",
              "- file: " + "; ".join(f"`{x[1]['duong_dan']}`" for x in ds[:3]) + (f" … (+{len(ds) - 3})" if len(ds) > 3 else ""),
              "- sha: " + ", ".join(f"`{x[0][:12]}`" for x in ds),
              "", "Đoạn mẫu (trang giữa):", "```", v["mau"], "```", ""]
    open(os.path.join(OCR, "phieu_duyet.md"), "w", encoding="utf-8").write("\n".join(L))
    print(len(cho), "tài liệu đang chờ duyệt -> data/ocr/phieu_duyet.md")


def tra_loi(sha, kq, ghi_chu=""):
    from langgraph.types import Command
    app = do_thi()
    shas = [s for s, _ in dang_cho(app)] if sha == "tat_ca" else [sha]
    for s in shas:
        app.invoke(Command(resume={"ket_qua": kq, "ghi_chu": ghi_chu}), _cfg(s))
        print(kq, s)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "bat_dau":
        bat_dau()
    elif a[0] == "tra_loi":
        tra_loi(a[1], a[2], " ".join(a[3:]))
    elif a[0] == "xem":
        for s, v in dang_cho(do_thi()):
            print(s, v["tin_cay_tb"], v["duong_dan"])
