import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pandas as pd

from eval.metrics import cham
from eval.run_eval import CAU_HINH

OUT = os.path.join(ROOT, "eval", "report.xlsx")
HINH = os.path.join(ROOT, "eval", "bieu_do")
TEN_CH = {"A": "A. Naive", "B": "B. + cắt theo Điều/mục, lọc", "C": "C. + hybrid", "D": "D. + rerank",
          "E": "E. + router 3 công cụ", "F": "F. + grade, tìm lại", "G": "G. + tự kiểm tra"}
TEN_NHOM = {"tien_do": "Tiến độ", "ho_so": "Hồ sơ", "luat": "Luật", "ket_hop": "Kết hợp", "ngoai_pham_vi": "Ngoài phạm vi"}
CHI_SO = [("dung", "Tỷ lệ đúng"), ("hit5", "Hit@5"), ("mrr10", "MRR@10"), ("du_nguon10", "Đủ nguồn@10"),
          ("trich_dung", "Trích dẫn đúng"), ("co_so_lieu_cam", "Dùng số liệu luật cũ"),
          ("faith_ragas", "Faithfulness RAGAS (0–1)"), ("relevancy_ragas", "Answer relevancy RAGAS (0–1)"),
          ("faithfulness", "Faithfulness (1–5)"), ("relevance", "Relevance (1–5)"),
          ("giay", "Thời gian TB (giây)"), ("so_lan_llm", "Số lần gọi LLM TB"),
          ("retrieval_loops", "Vòng tìm lại TB"), ("answer_loops", "Vòng sinh lại TB")]
MAU = "#257de0"


def tong_hop(df):
    rows = []
    for ch, g in df.groupby("cau_hinh"):
        r = {"Cấu hình": TEN_CH[ch], "Số câu": len(g)}
        for k, ten in CHI_SO:
            if k in g:
                v = g[k].dropna()
                r[ten] = round(v.mean(), 3) if len(v) else None
        rows.append(r)
    return pd.DataFrame(rows)


def bieu_do(th):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(HINH, exist_ok=True)
    plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#9aa0a6", "axes.labelcolor": "#3c4043",
                         "xtick.color": "#3c4043", "ytick.color": "#3c4043"})
    nhan = [c.split(".")[0] for c in th["Cấu hình"]]
    ve = [("Tỷ lệ đúng", True), ("Hit@5", True), ("MRR@10", True), ("Trích dẫn đúng", True),
          ("Faithfulness RAGAS (0–1)", True), ("Thời gian TB (giây)", False)]
    ve = [(t, p) for t, p in ve if t in th and th[t].notna().any()]
    fig, axs = plt.subplots(2, 3, figsize=(13, 7), dpi=150)
    for ax, (t, phan_tram) in zip(axs.flat, ve):
        y = th[t].fillna(0) * (100 if phan_tram else 1)
        b = ax.bar(nhan, y, color=MAU, width=0.6, edgecolor="white", linewidth=2)
        for r, v in zip(b, y):
            ax.text(r.get_x() + r.get_width() / 2, v, f"{v:.0f}%" if phan_tram else f"{v:.1f}", ha="center",
                    va="bottom", fontsize=9, color="#3c4043")
        ax.set_title(t, loc="left", fontsize=11, color="#202124")
        ax.grid(axis="y", color="#e8eaed", linewidth=0.8)
        ax.set_axisbelow(True)
        if phan_tram:
            ax.set_ylim(0, 105)
    for ax in list(axs.flat)[len(ve):]:
        ax.axis("off")
    fig.suptitle("So sánh 7 cấu hình A → G (65 câu)", x=0.01, ha="left", fontsize=13, color="#202124")
    fig.tight_layout()
    fig.savefig(os.path.join(HINH, "so_sanh_cau_hinh.png"))
    plt.close(fig)


def main():
    dung_llm = "--khong-llm" not in sys.argv
    chi_dem = "--chi-dem" in sys.argv
    df = pd.DataFrame([r for ch in CAU_HINH for r in cham(ch, dung_llm, chi_dem=chi_dem)])
    if df.empty:
        raise SystemExit("Chưa có kết quả")
    th = tong_hop(df)
    nhom = df.pivot_table(index="cau_hinh", columns="nhom", values="dung", aggfunc="mean").round(3)
    nhom = nhom.rename(index=TEN_CH, columns=TEN_NHOM).reset_index().rename(columns={"cau_hinh": "Cấu hình"})
    tach = df.assign(Bộ=df["da_dung_chinh"].map({True: "11 câu đã dùng chỉnh", False: "54 câu mới"})).pivot_table(
        index="cau_hinh", columns="Bộ", values="dung", aggfunc="mean").round(3)
    tach = tach.rename(index=TEN_CH).reset_index().rename(columns={"cau_hinh": "Cấu hình"})
    ghi_chu = pd.DataFrame({"Ghi chú": [
        "Cùng 65 câu (eval/questions.xlsx), cùng LLM trên máy (llama-server cấu hình E), cùng prompt generate.",
        "A–D không có router/CSDL/bộ nhớ hội thoại: câu tiến độ chỉ đúng nếu giấy tờ có ghi; câu hỏi tiếp và câu mơ hồ "
        "không được xử lý.",
        "Hit@5, MRR@10, Đủ nguồn@10: theo thứ tự đoạn đưa vào generate; nguồn CSDL tính hạng 1 khi router gọi đúng hàm "
        "cho đúng khách. Câu không có nguồn đúng (văn bản chưa có trong kho, ngoài phạm vi) không tính.",
        "Tỷ lệ đúng: câu thường = có đủ số liệu then chốt và không có số liệu của luật đã hết hiệu lực; câu 'chưa biết' "
        "= nói chưa biết/chưa có + nêu văn bản còn thiếu; câu mơ hồ = hỏi lại.",
        "Faithfulness RAGAS (0–1) = số khẳng định có căn cứ trong ngữ cảnh / tổng khẳng định (LLM tách và xét từng "
        "khẳng định). Answer relevancy RAGAS (0–1) = cosine BGE-M3 giữa câu hỏi gốc và 3 câu hỏi LLM suy ngược từ câu "
        "trả lời; trả lời né tránh = 0; câu 'chưa biết' và câu cần hỏi lại không tính.",
        "Giám khảo là chính LLM trên máy (thiên lệch 'tự chấm mình'); điểm 1–5 cũ giữ để so. Số đo chính là các chỉ số "
        "chấm bằng code. Ô trống = cấu hình chưa được giám khảo chấm.",
        "11 câu đánh dấu da_dung_chinh đã dùng để chỉnh ở Phần 4: xem sheet 'Câu mới – đã chỉnh' để so riêng.",
    ]})
    with pd.ExcelWriter(OUT, engine="openpyxl") as w:
        th.to_excel(w, sheet_name="Tổng hợp", index=False)
        nhom.to_excel(w, sheet_name="Theo nhóm", index=False)
        tach.to_excel(w, sheet_name="Câu mới – đã chỉnh", index=False)
        df.to_excel(w, sheet_name="Chi tiết", index=False)
        ghi_chu.to_excel(w, sheet_name="Ghi chú", index=False)
        for ws in w.book.worksheets:
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(
                    60, max(10, max(len(str(c.value or "")) for c in col) + 2))
            ws.freeze_panes = "B2"
    bieu_do(th)
    print(th.to_string())
    print("Đã ghi", OUT, "và", HINH)


if __name__ == "__main__":
    main()
