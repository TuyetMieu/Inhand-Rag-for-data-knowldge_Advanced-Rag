import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rag import llm
from rag.graph import dung_do_thi, hoi

BO = {
    "mau": [
        ("mau1", "p1", "KH001 đóng cọc vậy có đúng luật không?"),
        ("mau2", "p2", "KH002 đóng cọc vậy có đúng luật không?"),
        ("mau3a", "p3", "Lãi chậm bàn giao trong HĐMB của KH001 tính thế nào?"),
        ("mau3b", "p3", "Còn KH002 thì sao?"),
        ("mau4", "p4", "CĐT được thu tối đa bao nhiêu phần trăm giá trị hợp đồng trước khi bàn giao nhà?"),
    ],
    "nhom": [
        ("P_KH031", "n1", "KH031 đã nhận sổ hồng chưa, nhận ngày nào?"),
        ("A_KH003", "n2", "KH003 đang ở bước nào và bước tiếp theo là gì?"),
        ("C_KH005", "n3", "KH005 còn bao nhiêu ngày nữa thì hết hạn nộp hồ sơ sang tên?"),
        ("E1_KH013", "n4", "KH013 đã đóng đến đợt mấy, còn phải nộp bao nhiêu?"),
        ("E2_KH010", "n5", "Khoản vay của KH010 đã giải ngân chưa? Vướng ở đâu?"),
        ("E5_KH029", "n6", "Hồ sơ KH029 đang vướng gì và cần làm gì tiếp?"),
    ],
}


def chay(app, ten, phien, cau, che_do):
    n = len(llm.THONG_KE)
    t0 = time.time()
    kq = hoi(app, cau, thread_id=phien, che_do=che_do)
    giay = time.time() - t0
    tk = llm.THONG_KE[n:]
    out = {"ten": ten, "phien": phien, "cau": cau, "che_do": che_do, "giay": round(giay, 1),
           "so_lan_llm": len(tk), "token_vao": sum(x["vao"] or 0 for x in tk), "token_ra": sum(x["ra"] or 0 for x in tk),
           "rewritten": kq.get("rewritten"), "plan": kq.get("tat_ca_cau_con"), "grade": kq.get("grade"),
           "retrieval_loops": kq.get("retrieval_loops"), "answer_loops": kq.get("answer_loops"),
           "check": kq.get("check"), "final": kq.get("final"), "citations": kq.get("citations"),
           "trace": kq.get("trace")}
    print("=" * 100)
    print(f"[{ten}] {cau}   ({giay:.0f}s, {len(tk)} lần gọi LLM, {out['token_vao']} token vào)")
    print("-" * 100)
    print("\n".join("  · " + x for x in kq.get("trace") or []))
    print("-" * 100)
    print(kq.get("final"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--che-do", default="day_du", choices=["thang", "day_du"])
    ap.add_argument("--bo", nargs="*", default=[])
    ap.add_argument("--cau")
    ap.add_argument("--chi", nargs="*", help="chỉ chạy các câu có tên này")
    a = ap.parse_args()
    app = dung_do_thi(a.che_do)
    ds = [x for b in a.bo for x in BO[b]] + ([("cau", "cau", a.cau)] if a.cau else [])
    if a.chi:
        ds = [x for x in ds if x[0] in a.chi]
    kq = [chay(app, ten, f"{a.che_do}_{ph}", cau, a.che_do) for ten, ph, cau in ds]
    os.makedirs(os.path.join(ROOT, "data", "chay_thu"), exist_ok=True)
    p = os.path.join(ROOT, "data", "chay_thu", f"{a.che_do}_{'_'.join(a.bo) or 'cau'}.json")
    json.dump(kq, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\nĐã ghi {p}; tổng {sum(x['giay'] for x in kq):.0f}s cho {len(kq)} câu")


if __name__ == "__main__":
    main()
