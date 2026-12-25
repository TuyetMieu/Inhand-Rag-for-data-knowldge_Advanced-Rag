import csv
import hashlib
import json
import os
import re

from dien_ho_so.cau_hinh import DANH_MUC, DU_LIEU

import docx
from tools.doi_chieu import plain
from tools.sinh_ho_so import FORM, GAP, LP, has_gaps, templates
from tools.gen_metadata import stage_of

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

BAT_BUOC = {
    1: ["phieu thong tin khac hang", "2.cccd", "/ho so dat coc", "phieu thu tien dat co",
        "phieu xac nhan da nhan du tien dat coc", "phieu xac nhan can khong bi ban trung",
        "phieu tinh gia ban va tien do thanh toan"],
    2: ["15.hop dong mua ban", "16.phu luc", "17.phu luc", "18.phu luc", "19.phu luc", "20 phu luc",
        "thong tin cu tru", "xac nhan dong so huu"],
    4: ["phieu kiem tra hien trang truoc ban giao"],
    5: ["bien ban giao nhan giay chung nhan", "don dang ky bien dong"],
}

CHON_BAN = {"ho so dat coc": "03", "van ban uy quyen": "03", "phieu xac nhan can khong bi ban trung": "03", "van ban xac dinh thoa thuan tai san rieng": "02"}

KHONG_HOP = [
    (r"Kho bạc Nhà nước|KBNN", "Mẫu ủy nhiệm chi/chứng từ của Kho bạc Nhà nước (ngân sách), không phải của ngân hàng thương mại"),
    (r"sắp xếp lại, xử lý|cơ quan quản lý cấp trên", "Mẫu kiểm tra nhà đất là tài sản công, không phải nhà ở thương mại"),
]


def dieu_kien(p):
    dk = []
    for mau, ten in [("ch-001", "ket_hon"), ("ch-002", "doc_than"), ("ch-003", "dong_so_huu"),
                     ("ch-004", "tai_san_rieng"), ("ch-005", "doanh_nghiep")]:
        if mau in p:
            dk.append(ten)
    if "mua qua mo gioi" in p or "mua qua moi gioi" in p:
        dk.append("moi_gioi")
    if "vay ngan hang" in p or "ngan hang giai ngan" in p:
        dk.append("vay")
    if "thanh toan cham" in p:
        dk.append("tra_cham")
    if "giay to hon nhan" in p:
        dk.append("tai_san_rieng" if "tai san rieng" in p else "doc_than" if "tinh trang hon nhan" in p else "ket_hon")
    if re.search(r"van ban uy quyen|pham vi uy quyen", p):
        dk.append("uy_quyen")
    if "can ho chung cu" in p:
        dk.append("chung_cu")
    if "biet thu, lien ke" in p:
        dk.append("thap_tang")
    return dk


def moc(st, p):
    if st == 1:
        return "dat_coc" if re.search(r"/ho so (gia ban|dat coc|phe duyet)|/chung tu nhan tien|dat coc", p) else "giu_cho"
    if st == 5:
        return "nhan_gcn" if "bien ban giao nhan" in p else "nop_ho_so_sang_ten"
    return {2: "ky_hdmb", 3: "thanh_toan", 4: "ban_giao"}[st]


def doc_chu(path):
    d = docx.Document(LP + os.path.normpath(path))
    return ["".join(t.text or "" for t in p.iter(W + "t")) for p in d.element.body.iter(W + "p")]


def chon_ban(rel, files):
    dau = CHON_BAN.get(plain(rel.split("/")[-1]).strip(" ."))
    if not dau:
        return files
    ds = [f for f in sorted(os.listdir(LP + os.path.normpath(os.path.join(FORM, rel)))) if f.startswith(dau) and f.lower().endswith(".docx")]
    if len(ds) != 1:
        raise LookupError(f"{rel}: cần đúng một bản {dau}, thấy {ds}")
    return ds


def ban_do_theo_bam():
    p = DU_LIEU / "ban_do_o.json"
    if not p.exists():
        return {}
    ra = {}
    for k, m in json.loads(p.read_text(encoding="utf-8")).items():
        ra.setdefault(m["sha256"], (k, any("NGHIÊM TRỌNG" in c for c in m["canh_bao"])))
    return ra


def lap():
    out, dem, bd = [], {}, ban_do_theo_bam()
    for rel, files in sorted(templates().items()):
        phan = rel.split("/")
        st = stage_of(phan[0])
        p = "/" + plain("/".join(phan[1:]))
        files = chon_ban(rel, files)
        for f in files:
            dem[st] = dem.get(st, 0) + 1
            goc = os.path.join(FORM, rel, f)
            chu = doc_chu(goc)
            ca = "\n".join(chu)
            ten = re.sub(r"^\d+\s*[-_.]\s*", "", os.path.splitext(f)[0]).strip(" .")
            if len(files) == 1 and len(phan) > 1:
                ten = re.sub(r"^\d+\s*\.?\s*", "", phan[-1]).strip(" .") or ten
            dk = dieu_kien(p)
            with open(LP + os.path.normpath(goc), "rb") as fh:
                ma_bd, khoa = bd.get(hashlib.sha256(fh.read()).hexdigest(), (None, False))
            out.append({
                "id": f"G{st}-{dem[st]:02d}", "giai_doan": st, "moc": moc(st, p), "ten": ten,
                "bat_buoc": any(x in p for x in BAT_BUOC.get(st, [])), "dieu_kien": dk,
                "so_cho_trong": sum(len(GAP.findall(x)) for x in chu),
                "dien_duoc": has_gaps(goc),
                "canh_bao": next((g for m, g in KHONG_HOP if re.search(m, ca, re.I)), None),
                "duong_dan": f"{rel}/{f}", "nhieu_mau_cung_thu_muc": len(files) > 1,
                "ma_ban_do": ma_bd, "khoa_dien": khoa,
            })
    return out


def doc():
    return json.loads(DANH_MUC.read_text(encoding="utf-8"))


def main():
    ds = lap()
    DU_LIEU.mkdir(exist_ok=True)
    DANH_MUC.write_text(json.dumps(ds, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(DU_LIEU / "danh_muc_mau.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ds[0]))
        w.writeheader()
        w.writerows({**x, "dieu_kien": " + ".join(x["dieu_kien"])} for x in ds)
    print(len(ds), "mẫu ->", DANH_MUC)
    for st in range(1, 6):
        g = [x for x in ds if x["giai_doan"] == st]
        print(f"  GĐ{st}: {len(g)} mẫu, bắt buộc {sum(x['bat_buoc'] for x in g)}, có điều kiện {sum(bool(x['dieu_kien']) for x in g)}, "
              f"không có chỗ trống {sum(not x['dien_duoc'] for x in g)}, cảnh báo {sum(bool(x['canh_bao']) for x in g)}")
    for x in ds:
        if x["canh_bao"] or not x["dien_duoc"]:
            print("   !", x["id"], x["ten"], "|", x["canh_bao"] or "không có chỗ trống")


if __name__ == "__main__":
    main()
