import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

from dien_ho_so import dien, kiem_dien
from dien_ho_so.cau_hinh import GOC
from dien_ho_so.mua_lai import DUNG_DUOC, GIAY, doc
from du_lieu_dat import kho
from du_lieu_dat.tro_ly import ban_phieu

NAY = dt.date(2026, 12, 24)
DOC = [("đặt cọc 300 triệu", {"dc.tien": "300000000"}), ("tìm nhà tầm 7 tỷ", {}), ("khách trả giá 6 tỷ 5", {}), ("người bán là cháu của chủ nhà", {}),
       ("giá chốt 6,8 tỷ, cọc trước 200 triệu trong 30 ngày", {"hd.gia": "6800000000", "dc.tien": "200000000", "dc.den": "23/01/2027"}), ("trả đợt 1 500 triệu", {"tra.tien": "500000000"}),
       ("chủ nhà tên Lê Văn Cũ, CCCD 001080000999, địa chỉ 5 phố Huế, Hà Nội, vợ là Trần Thị Mới", {"ban.dai_dien": "Lê Văn Cũ", "ban.dd_cccd": "001080000999", "ban.dia_chi": "5 phố Huế, Hà Nội", "ban2.ho_ten": "Trần Thị Mới"}),
       ("sổ đỏ số CH 123456, thửa đất số 12, tờ bản đồ số 5, số vào sổ CS 00123", {"gcn.so": "CH 123456", "gcn.thua": "12", "gcn.to": "5", "gcn.vao_so": "CS 00123"})]


def main():
    hong = 0
    for tin, can in DOC:
        ra = doc(tin, NAY)[0]
        hong += ra != can
        print("đạt " if ra == can else "HỎNG", tin, "" if ra == can else ra)
    cdt = [str(v) for k, v in json.loads((GOC / "chu_dau_tu.json").read_text(encoding="utf-8")).items() if v and k.startswith("ban.")]
    giu = {k: (v, "Bạn nhắn") for k, v in {**DOC[6][1], **DOC[7][1], "dc.tien": "300000000", "dc.den": "23/01/2027", "tra.tien": "500000000", "dc.ngay": "24/12/2026"}.items()}
    can, loi, n = [ban_phieu(b) for b in kho.hoi("SELECT * FROM bds WHERE muc_dich = 'ban' ORDER BY ma_bds")], [], 0
    with tempfile.TemporaryDirectory() as t:
        i, m = map(int, sys.argv[1].split("/")) if len(sys.argv) > 1 else (1, 1)
        chinh = [g for ds in GIAY.values() for g in ds]
        for stt, b in enumerate(can):
            if stt % m != i - 1:
                continue
            for g in DUNG_DUOC if stt // m % 6 == 0 else chinh:
                for kh, gi in ((None, {}), ("KH022", giu)):
                    p = dien.soan(g, kh, hom_nay=NAY, mua_lai={"can": b, "giu": gi})
                    f = dien.xuat(p, p["ma_xac_nhan"], Path(t))
                    n += 1
                    loi += [(b["ma_bds"], g, x) for x in kiem_dien.kiem(p, f)]
                    chu = "\n".join(o[3] for o in p["o"])
                    loi += [(b["ma_bds"], g, "lọt thông tin chủ đầu tư: " + v) for v in cdt if v in chu]
                    f.unlink()
    print(f"{len(can)} tin rao, {n} file, {len(loi)} lỗi")
    for x in loi[:8]:
        print("  ", x)
    raise SystemExit(bool(hong or loi))


if __name__ == "__main__":
    main()
