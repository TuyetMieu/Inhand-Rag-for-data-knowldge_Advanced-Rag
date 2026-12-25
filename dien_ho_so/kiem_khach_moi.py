import datetime as dt
import os
import tempfile
from pathlib import Path

from dien_ho_so import cau_hinh, dien
from dien_ho_so import khach_moi as K

q = K.q
NAY = "2026-12-24"


def main():
    from dien_ho_so.tro_ly_ho_so import tra_loi
    from tro_ly_chung.goi_api import LoiModel
    tam = Path(tempfile.mkdtemp())
    cau_hinh.KHO_TAI_LIEU, dien.RA = tam / "kho", tam / "ra"
    cau_hinh.KHO_TAI_LIEU.mkdir()
    dem = lambda: q._q("SELECT count(*) n FROM khach_hang")[0]["n"]
    that, hong, n = dem(), [], 0

    def tat(*_a, **_k):
        raise LoiModel("tắt model")

    def ok(ten, d):
        nonlocal n
        n += 1
        print("đạt " if d else "HỎNG", ten)
        d or hong.append(ten)
    with K.dung_thu():
        def hoi(tin, phien="a", phieu=None):
            return tra_loi({"tin": tin, "hom_nay": NAY, "phien": phien, "phieu": phieu or {}, "model": None}, tat)
        r = hoi("có 1 khách mới")
        ok("chưa có tên: hỏi tên, chưa ghi gì", r["them"]["cho_khach"] and dem() == that)
        r = hoi("Trần Văn Bình, sinh 03/04/1990, sđt 0999888777, CCCD 001090012345")
        ma = r["phieu"].get("ma_kh")
        ok("có tên: tạo mã kế tiếp, thêm đúng một dòng", ma and int(ma[2:]) > 0 and dem() == that + 1)
        d = q._khach(ma)
        ok("CSDL giữ CCCD và số điện thoại dạng che", "0999888777" not in str(d) and "001090012345" not in str(d) and d["ho_ten"] == "Trần Văn Bình")
        ok("bản đầy đủ đọc lại được trên máy này", "0999888777" in str(K.day_du(ma)))
        ok("file trên máy đã mã hóa", b"0999888777" not in (cau_hinh.KHO_TAI_LIEU / "khach_moi.bin").read_bytes())
        hoi("khách độc thân, ở số 12 Láng Hạ, Đống Đa, Hà Nội", phieu={"ma_kh": ma})
        ok("bổ sung thông tin vào đúng khách", q._q("SELECT tinh_trang_hon_nhan h FROM khach_hang WHERE ma_kh = %s", ma)[0]["h"] == "Độc thân" and dem() == that + 1)
        r = hoi(f"{ma} giờ cần giấy tờ gì?", phieu={"ma_kh": ma})
        ok("hỏi giấy tờ: đề cử mẫu trong kho, chưa tự làm file", r["trang_thai"] == "ok" and r["them"].get("goi_y") and not r["them"].get("cho_duyet") and not r["tep"])
        r = hoi("có khách mới tên Đặng Trà Hà", "b")
        ok("trùng tên khách cũ: hỏi lại, chưa tạo", "KH022" in r["tra_loi"] and dem() == that + 1)
        r = hoi("dùng KH022", "b")
        ok("người dùng nói cùng một người: dùng khách cũ", r["phieu"]["ma_kh"] == "KH022" and dem() == that + 1)
        hoi("có khách mới tên Đặng Trà Hà", "c")
        r = hoi("vẫn tạo", "c")
        ok("người dùng nói người khác: tạo riêng", dem() == that + 2 and r["phieu"]["ma_kh"] != "KH022")
        n0 = dem()
        for c in ("khách mới gửi cọc hôm qua", "KH022 đang tới đâu", "khách mới cần giấy tờ gì?"):
            try:
                hoi(c, "d")
            except LoiModel:
                pass
        ok("câu không bảo tạo: không ghi gì", dem() == n0)
        ok("sổ khách tạo từ app đủ để đưa lại sau khi nạp lại Excel", ma in str(K._doc()))
    ok("bảng tạm đã xóa, dữ liệu thật giữ nguyên", dem() == that and not q._q("SELECT nspname FROM pg_namespace WHERE nspname = %s", f"kiem_{os.getpid()}"))
    print(f"{n - len(hong)}/{n} đạt ({dt.date.today():%d/%m/%Y})")
    raise SystemExit(bool(hong))


if __name__ == "__main__":
    main()
