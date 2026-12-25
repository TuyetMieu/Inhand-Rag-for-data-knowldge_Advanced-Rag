HUONG_DAN = """Chạy RIÊNG từng tầng của pipeline trên dữ liệu thật, in kết quả ra màn hình để tự đối chiếu.

  Tầng                 Lệnh (trong D:\\group_project_v2\\bds_rag, thêm  .venv\\Scripts\\python -X utf8 -m eval.thu_tang  phía trước)
  ------------------   -------------------------------------------------------------------------------------------------
  Chunking             chunk --kh KH001 --giay "đặt cọc" [--naive] [--day-du]
                       chunk --van-ban luat_kdbds_2023 --dieu 23 [--naive]
  Mã hóa (embedding)   ma_hoa --cau "tiền đặt cọc tối đa"                 (vector dense + các từ sparse nặng nhất)
  Pre-retrieval        pre --cau "KH001 đóng cọc vậy có đúng luật không?"  (rewrite + plan bằng đồ thị thật, dừng sau plan)
                       pre --truoc "KH001 đóng cọc vậy có đúng luật không?" --cau "Còn KH002 thì sao?"   (câu hỏi tiếp)
  Retrieval            tim --kho luat --cau "..." [--ngay 2025-03-10] [--cach dense|sparse|lai|ca_ba] [--top 10] [--dung "cụm"]
                       tim --kho hoso --kh KH001 --cau "..." [--stage 1] [--du-kien]
  Reranking            rerank --kho luat --cau "..." [--hien 15] [--dung "cụm"]
  Post-retrieval       mo_rong --kho hoso --kh KH001 --cau "..."          (rerank -> giữ 8 -> thêm đoạn liền kề)
                       ngu_canh --kho luat --cau "..." [--db get_hop_dong:KH001]   (khối nguồn đưa vào LLM)
  Từng nút đồ thị      do_thi --cau "..." --den rewrite|plan|tool_hoso|rerank|expand|grade|generate|check|finalize
  OCR                  ocr --file demo/bo_thu_ocr/phieu_thu_coc_KH036_scan.pdf --dap-an demo/bo_thu_ocr/phieu_thu_coc_KH036_scan.dap_an.txt
  Đánh giá (RAGAS)     cham --cau-hinh B --id LU08 [--llm]                (chấm 1 câu đã chạy: code + giám khảo LLM)

Cần: Qdrant (mọi lệnh trừ chunk, cham), llama-server (pre, do_thi, cham --llm), PostgreSQL (pre, do_thi, --db).
Chỉ ĐỌC dữ liệu: không ghi vào Qdrant, CSDL hay file nào.
"""
import argparse
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("TQDM_DISABLE", "1")

W = 110


def tieu_de(s):
    print("\n" + "═" * W + "\n" + s + "\n" + "═" * W)


def cat(s, n=160):
    s = (s or "").replace("\n", " ⏎ ")
    return s if len(s) <= n else s[:n] + "…"


def than(t):
    return t.split("\n", 1)[1] if t.startswith("[") and "\n" in t else t


def nhan(d):
    if d.get("collection") == "luat":
        return f"{d.get('so_hieu') or d.get('van_ban_id')} Điều {d.get('dieu') or '-'}" + (
            f" k{d.get('khoan')}" if d.get("khoan") else "")
    return f"{d.get('ma_kh')} – {d.get('ten_giay')}" + (f" ({d.get('muc')})" if d.get("muc") else "")


def la_dung(d, cum):
    return bool(cum) and cum.lower() in (d.get("text") or "").lower()


def lenh_chunk(a):
    kho = "luat" if a.van_ban else "hoso"
    ds = [json.loads(x) for x in open(os.path.join(ROOT, "data", "chunks", f"{kho}.jsonl"), encoding="utf-8")]
    if kho == "luat":
        ds = [d for d in ds if d["van_ban_id"] == a.van_ban and (not a.dieu or str(d.get("dieu")) == str(a.dieu))]
    else:
        ds = [d for d in ds if a.kh in (d.get("ds_ma_kh") or [d.get("ma_kh")])
              and (not a.giay or a.giay.lower() in (d.get("ten_giay") or "").lower())]
    if not ds:
        print("Không có đoạn nào khớp.")
        return
    theo_giay = {}
    for d in ds:
        theo_giay.setdefault(d.get("sha256") or d["van_ban_id"], []).append(d)
    for k, g in list(theo_giay.items())[:a.toi_da]:
        g.sort(key=lambda d: d["stt"])
        d0 = g[0]
        tieu_de(f"CẮT THEO CẤU TRÚC – {d0.get('ten_giay') or d0.get('ten_van_ban')} – {len(g)} đoạn"
                + (f" (giấy có tổng {d0.get('so_doan')} đoạn)" if d0.get("so_doan") else ""))
        for d in g:
            t = than(d["text"])
            print(f"\n#{d['stt']}  {len(t)} ký tự  | dòng ngữ cảnh: {d['text'].split(chr(10), 1)[0]}")
            print(t if a.day_du else "   " + cat(t, 300))
        print("\nPayload (metadata trong Qdrant) của đoạn đầu:")
        print(json.dumps({x: v for x, v in d0.items() if x != "text"}, ensure_ascii=False, indent=1))
        if a.naive:
            from eval.naive import CAT, CHONG, cat_naive
            nv = [d for d in cat_naive() if (d.get("sha256") or d.get("van_ban_id")) == k]
            if kho == "luat" and a.dieu:
                nv = [d for d in nv if re.search(rf"Điều {a.dieu}\.", d["text"])]
            tieu_de(f"NAIVE {CAT}/{CHONG} – cùng tài liệu – {len(nv)} đoạn" + (f" có chứa Điều {a.dieu}" if a.dieu else ""))
            for d in nv:
                khac = sorted(set(re.findall(r"Điều (\d+)\.", d["text"])) - {str(a.dieu)}) if a.dieu else []
                print(f"\n#{d['stt']}  {len(d['text'])} ký tự" + (f"  ⚠ lẫn Điều {', '.join(khac)}" if khac else ""))
                print(d["text"] if a.day_du else "   " + cat(d["text"], 300))


def lenh_ma_hoa(a):
    from rag import tim_kiem as T
    t0 = time.time()
    T._bge()
    t1 = time.time()
    dv, si, sv = T.ma_hoa(a.cau)
    tok = T._bge().tokenizer.convert_ids_to_tokens(si)
    tieu_de(f"BGE-M3 – «{a.cau}» (nạp mô hình {t1 - t0:.1f} s, mã hóa {time.time() - t1:.2f} s)")
    print(f"Dense: {len(dv)} chiều, chuẩn hóa L2. 8 giá trị đầu: {[round(x, 4) for x in dv[:8]]}")
    print(f"Sparse: {len(si)} từ có trọng số (dùng cho tìm theo từ khóa):")
    for t, w in sorted(zip(tok, sv), key=lambda x: -x[1])[:25]:
        print(f"   {t:<20} {w:.3f}  " + "█" * int(w * 40))


def _loc(a):
    if a.kho == "hoso":
        return {"ma_kh": a.kh, "stage": a.stage, "tranche": a.dot, "du_kien": a.du_kien}
    return {"ngay_ap_dung": a.ngay}


def _in_top(ds, cum, diem="diem_rrf", n=10):
    for i, d in enumerate(ds[:n], 1):
        print(f"{i:>3}. {'✓' if la_dung(d, cum) else ' '} [{d.get(diem)}] {nhan(d)}\n       {cat(than(d.get('text', '')), 150)}")


def _sparse(a):
    from qdrant_client import models as m
    from rag import tim_kiem as T
    _, si, sv = T.ma_hoa(a.cau)
    dk = []
    if a.kho == "hoso":
        if a.kh:
            dk.append(m.FieldCondition(key="ds_ma_kh", match=m.MatchAny(any=[a.kh])))
        if a.stage:
            dk.append(m.FieldCondition(key="stage", match=m.MatchValue(value=int(a.stage))))
        if not a.du_kien:
            dk.append(m.FieldCondition(key="da_phat_sinh", match=m.MatchValue(value=True)))
    else:
        dd, _ = T.van_ban_dung_duoc(a.ngay)
        dk.append(m.FieldCondition(key="van_ban_id", match=m.MatchAny(any=list(dd))))
    r = T._qd().query_points(a.kho, query=m.SparseVector(indices=si, values=sv), using="sparse", limit=a.top,
                             query_filter=m.Filter(must=dk), with_payload=True)
    return [dict(p.payload, id=str(p.id), diem_rrf=round(p.score, 4)) for p in r.points]


def lenh_tim(a):
    from rag import tim_kiem as T
    if a.kho == "luat":
        dd, ngay = T.van_ban_dung_duoc(a.ngay)
        loai = sorted(v["id"] for v in T._registry()["van_ban"] if v["id"] not in dd)
        print(f"Văn bản dùng được tại ngày {ngay}: {len(dd)}; bị loại (hết/chưa hiệu lực hoặc chưa có): {loai or '–'}")
    T._bge()
    cach = ["dense", "sparse", "lai"] if a.cach == "ca_ba" else [a.cach]
    for c in cach:
        t0 = time.time()
        if c == "dense":
            ds = T.tim(a.kho, a.cau, chi_dense=True, top=a.top, **_loc(a))
        elif c == "sparse":
            ds = _sparse(a)
        else:
            ds = T.tim(a.kho, a.cau, top=max(a.top, 50), **_loc(a))
        tieu_de(f"TÌM {c.upper()} – kho {a.kho} – lọc {_loc(a)} – {time.time() - t0:.2f} s "
                f"(điểm: {'cosine' if c == 'dense' else 'tích trọng số từ' if c == 'sparse' else 'RRF'})")
        _in_top(ds, a.dung, n=a.top)


def _rerank(a):
    from rag import tim_kiem as T
    T._bge(), T._rr()
    t0 = time.time()
    ds = T.tim(a.kho, a.cau, **_loc(a))
    t1 = time.time()
    rr = T.rerank(a.cau, [dict(d) for d in ds], top=len(ds))
    return ds, rr, t1 - t0, time.time() - t1


def lenh_rerank(a):
    from rag.tim_kiem import K_GOP, TOP_GIU
    ds, rr, tt, tr = _rerank(a)
    tieu_de(f"RERANK – {len(ds)} đoạn tìm lai ({tt:.2f} s) -> bge-reranker ({tr:.2f} s) -> hạng gộp "
            f"1/({K_GOP}+hạng tìm) + 1/({K_GOP}+hạng rerank), giữ {TOP_GIU}")
    print(f"{'gộp':>4} {'tìm':>4} {'rerank':>6} {'logit':>7} {'điểm gộp':>9}   đoạn")
    for i, d in enumerate(rr[:a.hien], 1):
        dc = d["hang_tim"] - i
        print(f"{i:>4} {d['hang_tim']:>4} {d['hang_rerank']:>6} {d['diem_rerank']:>7} {d['diem_gop']:>9}   "
              f"{'✓' if la_dung(d, a.dung) else ' '} {('↑' + str(dc)) if dc > 0 else ('↓' + str(-dc)) if dc < 0 else '='} "
              f"{nhan(d)}")
        if i == TOP_GIU:
            print("     " + "-" * 40 + f" ✂ chỉ giữ {TOP_GIU} đoạn trên cho generate")


def lenh_mo_rong(a):
    from rag import tim_kiem as T
    _, rr, _, _ = _rerank(a)
    giu = rr[:T.TOP_GIU]
    t0 = time.time()
    mr = T.mo_rong(giu)
    tieu_de(f"MỞ RỘNG – {len(giu)} đoạn giữ -> {len(mr)} đoạn ({time.time() - t0:.2f} s): luật thêm ≤2 đoạn trước/sau "
            "cùng Điều, hồ sơ thêm 1 trước + 1 sau cùng giấy")
    goc = {d["id"]: d for d in giu}
    for d in giu:
        print(f"  ● {nhan(d)} (stt {d.get('stt')})")
        for x in mr:
            if x.get("lien_ke_cua") == d["id"]:
                print(f"      + liền kề stt {x.get('stt')}: {cat(than(x['text']), 120)}")
    print(f"\nĐoạn liền kề thêm vào: {sum(1 for x in mr if x.get('lien_ke_cua') in goc)}")


def lenh_ngu_canh(a):
    from config import NGAY_CHOT_DU_LIEU
    from db import truy_van as q
    from rag import ngu_canh
    from rag import tim_kiem as T
    _, rr, _, _ = _rerank(a)
    docs = T.mo_rong(rr[:T.TOP_GIU])
    db = []
    for x in a.db or []:
        ham, ma = x.split(":")
        db.append({"ham": ham, "args": {"ma_kh": ma}, "ket_qua": getattr(q, ham)(ma)})
    khoi, bang = ngu_canh.dung({"docs": docs, "db_results": db, "ngay_tham_chieu": NGAY_CHOT_DU_LIEU})
    tieu_de(f"KHỐI NGUỒN đưa vào generate – {len(khoi)} ký tự / ngân sách {ngu_canh.NGAN_SACH}, {len(bang)} mã nguồn")
    print(khoi if a.day_du else khoi[:4000] + ("\n…(thêm --day-du để in hết)" if len(khoi) > 4000 else ""))
    print("\nBảng mã: " + ", ".join(f"{k}={v.get('nhan') or v.get('ham')}" for k, v in bang.items()))


NUT = ["bat_dau", "rewrite", "plan", "clarify", "tool_db", "tool_hoso", "tool_luat", "rerank", "expand", "grade",
       "lap_tim", "generate", "check", "sua_loi", "lam_lai", "finalize"]
HIEN = {"rewrite": ["rewritten"], "plan": ["khach", "plan", "clarify"], "tool_db": ["db_results"],
        "tool_hoso": ["ung_vien"], "tool_luat": ["ung_vien"], "rerank": ["ung_vien"], "expand": ["docs"],
        "grade": ["grade", "missing"], "generate": ["answer"], "check": ["check"], "finalize": ["final"],
        "clarify": ["final"]}


def _gon(k, v):
    if k in ("ung_vien", "docs") and isinstance(v, list):
        return "\n".join(f"   {i:>2}. [{d.get('sq_id')}] {nhan(d)} rrf={d.get('diem_rrf')}"
                         + (f" rerank={d.get('diem_rerank')} gộp={d.get('diem_gop')}" if d.get("diem_gop") else "")
                         + (" (liền kề)" if d.get("lien_ke_cua") else "") for i, d in enumerate(v[:20], 1)) \
            + (f"\n   … tổng {len(v)} đoạn" if len(v) > 20 else "")
    if k == "db_results" and isinstance(v, list):
        return "\n".join(f"   {r['ham']}({r['args']}): {cat(json.dumps(r.get('ket_qua'), ensure_ascii=False, default=str), 600)}"
                         for r in v)
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False, indent=1, default=str)
    return str(v)


def _chay_do_thi(a, den):
    from rag.graph import _vao, dung_do_thi, hoi
    app = dung_do_thi(a.che_do)
    phien = f"thu_{int(time.time())}"
    cfg = {"configurable": {"thread_id": phien}, "recursion_limit": 80}
    if a.truoc:
        print(f"(chạy trước câu «{a.truoc}» trong cùng phiên để có lịch sử…)")
        hoi(app, a.truoc, thread_id=phien, che_do=a.che_do)
    t0, tr = time.time(), time.time()
    for cap in app.stream(_vao(a.cau, a.che_do, None), config=cfg, stream_mode="updates",
                          interrupt_after=[den] if den != "finalize" else None):
        for nut, v in cap.items():
            if nut.startswith("__"):
                continue
            tieu_de(f"NÚT {nut}  (+{time.time() - tr:.1f} s, tổng {time.time() - t0:.1f} s)")
            tr = time.time()
            tv = (v or {}).get("trace")
            for t in (tv if isinstance(tv, list) else ["xóa các trường của lượt trước"]):
                print("  vết: " + cat(t, 600))
            if a.chi_tiet or nut == den:
                for k in HIEN.get(nut, []):
                    if k in (v or {}):
                        print(f"  {k}:\n{_gon(k, v[k])}")
    st = app.get_state(cfg)
    print(f"\n■ Dừng sau nút «{den}». Nút kế tiếp sẽ chạy: {list(st.next) or 'END'}  · tổng {time.time() - t0:.1f} s")
    return st.values


def lenh_pre(a):
    _chay_do_thi(a, "plan")


def lenh_do_thi(a):
    _chay_do_thi(a, a.den)


def lenh_ocr(a):
    from app.hang_doi import doan_truong
    from ingest.nap_bo_sung import trich_chu
    t0 = time.time()
    kq = trich_chu(a.file)
    chu = "\n".join(k["text"] for k in kq["khoi"])
    tieu_de(f"OCR – {os.path.basename(a.file)} – {kq['nguon_chu']} – {len(kq['khoi'])} khối/trang – "
            f"{time.time() - t0:.1f} s – độ tin cậy TB {kq.get('tin_cay')}")
    print(chu if a.day_du else chu[:2500] + ("\n…(thêm --day-du để in hết)" if len(chu) > 2500 else ""))
    tieu_de("TRƯỜNG ĐOÁN TỰ ĐỘNG (nhân viên sửa lại ở bước Duyệt)")
    print(json.dumps(doan_truong(chu, os.path.basename(a.file)), ensure_ascii=False, indent=1))
    if a.dap_an:
        from collections import Counter
        from ingest.ocr_bench import SO, _lev, _norm, _tu
        g, t = _norm(open(a.dap_an, encoding="utf-8").read().replace("=== Trang ===", " ")), _norm(chu)
        cg, ct = Counter(_tu(g)), Counter(_tu(t))
        so = SO.findall(g)
        tieu_de("SO VỚI ĐÁP ÁN")
        print(f"CER (tỷ lệ ký tự sai)      : {100 * _lev(g, t) / max(len(g), 1):.2f}%")
        print(f"Từ đúng                    : {100 * sum(min(n, ct[w]) for w, n in cg.items()) / max(sum(cg.values()), 1):.2f}%")
        print(f"Số tiền/CCCD/số dài đúng   : {sum(1 for n in so if n in t)}/{len(so)}"
              + (f"  sai: {[n for n in so if n not in t][:8]}" if any(n not in t for n in so) else ""))


def lenh_cham(a):
    from eval.metrics import cham_code, cham_llm
    from eval.run_eval import doc_cau_hoi, doc_kq
    q = {x["id"]: x for x in doc_cau_hoi()}[a.id]
    r = doc_kq(a.cau_hinh).get(a.id)
    if not r:
        print(f"Cấu hình {a.cau_hinh} chưa chạy câu {a.id}.")
        return
    tieu_de(f"{a.id} ({q['nhom']}) – cấu hình {a.cau_hinh}")
    for k in ("cau_hoi", "dap_an", "so_lieu_then_chot", "khong_duoc_co", "nguon_dung", "chua_biet", "can_hoi_lai"):
        print(f"  {k:<18}: {q[k]}")
    print("\n  Top nguồn hệ thống đưa vào LLM:")
    for i, d in enumerate(r["docs"][:10], 1):
        print(f"   {i:>2}. {nhan(d)}")
    print("\n  Câu trả lời:\n" + "\n".join("   " + x for x in (r["answer"] or "").splitlines()))
    tieu_de("CHẤM BẰNG CODE (≈ RAGAS context_precision/recall, answer_correctness)")
    print(json.dumps(cham_code(q, r), ensure_ascii=False, indent=1))
    if a.llm:
        tieu_de("GIÁM KHẢO LLM (≈ RAGAS faithfulness, answer_relevancy; thang 1–5)")
        print(json.dumps(cham_llm(q, r), ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=HUONG_DAN, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="lenh", required=True)

    p = sp.add_parser("chunk")
    p.add_argument("--kh", default="KH001")
    p.add_argument("--giay")
    p.add_argument("--van-ban")
    p.add_argument("--dieu")
    p.add_argument("--naive", action="store_true")
    p.add_argument("--day-du", action="store_true")
    p.add_argument("--toi-da", type=int, default=3, help="số giấy in tối đa")

    p = sp.add_parser("ma_hoa")
    p.add_argument("--cau", required=True)

    for ten in ("tim", "rerank", "mo_rong", "ngu_canh"):
        p = sp.add_parser(ten)
        p.add_argument("--cau", required=True)
        p.add_argument("--kho", choices=["hoso", "luat"], required=True)
        p.add_argument("--kh")
        p.add_argument("--stage")
        p.add_argument("--dot")
        p.add_argument("--du-kien", action="store_true", help="hồ sơ: lấy cả giấy chưa phát sinh tại ngày chốt")
        p.add_argument("--ngay", help="luật: ngày áp dụng YYYY-MM-DD (mặc định ngày chốt dữ liệu)")
        p.add_argument("--dung", help="cụm từ của đoạn đúng, để đánh dấu ✓")
        p.add_argument("--top", type=int, default=10)
        p.add_argument("--hien", type=int, default=15)
        p.add_argument("--cach", choices=["dense", "sparse", "lai", "ca_ba"], default="ca_ba")
        p.add_argument("--db", nargs="*", help="ngu_canh: thêm kết quả CSDL, vd get_hop_dong:KH001")
        p.add_argument("--day-du", action="store_true")

    for ten in ("pre", "do_thi"):
        p = sp.add_parser(ten)
        p.add_argument("--cau", required=True)
        p.add_argument("--truoc", help="câu hỏi trước trong cùng phiên (để thử hỏi tiếp)")
        p.add_argument("--che-do", default="day_du", choices=["thang", "grade", "day_du"])
        p.add_argument("--chi-tiet", action="store_true", help="in đầu ra của mọi nút, không chỉ nút dừng")
        if ten == "do_thi":
            p.add_argument("--den", default="finalize", choices=NUT)

    p = sp.add_parser("ocr")
    p.add_argument("--file", required=True)
    p.add_argument("--dap-an", help="file .txt chữ đúng để đo CER")
    p.add_argument("--day-du", action="store_true")

    p = sp.add_parser("cham")
    p.add_argument("--cau-hinh", default="B")
    p.add_argument("--id", required=True)
    p.add_argument("--llm", action="store_true")

    a = ap.parse_args()
    globals()["lenh_" + a.lenh](a)


if __name__ == "__main__":
    main()
