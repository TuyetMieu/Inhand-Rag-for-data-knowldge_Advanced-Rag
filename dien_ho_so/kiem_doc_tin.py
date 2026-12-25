import datetime as dt
import importlib.util
import json
import sys
import time

from dien_ho_so.cau_hinh import DU_LIEU, GOC
from dien_ho_so.doc_tin_nhan import LoiModel, chuan_hoa, giai_json, goi_model

SS = GOC.parent / "so_sanh_model"
HN = dt.date(2026, 12, 22)
MO = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv[:-1] else "nemotron"
TEP = DU_LIEU / ("tra_loi_cau_moi.json" if MO == "nemotron" else f"tra_loi_cau_moi_{MO}.json")
CU = SS / "ket_qua" / f"{MO}.jsonl"
D, C, H = "dien_giay", "de_cu", "hoi_dap"
MOI = [
    ("Mốt ký hợp đồng đặt cọc cho KH9, cọc 2 tỷ 1 nhé", D, dict(giay="dat_coc", ma_kh="KH009", so_tien="2100000000", ngay_ky="24/12/2026"), []),
    ("Mai Thị Thử Hai, sn 7-8-95, cccd 001 195 000 777, đt 0900 000 778. Lập phiếu thông tin giúp em", D,
     dict(giay="phieu_thong_tin", ho_ten="Mai Thị Thử Hai", ngay_sinh="07/08/1995", cccd="001195000777", sdt="0900000778"), []),
    ("Khách Hồ Văn Nháp, cccd 00109000012, sinh 12/12/1990", D, dict(ho_ten="Hồ Văn Nháp", ngay_sinh="12/12/1990"), ["cccd"]),
    ("Chồng em là Lý Văn Giả cccd 001080000131, em là Đinh Thị Mẫu cccd 001182000242, em đứng tên mua", D,
     dict(ho_ten="Đinh Thị Mẫu", cccd="001182000242", vo_chong="Lý Văn Giả", cccd_vo_chong="001080000131", hon_nhan="Đã kết hôn"), []),
    ("KH031 hôm nay bàn giao nhà, lập biên bản giúp", D, dict(giay="ban_giao", ma_kh="KH031", ngay_ky="22/12/2026"), []),
    ("Ngày mai KH012 đặt cọc thì cần những giấy tờ gì?", C, dict(ma_kh="KH012", ngay_ky="23/12/2026"), []),
    ("Gửi thông báo thanh toán đợt 3 cho KH040, số tiền 1.250.500.000đ", D, dict(giay="thong_bao_thanh_toan", ma_kh="KH040", so_tien="1250500000"), []),
    ("cccd khach cap ngay 5/6/21 o cuc canh sat qlhc ve ttxh, email la test.nhap@example.com", D,
     dict(ngay_cap="05/06/2021", noi_cap="cuc canh sat qlhc ve ttxh", email="test.nhap@example.com"), []),
    ("Tiền cọc 200 triệu, à không 250 triệu, của KH018, làm lại hợp đồng cọc", D, dict(giay="dat_coc", ma_kh="KH018", so_tien="250000000"), []),
    ("Căn GH5-22 còn trống không em?", H, dict(ma_can="GH5-22"), []),
    ("Anh Phan Văn Tạm chưa vợ, thường trú 21 ngách 3 phố Bịa, Hà Nội", D,
     dict(ho_ten="Phan Văn Tạm", hon_nhan="Độc thân", dia_chi="21 ngách 3 phố Bịa, Hà Nội"), []),
    ("KH003 thanh toán chậm thì bị phạt thế nào?", H, dict(ma_kh="KH003"), []),
    ("Cô Trịnh Thị Vắng ủy quyền cho cháu Trịnh Văn Thay, cccd của cháu 001099000353, làm giấy ủy quyền", D,
     dict(giay="uy_quyen", ho_ten="Trịnh Thị Vắng", nguoi_uy_quyen="Trịnh Văn Thay"), ["cccd"]),
    ("Làm đơn đăng ký biến động cho KH 27, 5 ngày nữa nộp", D, dict(giay="dang_ky_bien_dong", ma_kh="KH027"), []),
]


def cham_module():
    sp = importlib.util.spec_from_file_location("cham_ss", SS / "cham.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m.cham


def main():
    cham = cham_module()
    cu = {c["id"]: c for c in json.loads((SS / "bo_thu.json").read_text(encoding="utf-8"))}
    bo = [("câu cũ", c, x["tho"], []) for x in map(json.loads, CU.read_text(encoding="utf-8").splitlines() if CU.exists() else [])
          for c in [cu[x["id"]]]]
    luu = json.loads(TEP.read_text(encoding="utf-8")) if TEP.exists() else {}
    for i, (tin, y, t, hoi) in enumerate(MOI, 1):
        if tin not in luu and "--goi" in sys.argv:
            try:
                luu[tin] = goi_model(tin, HN, MO)
            except LoiModel as e:
                print("Dừng gọi:", e)
                break
            TEP.write_text(json.dumps(luu, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(6.8)
    bo += [("câu mới", {"id": f"M{i:02d}", "vao": tin, "y_dinh": y, "truong": t}, luu[tin], hoi)
           for i, (tin, y, t, hoi) in enumerate(MOI, 1) if tin in luu]
    if not bo:
        print(f"Chưa có câu trả lời nào của {MO}. Chạy so_sanh_model/chay.py {MO} và thêm --goi.")
    for nhom in ("câu cũ", "câu mới"):
        g = [b for b in bo if b[0] == nhom]
        s = {"tho": 0, "sau": 0, "dung": 0, "can": 0, "sai": 0, "thua": 0}
        for _, c, tho, hoi in g:
            try:
                d = giai_json(tho)
            except LoiModel:
                d = {}
            k = chuan_hoa(d, c["vao"], HN)
            r0, r = cham(c, {"json": d}), cham(c, {"json": k})
            hoi_ok = all(any(x["khoa"] == h for x in k["can_xac_nhan"]) for h in hoi)
            ok = r["tron_ven"] and hoi_ok
            s["tho"] += r0["tron_ven"] and not hoi
            s["sau"] += ok
            s["dung"] += len(r["dung"]); s["can"] += len(c["truong"]); s["sai"] += len(r["sai"]); s["thua"] += len(r["thua"])
            if not ok:
                print(f"  {c['id']} {c['vao'][:90]!r}\n     cần {c['y_dinh']} {c['truong']} hỏi lại {hoi}\n     được {k}\n     thô {tho}")
        if g:
            print(f"{nhom}: {len(g)} câu | đúng trọn vẹn: model {s['tho']}, sau khi code xử lý {s['sau']} | "
                  f"trường đúng {s['dung']}/{s['can']}, sai {s['sai']}, thừa {s['thua']}")


if __name__ == "__main__":
    main()
