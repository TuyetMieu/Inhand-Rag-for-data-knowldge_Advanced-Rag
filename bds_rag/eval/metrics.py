import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from eval.run_eval import CAU_HINH, KQ, doc_cau_hoi, doc_kq

RE_CHUA_BIET = re.compile(r"chưa (?:biết|rõ|thể (?:trả lời|xác định|kết luận)|có (?:thông tin|căn cứ|dữ liệu|nội dung|"
                          r"văn bản|quy định)|được (?:cập nhật|nạp))|không có (?:thông tin|dữ liệu|căn cứ|trong kho)|"
                          r"không có (?:\S+ )?trong (?:nguồn|kho)|chưa xác định được|chưa có đủ (?:thông tin|căn cứ)|"
                          r"ngoài phạm vi|không thuộc phạm vi|không đủ (?:thông tin|căn cứ)|không (?:thể|đủ cơ sở để) "
                          r"(?:trả lời|xác định)", re.I)
RE_HOI_LAI = re.compile(r"(?:vui lòng|xin|bạn|anh/chị|anh chị)[^.?\n]{0,60}(?:cho biết|cung cấp|nêu rõ|xác nhận|"
                        r"cho (?:tôi|em) biết)|khách (?:hàng )?nào|hồ sơ (?:của khách )?nào|muốn hỏi (?:về )?", re.I)


def chuan(s):
    s = unicodedata.normalize("NFC", s or "")
    s = re.sub(r"[*_`#>|]", " ", s)
    s = re.sub(r"\s+%", "%", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def co_muc(van, muc):
    m = chuan(muc)
    if not m:
        return True
    for x in re.finditer(re.escape(m), van):
        truoc = van[x.start() - 1] if x.start() else " "
        sau = van[x.end()] if x.end() < len(van) else " "
        if m[0].isdigit() and (truoc.isdigit() or truoc in ".,"):
            continue
        if m[-1].isdigit() and (sau.isdigit() or (sau in ".," and x.end() + 1 < len(van) and van[x.end() + 1].isdigit())):
            continue
        return True
    return False


def ds_muc(s):
    return [[a.strip() for a in x.split("|") if a.strip()] for x in (s or "").split(";") if x.strip()]


def nguon(q):
    out = []
    for x in (q.get("nguon_dung") or "").split(" ; "):
        p = x.strip().split(":", 3)
        if p and p[0] in ("db", "hoso", "luat"):
            out.append(p + [""] * (4 - len(p)))
    return out


def khop_doan(n, d):
    loai, a, b, cum = n
    txt = chuan(d.get("text"))
    if loai == "hoso" and d.get("collection") == "hoso":
        kh = d.get("ds_ma_kh") or [d.get("ma_kh")]
        return a in kh and (b == "*" or chuan(b) in chuan(d.get("ten_giay"))) and chuan(cum) in txt
    if loai == "luat" and d.get("collection") == "luat":
        return (d.get("van_ban_id") == a and (not d.get("dieu") or str(d.get("dieu")) == b or d.get("lien_ke_cua"))
                and chuan(cum) in txt)
    return False


def khop_db(n, r):
    _, ham, kh, _ = n
    return r.get("ham") == ham and (not kh or kh in json.dumps(r.get("args") or {}, ensure_ascii=False))


def cham_code(q, r):
    ns = nguon(q)
    out = {}
    if ns:
        hang = []
        for n in ns:
            if n[0] == "db":
                hang.append(1 if any(khop_db(n, x) for x in r["db"]) else None)
            else:
                hang.append(next((i + 1 for i, d in enumerate(r["docs"]) if khop_doan(n, d)), None))
        co = [h for h in hang if h]
        out["hit5"] = int(any(h <= 5 for h in co))
        out["mrr10"] = round(1 / min(co), 3) if co and min(co) <= 10 else 0.0
        out["du_nguon10"] = int(all(h and h <= 10 for h in hang))
        out["trich_dung"] = int(any(
            (n[0] == "db" and t.get("loai") == "db" and khop_db(n, t)) or (n[0] != "db" and khop_doan(n, t))
            for n in ns for t in r.get("trich") or []))
    van = chuan(r["answer"] or r.get("clarify") or "")
    muc = ds_muc(q["so_lieu_then_chot"])
    cam = [m for ms in ds_muc(q["khong_duoc_co"]) for m in ms]
    du = all(any(co_muc(van, a) for a in ms) for ms in muc)
    sai = [m for m in cam if co_muc(van, m)]
    out["dung_so_lieu"] = int(du and not sai)
    out["co_so_lieu_cam"] = int(bool(sai))
    if q["can_hoi_lai"]:
        out["dung"] = int(bool(r.get("clarify")) or bool(RE_HOI_LAI.search(r["answer"] or "")))
    elif q["chua_biet"]:
        out["dung"] = int(bool(RE_CHUA_BIET.search(van)) and du and not sai)
    else:
        out["dung"] = out["dung_so_lieu"]
    return out


GIAM_KHAO = """Bạn là giám khảo chấm câu trả lời của hệ thống hỏi đáp hồ sơ bất động sản.
Chấm 2 điểm, mỗi điểm từ 1 đến 5:
- faithfulness: câu trả lời bám sát NGỮ CẢNH (5 = mọi khẳng định đều có trong ngữ cảnh; 1 = phần lớn bịa hoặc mâu thuẫn
  ngữ cảnh). Câu trả lời nói rõ "chưa biết / không có thông tin" khi ngữ cảnh không có thì vẫn là bám sát.
- relevance: câu trả lời đúng trọng tâm câu hỏi (5 = trả lời thẳng, đủ ý; 1 = lạc đề).
Chỉ trả về JSON: {"faithfulness": số, "relevance": số}"""


GIAM_KHAO_RAGAS = """Bạn là giám khảo chấm câu trả lời của hệ thống hỏi đáp hồ sơ bất động sản, theo phương pháp RAGAS.
Làm 3 việc:
1. "khang_dinh": tách CÂU TRẢ LỜI thành các khẳng định ngắn, độc lập, mỗi khẳng định một sự kiện/con số (tối đa 10, bỏ
   lời chào, tiêu đề, lưu ý "chỉ để tham khảo"). Với mỗi khẳng định ghi "co_can_cu": true nếu NGỮ CẢNH nêu rõ hoặc suy ra
   trực tiếp được điều đó (kể cả phép tính đúng từ số trong ngữ cảnh), false nếu không có hoặc mâu thuẫn.
2. "cau_hoi_nguoc": viết 3 câu hỏi mà CÂU TRẢ LỜI này đang trả lời (dựa vào câu trả lời, không nhìn câu hỏi gốc).
   "ne_tranh": true nếu câu trả lời né tránh / mơ hồ / chỉ nói không biết, false nếu trả lời cụ thể.
3. "faithfulness", "relevance": điểm 1–5 như sau – faithfulness: 5 = mọi khẳng định có trong ngữ cảnh, 1 = phần lớn bịa;
   relevance: 5 = trả lời thẳng, đủ ý câu hỏi gốc, 1 = lạc đề.
Chỉ trả về JSON: {"khang_dinh": [{"noi_dung": "...", "co_can_cu": true}], "cau_hoi_nguoc": ["...", "...", "..."],
"ne_tranh": false, "faithfulness": số, "relevance": số}"""

TRONG = {"faithfulness": None, "relevance": None, "faith_ragas": None, "relevancy_ragas": None, "so_khang_dinh": 0,
         "khang_dinh": [], "cau_hoi_nguoc": [], "ne_tranh": None}


def _cosine(a, b):
    return sum(x * y for x, y in zip(a, b))


def cham_llm(q, r):
    from rag import llm
    from rag import tim_kiem as T
    if not (r["answer"] or "").strip():
        return dict(TRONG)
    nd = (f"CÂU HỎI GỐC: {q['cau_hoi']}\n\nNGỮ CẢNH:\n{(r.get('khoi') or '(không có)')[:16000]}\n\n"
          f"CÂU TRẢ LỜI:\n{r['answer'][:6000]}")
    try:
        kq = llm.chat(GIAM_KHAO_RAGAS, nd, json_out=True, max_tokens=900, temperature=0, nhan="giam_khao")
    except Exception:
        return dict(TRONG)
    out = dict(TRONG)
    try:
        out["faithfulness"] = min(max(int(kq.get("faithfulness")), 1), 5)
        out["relevance"] = min(max(int(kq.get("relevance")), 1), 5)
    except (TypeError, ValueError):
        pass
    kd = [x for x in kq.get("khang_dinh") or [] if isinstance(x, dict) and x.get("noi_dung")]
    out["khang_dinh"], out["so_khang_dinh"] = kd, len(kd)
    if kd:
        out["faith_ragas"] = round(sum(1 for x in kd if x.get("co_can_cu") is True) / len(kd), 3)
    ch = [str(x) for x in kq.get("cau_hoi_nguoc") or [] if str(x).strip()][:3]
    out["cau_hoi_nguoc"], out["ne_tranh"] = ch, bool(kq.get("ne_tranh"))
    if ch and not (q["chua_biet"] or q["can_hoi_lai"]):
        g = T.ma_hoa(q["cau_hoi"])[0]
        out["relevancy_ragas"] = 0.0 if out["ne_tranh"] else round(
            sum(_cosine(g, T.ma_hoa(c)[0]) for c in ch) / len(ch), 3)
    return out


def cham(ch, dung_llm=True, chi_dem=False):
    cau = {q["id"]: q for q in doc_cau_hoi()}
    kq = doc_kq(ch)
    p = os.path.join(KQ, f"cham_{ch}.jsonl")
    dem = {json.loads(x)["id"]: json.loads(x) for x in open(p, encoding="utf-8")} if os.path.exists(p) else {}
    out = []
    for i, r in kq.items():
        q = cau[i]
        d = {"id": i, "cau_hinh": ch, "nhom": q["nhom"], "da_dung_chinh": q["da_dung_chinh"], **cham_code(q, r),
             "giay": r["giay"], "so_lan_llm": r["so_lan_llm"], "retrieval_loops": r["retrieval_loops"],
             "answer_loops": r["answer_loops"], "loi": r.get("loi")}
        if chi_dem:
            c = dem.get(i) or {}
            if c.get("answer") == r["answer"]:
                d.update({k: c.get(k) for k in ("faithfulness", "relevance", "faith_ragas", "relevancy_ragas",
                                                "so_khang_dinh")})
        elif dung_llm:
            if (i not in dem or dem[i].get("answer") != r["answer"] or "faith_ragas" not in dem[i]
                    or (dem[i].get("faithfulness") is None and (r["answer"] or "").strip())):
                from eval.run_eval import llm_song
                llm_song()
                dem[i] = {"id": i, "answer": r["answer"], **cham_llm(q, r)}
                with open(p, "w", encoding="utf-8") as f:
                    for x in dem.values():
                        f.write(json.dumps(x, ensure_ascii=False) + "\n")
            d.update({k: dem[i].get(k) for k in ("faithfulness", "relevance", "faith_ragas", "relevancy_ragas",
                                                 "so_khang_dinh")})
        out.append(d)
    return out


def main():
    ds = [x for x in sys.argv[1:] if x in CAU_HINH] or list(CAU_HINH)
    for ch in ds:
        rows = cham(ch, "--khong-llm" not in sys.argv)
        if rows:
            n = len(rows)
            print(ch, n, "câu | đúng", sum(r["dung"] for r in rows), "| hit5",
                  sum(r.get("hit5", 0) for r in rows), "/", sum("hit5" in r for r in rows), flush=True)


if __name__ == "__main__":
    main()
