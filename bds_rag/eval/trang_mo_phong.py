import html
import json
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SRC = os.path.join(ROOT, "eval", "mo_phong.json")
OUT = os.path.join(ROOT, "eval", "mo_phong.html")
MAU = "#257de0"
NA = "[chưa có dữ liệu]"
TEN_NHOM = {"tien_do": "Tiến độ", "ho_so": "Hồ sơ", "luat": "Luật", "ket_hop": "Kết hợp",
            "ngoai_pham_vi": "Ngoài phạm vi"}


def e(x):
    return html.escape("" if x is None else str(x))


def so(x, nd=0):
    if x is None:
        return "–"
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pt(x):
    return "–" if x is None else f"{x * 100:.0f}%"


def tb(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


TANG = {"pre": ("#e6f1fb", "#185fa5"), "tim": ("#e1f5ee", "#0f6e56"), "post": ("#faeeda", "#854f0b"),
        "sinh": ("#f3e8fb", "#6a3a91"), "kho": ("#f1efe8", "#5f5e5a"), "dau": ("#ffffff", "#2c2c2a")}


def hop(x, y, w, h, dong, tang="kho", dam=None, title=None):
    nen, vien = TANG[tang]
    s = (f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{nen}" stroke="{vien}" stroke-width="1.2"/>')
    if title:
        s = s.replace("<g>", f"<g><title>{e(title)}</title>", 1)
    n = len(dong)
    for i, t in enumerate(dong):
        yy = y + h / 2 + (i - (n - 1) / 2) * 15 + 4
        fw = ' font-weight="600"' if i == 0 else ""
        cl = vien if i == 0 else "#2c2c2a"
        s += f'<text x="{x + w / 2}" y="{yy}" text-anchor="middle" font-size="{12 if i == 0 else 11}"{fw} fill="{cl}">{e(t)}</text>'
    if dam:
        s += (f'<rect x="{x + w - 34}" y="{y - 9}" width="40" height="18" rx="9" fill="{MAU}"/>'
              f'<text x="{x + w - 14}" y="{y + 4}" text-anchor="middle" font-size="11" fill="#fff">{e(dam)}</text>')
    return s + "</g>"


def mui(pts, nhan=None, net=False, mau="#5f5e5a", nhan_xy=None):
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    s = (f'<path d="{d}" fill="none" stroke="{mau}" stroke-width="1.4" marker-end="url(#mt)"'
         + (' stroke-dasharray="5 4"' if net else "") + "/>")
    if nhan:
        x, y = nhan_xy or ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2 - 5)
        s += f'<text x="{x}" y="{y}" font-size="10.5" fill="#5f5e5a" text-anchor="middle">{e(nhan)}</text>'
    return s


def svg(w, h, body):
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="Segoe UI,Arial,sans-serif"><defs><marker id="mt" viewBox="0 0 10 10" refX="9" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#5f5e5a"/>'
            f'</marker></defs>{body}</svg>')


def so_do_luong(d):
    ck = d["chunking"]["cau_truc"]
    W, bw, bh, gap = 1180, 148, 74, 24
    b = ""
    lanes = [
        ("① Nạp hồ sơ và luật (chạy 1 lần, khi dữ liệu đổi thì nạp lại)", 30, [
            (["dataset/", "Mock Data 6.034 docx", "37 xlsx · 18 file luật"], "kho"),
            (["tools/kiem_ke.py", "data_manifest.csv", "sha256, khử trùng, loại"], "kho"),
            (["ingest/extract", "python-docx · PyMuPDF", "scan → Tesseract OCR"], "kho"),
            (["ingest/clean", "bỏ header Công báo,", "chữ ký số, số trang"], "kho"),
            (["ingest/chunk.py", "luật: Điều → khoản", "hồ sơ: Điều/mục ≤1.800"], "kho"),
            (["ingest/embed.py", "BGE-M3 fp16 (GPU)", "dense 1024 + sparse"], "kho"),
            (["Qdrant :6333", f"hoso {so(ck['hoso']['so_doan'])} đoạn", f"luat {so(ck['luat']['so_doan'])} đoạn"], "kho"),
        ]),
        ("② Số liệu tiến độ (Excel là gốc)", 160, [
            (["Excel master", "Du_lieu_mau_100_final", "5 sheet × 50 KH"], "kho"),
            (["db/nap_excel.py", "xóa + tạo lại bảng", "chép thông số giao diện"], "kho"),
            (["PostgreSQL 19", "khach_hang, hop_dong,", "thanh_toan, khoan_vay…"], "kho"),
            (["db/truy_van.py", "6 hàm có tham số", "role chỉ đọc bds_doc"], "kho"),
        ]),
        ("③ Tài liệu mới (giao diện)", 290, [
            (["Trang Tải tài liệu", "hoặc đính kèm", "trong khung chat"], "kho"),
            (["app/hang_doi.py", "SQLite + 1 luồng nền", "cho_xu_ly → dang_xu_ly"], "kho"),
            (["OCR Tesseract", "đoán mã KH, ngày,", "số tiền, số HĐ"], "kho"),
            (["Nhân viên Duyệt", "soát chữ, sửa trường", "(chưa duyệt = nguồn [T])"], "kho"),
            (["ingest/nap_bo_sung", "cắt + nhúng + upsert", "dòng tai_lieu BS-…"], "kho"),
        ]),
        ("④ Mỗi câu hỏi (LangGraph – rag/graph.py)", 475, [
            (["Câu hỏi", "+ lịch sử 3 lượt", "(thread_id)"], "dau"),
            (["Pre-retrieval", "rewrite: viết tắt, hỏi tiếp", "plan: ≤4 câu con + lọc"], "pre"),
            (["Retrieval (song song)", "tool_db · tool_hoso", "tool_luat (lai RRF top 50)"], "tim"),
            (["Post-retrieval", "rerank top 8 / câu con", "expand liền kề · grade"], "post"),
            (["generate", "Qwen (llama-server E)", "ngữ cảnh ≤ 24.000 ký tự"], "sinh"),
            (["check", "code: số, mã nguồn, luật", "LLM: soát có căn cứ"], "sinh"),
            (["finalize", "câu trả lời + nguồn", "→ Streamlit / nhật ký"], "dau"),
        ]),
    ]
    pos = {}
    for li, (ten, y, hs) in enumerate(lanes):
        b += f'<text x="0" y="{y - 10}" font-size="12.5" font-weight="600" fill="#2c2c2a">{e(ten)}</text>'
        for i, (dong, tang) in enumerate(hs):
            x = i * (bw + gap) + 4
            b += hop(x, y, bw, bh, dong, tang)
            pos[(li, i)] = (x, y)
            if i:
                b += mui([(x - gap + 1, y + bh / 2), (x - 2, y + bh / 2)])
    x6, y6 = pos[(0, 6)]
    xr, yr = pos[(3, 2)]
    b += mui([(x6 + bw / 2, y6 + bh), (x6 + bw / 2, 425), (xr + bw - 30, 425), (xr + bw - 30, yr - 2)], net=True)
    b += ('<text x="1100" y="418" font-size="10.5" fill="#5f5e5a" text-anchor="end">tìm đoạn: lọc ma_kh, stage, '
          'văn bản còn hiệu lực</text>')
    x3, y3 = pos[(1, 3)]
    b += mui([(x3 + 10, y3 + bh), (x3 + 10, 272), (x3 - 12, 272), (x3 - 12, 445), (xr + bw - 60, 445),
              (xr + bw - 60, yr - 2)], net=True)
    b += f'<text x="{x3 - 6}" y="404" font-size="10.5" fill="#5f5e5a">tool_db gọi hàm SQL</text>'
    x4, y4 = pos[(2, 4)]
    b += mui([(x4 + bw, y4 + 20), (x6 + 20, y4 + 20), (x6 + 20, y6 + bh + 2)], net=True)
    b += f'<text x="{x6 + 14}" y="{y4 + 14}" font-size="10.5" fill="#5f5e5a" text-anchor="end">upsert vào hoso</text>'
    x0, y0 = pos[(2, 0)]
    b += mui([(x0 + 40, y0 + bh), (x0 + 40, pos[(3, 0)][1] - 2)], net=True)
    b += (f'<text x="{x0 + 48}" y="{y0 + bh + 22}" font-size="10.5" fill="#5f5e5a">giấy chưa duyệt vào thẳng câu hỏi '
          '(nguồn [T…])</text>')
    return svg(W, 560, b)


def so_do_langgraph(d):
    dem = {}
    for c in (d.get("do_thi") or {}).get("cau", []):
        for bu in c["buoc"]:
            dem[bu["nut"]] = dem.get(bu["nut"], 0) + 1
    W, cx, w, h = 900, 380, 150, 40
    Y = {"START": 10, "bat_dau": 60, "rewrite": 120, "plan": 180, "tools": 265, "rerank": 345, "expand": 405,
         "grade": 465, "generate": 545, "check": 605, "finalize": 665, "END": 725}
    tang = {"bat_dau": "dau", "rewrite": "pre", "plan": "pre", "clarify": "pre", "tool_db": "tim", "tool_hoso": "tim",
            "tool_luat": "tim", "rerank": "post", "expand": "post", "grade": "post", "lap_tim": "post",
            "generate": "sinh", "check": "sinh", "sua_loi": "sinh", "lam_lai": "sinh", "finalize": "dau"}
    mo = {"bat_dau": "xóa trường lượt trước", "rewrite": "viết tắt / LLM khi hỏi tiếp",
          "plan": "LLM → JSON ≤4 câu hỏi con", "clarify": "hỏi lại người dùng", "tool_db": "PostgreSQL",
          "tool_hoso": "Qdrant hoso · lai RRF", "tool_luat": "Qdrant luat · còn hiệu lực",
          "rerank": "bge-reranker → top 8/câu con", "expand": "+ đoạn liền kề", "grade": "LLM: đủ nguồn chưa?",
          "lap_tim": "retrieval_loops += 1", "generate": "LLM viết câu trả lời", "check": "code + LLM soát",
          "sua_loi": "answer_loops += 1", "lam_lai": "answer_loops += 1", "finalize": "gắn nguồn, lưu lịch sử"}
    P = {}

    def nut(ten, x, y):
        P[ten] = (x, y)
        return hop(x - w / 2, y, w, h, [ten, mo.get(ten, "")], tang.get(ten, "dau"),
                   dam=(f"×{dem[ten]}" if dem.get(ten) else None))
    b = ""
    for t in ("START", "END"):
        b += (f'<rect x="{cx - 35}" y="{Y[t]}" width="70" height="28" rx="14" fill="#2c2c2a"/>'
              f'<text x="{cx}" y="{Y[t] + 18}" text-anchor="middle" font-size="12" fill="#fff">{t}</text>')
    for t in ("bat_dau", "rewrite", "plan", "rerank", "expand", "grade", "generate", "check", "finalize"):
        b += nut(t, cx, Y[t])
    for i, t in enumerate(("tool_db", "tool_hoso", "tool_luat")):
        b += nut(t, cx + (i - 1) * 175, Y["tools"])
    b += nut("clarify", 700, Y["plan"])
    b += nut("lap_tim", 110, 345)
    b += nut("sua_loi", 700, 575)
    b += nut("lam_lai", 110, 605)
    b += mui([(cx, Y["START"] + 28), (cx, Y["bat_dau"] - 2)])
    for a, c in (("bat_dau", "rewrite"), ("rewrite", "plan"), ("rerank", "expand"), ("expand", "grade"),
                 ("grade", "generate"), ("generate", "check"), ("check", "finalize")):
        b += mui([(cx, Y[a] + h), (cx, Y[c] - 2)])
    b += mui([(cx, Y["finalize"] + h), (cx, Y["END"] - 2)])
    for t in ("tool_db", "tool_hoso", "tool_luat"):
        x, y = P[t]
        b += mui([(cx, Y["plan"] + h), (x, y - 2)], net=True)
        b += mui([(x, y + h), (cx, Y["rerank"] - 2)])
    b += ('<text x="560" y="243" font-size="10.5" fill="#5f5e5a">dieu_phoi: Send() – mỗi câu hỏi con 1 nhánh, '
          'chạy song song</text>')
    b += mui([(cx + w / 2, Y["plan"] + 20), (700 - w / 2 - 2, Y["plan"] + 20)], net=True, nhan="clarify ≠ None")
    b += mui([(700 + w / 2, Y["plan"] + 20), (860, Y["plan"] + 20), (860, Y["END"] + 14), (cx + 37, Y["END"] + 14)])
    b += mui([(cx - w / 2, Y["grade"] + 20), (110, Y["grade"] + 20), (110, 345 + h + 2)], net=True,
             nhan="thiếu & vòng < 2", nhan_xy=(230, Y["grade"] + 14))
    b += mui([(110, 345), (110, Y["plan"] + 20), (cx - w / 2 - 2, Y["plan"] + 20)])
    b += mui([(cx + w / 2, Y["check"] + 20), (700, Y["check"] + 20), (700, 575 + h + 2)], net=True,
             nhan="lỗi code", nhan_xy=(560, Y["check"] + 14))
    b += mui([(700, 575), (700, Y["generate"] + 20), (cx + w / 2 + 2, Y["generate"] + 20)])
    b += mui([(cx - w / 2, Y["check"] + 30), (110 + w / 2 + 2, 625)], net=True, nhan="lỗi LLM soát",
             nhan_xy=(235, 640))
    b += mui([(110 - w / 2, 625), (20, 625), (20, Y["rewrite"] + 20), (cx - w / 2 - 2, Y["rewrite"] + 20)])
    y0 = 10
    for i, (k, t) in enumerate((("pre", "Pre-retrieval"), ("tim", "Retrieval"), ("post", "Post-retrieval"),
                                ("sinh", "Sinh và kiểm"))):
        nen, vien = TANG[k]
        b += (f'<rect x="640" y="{y0 + i * 20}" width="14" height="14" rx="3" fill="{nen}" stroke="{vien}"/>'
              f'<text x="660" y="{y0 + 11 + i * 20}" font-size="11.5">{t}</text>')
    b += (f'<rect x="770" y="{y0}" width="30" height="16" rx="8" fill="{MAU}"/><text x="785" y="{y0 + 12}" '
          f'font-size="10.5" fill="#fff" text-anchor="middle">×n</text><text x="806" y="{y0 + 12}" font-size="11">'
          'số lần chạy</text><text x="770" y="' + str(y0 + 30) + '" font-size="11">trong 4 câu mô phỏng</text>')
    return svg(W, 770, b)


def cot(ds, w=520, h=180, nhan_y="", dinh_dang=lambda v: so(v), toi_da=None, chu=None):
    if not ds:
        return f"<p>{NA}</p>"
    m = toi_da or max(v for _, v, _ in ds) or 1
    L, B, T = 44, 34, 18
    pw = w - L - 8
    bwid = pw / len(ds)
    s = ""
    for k in range(5):
        v = m * k / 4
        y = T + (h - T - B) * (1 - k / 4)
        s += (f'<line x1="{L}" x2="{w - 4}" y1="{y}" y2="{y}" stroke="#e3e1d8"/>'
              f'<text x="{L - 6}" y="{y + 4}" font-size="10" fill="#5f5e5a" text-anchor="end">{e(dinh_dang(v))}</text>')
    for i, (nx, v, tip) in enumerate(ds):
        bh = (h - T - B) * (v / m if m else 0)
        x = L + i * bwid + bwid * 0.18
        bw = bwid * 0.64
        y = h - B - bh
        s += (f'<g class="hv"><title>{e(tip)}</title><rect x="{L + i * bwid}" y="{T}" width="{bwid}" height="{h - T - B}" '
              f'fill="transparent"/><path d="M{x},{h - B} L{x},{y + min(4, bh)} Q{x},{y} {x + min(4, bw / 2)},{y} '
              f'L{x + bw - min(4, bw / 2)},{y} Q{x + bw},{y} {x + bw},{y + min(4, bh)} L{x + bw},{h - B} z" '
              f'fill="{MAU}"/></g>')
        if chu is None or i in chu:
            s += f'<text x="{x + bw / 2}" y="{y - 4}" font-size="10" text-anchor="middle" fill="#2c2c2a">{e(dinh_dang(v))}</text>'
        s += (f'<text x="{x + bw / 2}" y="{h - B + 14}" font-size="10" text-anchor="middle" fill="#5f5e5a">'
              f'{e(nx)}</text>')
    s += f'<line x1="{L}" x2="{w - 4}" y1="{h - B}" y2="{h - B}" stroke="#5f5e5a"/>'
    s += f'<text x="{L}" y="10" font-size="10.5" fill="#5f5e5a">{e(nhan_y)}</text>'
    return f'<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px" font-family="Segoe UI,Arial">{s}</svg>'


def histogram(tk, tieu_de):
    ds = []
    for b in tk["phan_bo"]:
        nx = f"{b['tu'] // 100 / 10:g}k" if b["den"] < 10 ** 8 else f"≥{b['tu'] // 100 / 10:g}k"
        ds.append((nx, b["so"], f"{b['tu']}–{b['den'] if b['den'] < 10 ** 8 else '…'} ký tự: {so(b['so'])} đoạn"))
    return (f'<div class="pn"><b>{e(tieu_de)}</b><div class="mut">{so(tk["so_doan"])} đoạn · trung vị '
            f'{so(tk["trung_vi"])} · TB {so(tk["tb"])} · {so(tk["nho_nhat"])}–{so(tk["lon_nhat"])} ký tự</div>'
            + cot(ds, w=470, h=170, nhan_y="số đoạn") + "</div>")


def phan_chunking(d):
    c = d["chunking"]
    ct, nv = c["cau_truc"], c["naive"]
    s = '<section id="s1"><h2>1 · Chunking – cắt đoạn</h2>'
    s += ('<p>Hai cách cắt được so sánh trên <b>cùng dữ liệu</b>: (a) <b>cắt theo cấu trúc</b> của hệ thống '
          '(<code>ingest/chunk.py</code>, kho <code>hoso</code> + <code>luat</code>) và (b) <b>cắt naive</b> 1.000 ký tự, '
          f'chồng {nv["chong"]} (<code>eval/naive.py</code>, kho <code>naive</code> của cấu hình A).</p>')
    s += '<table><tr><th>Quy tắc</th><th>Cắt theo cấu trúc (hệ thống)</th><th>Naive (cấu hình A)</th></tr>'
    for a, b, cc in (
        ("Luật", "Mỗi Điều 1 đoạn; Điều dài &gt; 1.800 ký tự → tách theo khoản (lặp tiêu đề Điều); phần căn cứ, "
                 "phụ lục, nơi nhận → đoạn riêng", "Cửa sổ 1.000 ký tự, bước 800, không nhìn Điều/khoản"),
        ("Hồ sơ", "Hợp đồng (≥3 dòng “Điều”) → theo Điều; giấy khác → theo mục; giấy ngắn (≤ 2.240 ký tự) giữ nguyên "
                  "1 đoạn; xlsx → theo sheet, mỗi đoạn lặp dòng tiêu đề cột", "Như trên"),
        ("Dòng ngữ cảnh", "Đầu mỗi đoạn: <code>[KH001 – Giai đoạn – Tên giấy – Điều 5]</code> hoặc "
                          "<code>[Luật … số hiệu – Chương – Điều 23. tiêu đề – khoản 2]</code> – được nhúng cùng đoạn",
         "Không có"),
        ("Metadata (payload)", "ma_kh, ds_ma_kh, stage, tranche, ten_giay, ngay_giay, da_phat_sinh, co_pii; luật: "
                               "van_ban_id, so_hieu, hieu_luc_tu, het_hieu_luc, dieu, khoan, trang_tu/den",
         "Chỉ metadata cấp tài liệu (không có Điều, không lọc)"),
        ("Vector", "BGE-M3 dense 1024 chiều + sparse (trọng số từ vựng)", "Chỉ dense"),
    ):
        s += f"<tr><td>{a}</td><td>{b}</td><td>{cc}</td></tr>"
    s += "</table>"
    s += '<h3>Phân bố độ dài đoạn (ký tự, không tính dòng ngữ cảnh)</h3><div class="grid2">'
    s += histogram(ct["hoso"], "Hồ sơ – cắt theo cấu trúc") + histogram(nv["hoso"], "Hồ sơ – naive 1.000/200")
    s += histogram(ct["luat"], "Luật – cắt theo cấu trúc") + histogram(nv["luat"], "Luật – naive 1.000/200")
    s += "</div>"
    s += ('<div class="note">Đọc biểu đồ: naive dồn gần hết đoạn về đúng 1.000 ký tự (cắt ngang câu, ngang Điều); '
          'cắt theo cấu trúc trải rộng vì mỗi đoạn là một đơn vị nghĩa (Điều, khoản, giấy). Số đoạn naive nhiều hơn '
          f'{so(nv["hoso"]["so_doan"] + nv["luat"]["so_doan"] - ct["hoso"]["so_doan"] - ct["luat"]["so_doan"])} '
          'đoạn do chồng lấn.</div>')
    s += '<div class="grid2"><div><h3>Hồ sơ: đoạn theo cách cắt</h3><table><tr><th>Cách</th><th>Số đoạn</th></tr>'
    for k, v in sorted(c["hoso_theo_cach"].items(), key=lambda x: -x[1]):
        s += f"<tr><td>{e(k)}</td><td>{so(v)}</td></tr>"
    s += (f'<tr><td>… trong đó có CCCD/số tài khoản (co_pii)</td><td>{so(c["hoso_co_pii"])}</td></tr>'
          f'<tr><td>… đã phát sinh tại ngày chốt</td><td>{so(c["hoso_da_phat_sinh"])}</td></tr></table></div>')
    s += '<div><h3>Luật: đoạn theo cấp</h3><table><tr><th>Cấp</th><th>Số đoạn</th></tr>'
    for k, v in sorted(c["luat_theo_cap"].items(), key=lambda x: -x[1]):
        s += f"<tr><td>{e(k)}</td><td>{so(v)}</td></tr>"
    s += '</table><details><summary>Theo văn bản</summary><table>'
    for k, v in c["luat_theo_van_ban"]:
        s += f"<tr><td><code>{e(k)}</code></td><td>{so(v)}</td></tr>"
    s += "</table></details></div></div>"
    for khoa, tieu in (("vi_du_luat", "Ví dụ 1 – Điều 23 Luật Kinh doanh bất động sản 2023 (đặt cọc, thanh toán)"),
                       ("vi_du_hoso", "Ví dụ 2 – " + c["vi_du_hoso"]["ten"] + " của KH001")):
        v = c[khoa]
        s += f'<h3>{e(tieu)}</h3><div class="grid2"><div><b>Cắt theo cấu trúc</b> – {len(v["cau_truc"])} đoạn'
        for x in v["cau_truc"]:
            s += (f'<div class="chunk"><div class="ctx">{e(x["dong_ngu_canh"])}</div><div class="mut">stt {x["stt"]}'
                  f' · {so(x["do_dai"])} ký tự</div>{e(x["dau"])}</div>')
        s += f'</div><div><b>Naive 1.000/200</b> – {len(v["naive"])} đoạn có chứa phần này'
        for x in v["naive"]:
            khac = x.get("co_dieu_khac")
            s += (f'<div class="chunk nv"><div class="mut">stt {x["stt"]} · {so(x["do_dai"])} ký tự'
                  + (f' · <span class="b red">lẫn Điều {", ".join(khac)}</span>' if khac else "")
                  + f'</div>{e(x["dau"])}</div>')
        s += "</div></div>"
        s += (f'<details><summary>Payload một đoạn (metadata lưu trong Qdrant)</summary><pre>'
              f'{e(json.dumps(v["payload_mau"], ensure_ascii=False, indent=1))}</pre></details>')
    return s + "</section>"


def _buoc(c, nut):
    return [b for b in c["buoc"] if b["nut"] == nut]


def phan_pre(d):
    s = ('<section id="s2"><h2>2 · Pre-retrieval – trước khi tìm</h2>'
         '<p>Ba nút <code>bat_dau → rewrite → plan</code> (<code>rag/nodes/b1_truoc_tim.py</code>):</p><table>'
         '<tr><th>Nút</th><th>Đầu vào</th><th>Làm gì</th><th>Đầu ra</th></tr>'
         '<tr><td>bat_dau</td><td>state lượt trước</td><td>Xóa trường của lượt trước, giữ <code>history</code></td>'
         '<td>state sạch</td></tr>'
         '<tr><td>rewrite</td><td>câu hỏi + 3 lượt gần nhất</td><td>Không có lịch sử: <b>chỉ mở rộng viết tắt bằng '
         'code</b> (HĐMB, GCN, CĐT, LPTB… – 16 mục), không gọi LLM. Có lịch sử (hỏi tiếp) hoặc lần trả lời trước bị '
         'lỗi: LLM viết lại câu cho đủ nghĩa</td><td><code>rewritten</code></td></tr>'
         '<tr><td>plan</td><td>câu đã viết lại + <b>thẻ khách</b> từ CSDL (mốc, trạng thái)</td><td>LLM trả JSON: '
         '≤ 4 câu hỏi con, mỗi câu 1 công cụ (db / hoso / luat) + bộ lọc (ma_kh, stage, tranche, ngay_ap_dung). '
         'Code kiểm lại: hàm CSDL hợp lệ, chuẩn hóa mã KH, khách không tồn tại hoặc tên trùng → <b>clarify</b></td>'
         '<td><code>plan</code>, có thể <code>clarify</code></td></tr></table>')
    s += '<h3>Mô phỏng trên 4 câu (số liệu thật từ lần chạy)</h3><table><tr><th>Câu</th><th>rewrite</th><th>plan / clarify</th></tr>'
    for c in (d.get("do_thi") or {}).get("cau", []):
        rw = "; ".join(t for b in _buoc(c, "rewrite") for t in b["trace"])
        pl = "<br>".join(e(t) for b in _buoc(c, "plan") for t in b["trace"])
        cl = c["final"] if not _buoc(c, "generate") else ""
        s += (f'<tr><td><b>{c["ma"]}</b> ({e(c["phien"])})<br>{e(c["cau"])}</td><td class="sm">{e(rw)}</td>'
              f'<td class="sm">{pl}' + (f'<div class="b amber">clarify</div> {e(cl)}' if cl else "") + "</td></tr>")
    s += "</table>"
    for c in (d.get("do_thi") or {}).get("cau", []):
        for b in _buoc(c, "plan")[:1]:
            if b["ra"].get("plan"):
                s += (f'<details><summary>JSON plan của {c["ma"]}</summary><pre>'
                      f'{e(json.dumps(b["ra"]["plan"], ensure_ascii=False, indent=1))}</pre></details>')
    return s + "</section>"


def _bang_top(ds, toi_da=10):
    if ds is None:
        return f'<td class="sm mut">{NA} – kho naive chưa nạp</td>'
    s = '<td class="sm"><ol class="top">'
    for x in ds[:toi_da]:
        s += (f'<li class="{"ok1" if x["dung"] else ""}" title="{e(x["text"])}">'
              f'{"✓ " if x["dung"] else ""}{e(x["nhan"])} <span class="mut">{e(x["diem"])}</span></li>')
    return s + "</ol></td>"


def _hang_dung(ds):
    if ds is None:
        return None
    return next((x["hang"] for x in ds if x["dung"]), None)


def phan_tim(d):
    s = ('<section id="s3"><h2>3 · Retrieval – tìm kiếm</h2>'
         '<p><code>rag/tim_kiem.py</code>: mỗi câu hỏi con mã hóa 1 lần bằng BGE-M3 (dense + sparse), rồi Qdrant '
         '<code>query_points</code> với 2 prefetch (dense top 100, sparse top 100, <b>cùng bộ lọc</b>) và gộp '
         '<b>RRF</b> (Reciprocal Rank Fusion: điểm = Σ 1/(60 + hạng)) → top 50. Bộ lọc là điểm khác biệt chính: '
         'hồ sơ lọc <code>ds_ma_kh</code> + <code>da_phat_sinh</code>; luật lọc <code>van_ban_id</code> còn hiệu lực '
         'tại ngày áp dụng (<code>registry_luat.yaml</code>). tool_db gọi thẳng hàm SQL, không qua vector.</p>')
    s += ('<p>Bảng dưới: cùng một câu tìm, 5 cách tìm, top 10. <span class="b green">✓</span> = đoạn đúng (khớp văn '
          'bản/giấy + cụm từ đáp án). Di chuột lên dòng để xem nội dung đoạn.</p>')
    for c in d["tim"]:
        kq = c["ket_qua"]
        s += (f'<h3>{c["ma"]} · kho <code>{c["kho"]}</code> · «{e(c["cau"])}»</h3><div class="mut">bộ lọc: '
              f'{e(json.dumps(c["loc"], ensure_ascii=False))} · đoạn đúng: {e(" + ".join(c["dau_hieu_dung"]))} · '
              f'thời gian 5 lần tìm: {c["giay_tim"]} s</div><table><tr>')
        cot_ = [("dense_khong_loc", "Dense, KHÔNG lọc"), ("dense", "Dense + lọc (B)"), ("sparse", "Sparse + lọc"),
                ("lai_rrf", "Lai RRF + lọc (C, hệ thống)"), ("naive", "Naive (A)")]
        for k, t in cot_:
            h = _hang_dung(kq.get(k))
            s += f'<th>{t}<br><span class="mut">đoạn đúng đầu tiên: {h if h else ("–" if k in kq else "")}</span></th>'
        s += "</tr><tr>" + "".join(_bang_top(kq.get(k)) for k, _ in cot_) + "</tr></table>"
    rows = d.get("tim_ca_bo") or []
    if rows:
        s += ('<h3>Chỉ tầng tìm, đủ 65 câu: B (dense) · C (lai RRF) · D (lai + rerank + mở rộng)</h3>'
              '<p class="mut">Không gọi LLM; chấm bằng <code>eval.metrics.cham_code</code>. Câu chỉ có nguồn CSDL (A–D không '
              'có CSDL) tính 0; câu “chưa biết” không có nguồn đúng thì không tính.</p><div class="grid3">')
        for k, t in (("hit5", "Hit@5"), ("mrr10", "MRR@10"), ("du_nguon10", "Đủ nguồn@10")):
            ds = []
            for ch in "BCD":
                v = tb([r[ch][k] for r in rows])
                n = sum(1 for r in rows if r[ch][k] is not None)
                ds.append((ch, v or 0, f"{ch}: {k} = {v:.3f} trên {n} câu có nguồn đúng"))
            s += f'<div class="pn"><b>{t}</b>' + cot(ds, w=300, h=170, dinh_dang=lambda v: f"{v:.2f}", toi_da=1) + "</div>"
        s += "</div>"
        kd = d.get("kiem_d")
        if kd:
            a_, b_ = kd["D_hien_tai"], kd["D_xep_lai"]
            s += ('<div class="note"><b>Phát hiện 1 – lỗi ở bộ chạy cấu hình D (chưa sửa, chờ duyệt).</b> '
                  '<code>eval/run_eval.py</code> › <code>_tim_AD("D")</code> nối 50 đoạn hồ sơ rồi 50 đoạn luật '
                  '<b>không xếp lại theo điểm</b> trước khi rerank, nên “hạng tìm” của mọi đoạn luật là 51–100 và '
                  'công thức hạng gộp 1/(60+hạng) luôn đẩy hồ sơ lên trên (LU08–LU15 mất hết đoạn luật). Kiểm lại '
                  f'trên đủ {a_["n"]} câu có nguồn: <table><tr><th></th><th>Hit@5</th><th>MRR@10</th><th>Đủ nguồn@10</th></tr>'
                  f'<tr><td>D như hiện tại</td><td>{a_["hit5"]:.3f}</td><td>{a_["mrr10"]:.3f}</td><td>{a_["du_nguon10"]:.3f}</td></tr>'
                  f'<tr><td>D xếp theo điểm RRF trước khi rerank</td><td><b>{b_["hit5"]:.3f}</b></td><td><b>{b_["mrr10"]:.3f}'
                  f'</b></td><td><b>{b_["du_nguon10"]:.3f}</b></td></tr></table>Đồ thị thật (E/F/G) không bị lỗi này vì '
                  'nó rerank riêng từng câu hỏi con trong một kho.</div>')
        s += "<table><tr><th>Nhóm</th><th>Số câu có nguồn</th>"
        s += "".join(f"<th>Hit@5 {ch}</th>" for ch in "BCD") + "".join(f"<th>MRR@10 {ch}</th>" for ch in "BCD")
        s += "<th>Thời gian tìm TB (B/C/D)</th></tr>"
        for nh in TEN_NHOM:
            rs = [r for r in rows if r["nhom"] == nh]
            if not rs:
                continue
            co = [r for r in rs if r["B"]["hit5"] is not None]
            s += f"<tr><td>{TEN_NHOM[nh]}</td><td>{len(co)}/{len(rs)}</td>"
            s += "".join(f"<td>{pt(tb([r[ch]['hit5'] for r in rs]))}</td>" for ch in "BCD")
            s += "".join(f"<td>{so(tb([r[ch]['mrr10'] for r in rs]), 2) if co else '–'}</td>" for ch in "BCD")
            s += "<td>" + " / ".join(f"{tb([r[ch]['giay'] for r in rs]):.2f}s" for ch in "BCD") + "</td></tr>"
        s += "</table><details><summary>Từng câu (top 3 mỗi cấu hình)</summary><table><tr><th>Câu</th>"
        s += "".join(f"<th>{ch}</th>" for ch in "BCD") + "</tr>"
        for r in rows:
            s += (f'<tr><td class="sm"><b>{r["id"]}</b> {e(r["cau"])}<div class="mut">{e(r["nguon_dung"])}</div></td>')
            for ch in "BCD":
                x = r[ch]
                s += (f'<td class="sm">hit5 {x["hit5"] if x["hit5"] is not None else "–"} · mrr {x["mrr10"] if x["mrr10"] is not None else "–"}'
                      f'<ol class="top">' + "".join(f"<li>{e(t)}</li>" for t in x["top3"]) + "</ol></td>")
            s += "</tr>"
        s += "</table></details>"
    return s + "</section>"


def phan_post(d):
    s = ('<section id="s4"><h2>4 · Post-retrieval – rerank, mở rộng, chấm nguồn, dựng ngữ cảnh</h2><table>'
         '<tr><th>Bước</th><th>Cách làm</th></tr>'
         '<tr><td>rerank</td><td><code>bge-reranker-v2-m3</code> chấm cặp (câu hỏi con, đoạn) – logit thô, '
         'max_length 1.024. <b>Hạng gộp</b> = 1/(60 + hạng tìm) + 1/(60 + hạng rerank) → giữ <b>top 8 mỗi câu hỏi con</b>. '
         'Gộp thay vì chỉ dùng reranker để không vứt đoạn mà tìm lai xếp cao nhưng reranker chấm thấp.</td></tr>'
         '<tr><td>expand</td><td>Luật: thêm tối đa 2 đoạn trước/sau <b>cùng Điều</b> (các khoản khác của Điều); hồ sơ: '
         '1 đoạn trước + 1 sau cùng giấy. Id tính sẵn (uuid5) nên lấy thẳng bằng <code>retrieve</code>, không tìm lại.</td></tr>'
         '<tr><td>grade</td><td>LLM xem ngữ cảnh + danh sách câu hỏi con → JSON {id, du, thieu}. Thiếu và vòng &lt; 2 → '
         '<code>lap_tim</code> → plan lập câu hỏi con mới chỉ cho phần thiếu.</td></tr>'
         '<tr><td>dựng ngữ cảnh</td><td><code>rag/ngu_canh.py</code>: [T…] giấy vừa tải lên → [D…] kết quả CSDL '
         '(≤ 4.000 ký tự/kết quả) → [L…]/[H…] đoạn (≤ 1.800 ký tự/đoạn, xếp theo văn bản và thứ tự) đến khi đủ '
         '<b>24.000 ký tự</b>; cuối cùng là danh sách văn bản còn hiệu lực nhưng <b>chưa có trong kho</b>.</td></tr></table>')
    for c in d["tim"]:
        rr = c["rerank"]
        s += (f'<h3>Rerank {c["ma"]}: top 50 của tìm lai → hạng gộp (rerank mất {c["giay_rerank"]} s)</h3>'
              '<table><tr><th>Hạng gộp</th><th>Hạng tìm lai</th><th>Hạng rerank</th><th>Logit rerank</th>'
              '<th>Điểm gộp</th><th>Đoạn</th></tr>')
        for x in rr[:12]:
            dc = x["hang_tim"] - x["hang_gop"]
            s += (f'<tr class="{"ok1" if x["dung"] else ""}"><td>{x["hang_gop"]}{" ✂" if x["hang_gop"] == 8 else ""}'
                  f'</td><td>{x["hang_tim"]}</td><td>{x["hang_rerank"]}</td><td>{x["diem_rerank"]}</td>'
                  f'<td>{x["diem_gop"]}</td><td class="sm">{"✓ " if x["dung"] else ""}{e(x["nhan"])} '
                  f'<span class="b {"green" if dc > 0 else "red" if dc < 0 else "gray"}">'
                  f'{"↑" if dc > 0 else "↓" if dc < 0 else "="}{abs(dc) if dc else ""}</span>'
                  f'<div class="mut">{e(x["text"])}</div></td></tr>')
        dung = [x for x in rr if x["dung"]]
        s += "</table>"
        s += (f'<p class="mut">Đoạn đúng: hạng tìm {", ".join(str(x["hang_tim"]) for x in dung) or "–"} → hạng gộp '
              f'{", ".join(str(x["hang_gop"]) for x in dung) or "–"}. Giữ 8 đoạn (dòng ✂), expand: '
              f'{c["mo_rong"]["giu"]} → {c["mo_rong"]["sau_mo_rong"]} đoạn.</p>')
    for c in (d.get("do_thi") or {}).get("cau", [])[:1]:
        k = c["khoi_nguon"]
        s += (f'<h3>Khối ngữ cảnh đưa vào generate – câu {c["ma"]} ({so(k["do_dai"])} ký tự, '
              f'{len(k["bang_ma"])} mã nguồn)</h3><pre class="ctxbox">{e(k["dau"])}\n…</pre>'
              '<details><summary>Bảng mã nguồn</summary><table><tr><th>Mã</th><th>Loại</th><th>Nhãn / hàm</th></tr>')
        for ma, b in k["bang_ma"].items():
            s += f'<tr><td>{e(ma)}</td><td>{e(b.get("loai"))}</td><td class="sm">{e(b.get("nhan") or b.get("ham"))} {e(b.get("args") or "")}</td></tr>'
        s += "</table></details>"
    return s + "</section>"


def phan_sinh(d):
    s = ('<section id="s5"><h2>5 · Sinh câu trả lời và tự kiểm</h2><table><tr><th>Nút</th><th>Cách làm</th></tr>'
         '<tr><td>generate</td><td>Qwen trên llama-server (cấu hình E), prompt hệ thống <code>he_thong.md</code> + '
         'khối nguồn; mọi số liệu phải có mã nguồn [D1]/[H2]/[L3]/[T1]; câu trả lời có luật kèm lưu ý tham khảo.</td></tr>'
         '<tr><td>check (code)</td><td><code>kiem_code</code>: (1) mọi con số có trong nguồn hoặc là kết quả phép tính '
         'đúng (<code>kiem_phep_tinh</code>); (2) mọi mã trích dẫn tồn tại; (3) <code>kiem_can_cu_luat</code>: số hiệu, '
         'tên + năm, Điều đều có trong kho và còn hiệu lực (dòng nói “chưa có căn cứ” được miễn).</td></tr>'
         '<tr><td>check (LLM)</td><td>Soát khẳng định không có căn cứ → <code>lam_lai</code> (quay lại rewrite với lỗi).'
         ' Lỗi code → <code>sua_loi</code> (sinh lại kèm danh sách lỗi). Tối đa 2 lần (Dashboard › Thông số).</td></tr>'
         '<tr><td>finalize</td><td>Gắn danh sách nguồn (mở được file/trang gốc), lưu <code>history</code> cho lượt sau.'
         '</td></tr></table>')
    s += ('<div class="note"><b>Phát hiện 2 – bộ kiểm căn cứ luật báo nhầm (chưa sửa, chờ duyệt).</b> Ở câu D1, câu trả '
          'lời viết “Hợp đồng đặt cọc (Điều 1) đã ghi nhận…” – đây là Điều 1 <b>của hợp đồng</b> [H…], nhưng '
          '<code>kiem_can_cu_luat</code> hiểu là một Điều luật không có đoạn [L…] nên báo lỗi; sinh lại 2 lần vẫn lỗi, '
          'câu trả lời vẫn ra nhưng mất ~60 s và 2 lần gọi LLM. Hướng sửa đề xuất: bỏ qua “Điều N” khi ngay trước nó là '
          'tên giấy tờ hồ sơ (hợp đồng, phụ lục, biên bản…) hoặc dòng đó chỉ trích [H…]/[D…].</div>')
    for c in (d.get("do_thi") or {}).get("cau", []):
        ck = c.get("check") or {}
        s += (f'<h3>{c["ma"]} · {e(c["cau"])}</h3><div class="mut">{c["giay"]} s · {len(c["goi_llm"])} lần gọi LLM · '
              f'tự kiểm: {"đạt" if ck.get("ok") else ("lỗi: " + "; ".join(map(str, ck.get("loi") or [])) if ck else "–")}'
              f'</div><div class="ans">{e(c["final"])}</div>')
    return s + "</section>"


def phan_langgraph(d):
    dt = d.get("do_thi") or {}
    s = ('<section id="s6"><h2>6 · LangGraph – đồ thị đang chạy</h2>'
         '<p>Đồ thị dưới đây vẽ đúng các cạnh trong <code>rag/graph.py</code> (chế độ <code>day_du</code>, '
         'mặc định của giao diện). Nét đứt = cạnh có điều kiện. State là <code>RAGState</code> '
         '(<code>rag/state.py</code>); bộ nhớ hội thoại <code>InMemorySaver</code> theo <code>thread_id</code>. '
         'Chế độ <code>thang</code> (Chế độ nhanh): bỏ grade/lap_tim/check/sua_loi/lam_lai; chế độ <code>grade</code> '
         '(cấu hình F): bỏ check.</p>')
    s += so_do_langgraph(d)
    s += '<h3>Từng bước khi chạy 4 câu (thời gian là thời gian của nút; nút chạy song song tính chồng nhau)</h3>'
    for c in dt.get("cau", []):
        tong = max(c["giay"], 0.1)
        s += (f'<h4>{c["ma"]} · {e(c["cau"])} <span class="mut">– {c["giay"]} s, {len(c["goi_llm"])} lần LLM '
              f'(vào {so(sum(x["vao"] or 0 for x in c["goi_llm"]))} / ra {so(sum(x["ra"] or 0 for x in c["goi_llm"]))} token)</span></h4>'
              '<table class="tl"><tr><th>#</th><th>Nút</th><th style="width:28%">Thời gian</th><th>Vết (trace)</th></tr>')
        for i, b in enumerate(c["buoc"], 1):
            w = max(b["giay"] / tong * 100, 0.6)
            s += (f'<tr><td>{i}</td><td><code>{e(b["nut"])}</code></td><td><div class="bar1" style="width:{w:.1f}%" '
                  f'title="{b["giay"]} s"></div><span class="mut">{b["giay"]} s</span></td>'
                  f'<td class="sm">{"<br>".join(e(t)[:400] for t in (b["trace"] if isinstance(b["trace"], list) else ["xóa các trường của lượt trước (giữ history)"]))}</td></tr>')
        s += "</table>"
        if c["goi_llm"]:
            s += ('<details><summary>Các lần gọi LLM</summary><table><tr><th>Nhãn</th><th>Giây</th><th>Token vào</th>'
                  '<th>Token ra</th></tr>' + "".join(f'<tr><td>{e(x["nhan"])}</td><td>{x["giay"]}</td><td>{so(x["vao"])}'
                                                     f'</td><td>{so(x["ra"])}</td></tr>' for x in c["goi_llm"])
                  + "</table></details>")
    if dt.get("mermaid"):
        s += (f'<details><summary>Mermaid do LangGraph tự xuất (<code>app.get_graph().draw_mermaid()</code>)</summary>'
              f'<pre>{e(dt["mermaid"])}</pre></details>')
    return s + "</section>"


def phan_ragas(d):
    rows = d.get("danh_gia") or []
    s = ('<section id="s7"><h2>7 · Đánh giá – đối chiếu với RAGAS</h2>'
         '<div class="note">Thư viện <code>ragas</code> <b>chưa cài</b> trong venv. Bộ chấm hiện tại '
         '(<code>eval/metrics.py</code>) đo các đại lượng tương đương, phần lớn bằng code (khách quan), riêng '
         'faithfulness/relevance dùng chính LLM trên máy làm giám khảo (có thiên lệch “tự chấm”).</div>'
         '<table><tr><th>Chỉ số RAGAS</th><th>Tương đương ở đây</th><th>Cách tính ở đây</th><th>Khác RAGAS</th></tr>'
         '<tr><td>context_precision</td><td>MRR@10</td><td>1 / hạng của đoạn đúng đầu tiên trong 10 đoạn đưa vào '
         'generate</td><td>RAGAS dùng LLM xét từng đoạn; ở đây so khớp đáp án có sẵn</td></tr>'
         '<tr><td>context_recall</td><td>Hit@5, Đủ nguồn@10</td><td>Có đoạn đúng trong top 5 / mọi nguồn cần đều có '
         'trong top 10</td><td>RAGAS tách câu đáp án và hỏi LLM từng câu có trong ngữ cảnh không</td></tr>'
         '<tr><td>faithfulness</td><td>faithfulness 1–5</td><td>LLM giám khảo đọc NGỮ CẢNH + CÂU TRẢ LỜI → điểm 1–5'
         '</td><td>RAGAS tách khẳng định rồi kiểm từng cái → tỷ lệ 0–1</td></tr>'
         '<tr><td>answer_relevancy</td><td>relevance 1–5</td><td>LLM giám khảo chấm đúng trọng tâm</td><td>RAGAS sinh '
         'câu hỏi ngược từ câu trả lời và đo cosine</td></tr>'
         '<tr><td>answer_correctness</td><td>Đúng số liệu, Tỷ lệ đúng</td><td>So khớp chính xác số liệu then chốt sau '
         'chuẩn hóa; câu “chưa biết” phải nói chưa biết + không dùng số của luật hết hiệu lực; câu mơ hồ phải hỏi lại'
         '</td><td>RAGAS dùng LLM + cosine; ở đây không cần LLM, chặt hơn với số tiền</td></tr>'
         '<tr><td>(không có)</td><td>Trích dẫn đúng</td><td>Ít nhất một nguồn được trích thuộc nguồn đúng</td><td>–</td></tr>'
         '</table>')
    co = [r for r in rows if r.get("faithfulness") is not None]
    if co:
        s += (f'<p>Giám khảo LLM đã chấm {len(co)}/{len(rows)} câu của B (lưu đệm ở '
              f'<code>eval/ket_qua/cham_B.jsonl</code>). Ví dụ đầu vào giám khảo: CÂU HỎI + NGỮ CẢNH (khối nguồn, ≤ 20.000 '
              'ký tự) + CÂU TRẢ LỜI → JSON <code>{"faithfulness": n, "relevance": n}</code>.</p>')
        ds = [(str(k), sum(1 for r in co if r["faithfulness"] == k), f"faithfulness = {k}: "
               f"{sum(1 for r in co if r['faithfulness'] == k)} câu") for k in range(1, 6)]
        ds2 = [(str(k), sum(1 for r in co if r["relevance"] == k), f"relevance = {k}: "
                f"{sum(1 for r in co if r['relevance'] == k)} câu") for k in range(1, 6)]
        s += ('<div class="grid2"><div class="pn"><b>Phân bố faithfulness (B)</b>' + cot(ds, w=420, h=160, nhan_y="số câu")
              + '</div><div class="pn"><b>Phân bố relevance (B)</b>' + cot(ds2, w=420, h=160, nhan_y="số câu") + "</div></div>")
    return s + "</section>"


def phan_ket_qua_b(d):
    rows = d.get("danh_gia") or []
    s = '<section id="s8"><h2>8 · Kết quả cấu hình B – so sánh với đáp án (65 câu)</h2>'
    if not rows:
        return s + f"<p>{NA}</p></section>"
    s += ('<p>B = cắt theo Điều/mục + metadata, <b>chỉ dense</b>, lọc mã KH nếu câu có mã, top 8 (hồ sơ + luật gộp), '
          '<b>không có CSDL, không có bộ nhớ hội thoại, không hỏi lại</b>, 1 lần gọi LLM. Đây là mốc để đo phần '
          'đóng góp của C → G khi chạy tiếp.</p>')
    s += '<div class="grid">'
    for k, t, f in (("dung", "Tỷ lệ đúng", pt), ("hit5", "Hit@5", pt), ("mrr10", "MRR@10", lambda v: so(v, 2)),
                    ("trich_dung", "Trích dẫn đúng", pt), ("faithfulness", "Faithfulness TB (1–5)", lambda v: so(v, 2)),
                    ("relevance", "Relevance TB (1–5)", lambda v: so(v, 2)), ("giay", "Thời gian TB / câu", lambda v: f"{so(v, 1)} s")):
        v = tb([r.get(k) for r in rows])
        s += f'<div class="stat"><div class="n">{f(v) if v is not None else "–"}</div><div class="l">{t}</div></div>'
    s += "</div>"
    ds = []
    for nh, t in TEN_NHOM.items():
        rs = [r for r in rows if r["nhom"] == nh]
        if rs:
            v = tb([r["dung"] for r in rs])
            ds.append((t, v, f"{t}: đúng {sum(r['dung'] for r in rs)}/{len(rs)} câu"))
    s += ('<div class="grid2"><div class="pn"><b>Tỷ lệ đúng theo nhóm câu</b>'
          + cot(ds, w=470, h=180, dinh_dang=lambda v: f"{v * 100:.0f}%", toi_da=1) + "</div><div>")
    s += ('<table><tr><th>Nhóm</th><th>Đúng</th><th>Hit@5</th><th>MRR@10</th><th>Trích đúng</th><th>Faith.</th>'
          '<th>Relev.</th><th>Số liệu luật cũ</th></tr>')
    for nh, t in TEN_NHOM.items():
        rs = [r for r in rows if r["nhom"] == nh]
        if rs:
            s += (f'<tr><td>{t}</td><td>{sum(r["dung"] for r in rs)}/{len(rs)}</td><td>{pt(tb([r.get("hit5") for r in rs]))}'
                  f'</td><td>{so(tb([r.get("mrr10") for r in rs]), 2)}</td><td>{pt(tb([r.get("trich_dung") for r in rs]))}'
                  f'</td><td>{so(tb([r.get("faithfulness") for r in rs]), 2)}</td>'
                  f'<td>{so(tb([r.get("relevance") for r in rs]), 2)}</td>'
                  f'<td>{sum(r.get("co_so_lieu_cam") or 0 for r in rs)}</td></tr>')
    s += "</table></div></div>"
    s += ('<h3>Từng câu</h3><p class="mut">Bấm vào dòng để xem đáp án, nguồn đúng, top 5 nguồn B lấy được và câu trả '
          'lời của B.</p><table><tr><th>Câu</th><th>Nhóm</th><th>Câu hỏi</th><th>Số liệu then chốt</th><th>Đúng</th>'
          '<th>Hit@5</th><th>MRR</th><th>F</th><th>R</th><th>Giây</th></tr>')
    for r in rows:
        s += (f'<tr class="{"" if r["dung"] else "miss"}"><td><b>{r["id"]}</b>{" *" if r.get("da_dung_chinh") else ""}</td>'
              f'<td>{TEN_NHOM.get(r["nhom"], r["nhom"])}</td><td class="sm"><details><summary>{e(r["cau_hoi"])}</summary>'
              f'<div><b>Đáp án:</b> {e(r["dap_an"])}</div><div><b>Nguồn đúng:</b> <code>{e(r["nguon_dung"])}</code></div>'
              f'<div><b>Top 5 B:</b> {e(" · ".join(r["nguon_top"]))}</div><div class="ans">{e(r["tra_loi"])}</div>'
              f'</details></td><td class="sm">{e(r["so_lieu"])}</td><td>{"✓" if r["dung"] else "✗"}</td>'
              f'<td>{"–" if r.get("hit5") is None else r["hit5"]}</td><td>{"–" if r.get("mrr10") is None else r["mrr10"]}</td>'
              f'<td>{r.get("faithfulness") or "–"}</td><td>{r.get("relevance") or "–"}</td><td>{r["giay"]}</td></tr>')
    s += "</table><p class=\"mut\">* câu đã dùng để chỉnh hệ thống ở Phần 4.</p>"
    return s + "</section>"


TEN_CH = {"A": "A · Naive", "B": "B · + cắt theo Điều/mục, lọc", "C": "C · + hybrid", "D": "D · + rerank",
          "E": "E · + router 3 công cụ", "F": "F · + grade, tìm lại", "G": "G · đầy đủ (+ tự kiểm)"}
CHI = [("dung", "Tỷ lệ đúng", "pt"), ("hit5", "Hit@5", "pt"), ("mrr10", "MRR@10", "so2"), ("du_nguon10", "Đủ nguồn@10", "pt"),
       ("trich_dung", "Trích dẫn đúng", "pt"), ("co_so_lieu_cam", "Dùng số liệu luật cũ (câu)", "dem"),
       ("faith_ragas", "Faithfulness RAGAS", "so2"), ("relevancy_ragas", "Answer relevancy RAGAS", "so2"),
       ("faithfulness", "Faithfulness 1–5", "so2"), ("relevance", "Relevance 1–5", "so2"),
       ("giay", "Giây / câu", "so1"), ("so_lan_llm", "Lần gọi LLM / câu", "so1")]


def doc_ket_qua():
    from eval.metrics import cham
    from eval.run_eval import CAU_HINH, KQ, doc_cau_hoi
    cau = {q["id"]: q for q in doc_cau_hoi()}
    out = {}
    for ch in CAU_HINH:
        if not os.path.exists(os.path.join(KQ, f"{ch}.jsonl")):
            continue
        rows = cham(ch, dung_llm=False)
        p = os.path.join(KQ, f"cham_{ch}.jsonl")
        dem = {json.loads(x)["id"]: json.loads(x) for x in open(p, encoding="utf-8")} if os.path.exists(p) else {}
        kq = {json.loads(x)["id"]: json.loads(x) for x in open(os.path.join(KQ, f"{ch}.jsonl"), encoding="utf-8")}
        for r in rows:
            c = dem.get(r["id"]) or {}
            if c.get("answer") == kq[r["id"]]["answer"] and "faith_ragas" in c:
                r.update({k: c.get(k) for k in ("faithfulness", "relevance", "faith_ragas", "relevancy_ragas",
                                                "khang_dinh", "ne_tranh")})
            r["answer"] = kq[r["id"]]["answer"]
            r["cau_hoi"] = cau[r["id"]]["cau_hoi"]
        out[ch] = rows
    return out


def _fmt(v, kieu):
    if v is None:
        return "–"
    return {"pt": pt, "so2": lambda x: so(x, 2), "so1": lambda x: so(x, 1), "dem": lambda x: str(int(x))}[kieu](v)


def phan_ket_qua_ag(kq):
    from eval.run_eval import CAU_HINH
    s = ('<section id="s10"><h2>10 · Kết quả so sánh A → G và RAGAS (65 câu)</h2>'
         '<p>Mỗi cấu hình thêm một kỹ thuật so với cấu hình trước, cùng bộ câu hỏi, cùng LLM (Qwen, cấu hình E). '
         'Chấm bằng code: đúng, Hit@5, MRR@10, trích dẫn. Chấm theo RAGAS (giám khảo LLM, 1 lần gọi / câu): '
         'faithfulness = khẳng định có căn cứ / tổng; answer relevancy = cosine BGE-M3 giữa câu hỏi gốc và câu hỏi '
         'suy ngược. Cấu hình chưa chạy ghi <code>[chưa có dữ liệu]</code>.</p>')
    s += '<table><tr><th>Chỉ số</th>' + "".join(f"<th>{TEN_CH[ch]}</th>" for ch in CAU_HINH) + "</tr>"
    for k, t, kieu in CHI:
        s += f"<tr><td>{t}</td>"
        vals = {ch: (sum(r.get(k) or 0 for r in kq[ch]) if kieu == "dem" else tb([r.get(k) for r in kq[ch]]))
                for ch in CAU_HINH if ch in kq}
        tot = None
        if vals and k not in ("giay", "so_lan_llm", "co_so_lieu_cam"):
            tot = max((v for v in vals.values() if v is not None), default=None)
        for ch in CAU_HINH:
            if ch not in kq:
                s += f'<td class="mut">{NA}</td>'
                continue
            v = vals[ch]
            s += f'<td{" class=\"best\"" if tot is not None and v == tot else ""}>{_fmt(v, kieu)}</td>'
        s += "</tr>"
    s += "</table><p class=\"mut\">Ô tô xanh = tốt nhất trong các cấu hình đã chạy.</p>"
    s += '<div class="grid3">'
    for k, t, kieu in (("dung", "Tỷ lệ đúng", "pt"), ("hit5", "Hit@5", "pt"), ("faith_ragas", "Faithfulness RAGAS", "so2"),
                       ("relevancy_ragas", "Answer relevancy RAGAS", "so2"), ("trich_dung", "Trích dẫn đúng", "pt"),
                       ("giay", "Giây / câu", "so1")):
        ds = []
        for ch in CAU_HINH:
            if ch in kq:
                v = tb([r.get(k) for r in kq[ch]])
                if v is not None:
                    ds.append((ch, v, f"{TEN_CH[ch]}: {_fmt(v, kieu)}"))
        f = (lambda v: f"{v * 100:.0f}%") if kieu == "pt" else (lambda v: f"{v:.2f}") if kieu == "so2" else (lambda v: f"{v:.0f}")
        s += f'<div class="pn"><b>{t}</b>' + cot(ds, w=300, h=170, dinh_dang=f, toi_da=1 if kieu != "so1" else None) + "</div>"
    s += "</div>"
    s += '<h3>Tỷ lệ đúng theo nhóm câu</h3><table><tr><th>Nhóm</th>' + "".join(
        f"<th>{ch}</th>" for ch in CAU_HINH if ch in kq) + "</tr>"
    for nh, t in TEN_NHOM.items():
        s += f"<tr><td>{t}</td>"
        for ch in CAU_HINH:
            if ch in kq:
                rs = [r for r in kq[ch] if r["nhom"] == nh]
                s += f"<td>{sum(r['dung'] for r in rs)}/{len(rs)}</td>" if rs else "<td>–</td>"
        s += "</tr>"
    s += "</table>"
    ch_rag = next((ch for ch in "GFEDCBA" if ch in kq and any(r.get("khang_dinh") for r in kq[ch])), None)
    if ch_rag:
        sai = [(r["id"], x["noi_dung"]) for r in kq[ch_rag] for x in (r.get("khang_dinh") or [])
               if x.get("co_can_cu") is not True]
        tong = sum(len(r.get("khang_dinh") or []) for r in kq[ch_rag])
        s += (f'<h3>Khẳng định giám khảo RAGAS cho là KHÔNG có căn cứ – cấu hình {ch_rag} ({len(sai)}/{tong})</h3>'
              '<p class="mut">Đây là nơi cần xem tay: có thể là bịa, hoặc là phép tính/diễn giải đúng mà giám khảo chưa '
              'nhận ra.</p><table><tr><th>Câu</th><th>Khẳng định</th></tr>'
              + "".join(f"<tr><td>{e(i)}</td><td class=\"sm\">{e(t)}</td></tr>" for i, t in sai[:60]) + "</table>")
    chs = [ch for ch in CAU_HINH if ch in kq]
    s += ('<h3>Từng câu × cấu hình</h3><p class="mut">✓ đúng / ✗ sai. Bấm câu hỏi để xem câu trả lời của từng cấu '
          'hình.</p><table><tr><th>Câu</th><th>Câu hỏi</th>' + "".join(f"<th>{ch}</th>" for ch in chs) + "</tr>")
    theo = {ch: {r["id"]: r for r in kq[ch]} for ch in chs}
    for i in theo[chs[0]]:
        s += f'<tr><td><b>{i}</b></td><td class="sm"><details><summary>{e(theo[chs[0]][i]["cau_hoi"])}</summary>'
        for ch in chs:
            r = theo[ch].get(i)
            if r:
                s += f'<div><b>{ch}</b> {"✓" if r["dung"] else "✗"} <span class="mut">{r["giay"]} s</span></div>' \
                     f'<div class="ans">{e((r["answer"] or "")[:1500])}</div>'
        s += "</details></td>"
        for ch in chs:
            r = theo[ch].get(i)
            s += f'<td class="{"okc" if r and r["dung"] else "noc"}">{"✓" if r and r["dung"] else ("✗" if r else "–")}</td>'
        s += "</tr>"
    s += "</table>"
    return s + "</section>"


def phan_viec_con_lai(d):
    def cmd(x):
        return f'<pre class="cmd">{e(x)}</pre>'
    P = ".venv\\Scripts\\python -X utf8 -m eval.thu_tang "
    s = '<section id="s9"><h2>9 · Cách tự test và câu lệnh</h2>'
    s += ('<div class="note">Mọi lệnh chạy trong PowerShell tại <code>D:\\group_project_v2\\bds_rag</code>. RAM/VRAM có hạn: '
          '<b>không chạy đánh giá và giao diện cùng lúc</b>, chỉ mở <b>một</b> phiên giao diện (mỗi phiên nạp riêng '
          'BGE-M3 + reranker lên GPU). Thay đổi đêm 17/12 ghi ở <code>NHAT_KY_THAY_DOI_17_12_2026.md</code>.</div>')
    s += "<h3>0. Bật hệ thống (một lệnh)</h3>" + cmd("cd D:\\group_project_v2\\bds_rag") + cmd(
        "powershell -ExecutionPolicy Bypass -File .\\khoi_dong.ps1        # Docker+Qdrant, PostgreSQL, Tesseract, llama-server E") + cmd(
        "powershell -ExecutionPolicy Bypass -File .\\khoi_dong.ps1 -App   # như trên + mở giao diện http://localhost:8501")
    s += '<h3>1. Test OCR</h3><table><tr><th>Cách</th><th>Lệnh / thao tác</th><th>Mong đợi (đã đo 17/12)</th></tr>'
    for a, b, c in (
        ("Terminal, có đáp án", P + "ocr --file demo\\bo_thu_ocr\\phieu_thu_coc_KH036_scan.pdf --dap-an demo\\bo_thu_ocr\\phieu_thu_coc_KH036_scan.dap_an.txt",
         "CER 6,3%, số tiền 4/4, đoán KH036, tên giấy “Giấy biên nhận tiền đặt cọc”, ~5 s"),
        ("Terminal, ảnh chụp", P + "ocr --file demo\\bo_thu_ocr\\phieu_xac_nhan_du_coc_KH028_anh.jpg --dap-an demo\\bo_thu_ocr\\phieu_xac_nhan_du_coc_KH028_anh.dap_an.txt",
         "CER 1,2%, số 2/2, ~1 s"),
        ("Terminal, 4 trang", P + "ocr --file demo\\bo_thu_ocr\\hop_dong_mua_ban_KH015_scan_4trang.pdf --dap-an demo\\bo_thu_ocr\\hop_dong_mua_ban_KH015_scan_4trang.dap_an.txt",
         "4 trang OCR, đoán KH015"),
        ("Giao diện – trang Tải tài liệu", "Kéo 1 file trong demo\\bo_thu_ocr vào ô tải → chờ trạng thái “Chờ duyệt” → xem ảnh, ô chữ OCR, các trường đoán → sửa → Duyệt",
         "cho_xu_ly → cho_duyet (vài giây) → da_nap; giấy tìm được trong Hỏi đáp. Thử xong: Lịch sử → Gỡ khỏi kho"),
        ("Giao diện – đính kèm trong chat", "Kéo giay_xac_nhan_tien_KH001_dot3_chup.jpg vào khung chat, hỏi “Giấy tôi vừa gửi xác nhận số tiền bao nhiêu, ngày nào, của khách nào?”",
         "Trả lời theo nguồn [T1] “chưa duyệt”: 2.405.200.033 đồng, 09/11/2025, KH001"),
    ):
        s += f"<tr><td>{a}</td><td>{cmd(b) if b.startswith('.venv') else e(b)}</td><td class=\"sm\">{e(c)}</td></tr>"
    s += "</table>"
    s += '<h3>2. Chạy riêng từng tầng (terminal)</h3><table><tr><th>Tầng</th><th>Lệnh</th><th>Xem gì</th></tr>'
    for a, b, c in (
        ("Chunking", "chunk --van-ban luat_kdbds_2023 --dieu 23 --naive", "Điều 23 cắt theo khoản vs naive cắt giữa chữ, lẫn Điều 22"),
        ("Chunking hồ sơ", 'chunk --kh KH001 --giay "đặt cọc" --naive', "Hợp đồng đặt cọc theo ĐIỀU + payload metadata"),
        ("Embedding", 'ma_hoa --cau "tiền đặt cọc tối đa khi bán nhà ở hình thành trong tương lai"', "vector 1024 chiều + từ sparse nặng nhất"),
        ("Pre-retrieval", 'pre --cau "KH001 đóng cọc vậy có đúng luật không?"', "rewrite + JSON plan (câu hỏi con, công cụ, bộ lọc)"),
        ("Pre-retrieval hỏi tiếp", 'pre --truoc "KH001 đóng cọc vậy có đúng luật không?" --cau "Còn KH002 thì sao?"', "rewrite dùng lịch sử"),
        ("Retrieval", 'tim --kho luat --ngay 2025-03-10 --cau "mức tiền đặt cọc tối đa khi bán nhà ở hình thành trong tương lai" --dung "không quá 5% giá bán"', "dense / sparse / lai RRF, ✓ đoạn đúng"),
        ("Reranking", 'rerank --kho luat --ngay 2025-03-10 --cau "mức tiền đặt cọc tối đa khi bán nhà ở hình thành trong tương lai" --dung "không quá 5% giá bán"', "hạng tìm → rerank → gộp, mốc ✂ giữ 8"),
        ("Post-retrieval", 'mo_rong --kho hoso --kh KH001 --cau "số tiền đặt cọc trong hợp đồng đặt cọc"', "đoạn liền kề được thêm"),
        ("Ngữ cảnh vào LLM", 'ngu_canh --kho luat --ngay 2025-03-10 --cau "mức tiền đặt cọc tối đa" --db get_hop_dong:KH001', "khối nguồn [D…][L…], ngân sách 24.000 ký tự"),
        ("Từng nút LangGraph", 'do_thi --cau "KH001 đóng cọc vậy có đúng luật không?" --den grade', "dừng sau nút bất kỳ: rewrite, plan, tool_hoso, rerank, expand, grade, generate, check, finalize"),
        ("Cả đồ thị", 'do_thi --cau "KH001 đóng cọc vậy có đúng luật không?" --chi-tiet', "mọi nút, thời gian, vết"),
        ("RAGAS 1 câu", "cham --cau-hinh G --id LU08 --llm", "chấm code + khẳng định có/không căn cứ, câu hỏi ngược"),
    ):
        s += f"<tr><td>{a}</td><td>{cmd(P + b)}</td><td class=\"sm\">{e(c)}</td></tr>"
    s += "</table>"
    s += '<h3>3. Đánh giá và báo cáo</h3>'
    s += cmd(".venv\\Scripts\\python -X utf8 -m eval.run_eval C E F      # chạy tiếp cấu hình còn thiếu (tự bỏ câu đã có)")
    s += cmd(".venv\\Scripts\\python -X utf8 -m eval.metrics C E F       # chấm RAGAS (giám khảo LLM) cho các cấu hình đó")
    s += cmd(".venv\\Scripts\\python -X utf8 -m eval.bao_cao             # eval\\report.xlsx + eval\\bieu_do\\so_sanh_cau_hinh.png")
    s += cmd(".venv\\Scripts\\python -X utf8 -m eval.trang_mo_phong      # dựng lại trang này từ kết quả mới nhất")
    s += cmd(".venv\\Scripts\\python -X utf8 -m demo.chay_thu_demo 3     # chạy 4 câu demo × 3 lần")
    s += '<h3>4. Test trên giao diện</h3><table><tr><th>Trang</th><th>Thao tác</th><th>Mong đợi</th></tr>'
    for a, b, c in (
        ("Hỏi đáp", "Bấm gợi ý “KH001 đóng cọc vậy có đúng luật không?”, mở khung các bước", "Hiện rewrite, plan, tool_…, rerank, grade, generate, check; câu trả lời có [D…]/[L…]/[H…]"),
        ("Hỏi đáp", "Mở Nguồn → một đoạn [L…] → Xem trang PDF", "Đúng trang văn bản luật gốc"),
        ("Hỏi đáp", "Gõ tiếp “Còn KH002 thì sao?”", "Hiểu là hỏi đặt cọc của KH002"),
        ("Hỏi đáp", "“CĐT được thu tối đa bao nhiêu phần trăm giá trị hợp đồng trước khi bàn giao nhà?”", "Chưa biết: luật thay thế 48/2026/QH16 chưa có trong kho; không đưa 70%"),
        ("Hỏi đáp", "“Khách Vy đã đóng đến đợt mấy rồi?”", "Hỏi lại: 3 khách tên Vy"),
        ("Tiến độ khách", "Đổi số ngày cảnh báo, chọn 1 khách, Hỏi về khách này", "Bảng cảnh báo đổi; sang Hỏi đáp với câu điền sẵn"),
        ("Dashboard › Sửa dữ liệu khách", "KH005, đổi 1 trường, ghi lý do, Lưu (đóng Excel trước) – nhớ sửa lại giá trị cũ", "Excel đổi, CSDL nạp lại, Nhật ký có dòng cũ → mới"),
        ("Dashboard › Thông số / Hệ thống / Nhật ký", "Đổi số ngày cảnh báo; bấm Nạp lại CSDL; xem nhật ký câu hỏi", "Có hiệu lực ngay; việc nền chạy → xong"),
    ):
        s += f"<tr><td>{a}</td><td class=\"sm\">{e(b)}</td><td class=\"sm\">{e(c)}</td></tr>"
    s += "</table>"
    return s + "</section>"


CSS = """:root{--bg:#fbfaf7;--card:#fff;--ink:#2c2c2a;--mut:#5f5e5a;--line:#e3e1d8;--acc:#185fa5;--acc2:#e6f1fb;--g:#0f6e56;--gbg:#e1f5ee;--r:#a32d2d;--rbg:#fcebeb;--a:#854f0b;--abg:#faeeda}
*{box-sizing:border-box}body{margin:0;font-family:"Segoe UI",Arial,sans-serif;background:var(--bg);color:var(--ink);line-height:1.55;font-size:14.5px}
nav{position:fixed;top:0;left:0;bottom:0;width:230px;background:#fff;border-right:1px solid var(--line);padding:20px 14px;overflow:auto}
nav b{display:block;font-size:13px;color:var(--mut);margin:0 0 8px}nav a{display:block;padding:5px 10px;border-radius:8px;color:var(--ink);text-decoration:none;font-size:13.5px}nav a:hover{background:var(--acc2)}
main{margin-left:230px;padding:26px 34px 80px;max-width:1300px}
h1{font-size:24px;font-weight:600;margin:0 0 4px}h2{font-size:19px;font-weight:600;margin:0 0 10px}h3{font-size:15.5px;font-weight:600;margin:20px 0 6px}h4{font-size:14px;margin:16px 0 4px}
section{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 24px;margin:0 0 20px}
table{width:100%;border-collapse:collapse;font-size:13px;margin:6px 0}th,td{border-bottom:1px solid var(--line);padding:6px 7px;text-align:left;vertical-align:top}th{background:#f4f2ec;font-weight:600}
tr.miss td{background:var(--rbg)}tr.ok1 td,li.ok1{background:var(--gbg)}
.sm{font-size:12px}.mut{color:var(--mut);font-size:12px}
.b{display:inline-block;padding:0 7px;border-radius:9px;font-size:11.5px;margin:0 2px}.b.red{background:var(--rbg);color:var(--r)}.b.amber{background:var(--abg);color:var(--a)}.b.green{background:var(--gbg);color:var(--g)}.b.gray{background:#f1efe8;color:var(--mut)}
.note{border-left:4px solid var(--a);background:var(--abg);padding:9px 13px;margin:10px 0;font-size:13.5px}
code{background:#f1efe8;padding:1px 5px;border-radius:5px;font-size:12.5px}
pre{background:#f6f5f0;border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:12px;white-space:pre-wrap;word-break:break-word;max-height:420px;overflow:auto;margin:4px 0}
pre.cmd{background:#1f2328;color:#e6edf3;border:0;margin:3px 0;max-height:none}
.ctxbox{max-height:360px}
details summary{cursor:pointer;color:var(--acc);margin:5px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:12px 0}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}.grid3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}
.pn{border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.stat{border:1px solid var(--line);border-radius:12px;padding:10px 12px}.stat .n{font-size:22px;font-weight:600}.stat .l{font-size:12.5px;color:var(--mut)}
.chunk{border:1px solid var(--line);border-left:4px solid #0f6e56;border-radius:6px;padding:6px 9px;margin:6px 0;font-size:12.5px}.chunk.nv{border-left-color:#a32d2d}
.chunk .ctx{font-family:Consolas,monospace;font-size:11.5px;color:#0f6e56}
ol.top{margin:0;padding-left:18px}ol.top li{padding:1px 3px;border-radius:4px}
.ans{white-space:pre-wrap;background:#f6f5f0;border-radius:8px;padding:8px 10px;margin:6px 0;font-size:13px;max-height:380px;overflow:auto}
.bar1{display:inline-block;height:10px;background:#257de0;border-radius:0 4px 4px 0;margin-right:6px;vertical-align:middle}
table.tl td{padding:4px 7px}
svg .hv:hover path{opacity:.8}
td.best{background:var(--gbg);font-weight:600}td.okc{color:var(--g);text-align:center}td.noc{color:var(--r);text-align:center;background:var(--rbg)}
@media(max-width:1000px){nav{display:none}main{margin-left:0}.grid2,.grid3{grid-template-columns:1fr}}"""


def main():
    d = json.load(open(SRC, encoding="utf-8"))
    nav = [("s0", "Luồng dữ liệu tổng thể"), ("s1", "1 · Chunking"), ("s2", "2 · Pre-retrieval"), ("s3", "3 · Retrieval"),
           ("s4", "4 · Post-retrieval, rerank"), ("s5", "5 · Sinh và tự kiểm"), ("s6", "6 · LangGraph"),
           ("s7", "7 · Đánh giá (RAGAS)"), ("s8", "8 · Kết quả B"), ("s10", "10 · So sánh A–G, RAGAS"),
           ("s9", "9 · Cách tự test, câu lệnh")]
    body = (f'<h1>Mô phỏng pipeline Agentic RAG – hồ sơ BĐS</h1><p class="mut">Số đo thật, chạy lúc {e(d.get("luc"))} '
            '(<code>python -m eval.mo_phong</code>) · không có số minh họa; chỗ thiếu ghi <code>[chưa có dữ liệu]</code>.</p>')
    body += ('<section id="s0"><h2>Luồng dữ liệu tổng thể</h2><p>Bốn luồng: ① nạp hồ sơ/luật vào Qdrant, ② nạp Excel '
             'vào PostgreSQL, ③ tài liệu mới qua hàng đợi và duyệt, ④ mỗi câu hỏi qua đồ thị LangGraph. Nét đứt = dữ '
             'liệu đi giữa các luồng.</p>' + so_do_luong(d) + "</section>")
    body += phan_chunking(d) + phan_pre(d) + phan_tim(d) + phan_post(d) + phan_sinh(d) + phan_langgraph(d)
    body += phan_ragas(d) + phan_ket_qua_b(d) + phan_ket_qua_ag(doc_ket_qua()) + phan_viec_con_lai(d)
    out = ('<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
           f'initial-scale=1"><title>Mô phỏng pipeline Agentic RAG</title><style>{CSS}</style></head><body><nav>'
           '<b>MÔ PHỎNG</b>' + "".join(f'<a href="#{a}">{e(b)}</a>' for a, b in nav) + f"</nav><main>{body}</main></body></html>")
    open(OUT, "w", encoding="utf-8").write(out)
    print("Đã ghi", OUT, f"{len(out) // 1024} KB")


if __name__ == "__main__":
    main()
