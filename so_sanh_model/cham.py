import html
import json
import re
import statistics as st
import unicodedata
from pathlib import Path

GOC = Path(__file__).resolve().parent
KQ = GOC / "ket_qua"
TEN_NHOM = {"ro_rang": "Viết rõ ràng", "viet_tat": "Viết tắt, không dấu", "de_nham": "Nhiều người, dễ nhầm", "sua_lai": "Sửa lại thông tin",
            "ngay_thang": "Ngày tháng", "khong_bia": "Không được bịa", "doan_ho_so": "Đọc đoạn hồ sơ (RAG)"}


def chuan(k, v):
    s = unicodedata.normalize("NFC", str(v)).strip()
    if k in ("cccd", "cccd_vo_chong", "sdt", "so_tien"):
        return re.sub(r"\D", "", s)
    if k.startswith("ngay_"):
        m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", s)
        return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else s
    return re.sub(r"[\s,.;:]+", " ", s.casefold()).strip()


def cham(c, x):
    j = (x or {}).get("json") or {}
    f = j.get("truong") if isinstance(j.get("truong"), dict) else {}
    f = {k: v for k, v in f.items() if v not in (None, "", [], {})}
    r = {"json_ok": bool(j), "y_dinh": j.get("y_dinh") == c["y_dinh"], "dung": [], "sai": [], "sot": [], "thua": []}
    for k, v in c["truong"].items():
        r["sot" if k not in f else "dung" if chuan(k, f[k]) == chuan(k, v) else "sai"].append(k)
    r["thua"] = [k for k in f if k not in c["truong"]]
    r["tron_ven"] = r["json_ok"] and r["y_dinh"] and not (r["sai"] or r["sot"] or r["thua"])
    r["f"], r["y"] = f, j.get("y_dinh")
    return r


def tong(cap, xs):
    n = len(cap)
    s = {k: sum(len(r[k]) for _, r in cap) for k in ("dung", "sai", "sot", "thua")}
    can = s["dung"] + s["sai"] + s["sot"]
    g = [x["giay"] for x in xs if x["giay"]]
    return {**s, "n": n, "can": can, "tron": sum(r["tron_ven"] for _, r in cap), "y": sum(r["y_dinh"] for _, r in cap),
            "json": sum(r["json_ok"] for _, r in cap), "tb": st.median(g) if g else None, "max": max(g) if g else None}


def main():
    mh = json.loads((GOC / "mo_hinh.json").read_text(encoding="utf-8"))
    bo = json.loads((GOC / "bo_thu.json").read_text(encoding="utf-8"))
    chay = {}
    for t in mh:
        p = KQ / f"{t}.jsonl"
        if p.exists():
            d = {x["id"]: x for x in map(json.loads, p.read_text(encoding="utf-8").splitlines()) if not x["loi"]}
            if d:
                chay[t] = d
    if not chay:
        raise SystemExit("Chưa có kết quả nào. Chạy chay.py trước.")
    chung = [c for c in bo if all(c["id"] in d for d in chay.values())]
    KQua = {t: {c["id"]: cham(c, d[c["id"]]) for c in chung} for t, d in chay.items()}
    T = {t: tong([(c, KQua[t][c["id"]]) for c in chung], [chay[t][c["id"]] for c in chung]) for t in chay}
    dong = [("Câu đúng trọn vẹn", lambda s: f"{s['tron']}/{s['n']}"), ("Trường trích đúng", lambda s: f"{s['dung']}/{s['can']}"),
            ("Trường sai giá trị", lambda s: s["sai"]), ("Trường bỏ sót", lambda s: s["sot"]), ("Trường thêm thừa/bịa", lambda s: s["thua"]),
            ("Đúng ý định", lambda s: f"{s['y']}/{s['n']}"), ("JSON hợp lệ", lambda s: f"{s['json']}/{s['n']}"),
            ("Thời gian giữa (giây)", lambda s: s["tb"]), ("Lâu nhất (giây)", lambda s: s["max"])]
    print(f"So trên {len(chung)}/{len(bo)} câu mọi model đều đã chạy")
    for ten, fn in dong:
        print(f"  {ten:24}", " | ".join(f"{t}: {fn(T[t])}" for t in chay))
    e = lambda s: html.escape(str(s))
    dau = "".join(f"<th>{e(mh[t]['ten'])}</th>" for t in chay)
    b1 = "".join(f"<tr><td>{e(a)}</td>" + "".join(f"<td>{e(fn(T[t]))}</td>" for t in chay) + "</tr>" for a, fn in dong)
    b2 = ""
    for nh, ten in TEN_NHOM.items():
        cs = [c for c in chung if c["nhom"] == nh]
        if cs:
            b2 += f"<tr><td>{e(ten)}</td>" + "".join(f"<td>{sum(KQua[t][c['id']]['tron_ven'] for c in cs)}/{len(cs)}</td>" for t in chay) + "</tr>"
    b3 = ""
    for c in chung:
        o = ""
        for t in chay:
            r = KQua[t][c["id"]]
            li = f"<li class='{'ok' if r['y_dinh'] else 'x'}'>ý định: {e(r['y'])}</li>"
            for k, v in r["f"].items():
                lop, gh = ("ok", "") if k in r["dung"] else ("x", f" (đúng: {e(c['truong'][k])})") if k in r["sai"] else ("x", " (thừa)")
                li += f"<li class='{lop}'>{e(k)}: {e(v)}{gh}</li>"
            li += "".join(f"<li class='x'>{e(k)}: bỏ sót (đúng: {e(c['truong'][k])})</li>" for k in r["sot"])
            o += f"<td><b>{'Đúng' if r['tron_ven'] else 'Có lỗi'}</b> · {e(chay[t][c['id']]['giay'])} giây<ul>{li}</ul></td>"
        b3 += f"<tr><td>{c['id']}<br><small>{e(TEN_NHOM[c['nhom']])}</small></td><td class='v'>{e(c['vao'])}</td>{o}</tr>"
    (KQ / "bao_cao.html").write_text(f"""<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>So sánh model trích thông tin</title><style>
body{{font:15px/1.5 'Segoe UI',sans-serif;margin:24px auto;max-width:1300px;padding:0 16px;color:#1c2430;background:#fff}}
.b{{overflow-x:auto;margin-bottom:28px}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #d5dae1;padding:8px 10px;text-align:left;vertical-align:top}}
th{{background:#f2f4f7}}ul{{margin:4px 0;padding-left:18px}}.ok{{color:#17663a}}.x{{color:#b3261e;font-weight:600}}.v{{white-space:pre-wrap;max-width:380px}}</style>
<h1>So sánh model đọc tin nhắn và đoạn hồ sơ</h1><p>So trên {len(chung)}/{len(bo)} câu mọi model đều đã chạy. Mọi thông tin cá nhân trong bộ thử đều là giả.</p>
<div class="b"><table><tr><th>Tổng hợp</th>{dau}</tr>{b1}</table></div>
<div class="b"><table><tr><th>Câu đúng trọn vẹn theo nhóm</th>{dau}</tr>{b2}</table></div>
<div class="b"><table><tr><th>Câu</th><th>Đầu vào</th>{dau}</tr>{b3}</table></div></html>""", encoding="utf-8")
    print("Báo cáo:", KQ / "bao_cao.html")


if __name__ == "__main__":
    main()
