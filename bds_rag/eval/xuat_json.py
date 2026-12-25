import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("TQDM_DISABLE", "1")
OUT = os.path.join(ROOT, "eval", "json_mau")
MP = json.load(open(os.path.join(ROOT, "eval", "mo_phong.json"), encoding="utf-8"))

R1 = {"kho": "luat", "cau": "mức tiền đặt cọc tối đa khi bán nhà ở hình thành trong tương lai",
      "loc": {"ngay_ap_dung": "2025-03-10"}, "dung": "không quá 5% giá bán"}
R2 = {"kho": "hoso", "cau": "KH001 số tiền đặt cọc trong hợp đồng đặt cọc", "loc": {"ma_kh": "KH001"},
      "dung_giay": "Hợp đồng đặt cọc"}
GIU_PAYLOAD = ("collection", "ma_kh", "ds_ma_kh", "ten_giay", "stage", "tranche", "muc", "da_phat_sinh", "ngay_giay",
               "van_ban_id", "so_hieu", "hieu_luc_tu", "het_hieu_luc", "dieu", "khoan", "trang_tu", "trang_den", "stt",
               "so_doan")


def ghi(ten, obj):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, ten)
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
    print(f"{ten}: {os.path.getsize(p) // 1024} KB")


def than(t):
    return t.split("\n", 1)[1] if t.startswith("[") and "\n" in t else t


def doc_chunks(kho):
    return [json.loads(x) for x in open(os.path.join(ROOT, "data", "chunks", f"{kho}.jsonl"), encoding="utf-8")]


def gon(d, dung=None, n=300):
    o = {k: d[k] for k in GIU_PAYLOAD if d.get(k) not in (None, "", [])}
    o["id"] = d.get("id")
    o["noi_dung"] = than(d.get("text", ""))[:n] + ("…" if len(than(d.get("text", ""))) > n else "")
    if dung is not None:
        o["dung"] = dung
    return o


def chunking_hoso():
    from eval.naive import CAT, CHONG, cat_naive
    from ingest.chunk import GOM, MAX
    sha = MP["chunking"]["vi_du_hoso"]["payload_mau"]["sha256"]
    goc = json.load(open(os.path.join(ROOT, "data", "text", f"{sha}.json"), encoding="utf-8"))
    ct = sorted([d for d in doc_chunks("hoso") if d["sha256"] == sha], key=lambda d: d["stt"])
    nv = [d for d in cat_naive() if d.get("sha256") == sha]
    ghi("01_chunking_hoso.json", {
        "_mo_ta": "Một giấy thật (Hợp đồng đặt cọc KH001) đi qua bước cắt đoạn. Bước 1: trích chữ docx thành các khối "
                  "(đoạn văn/bảng). Bước 2: ingest/chunk.py gom khối thành đoạn theo cấu trúc và gắn metadata. "
                  "Bước 3 (để so sánh): cắt naive 1.000 ký tự chồng 200 như cấu hình A.",
        "buoc_1_van_ban_goc": {"duong_dan": goc["duong_dan"], "sha256": sha, "dinh_dang": goc["dinh_dang"],
                               "tong_ky_tu": int(goc["so_ky_tu"]), "so_khoi": len(goc["khoi"]),
                               "khoi": [{"stt": i, "loai": k.get("loai"), "text": k["text"]}
                                        for i, k in enumerate(goc["khoi"])]},
        "buoc_2_quy_tac_cat": {
            "nhan_dang": "Hợp đồng nếu có ≥ 3 dòng bắt đầu bằng 'ĐIỀU N' -> cắt tại mỗi Điều; giấy khác cắt theo mục "
                         "(I., II., 1., …); giấy ≤ GOM×1,4 ký tự giữ nguyên 1 đoạn",
            "GOM_ky_tu": GOM, "MAX_ky_tu": MAX,
            "Dieu_qua_dai": f"> MAX×1,3 = {int(MAX * 1.3)} ký tự -> cắt tiếp theo độ dài GOM",
            "dong_ngu_canh": "[mã KH – giai đoạn – tên giấy – mục] đặt đầu đoạn, được nhúng cùng nội dung",
            "metadata": "lấy từ data_manifest.csv (đường dẫn, giai đoạn, đợt), metadata_KHxxx.json (ngày, người ký, "
                        "trạng thái), so ngày giấy với ngày chốt -> da_phat_sinh; quét CCCD/số TK -> co_pii"},
        "buoc_2_ket_qua_cau_truc": [{
            "stt": d["stt"], "muc": d.get("muc"), "so_ky_tu_noi_dung": len(than(d["text"])),
            "dong_ngu_canh": d["text"].split("\n", 1)[0], "noi_dung": than(d["text"]),
            "payload_qdrant": {k: v for k, v in d.items() if k != "text"}} for d in ct],
        "buoc_3_naive_de_so_sanh": {"cat": CAT, "chong": CHONG, "metadata": "chỉ cấp tài liệu, không có mục/Điều",
                                    "doan": [{"stt": d["stt"], "so_ky_tu": len(d["text"]), "noi_dung": d["text"]}
                                             for d in nv]},
        "so_sanh": {"so_doan_cau_truc": len(ct), "so_doan_naive": len(nv),
                    "doan_naive_bat_dau_giua_cau": sum(1 for d in nv[1:] if d["text"][:1].islower())}})


def chunking_luat():
    from eval.naive import CAT, CHONG, cat_naive
    ct = sorted([d for d in doc_chunks("luat") if d["van_ban_id"] == "luat_kdbds_2023" and str(d.get("dieu")) == "23"],
                key=lambda d: d["stt"])
    l = json.load(open(os.path.join(ROOT, "data", "clean", "luat", "luat_kdbds_2023.json"), encoding="utf-8"))
    tu, den = min(d["trang_tu"] for d in ct), max(d["trang_den"] for d in ct)
    nv = [d for d in cat_naive() if d.get("van_ban_id") == "luat_kdbds_2023" and re.search(r"Điều 23\.", d["text"])]
    ghi("02_chunking_luat.json", {
        "_mo_ta": "Điều 23 Luật Kinh doanh bất động sản 2023 đi qua bước cắt đoạn: trang PDF đã làm sạch -> đoạn theo "
                  "Điều (Điều dài tách theo khoản, lặp tiêu đề Điều) -> so với naive.",
        "buoc_1_trang_goc": [{"trang": t["trang"], "text": t["text"]} for t in l["trang"] if tu <= t["trang"] <= den],
        "buoc_2_quy_tac_cat": {"don_vi": "1 Điều = 1 đoạn; Điều > 1.800 ký tự -> nhóm khoản liền nhau ≤ 1.800 ký tự, "
                                         "đoạn sau có '(tiếp)' và lặp tiêu đề Điều",
                               "ngoai_Dieu": "căn cứ ban hành, nơi nhận, phụ lục -> đoạn riêng (phan = mo_dau/ket)",
                               "metadata_hieu_luc": "hieu_luc_tu / het_hieu_luc lấy từ registry_luat.yaml -> dùng để lọc "
                                                    "văn bản còn hiệu lực khi tìm"},
        "buoc_2_ket_qua_cau_truc": [{"stt": d["stt"], "khoan": d.get("khoan"), "so_ky_tu_noi_dung": len(than(d["text"])),
                                     "dong_ngu_canh": d["text"].split("\n", 1)[0], "noi_dung": than(d["text"]),
                                     "payload_qdrant": {k: v for k, v in d.items() if k != "text"}} for d in ct],
        "buoc_3_naive_de_so_sanh": {"cat": CAT, "chong": CHONG, "doan_co_chua_Dieu_23": [
            {"stt": d["stt"], "so_ky_tu": len(d["text"]),
             "lan_sang_Dieu_khac": sorted(set(re.findall(r"Điều (\d+)\.", d["text"])) - {"23"}),
             "noi_dung": d["text"]} for d in nv]}})


def pre_retrieval():
    out = []
    for c in MP["do_thi"]["cau"]:
        b = {x["nut"]: x for x in c["buoc"]}
        out.append({"ma": c["ma"], "phien": c["phien"], "cau_hoi": c["cau"],
                    "rewrite": {"cach": "LLM (có lịch sử hội thoại)" if "LLM" in " ".join(b["rewrite"]["trace"])
                                else "chỉ mở rộng viết tắt bằng code, không gọi LLM",
                                "dau_ra_rewritten": b["rewrite"]["ra"].get("rewritten"), "vet": b["rewrite"]["trace"]},
                    "plan": {"vet": b["plan"]["trace"], "khach": b["plan"]["ra"].get("khach"),
                             "cau_hoi_con": b["plan"]["ra"].get("plan"), "clarify": b["plan"]["ra"].get("clarify")},
                    "dieu_phoi": "clarify" if b["plan"]["ra"].get("clarify") else
                    [f"Send(tool_{s['tool']}, {s['id']})" for s in b["plan"]["ra"].get("plan") or []]})
    ghi("03_pre_retrieval.json", {
        "_mo_ta": "Tầng trước khi tìm (rag/nodes/b1_truoc_tim.py) trên 4 câu, chạy bằng đồ thị thật. D2 hỏi tiếp D1 "
                  "trong cùng phiên. Mỗi câu hỏi con có đúng 1 công cụ: db (hàm SQL + tham số), hoso (lọc ma_kh, stage, "
                  "tranche), luat (lọc ngày áp dụng -> chỉ văn bản còn hiệu lực).",
        "luc_chay": MP["luc"], "cau": out})


def _bo_loc(c):
    from rag import tim_kiem as T
    if c["kho"] == "hoso":
        return {"must": [{"key": "ds_ma_kh", "match_any": [c["loc"]["ma_kh"]]},
                         {"key": "da_phat_sinh", "match": True}]}
    dd, ngay = T.van_ban_dung_duoc(c["loc"]["ngay_ap_dung"])
    return {"must": [{"key": "van_ban_id", "match_any": sorted(dd)}],
            "_ghi_chu": f"văn bản còn hiệu lực tại {ngay}; bị loại: "
                        f"{sorted(v['id'] for v in T._registry()['van_ban'] if v['id'] not in dd)}"}


def _dung(c, d):
    if c["kho"] == "luat":
        return c["dung"].lower() in (d.get("text") or "").lower()
    return c["dung_giay"].lower() in (d.get("ten_giay") or "").lower()


def retrieval():
    from qdrant_client import models as m
    from rag import tim_kiem as T
    T._bge()
    out = []
    for c in (R1, R2):
        kw = c["loc"]
        dv, si, sv = T.ma_hoa(c["cau"])
        tok = T._bge().tokenizer.convert_ids_to_tokens(si)
        t = {}
        t0 = time.time()
        t["dense"] = T.tim(c["kho"], c["cau"], chi_dense=True, top=10, **kw)
        t1 = time.time()
        flt = m.Filter(must=[m.FieldCondition(key="ds_ma_kh", match=m.MatchAny(any=[kw["ma_kh"]])),
                             m.FieldCondition(key="da_phat_sinh", match=m.MatchValue(value=True))]) \
            if c["kho"] == "hoso" else m.Filter(must=[m.FieldCondition(
                key="van_ban_id", match=m.MatchAny(any=list(T.van_ban_dung_duoc(kw["ngay_ap_dung"])[0])))])
        r = T._qd().query_points(c["kho"], query=m.SparseVector(indices=si, values=sv), using="sparse", limit=10,
                                 query_filter=flt, with_payload=True)
        t["sparse"] = [dict(p.payload, id=str(p.id), diem_rrf=round(p.score, 4)) for p in r.points]
        t2 = time.time()
        t["lai_rrf"] = T.tim(c["kho"], c["cau"], **kw)[:10]
        t3 = time.time()
        out.append({
            "cau_tim": c["cau"], "kho": c["kho"],
            "buoc_1_ma_hoa_BGE_M3": {"dense": {"so_chieu": len(dv), "8_gia_tri_dau": [round(x, 4) for x in dv[:8]]},
                                     "sparse_tu_va_trong_so": {a: round(b, 3) for a, b in
                                                               sorted(zip(tok, sv), key=lambda x: -x[1])}},
            "buoc_2_bo_loc_qdrant": _bo_loc(c),
            "buoc_3_ket_qua": {
                "dense": {"diem": "cosine", "giay": round(t1 - t0, 2),
                          "top10": [dict(hang=i + 1, diem=d["diem_rrf"], **gon(d, _dung(c, d))) for i, d in enumerate(t["dense"])]},
                "sparse": {"diem": "tích trọng số từ trùng", "giay": round(t2 - t1, 2),
                           "top10": [dict(hang=i + 1, diem=d["diem_rrf"], **gon(d, _dung(c, d))) for i, d in enumerate(t["sparse"])]},
                "lai_rrf": {"diem": "RRF = Σ 1/(k + hạng) trên dense top 100 + sparse top 100 (cách hệ thống dùng)",
                            "giay": round(t3 - t2, 2),
                            "top10": [dict(hang=i + 1, diem=d["diem_rrf"], **gon(d, _dung(c, d))) for i, d in enumerate(t["lai_rrf"])]}},
            "hang_doan_dung_dau_tien": {k: next((i + 1 for i, d in enumerate(v) if _dung(c, d)), None) for k, v in t.items()}})
    ghi("04_retrieval.json", {"_mo_ta": "Tầng tìm (rag/tim_kiem.py): 2 câu tìm thật – R1 trong kho luat, R2 trong kho "
                                        "hoso. 'dung' = đoạn chứa đáp án.", "cau": out})


def rerank_va_post():
    from config import NGAY_CHOT_DU_LIEU
    from db import truy_van as q
    from rag import ngu_canh
    from rag import tim_kiem as T
    T._bge(), T._rr()
    rr_out, post_out = [], []
    for c in (R1, R2):
        ds = T.tim(c["kho"], c["cau"], **c["loc"])
        t0 = time.time()
        rr = T.rerank(c["cau"], [dict(d) for d in ds], top=len(ds))
        giay = time.time() - t0
        rr_out.append({
            "cau_tim": c["cau"], "so_doan_vao": len(ds), "giay_rerank": round(giay, 2),
            "ket_qua": [{"hang_gop": i + 1, "hang_tim_lai": d["hang_tim"], "hang_rerank": d["hang_rerank"],
                         "logit_rerank": d["diem_rerank"], "diem_gop": d["diem_gop"], "giu": i < T.TOP_GIU,
                         "dung": _dung(c, d), "nhan": (f"{d.get('so_hieu')} Điều {d.get('dieu')} khoản {d.get('khoan')}"
                                                       if c["kho"] == "luat" else f"{d.get('ma_kh')} – {d.get('ten_giay')} – {d.get('muc')}"),
                         "noi_dung": than(d["text"])[:200]} for i, d in enumerate(rr)]})
        giu = rr[:T.TOP_GIU]
        mr = T.mo_rong(giu)
        post_out.append({"cau_tim": c["cau"],
                         "buoc_1_giu_sau_rerank": [gon(d, _dung(c, d), 150) for d in giu],
                         "buoc_2_doan_lien_ke_them": [dict(gon(d, None, 150), lien_ke_cua=d["lien_ke_cua"]) for d in mr
                                                      if d.get("lien_ke_cua")],
                         "tong_so_doan_sau_mo_rong": len(mr), "_docs": mr})
    ghi("05_rerank.json", {
        "_mo_ta": "Rerank (rag/tim_kiem.rerank): bge-reranker-v2-m3 chấm từng cặp (câu tìm, đoạn) -> logit; hạng gộp = "
                  f"1/({T.K_GOP} + hạng tìm lai) + 1/({T.K_GOP} + hạng rerank); giữ {T.TOP_GIU} đoạn đầu. Đủ 50 đoạn.",
        "cau": rr_out})
    docs = post_out[1]["_docs"] + post_out[0]["_docs"]
    db = [{"ham": "get_hop_dong", "args": {"ma_kh": "KH001"}, "ket_qua": q.get_hop_dong("KH001")}]
    khoi, bang = ngu_canh.dung({"docs": docs, "db_results": db, "ngay_tham_chieu": NGAY_CHOT_DU_LIEU})
    for p in post_out:
        p.pop("_docs")
    ghi("06_post_retrieval.json", {
        "_mo_ta": "Sau rerank: expand thêm đoạn liền kề (luật: ≤2 đoạn trước/sau cùng Điều; hồ sơ: 1 trước + 1 sau "
                  "cùng giấy), rồi rag/ngu_canh.dung() dựng khối nguồn có mã [D]/[H]/[L] đưa vào LLM. Khối nguồn ở "
                  "đây ghép CSDL hợp đồng KH001 + kết quả R2 + R1 (giống câu D1).",
        "mo_rong": post_out,
        "khoi_nguon": {"so_ky_tu": len(khoi), "ngan_sach": ngu_canh.NGAN_SACH, "tran_moi_doan": ngu_canh.TOI_DA_DOAN,
                       "tran_moi_ket_qua_csdl": ngu_canh.TOI_DA_DB,
                       "bang_ma_nguon": {k: {kk: vv for kk, vv in v.items() if kk in ("loai", "nhan", "ham", "args")}
                                         for k, v in bang.items()},
                       "noi_dung_day_du": khoi}})


def sinh_va_kiem():
    out = []
    for c in MP["do_thi"]["cau"]:
        out.append({"ma": c["ma"], "cau_hoi": c["cau"], "tong_giay": c["giay"], "so_lan_goi_llm": len(c["goi_llm"]),
                    "goi_llm": c["goi_llm"],
                    "cac_lan_generate_check": [{"nut": b["nut"], "giay": b["giay"], "vet": b["trace"],
                                                "check": b["ra"].get("check")} for b in c["buoc"]
                                               if b["nut"] in ("generate", "check", "sua_loi", "lam_lai")],
                    "check_cuoi": c.get("check"), "cau_tra_loi_cuoi": c.get("final")})
    ghi("07_sinh_va_kiem.json", {
        "_mo_ta": "generate (Qwen trên llama-server, cấu hình E) -> check: (1) code – mọi số có trong nguồn hoặc tính "
                  "lại đúng, mọi mã [..] tồn tại, số hiệu/Điều luật có trong kho và còn hiệu lực; (2) LLM soát khẳng "
                  "định không có căn cứ. Lỗi code -> sua_loi -> generate; lỗi LLM -> lam_lai -> rewrite; tối đa 2 lần.",
        "cau": out})


def langgraph():
    out = []
    for c in MP["do_thi"]["cau"]:
        out.append({"ma": c["ma"], "phien": c["phien"], "cau_hoi": c["cau"], "tong_giay": c["giay"],
                    "thu_tu_nut": [b["nut"] for b in c["buoc"]],
                    "tung_nut": [{"buoc": i + 1, "nut": b["nut"], "giay": b["giay"], "luc_giay": b["luc"],
                                  "ghi_vao_state": b["ra"], "vet": b["trace"]} for i, b in enumerate(c["buoc"])]})
    ghi("08_langgraph_trang_thai.json", {
        "_mo_ta": "Đồ thị rag/graph.py chế độ day_du. Mỗi phần tử = 1 nút chạy xong, 'ghi_vao_state' là phần cập nhật "
                  "nút đó trả về (ung_vien/docs rút gọn 8 đoạn đầu). tool_db/tool_hoso/tool_luat chạy song song "
                  "(Send). Phiên p1 có 2 lượt: D1 rồi D2 hỏi tiếp.",
        "do_thi_mermaid": MP["do_thi"]["mermaid"], "cau": out})


def danh_gia():
    from eval.metrics import GIAM_KHAO
    rows = {r["id"]: r for r in MP["danh_gia"]}
    vd = [rows[i] for i in ("HS01", "LU08", "LU14", "TD03", "KH15") if i in rows]

    def tb(k, rs):
        xs = [r.get(k) for r in rs if r.get(k) is not None]
        return round(sum(xs) / len(xs), 3) if xs else None
    nhom = {}
    for r in MP["danh_gia"]:
        nhom.setdefault(r["nhom"], []).append(r)
    ghi("09_danh_gia.json", {
        "_mo_ta": "Chấm cấu hình B (eval/metrics.py). Tương đương RAGAS: hit5/mrr10 ≈ context_precision, du_nguon10 ≈ "
                  "context_recall, dung/dung_so_lieu ≈ answer_correctness (so khớp số chính xác), faithfulness/relevance "
                  "≈ RAGAS faithfulness/answer_relevancy nhưng chấm thang 1–5 bằng LLM trên máy (thư viện ragas chưa cài).",
        "prompt_giam_khao_llm": GIAM_KHAO,
        "tong_hop_B": {k: tb(k, MP["danh_gia"]) for k in ("dung", "hit5", "mrr10", "du_nguon10", "trich_dung",
                                                          "faithfulness", "relevance", "giay")},
        "theo_nhom_B": {n: {"so_cau": len(rs), **{k: tb(k, rs) for k in ("dung", "hit5", "mrr10", "faithfulness")}}
                        for n, rs in nhom.items()},
        "chi_tang_tim_du_bo_BCD": MP.get("kiem_d") and {
            "B_dense": {"hit5": tb("hit5", [r["B"] for r in MP["tim_ca_bo"]]), "mrr10": tb("mrr10", [r["B"] for r in MP["tim_ca_bo"]])},
            "C_lai_rrf": {"hit5": tb("hit5", [r["C"] for r in MP["tim_ca_bo"]]), "mrr10": tb("mrr10", [r["C"] for r in MP["tim_ca_bo"]])},
            "D_hien_tai": MP["kiem_d"]["D_hien_tai"], "D_xep_lai_truoc_rerank": MP["kiem_d"]["D_xep_lai"]},
        "vi_du_tung_cau": vd})


def main():
    for f in (chunking_hoso, chunking_luat, pre_retrieval, retrieval, rerank_va_post, sinh_va_kiem, langgraph, danh_gia):
        f()
    print("Thư mục:", OUT)


if __name__ == "__main__":
    main()
