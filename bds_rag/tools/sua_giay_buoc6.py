import csv, datetime, glob, os, re, sys

import docx
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from tools import sinh_ho_so as S, tinh_huong
from tools.doi_chieu import excel_rows, plain

DATA = os.path.join(S.ROOT, "data")
THU = "--thu" in sys.argv
NOW = datetime.datetime.now().isoformat(timespec="seconds")
LOG = []


def L(p):
    return S.LP + os.path.normpath(p)


def kh_dir(kh):
    return glob.glob(os.path.join(S.MOCK, kh + "*"))[0]


def paras(d):
    for el in d.element.body.iter(qn("w:p")):
        yield Paragraph(el, d)


def rows(name):
    return list(csv.DictReader(open(os.path.join(DATA, name), encoding="utf-8-sig")))


def log(kh, act, rel, why, keep=""):
    LOG.append([NOW, kh, act, rel, why, keep])
    print(f"  {kh} {act}: {rel} – {why}")


def dien_cccd(X, TH):
    for r in rows("doi_chieu_lech.csv"):
        if "để trống" not in r["ket_qua"]:
            continue
        kh = r["ma_kh"]; c = S.ctx_for(kh, X, TH); root = kh_dir(kh)
        for f in glob.glob(os.path.join(root, "**", "*.docx"), recursive=True):
            pf = plain(os.path.basename(f))
            if not re.search(r"cccd|can cuoc", pf):
                continue
            d = docx.Document(L(f)); body = "\n".join(S._ptext(p) for p in paras(d))
            m = re.search(r"Họ, chữ đệm và tên khai sinh:\s*([^\n\t.]+)", body)
            ten = (m.group(1).strip() if m else "")
            if c["vo_chong"] and (plain(c["vo_chong"]) in pf or plain(c["vo_chong"]) == plain(ten)):
                so = c["cccd_vc"]
            elif plain(c["ten"]) in pf or plain(c["ten"]) == plain(ten) or not ten:
                so = c["cccd"]
            else:
                print("  ?? không rõ người:", f); continue
            if not so:
                continue
            n = 0
            for p in paras(d):
                if re.search(r"Số định danh cá nhân:\s*$", S._ptext(p)):
                    runs = S._text_runs(p)
                    t = runs[-1].xpath("./w:t")[-1]
                    t.text = t.text.rstrip() + " " + so
                    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve"); n += 1
            if n:
                if not THU: d.save(L(f))
                log(kh, "sua_noi_dung", os.path.relpath(f, root), f"điền số định danh cá nhân {so} (theo Excel) vào ô đang để trống")


def xoa_trung(X, TH):
    for r in rows("doi_chieu_dien_sai.csv"):
        if not r["loai"].startswith("khác loại giấy"):
            continue
        kh = r["ma_kh"]; a, b = [x.strip() for x in r["chi_tiet"].split("≡")]
        root = kh_dir(kh)
        if "Quyết định bổ nhiệm" in a and "phân cấp" in b:
            xoa, giu = a, b
            con = [f for f in glob.glob(os.path.join(root, os.path.dirname(a), "*.docx")) if os.path.normpath(f) != os.path.normpath(os.path.join(root, a))]
            if not con:
                c = S.ctx_for(kh, X, TH); f = os.path.join(root, a)
                if not THU:
                    tinh_huong.mau_tu_soan(a, c).save(L(f))
                log(kh, "sua_noi_dung", a, "bản cũ là Quyết định phân cấp thẩm quyền ký (trùng y hệt giấy mục 4); soạn lại Quyết định bổ nhiệm người đại diện chủ đầu tư từ Excel")
                continue
        elif "cap_nhat" in b:
            xoa, giu = b, a
        elif "02-Hợp đồng thế chấp" in b:
            xoa, giu = b, a
        else:
            print("  ?? chưa có cách xử lý:", r); continue
        f = os.path.join(root, xoa)
        if os.path.exists(L(f)):
            if not THU: os.remove(L(f))
            log(kh, "xoa_file", xoa, "nội dung y hệt giấy khác loại trong cùng khách (bản thừa)", giu)


def thay_thong_bao(X, TH):
    for r in rows("doi_chieu_dien_sai.csv"):
        if "13/06/2019" not in r["loai"]:
            continue
        kh = r["ma_kh"]; c = S.ctx_for(kh, X, TH); rel = r["chi_tiet"]
        d = tinh_huong.mau_tu_soan(rel, c)
        if d is None:
            print("  ?? không soạn được:", rel); continue
        f = os.path.join(kh_dir(kh), rel)
        if not THU: d.save(L(f))
        log(kh, "sua_noi_dung", rel, "thay toàn bộ nội dung: bản cũ chép văn bản thật của dự án khác (D'.Capitale, 2019); soạn lại từ Excel của khách")


NGAY_LOI = re.compile(r"(ngày (\d{1,2}) tháng (\d{1,2}) năm )(?:20\d\d/\d\d/|20)(20\d\d)")


def sua_ngay(X, TH):
    for r in rows("doi_chieu_dien_sai.csv"):
        if not r["loai"].startswith("ngày văn bản bất thường") or "13/06/2019" in r["loai"] or "2003" in r["loai"]:
            continue
        kh = r["ma_kh"]; c = S.ctx_for(kh, X, TH); rel = r["chi_tiet"]
        f = os.path.join(kh_dir(kh), rel); d = docx.Document(L(f)); sua = []
        for p in paras(d):
            t = S._ptext(p)
            def rep(m):
                ngay = f"{int(m.group(2)):02d}/{int(m.group(3)):02d}/{m.group(4)}"
                sua.append(ngay)
                return f"{m.group(1)}{m.group(4)}" if ngay == c["ngay_bg"] else f"ngày {S.NA}"
            n = NGAY_LOI.sub(rep, t)
            if n != t:
                S.set_para(p, n)
        if sua:
            if not THU: d.save(L(f))
            log(kh, "sua_noi_dung", rel, f"sửa ngày bị lỗi ghép chuỗi (vd 'năm 202027', 'năm 2019/11/2027') thành {', '.join(sorted(set(sua)))} – khớp ngày bàn giao Excel {c['ngay_bg']}")


def main():
    X, TH = excel_rows(), S.load_th()
    print("== điền CCCD"); dien_cccd(X, TH)
    print("== xóa bản trùng"); xoa_trung(X, TH)
    print("== thay thông báo bàn giao"); thay_thong_bao(X, TH)
    print("== sửa ngày lỗi"); sua_ngay(X, TH)
    print(len(LOG), "thay đổi", "(chạy thử, chưa ghi)" if THU else "")
    if not THU:
        S.log_rows(LOG)


if __name__ == "__main__":
    main()
