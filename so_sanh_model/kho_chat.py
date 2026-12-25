import html
import json
import os
import re
import time

from dien_ho_so.khach_moi import _dpapi
from so_sanh_model import ung_dung as U
from tro_ly_chung.dieu_phoi import TEN

from desktop import giao_dien as G

TOI_DA = 200


def _thu_muc():
    d = U.KQ / "tro_chuyen"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _tep(phien):
    if not re.fullmatch(r"[0-9a-f]{32}", str(phien)):
        raise ValueError("Mã cuộc trò chuyện không hợp lệ")
    return _thu_muc() / f"{phien}.bin"


def luu(phien, d):
    f = _tep(phien)
    tam = f.with_suffix(".tam")
    tam.write_bytes(_dpapi("CryptProtectData", json.dumps({**d, "luc": time.time()}, ensure_ascii=False, default=str).encode("utf-8")))
    os.replace(tam, f)


def doc(phien):
    return json.loads(_dpapi("CryptUnprotectData", _tep(phien).read_bytes()))


def ds():
    ra = []
    for f in sorted(_thu_muc().glob("*.bin"), key=lambda f: f.stat().st_mtime, reverse=True)[:TOI_DA]:
        try:
            ra.append((f.stem, doc(f.stem)["ten"]))
        except (OSError, ValueError, KeyError):
            continue
    return ra


def xoa(phien):
    _tep(phien).unlink(missing_ok=True)


MUC = {"Kết luận", "Căn cứ và phân tích", "Rủi ro nếu làm sai", "Nên làm", "Cần bạn cho biết thêm", "Căn cứ:", "Lưu ý:", "Giải thích", "Số tiền phải nộp", "Cảnh báo pháp lý", "Lưu ý pháp lý", *TEN.values()}
_MA = re.compile(r"\[([LB]\d+)\]")


def ve(chu, co=()):
    e = lambda s: _MA.sub(lambda m: f"<a href='{m[1]}' style='color:{G.XANH};text-decoration:none'>[{m[1]}]</a>" if m[0] in co else m[0], html.escape(s, quote=False))
    ra, bang = [], []

    def dong_bang():
        if bang:
            o = lambda t, x: f"<{t} align='left' style='padding:4px 8px'>{e(x.strip())}</{t}>"
            ra.append("<table border='1' cellspacing='0' cellpadding='0' width='100%' style='border-collapse:collapse;margin:6px 0'>" + "".join("<tr>" + "".join(o("td" if i else "th", x) for x in h) + "</tr>" for i, h in enumerate(bang)) + "</table>")
            bang.clear()
    for d in str(chu).split("\n"):
        s = d.strip()
        if s.startswith("| ") and s.endswith(" |"):
            bang.append(s[2:-2].split(" | "))
            continue
        dong_bang()
        if not s:
            ra.append("<p style='margin:0;font-size:5pt'>&nbsp;</p>")
        elif m := re.match(r"Trích (\[L\d+\]): (.*)", s):
            ra.append(f"<p style='margin:2px 0 6px 26px;color:{G.CHU_PHU}'><i>{html.escape(m[2], quote=False)}</i> " + (f"<a href='{m[1][1:-1]}' style='color:{G.XANH};text-decoration:none'>Đọc cả điều</a>" if m[1] in co else "") + "</p>")
        elif s in MUC:
            ra.append(f"<p style='margin:4px 0 2px 0'><b>{html.escape(s)}</b></p>")
        elif re.match(r"\d+\. .{8,}\?$", s):
            ra.append(f"<p style='margin:5px 0 2px 0'><b>{e(s)}</b></p>")
        elif s.startswith("- "):
            ra.append(f"<p style='margin:2px 0 2px {14 + 6 * (len(d) - len(d.lstrip()))}px;text-indent:-10px'>• {e(s[2:])}</p>")
        else:
            ra.append(f"<p style='margin:1px 0 1px {6 * (len(d) - len(d.lstrip()))}px'>{e(s)}</p>")
    dong_bang()
    return "".join(ra)


def gon(r):
    giu = ("cach", "muc", "tieu_de", "noi", "doc_dieu", "dau_hieu")
    return {"phan": [{**{k: p[k] for k in ("tro_ly", "trang_thai", "tra_loi", "nguon", "canh_bao", "tep")}, "them": {k: p["them"][k] for k in giu if k in p["them"]}} for p in r["phan"]],
            "buoc": list(r["buoc"]), "doan": r["doan"], "tai_lieu": [], "nhap_file": [], "mo_nhap": None, "dang_xem": None, "so": r.get("so") or [], "goi_y": r.get("goi_y") or []}
