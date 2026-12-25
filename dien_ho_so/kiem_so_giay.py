import json
import tempfile
from pathlib import Path

from dien_ho_so import cau_hinh, dien, so_giay
from dien_ho_so import khach_moi as K
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import LoiModel

kq = []
ok = lambda ten, d: kq.append((ten, bool(d)))


def tat(*_a, **_k):
    raise LoiModel("tắt model")


def bang_that():
    from config import POSTGRES_URL
    import psycopg
    with psycopg.connect(POSTGRES_URL) as cn:
        co = [r[0] for r in cn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")]
        return {t: cn.execute(f'SELECT count(*), coalesce(sum(hashtext(x::text)::bigint), 0) FROM "{t}" x').fetchone() for t in co}


tam = Path(tempfile.mkdtemp())
cau_hinh.KHO_TAI_LIEU, dien.RA = tam / "kho", tam / "ra"
cau_hinh.KHO_TAI_LIEU.mkdir()
truoc = bang_that()
muc = lambda r, k: next((m["gia_tri"] for p in r["phan"] if p["tro_ly"] == "ho_so" for x in p["them"].get("phieu_soan") or [] for m in x["muc"] if m["khoa"] == k), None)
with K.dung_thu():
    d = DieuPhoi(goi=tat, luu=True)
    g = lambda t, p="a", **k: d.gui(t, p, "2026-12-24", **k)
    r = g("có khách mới tên Trần Bịa Một, 0912345678, CCCD 001080000777, địa chỉ 9 phố Thử, Hà Nội, muốn mua nhà tầm 7 tỷ ở Cầu Giấy")
    ma = r["phieu"]["ma_kh"]
    ok("chưa tới bước nào thì chưa ghi giấy", not so_giay.ds_giay(ma) and not r["luu_db"]["loi"])
    r = g("khách ưng căn 1")
    ok("sang bước mà chưa bảo soạn: chỉ đề cử, chưa ghi giấy", not so_giay.ds_giay(ma) and not r["cho_duyet"])
    r = g("soạn đi")
    ds = so_giay.ds_giay(ma)
    ok("bảo soạn: bản nháp vào CSDL đúng khách, đúng căn", {x["giay"] for x in ds} == {"dat_coc", "phieu_thu"} and {x["ma_can"] for x in ds} == {r["can"]} and all(x["trang_thai"] == "nhap" and x["phien_ban"] == 1 for x in ds))
    ok("báo đã lưu", "Đã lưu vào hồ sơ " + ma in r["luu_db"]["chu"])
    can = r["can"]
    ok("bước của khách được ghi", so_giay.buoc(ma)["buoc"] == "chon_can" and so_giay.buoc(ma)["ma_can"] == can)
    r = g("mai đi đặt cọc 300 triệu")
    r = g("chủ nhà tên Lê Bịa Cũ, CCCD 001080000999, địa chỉ 5 phố Thử, Hà Nội")
    ban = so_giay.cac_ban(ma, "dat_coc", can)
    ok("mỗi lần sửa là một phiên bản, bản cũ còn nguyên", [x["phien_ban"] for x in ban] == list(range(len(ban), 0, -1)) and len(ban) >= 3)
    n = len(ban)
    g("Điều 328 Bộ luật Dân sự nói gì")
    ok("hỏi việc khác không sinh phiên bản mới", len(so_giay.cac_ban(ma, "dat_coc", can)) == n)
    r = g("đồng ý")
    x = so_giay.cac_ban(ma, "dat_coc", can)
    ok("đồng ý: chính bản nháp cuối thành đã lưu, có đường dẫn file", x[0]["trang_thai"] == "da_luu" and Path(x[0]["tep"]).exists() and len(x) == n)

    tho = so_giay._doc("SELECT noi_dung::text AS a, encode(day_du, 'escape') AS b FROM giay_khach")
    ok("CCCD, điện thoại, địa chỉ không nằm trần trong CSDL", not any(s in t["a"] + t["b"] for t in tho for s in ("001080000777", "001080000999", "0912345678", "9 phố Thử", "5 phố Thử")))
    ok("cột đọc được vẫn có số tiền, tên", any("300.000.000" in t["a"] and "Lê Bịa Cũ" in t["a"] for t in tho))

    from dien_ho_so import tro_ly_ho_so as T
    T._PHIEN.clear(), T._LUI.__setitem__(0, None)
    d = DieuPhoi(goi=tat, luu=True)
    r = g(f"{ma} đang làm tới đâu", "b")
    ok("hỏi khách đang ở đâu: trả từ sổ", "đang ở bước đặt cọc" in r["tra_loi"] and "đã lưu file Word" in r["tra_loi"])
    r = g(f"mở lại hợp đồng đặt cọc của {ma}", "b")
    ok("mở lại đúng nội dung cũ", r["cho_duyet"] and muc(r, "ban.dai_dien") == "Lê Bịa Cũ" and muc(r, "dc.tien") == "300.000.000" and muc(r, "mua.cccd") == "001080000777" and r["can"] == can and r["buoc"] == "dat_coc")
    ok("mở lại mà chưa sửa thì không thêm phiên bản", len(so_giay.cac_ban(ma, "dat_coc", can)) == n)
    r = g("", "b", viec="bo_sung", dat={"dc.tien": "350000000"})
    x = so_giay.cac_ban(ma, "dat_coc", can)
    ok("sửa trên bảng: thêm phiên bản nháp mới, bản đã lưu còn đó", len(x) == n + 1 and x[0]["trang_thai"] == "nhap" and x[1]["trang_thai"] == "da_luu")
    ok("xem lại được bản cũ đúng số cũ", so_giay._nd(so_giay.lay(x[1]["id"])["p"])["dc.tien"] == "300.000.000" and so_giay._nd(so_giay.lay(x[0]["id"])["p"])["dc.tien"] == "350.000.000")
    r = g("", "b", viec="huy")
    ok("bỏ bản nháp: đánh dấu đã bỏ, không xóa", so_giay.cac_ban(ma, "dat_coc", can)[0]["trang_thai"] == "da_bo" and len(so_giay.cac_ban(ma, "dat_coc", can)) == n + 1)
    r = g("mở lại", "b", mo_lai=x[1]["id"])
    ok("bấm mở một bản cũ", r["cho_duyet"] and muc(r, "dc.tien") == "300.000.000")
    ok("bản không có thật", "Không có giấy" in g("mở lại", "c", mo_lai=10 ** 9)["tra_loi"])
    r = g(f"{ma} giờ làm gì tiếp", "d")
    ok("cuộc trò chuyện mới: đi tiếp từ bước đã lưu", r["buoc"] == "ky_hd" and r["can"] == can)
    g("soạn đi", "d")
    ok("  bảo soạn thì có hợp đồng mua bán", any(x["giay"] == "hdmb" for x in so_giay.ds_giay(ma)))
    ok("danh sách khách có giấy", [(x["ma_kh"], x["so_giay"], x["buoc"]) for x in so_giay.ds_khach()] == [(ma, 3, "ky_hd")] and so_giay.ds_khach()[0]["ho_ten"] == "Trần Bịa Một")

    r = g("soạn phiếu thu tiền đặt cọc cho KH008", "e")
    x = so_giay.ds_giay("KH008")
    ok("khách có sẵn: giấy vào sổ, không có căn mua lại", r["cho_duyet"] and [y["giay"] for y in x] == ["phieu_thu"] and x[0]["ma_can"] == "")
    r = g("mở lại phiếu thu của KH008", "f")
    ok("mở lại giấy căn dự án", r["cho_duyet"] and len(so_giay.cac_ban("KH008", "phieu_thu")) == 1)
    ok("khách chưa có mã: không ghi, không lỗi", not g("khách muốn mua căn dự án, sắp đặt cọc", "g")["luu_db"]["loi"] and len(so_giay.ds_khach()) == 2)
    cu, K._ket_noi = K._ket_noi, tat
    r = g("KH008 giờ cần giấy tờ gì?", "e")
    ok("CSDL hỏng khi ghi sổ: vẫn trả lời và báo rõ", r["phan"] and ("Chưa ghi được" in r["luu_db"]["loi"] or not r["cho_duyet"]))
    K._ket_noi = cu
    json.dumps([dict(x) for x in so_giay.ds_giay(ma)], default=str)
ok("bảng thật không đổi", bang_that() == truoc)
for ten, x in kq:
    print("đạt " if x else "HỎNG", ten)
raise SystemExit(0 if all(x for _, x in kq) else 1)
