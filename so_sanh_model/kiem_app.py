import datetime
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

os.environ["DIEN_HO_SO_KHO"] = tempfile.mkdtemp()

from dien_ho_so import cau_hinh
from so_sanh_model import ung_dung as U

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QMessageBox, QPushButton, QTextBrowser

GOI = []
MAU_PDF = U.GOC.parent / "bds_rag" / "demo" / "bo_thu_ocr" / "phieu_thu_coc_KH036_scan.pdf"
TL = {"KH022 giờ cần giấy tờ gì?": ("de_cu", {"ma_kh": "KH022"}), "Lập phiếu thu tiền cọc cho KH001": ("dien_giay", {"ma_kh": "KH001", "giay": "phieu_thu"}),
      "KH001 sinh 01/01/1990, lập phiếu thu và phụ lục tiến độ": ("dien_giay", {"ma_kh": "KH001", "ngay_sinh": "01/01/1990", "giay": "phieu_thu"}),
      "cần thêm phụ lục giá bán": ("de_cu", {}), "cọc bao nhiêu là đúng luật?": ("hoi_dap", {}),
      "KH022 sinh 02/03/1990, lập phiếu thu": ("dien_giay", {"ma_kh": "KH022", "ngay_sinh": "02/03/1990"}),
      "KH005 cần giấy tờ gì?": ("de_cu", {"ma_kh": "KH005"})}


HET = []


def gia(tin, _n, ten=None):
    GOI.append((tin, ten))
    if HET and (HET[0] == 1 or ten in HET):
        raise U.HetMienPhi("luot", "Hết lượt miễn phí hôm nay", time.time() + 3600)
    if tin not in TL:
        raise U.LoiModel("Hết lượt miễn phí hôm nay của OpenRouter")
    y, f = TL[tin]
    return json.dumps({"y_dinh": y, "truong": f}, ensure_ascii=False)


def gia_goi(tl, ten, tin, *_a):
    if tl != "ho_so":
        raise U.LoiModel("model giả")
    c = gia(tin[-1]["content"], None, ten)
    return {"chu": c, "json": json.loads(c), "giay": 0, "vao": 0, "ra": 0, "model": U.ds_model()[ten]["ten"]}


def main():
    tm = Path(tempfile.mkdtemp())
    anh = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    phan = sys.argv[1] if len(sys.argv) > 1 else "tat_ca"
    chay = lambda n: phan in ("tat_ca", str(n))
    if phan != "1":
        U.doi_pdf = lambda tep, **_k: [Path(t) if str(t).lower().endswith(".pdf") else MAU_PDF for t in tep]
    U.goi_api._goi = gia_goi
    U.goi_model, U.dien.RA, U.CAI_DAT, U.NHAP = gia, tm / "giay", tm / "cd.json", tm / "nhap"
    U.mo = lambda p: hop.append(f"mở {p}")
    nay = [datetime.date(2026, 12, 23)]
    cau_hinh.hom_nay = lambda: nay[0]
    con = [True]
    U.con_mien_phi = lambda ma: con[0]
    shutil.copy(U.MO_HINH, tm / "mh.json")
    U.MO_HINH = tm / "mh.json"
    (tm / "kq").mkdir()
    shutil.copy(U.KQ / "nemotron.jsonl", tm / "kq")
    U.KQ = tm / "kq"
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setFont(U.QFont(U.G.FONT, 10))
    app.setStyleSheet(U.G.QSS)
    hop = []
    QMessageBox.question = staticmethod(lambda *a: QMessageBox.No)
    QMessageBox.warning = staticmethod(lambda *a: hop.append(a[-1]))
    from so_sanh_model.trang_chung import TrangChatChung
    TrangChatChung.LUU_SO = False
    w = U.CuaSo()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.show()
    kq = []
    t0 = time.time()

    def ok(ten, d):
        kq.append((ten, bool(d)))
        print("đạt " if d else "HỎNG", f"{time.time() - t0:5.1f}s", ten, flush=True)

    def cho(dk, giay=20):
        t = time.time()
        while time.time() - t < giay:
            app.processEvents()
            if dk():
                break
            time.sleep(0.01)
        for _ in range(15):
            app.processEvents()
            time.sleep(0.01)

    def chup(ten):
        if anh:
            w.grab().save(str(anh / f"{ten}.png"))

    chu = lambda: "\n".join(x.property("chu_goc") or x.text() for x in w.chat.cuon.findChildren(QLabel))
    xong = lambda: not w.chat.dang_chay

    hien_trang = lambda: bool(w.chat.bang.xem.trang)
    the = lambda chua: [x for x in w.chat.cuon.findChildren(QPushButton) if any(chua in y.text() for y in x.findChildren(QLabel))]

    def dat(khoa, v=None, danh_dau=False):
        for t, _ in w.chat.bang.bangs:
            for r, (k, _c) in t.khoa.items():
                if k == khoa:
                    if v:
                        t.item(r, 1).setText(v)
                    if danh_dau:
                        t.item(r, 0).setCheckState(Qt.Checked)
                    return True
        return False

    cho(lambda: True)
    chup("1_mo_dau")
    b = w.chat.bang
    if chay(1):
        w.chat.gui("KH022 giờ cần giấy tờ gì?"); cho(xong)
        ok("hỏi cần giấy gì: chỉ đề cử mẫu trong kho, chưa làm file", "Giữ chỗ" in chu() and not b.isVisible())
        w.chat.gui("soạn đi"); cho(xong)
        ok("  nhắn soạn đi: mở đúng giấy vừa đề cử", b.isVisible() and {"phieu_thong_tin", "kiem_tra_trung"} <= {p["giay"] for _, p in b.bangs})
        cho(hien_trang, 60)
        ok("hiện trang giấy Word ngay trong app", hien_trang() and b.hai.currentIndex() == 0)
        chup("2_hoi_va_soan")
        w.moi()
        w.chat.o.setPlainText("Lập phiếu thu tiền cọc cho KH001"); w.chat.n_gui.click(); cho(xong)
        ok("soạn giấy: hiện bảng xác nhận", b.isVisible() and b.tab.count() == 1 and b.n_ok.isEnabled())
        ok("sửa giá trị: phải cập nhật trước", dat("dia_diem", "Hà Nội") and b.n_sua.isEnabled() and not b.n_ok.isEnabled())
        b.n_sua.click(); cho(xong)
        ok("cập nhật xong: giá trị nằm ở mục sẽ điền", b.n_ok.isEnabled() and any(x["khoa"] == "dia_diem" and x["gia_tri"] == "Hà Nội" for x in b.bangs[0][1]["muc"]))
        w.chat.gui("sửa số bản lập thành 04"); cho(xong)
        ok("sửa bằng chat theo tên mục, không tốn lượt", any(x["gia_tri"] == "04" for x in b.bangs[0][1]["muc"]) and all(t != "sửa số bản lập thành 04" for t, _ in GOI))
        dat("dc.den", "31 tháng 13"); b.n_sua.click(); cho(xong)
        ok("ngày sai bị từ chối, bảng còn nguyên", "chưa đúng" in chu() and b.isVisible())
        ok("  chỗ gõ sai còn đó để sửa tiếp", "dc.den" in b.da_sua())
        dat("dc.den", "31/12/2025"); b.n_sua.click(); cho(xong)
        w.chat.gui("cọc bao nhiêu là đúng luật?"); cho(xong)
        ok("hỏi xen ngang: bản nháp còn đó", b.isVisible() and len(b.bangs) == 1)
        w.chat.gui("cần thêm phụ lục giá bán"); cho(xong)
        ok("cần thêm giấy: cộng vào bộ và mở giấy mới", [p["giay"] for _, p in b.bangs] == ["phieu_thu", "pl_gia_ban"] and b.chon.currentIndex() == 1)
        cho(hien_trang, 60)
        chup("3_them_giay")
        w.chat.gui("bỏ phụ lục giá bán"); cho(xong)
        ok("bỏ một giấy bằng chat", [p["giay"] for _, p in b.bangs] == ["phieu_thu"])
        b.n_ok.click(); cho(xong)
        f = list((tm / "giay").rglob("*.docx"))
        ok("đồng ý thì có file Word và nút mở", len(f) == 1 and b.isVisible() and b.n_word.isVisible() and not b.n_ok.isVisible() and the("File Word đã lưu"))
        cho(hien_trang, 60)
        chup("4_da_luu")
        the("Bản nháp")[0].click()
        ok("bấm thẻ bản nháp cũ: chỉ xem", b.xem_lai and "_NHAP" in b.xem_lai and not b.n_ok.isVisible() and not b.n_word.isVisible())
        w.moi()
        w.chat.gui("KH001 sinh 01/01/1990, lập phiếu thu và phụ lục tiến độ"); cho(xong)
        ok("hai giấy thì hai thẻ; có mục đỏ thì khóa nút tạo file", b.tab.count() == 2 and not b.n_ok.isEnabled())
        b._doi_giay(1); b.hai.setCurrentIndex(1)
        chup("5_phai_xac_nhan")
        b.hai.setCurrentIndex(0); cho(hien_trang, 60)
        dat("mua.ngay_sinh", danh_dau=True); b.n_sua.click(); cho(xong)
        ok("đánh dấu dùng giá trị: hết khóa", b.n_ok.isEnabled())
        b.n_huy.click(); cho(xong)
        ok("hủy", not b.isVisible() and "Đã hủy" in chu())
        w.chat.gui("tin làm model lỗi"); cho(xong)
        ok("model lỗi: báo rõ", "Hết lượt miễn phí" in chu())

    if chay(2):
        w.chuyen(w.de_cu); cho(lambda: w.de_cu.kh.count() > 0)
        ok("đề cử: đủ khách trong cơ sở dữ liệu", w.de_cu.kh.count() == __import__("db.truy_van", fromlist=["_q"])._q("SELECT count(*) n FROM khach_hang")[0]["n"] >= 50)
        n = len(GOI)
        w.de_cu.kh.setCurrentIndex(w.de_cu.kh.findData("KH022")); w.de_cu.xem()
        chup("6_de_cu")
        nut = [x for x in w.de_cu.bang.findChildren(QPushButton) if x.text() == "Điền giấy"]
        nut[0].click(); cho(xong)
        ok("bấm Điền giấy: mở bảng xác nhận, không tốn lượt gọi", w.trang.currentIndex() == 0 and b.isVisible() and len(GOI) == n)
        from dien_ho_so.tro_ly import tim_giay
        bd = json.loads((U.dien.DU_LIEU / "ban_do_o.json").read_text(encoding="utf-8"))
        ok("mọi giấy đều bấm được mà không cần model", all(tim_giay(f"Điền {m['ten']} cho KH001") == [k] for k, m in bd.items()))
        nay[0] = datetime.date(2028, 6, 30)
        w.de_cu.kh.setCurrentIndex(w.de_cu.kh.findData("KH029")); w.de_cu.xem()
        ok("khách tạm dừng: không có nút điền", "TẠM DỪNG" in w.de_cu.dau.text() and not [x for x in range(w.de_cu.bang.rowCount()) if w.de_cu.bang.cellWidget(x, 3)])
        nay[0] = datetime.date(2026, 12, 23)

        w.chuyen(w.ss)
        ok("so sánh: có số của Nemotron, model chưa có kết quả ghi Chưa chạy", any(w.ss.bang.item(1, c).text() == "27/32" for c in range(1, w.ss.bang.columnCount())) and "Chưa chạy" in [w.ss.bang.item(0, c).text() for c in range(1, w.ss.bang.columnCount())])
        w.ss.tin.setText("KH005 cần giấy tờ gì?"); w.ss.thu(); cho(w.ss.n_thu.isEnabled)
        ok("đọc thử trên mọi model", w.ss.bang2.rowCount() >= 3 and w.ss.bang2.columnCount() == w.ss.bang.columnCount())
        chup("7_so_sanh")
        k = U.them_model({"id": "a/b-1:free", "ten": "Thử (free)", "suy_nghi": False})
        w.chuyen(w.md)
        ok("thêm model, không thêm trùng", k in U.ds_model() and U.them_model({"id": "a/b-1:free", "ten": "x", "suy_nghi": False}) == k)
        w.md.dung(k)
        ok("đổi model có hiệu lực ở trang chat", w.chat.model == k and "Thử" in w.tt.text())
        w.md.thu(k); cho(lambda: "chạy được" in w.md.bao.text())
        ok("thử kết nối dùng đúng model", GOI[-1][1] == k and "chạy được" in w.md.bao.text())
        chup("8_model")
        ok("không có hộp báo lỗi", not hop)

    if chay(3):
        w.moi()
        HET.append(1); so_hop = len(hop)
        w.chat.gui("KH022 sinh 02/03/1990, lập phiếu thu"); cho(xong)
        ok("hết lượt: hiện dải đỏ, hộp báo và giờ có lại", w.dai.isVisible() and len(hop) == so_hop + 1 and "có lại lúc" in w.dai_chu.text())
        ok("  tin vừa gõ còn nguyên trong ô nhập", w.chat.o.toPlainText() == "KH022 sinh 02/03/1990, lập phiếu thu")
        chup("9_het_luot")
        n = len(GOI)
        w.chat.n_gui.click(); cho(xong)
        ok("  gửi tiếp: không gọi mạng nữa, không hiện hộp lần hai", len(GOI) == n and len(hop) == so_hop + 1)
        w.dien_giay("KH001", "Phụ lục giá bán", "pl_gia_ban"); cho(xong)
        ok("  nút soạn giấy vẫn chạy", b.isVisible() and len(GOI) == n)
        w.chuyen(w.ss); w.ss.chon.setCurrentIndex(w.ss.chon.findData("nemotron")); w.ss.chay()
        ok("  không cho chạy bộ thử", w.ss.tt is None and "Chưa chạy" in w.ss.bao.text())
        w2 = U.CuaSo()
        ok("  mở lại app vẫn nhớ", not w2.dai.isHidden())
        w2.close()
        HET[:] = ["groq_qwen"]; w._thu_lai()
        ok("  bấm Thử lại: mở hết các model", not w.dai.isVisible() and not U.bi_chan("groq_qwen") and not U.bi_chan("nemotron"))
        w.chat.o.clear(); w.moi(); w.chat.gui("KH022 sinh 02/03/1990, lập phiếu thu"); cho(xong)
        ok("  Groq hết lượt: Hồ sơ tự sang model dự phòng, không báo đỏ", b.isVisible() and GOI[-1][1] == "qwen4" and not w.dai.isVisible())
        ok("  ghi rõ model dự phòng và lý do", "Qwen4" in chu() and "dự phòng" in chu())
        ok("  Luật vẫn dùng model riêng", not U.bi_chan("nemotron") and U.model_dang_dung("luat") == "nemotron")
        U.cai_dat_app(het_luot={x: time.time() - 1 for x in U.cai_dat_app()["het_luot"]}); HET.clear()
        ok("  tới giờ có lại lượt: tự quay về model chính", not U.bi_chan("groq_qwen"))
        con[0] = False; w._kiem_model(); cho(lambda: U.bi_chan("nemotron"), 5)
        ok("model bị gỡ bản miễn phí: không dùng nữa, Nhà đất còn dự phòng", "không còn bản miễn phí" in str(U.bi_chan("nemotron")) and not w.dai.isVisible())
        con[0] = True; w._kiem_model(); cho(lambda: not U.bi_chan("nemotron"), 5)
        ok("  có lại thì tự mở", not U.bi_chan("nemotron"))
    if chay(4):
        nd, tl = w.nd, w.tl
        w.moi()
        w.chat.gui("Tìm nhà dưới 7 tỷ ở Hà Đông"); cho(xong)
        ok("hỏi nhà đất: có tin và nút xem nguồn", "HN-" in chu() and [x for x in w.chat.cuon.findChildren(QPushButton) if x.text().startswith("Xem ") and "nguồn" in x.text()])
        chup("10_nha_dat_chat")
        w.chat.gui("Lập phiếu thu tiền cọc cho KH001"); cho(xong)
        co = b.isVisible() and len(b.bangs) == 1
        w.chat.gui("Tìm nhà dưới 7 tỷ ở Hà Đông"); cho(xong)
        ok("đang soạn giấy mà hỏi nhà đất: bản nháp còn nguyên", co and b.isVisible() and len(b.bangs) == 1)
        w.chat.gui("cho tôi hợp đồng cọc của KH008"); cho(xong)
        ok("xin giấy của khách: thẻ có nút Mở và Lưu bản sao", [x for x in w.chat.cuon.findChildren(QPushButton) if x.text() == "Lưu bản sao"])
        chup("11_dua_tai_lieu")
        w.chat.dp._tl["dat"] = lambda *_a: 1 / 0
        w.chat.gui("Tìm nhà dưới 7 tỷ ở Hà Đông"); cho(xong)
        ok("một trợ lý hỏng: báo lỗi, bản nháp còn", "gặp lỗi" in chu() and b.isVisible())
        w.chat.dp._tl.pop("dat")
        w.moi()
        ok("trò chuyện mới: xóa phiếu cũ", not w.chat.dp.phien.get(w.chat.phien) and not b.isVisible())

        w.chuyen(nd)
        tong = nd.bang.rowCount()
        nd.quan.setCurrentIndex(nd.quan.findData("Ba Đình")); nd.tim()
        qd = nd.bang.rowCount()
        nd.gia.setText("7,5"); nd.tim()
        ok("trang Nhà đất: lọc quận và giá", tong > 50 and 0 < nd.bang.rowCount() <= qd < tong)
        nd.phap_ly.setCurrentIndex(1); nd.tim()
        nd.gia.setText("bảy"); nd.tim()
        ok("  giá gõ sai: có hướng dẫn", "phải là số" in nd.dau.text())
        nd.quan.setCurrentIndex(0); nd.phap_ly.setCurrentIndex(0); nd.gia.clear(); nd.tim(); nd.bang.selectRow(0)
        ok("  chọn tin: hiện chi tiết và nguồn", nd.ma and nd.ma in nd.ct.text() and "Google Sheet" in nd.ct.text() and nd.n_hoi.isEnabled())
        chup("12_nha_dat")

        w.chuyen(tl)
        ok("trang Tài liệu: kho trống", tl.ds.count() == 0 and not tl.n_duyet.isEnabled())
        tl.nhan_file([str(MAU_PDF)]); cho(lambda: not tl.dang_doc, 60)
        ok("đọc bản scan bằng OCR", tl.ds.count() == 1 and tl.d and tl.d["ma_kh"] == "KH036")
        cho(lambda: bool(tl.xem.trang), 20)
        ok("  có trang giấy bên cạnh thông tin", bool(tl.xem.trang))
        chup("13_tai_lieu")
        ok("  còn mục phải xem thì chưa duyệt được", tl.d["con_hoi"] == 0 or not tl.n_duyet.isEnabled())
        for _ in range(40):
            nut_dung = [x for x in tl.bang.findChildren(QPushButton) if x.text() == "Đúng" and x.isVisible()]
            if not nut_dung:
                break
            nut_dung[0].click(); cho(lambda: True)
        ok("  bấm Đúng hết: duyệt được", tl.d["con_hoi"] == 0 and tl.n_duyet.isEnabled())
        tl.n_duyet.click(); cho(lambda: True)
        tl.loai.setCurrentIndex(1); tl.lam_moi()
        ok("  duyệt xong: nằm ở mục Đã duyệt", tl.ds.count() == 1)
        tl.loai.setCurrentIndex(0)
        hd = MAU_PDF.with_name("hop_dong_mua_ban_KH015_scan_4trang.pdf")
        tl.nhan_file([str(hd)]); cho(lambda: not tl.dang_doc, 60)
        n_hoi = tl.d["con_hoi"]
        ok("giấy khác CSDL: phải hỏi, khóa nút duyệt", n_hoi > 0 and not tl.n_duyet.isEnabled())
        cho(lambda: bool(tl.xem.trang), 20)
        chup("15_phai_hoi")
        k = next(m["khoa"] for m in tl.d["muc"] if m["trang_thai"] == "can_hoi" and m["khoa"] == "so_tien")
        h2 = next(r for r in range(tl.bang.rowCount()) if tl.bang.item(r, 1).data(Qt.UserRole) == k)
        tl.bang.item(h2, 1).setText("8.436.509.609"); cho(lambda: tl.d["con_hoi"] < n_hoi, 5)
        ok("  gõ lại số tiền trong bảng: ghi nhận", tl.d["con_hoi"] == n_hoi - 1 and next(m for m in tl.d["muc"] if m["khoa"] == k)["gia_tri"] == 8436509609)
        w.chuyen(0)
        anh_giay = next(x for x in sorted(MAU_PDF.parent.iterdir()) if x.suffix == ".jpg")
        w.chat.kem([str(anh_giay)]); cho(xong, 60)
        nut_xem = [x for x in w.chat.cuon.findChildren(QPushButton) if x.text() == "Xem và duyệt tài liệu"]
        ok("đính kèm trong trò chuyện: có nút duyệt", nut_xem)
        chup("14_dinh_kem")
        nut_xem[0].click()
        ok("  bấm vào thì mở đúng tài liệu", w.trang.currentWidget() is tl and tl.d and tl.d["ten"] == anh_giay.name)
        ok("không có hộp báo lỗi", not hop)

    if chay(5):
        from dien_ho_so import khach_moi
        khung = lambda ten: [x for x in w.chat.cuon.findChildren(QFrame) if x.objectName() == ten]
        with khach_moi.dung_thu():
            MA_MOI = khach_moi.ma_ke()
            w.moi()
            ok("chưa rõ đang ở bước nào: ẩn dải bước", w.chat.buoc.isHidden())
            w.chat.gui("có khách mới tên Trần Văn Bình, 0912345678, muốn mua nhà dưới 3 tỷ ở Tây Hồ"); cho(xong)
            ok("tạo khách và tìm nhà trong một tin", "Đã tạo khách mới" in chu() and "HN-051" in chu())
            ok("  tin rao có vi bằng: khung cảnh báo đỏ", len(khung("loi")) == 1 and "vi bằng" in khung("loi")[0].findChildren(QLabel)[-1].text())
            chup("16_khach_moi_tim_nha")
            w.chat.gui("khách ưng căn HN-051"); cho(xong)
            ok("chọn căn: dải bước hiện bước, căn và khách", "HN-051" in w.chat.buoc.text() and MA_MOI in w.chat.buoc.text() and "<b" in w.chat.buoc.text() and "Hợp đồng đặt cọc" in chu())
            nut_giay = [x for x in w.chat.cuon.findChildren(QPushButton) if x.text() == "Hợp đồng đặt cọc"]
            ok("  mới đề cử, chưa tự làm file, có nút tên giấy", not b.isVisible() and nut_giay)
            chup("17a_nut_ten_giay")
            nut_giay[-1].click(); cho(xong)
            ok("  bấm tên giấy: soạn đúng giấy đó", b.isVisible() and [p["giay"] for _, p in b.bangs] == ["dat_coc"])
            w.chat.gui("chủ nhà đòi cọc 500 triệu, không có sổ, chỉ viết giấy tay"); cho(xong)
            ok("lời nói dính pháp lý: nêu ngay", len(khung("loi")) == 2 and "18,5%" in chu())
            chup("17_canh_bao")
            w.chuyen(w.de_cu); cho(lambda: True)
            ok("trang Đề cử có khách mới", w.de_cu.kh.count() == int(MA_MOI[2:]) and w.de_cu.kh.findData(MA_MOI) >= 0)
            w.de_cu.kh.setCurrentIndex(w.de_cu.kh.findData(MA_MOI)); w.de_cu.xem()
            ok("  xem được giấy của khách mới", w.de_cu.bang.rowCount() > 0 and "Giữ chỗ" in w.de_cu.dau.text())
            w.chuyen(0); w.moi()
            w.chat.gui("có khách mới tên Lê Thu Hà"); cho(xong)
            w.chat.gui("khách mua căn dự án, sắp đặt cọc"); cho(xong)
            ok("nhắc theo bước: khung vàng", len(khung("canh_bao")) >= 1)
            w.chat.gui("soạn đi"); cho(xong)
            ok("  căn dự án: soạn đi thì mở ba giấy của bước đặt cọc", b.isVisible() and len(b.bangs) == 3)
            chup("18_soan_san")
            w.chat.gui("đồng ý"); cho(xong)
            ok("  đồng ý: lưu file Word", "Đã lưu file Word" in chu())
        ok("không có hộp báo lỗi", not hop)

    if chay(6):
        from PySide6.QtCore import QMimeData, QUrl
        from dien_ho_so import khach_moi, so_giay
        from so_sanh_model import kho_chat
        with khach_moi.dung_thu():
            MA_MOI = khach_moi.ma_ke()
            w.chat.dp.luu = b.doc_so = True
            w.moi()
            hien = []
            w.chat._xong_phan.connect(lambda r: hien.append((r["tro_ly"], w.chat.dang_chay)))
            w.chat.gui("có khách mới tên Trần Văn Bình, 0912345678, muốn mua nhà dưới 3 tỷ ở Tây Hồ"); cho(xong)
            ok("từng trợ lý xong là hiện, không đợi cả lượt", hien and all(d for _, d in hien))
            w.chat.gui("khách ưng căn HN-051"); cho(xong)
            w.chat.gui("soạn đi"); cho(xong)
            ok("giấy của bước đặt cọc: mở bên phải và ghi vào sổ của khách", b.isVisible() and so_giay.ds_giay(MA_MOI) and so_giay.buoc(MA_MOI))
            n1 = max(x["phien_ban"] for x in so_giay.cac_ban(MA_MOI, b.bangs[0][1]["giay"], "HN-051"))
            w.chat.gui("sửa tiền đặt cọc thành 200 triệu"); cho(xong)
            giay = next((p["giay"] for _, p in b.bangs if len(so_giay.cac_ban(MA_MOI, p["giay"], "HN-051")) > 1), None)
            ok("sửa một mục: thêm bản mới, bản trước còn", giay and max(x["phien_ban"] for x in so_giay.cac_ban(MA_MOI, giay, "HN-051")) > n1)
            if giay:
                b.tab.setCurrentIndex(next(i for i, (_, p) in enumerate(b.bangs) if p["giay"] == giay)); cho(lambda: True)
                ok("  khung bên phải có danh sách các bản", not b.ban.isHidden() and b.ban.count() > 1)
                b.ban.setCurrentIndex(1); b._doi_ban(1); cho(hien_trang)
                ok("  xem bản cũ: nói khác mục nào, có nút dùng lại", "bản cũ" in b.bao.text() and "Bản này chưa có: Tiền đặt cọc" in b.bao.text() and not b.n_lay.isHidden() and not b.n_ok.isEnabled())
                chup("19_ban_cu")
                b.ban.setCurrentIndex(0); b._doi_ban(0)
                ok("  về bản đang sửa: lưu được lại", b.n_lay.isHidden())
            f1 = w.chat.phien
            ok("lịch sử: có cuộc vừa rồi", [m for m, _ in kho_chat.ds()] == [f1] and w.cuoc.count() == 1)
            tho = (U.KQ / "tro_chuyen" / f"{f1}.bin").read_bytes()
            ok("  file lịch sử đã mã hóa", b"0912345678" not in tho and "Trần".encode() not in tho and b"0912" not in tho)
            cu, so_nut = chu(), len([x for x in w.chat.cuon.findChildren(QPushButton) if x.text() == "Hợp đồng đặt cọc"])
            w.moi()
            w.chat.gui("Tìm nhà dưới 7 tỷ ở Hà Đông"); cho(xong)
            ok("  cuộc mới đứng riêng", len(kho_chat.ds()) == 2 and MA_MOI not in chu())
            w._mo_cuoc(next(w.cuoc.item(i) for i in range(w.cuoc.count()) if w.cuoc.item(i).data(Qt.UserRole) == f1)); cho(lambda: True)
            ok("  mở lại: đủ nội dung, còn nhớ khách và căn", "Trần Văn Bình" in chu() and "HN-051" in w.chat.buoc.text() and len(chu()) > len(cu) * 0.7 and w.cuoc.currentItem().data(Qt.UserRole) == f1 and not w.chat.o.toPlainText())
            chup("20_mo_lai_cuoc")
            ok("  mở lại: nút tên giấy vẫn còn", so_nut and len([x for x in w.chat.cuon.findChildren(QPushButton) if x.text() == "Hợp đồng đặt cọc"]) >= 1)
            n = [x for x in w.chat.cuon.findChildren(QPushButton) if x.text().startswith("Mở lại ") and x.text().endswith("để sửa")]
            ok("  có nút mở lại giấy đang làm dở", n)
            if n:
                n[-1].click(); cho(xong)
                ok("  bấm vào: giấy mở lại bên phải", b.isVisible() and b.bangs)
            w.chuyen(w.hk); cho(lambda: True)
            ok("trang Hồ sơ khách: có khách, giấy và các bản", w.hk.ds.count() == 1 and MA_MOI in w.hk.ds.item(0).text() and [x for x in w.hk.findChildren(QPushButton) if x.text() == "Mở để sửa"])
            chup("21_ho_so_khach")
            w.moi()
            anh_giay = next(x for x in sorted(MAU_PDF.parent.iterdir()) if x.suffix == ".jpg")
            m = QMimeData(); m.setImageData(U.QImage(str(anh_giay)))
            w.chat.o.insertFromMimeData(m)
            ok("dán ảnh: hiện hình thu nhỏ, chưa gửi", len(w.chat.kem_ds) == 1 and not w.chat.dai_kem.isHidden() and not w.chat.dang_chay)
            m2 = QMimeData(); m2.setUrls([QUrl.fromLocalFile(str(MAU_PDF)), QUrl.fromLocalFile(str(U.MO_HINH))])
            w.chat.o.insertFromMimeData(m2)
            ok("kéo thả file: nhận PDF, bỏ loại không đọc được", len(w.chat.kem_ds) == 2); cho(lambda: True)
            chup("22_dan_anh")
            w.chat._bo_kem(w.chat.kem_ds[1]); ok("  bỏ được từng file", len(w.chat.kem_ds) == 1)
            truoc = len(GOI)
            w.chat.o.setPlainText("Tìm nhà dưới 7 tỷ ở Hà Đông"); w.chat.gui()
            cho(lambda: xong() and not w.chat.cho_gui and "HN-" in chu(), 90)
            ok("ảnh kèm câu nhắn: đọc ảnh rồi trả lời câu nhắn", [x for x in w.chat.cuon.findChildren(QPushButton) if x.text() == "Xem và duyệt tài liệu"] and "HN-" in chu())
            ok("  không gửi đường dẫn hay chữ trong ảnh lên model", not any("anh_dan" in t or "NHAP" in t for t, _ in GOI[truoc:]))
            m3 = QMimeData(); m3.setText("chữ thường"); w.chat.o.clear(); w.chat.o.insertFromMimeData(m3)
            ok("dán chữ vẫn như cũ", w.chat.o.toPlainText() == "chữ thường" and not w.chat.kem_ds)
            w.chat.o.clear()
            w.moi()
            w.chat.gui("theo luật thì đặt cọc nhà bị hủy phải đền bao nhiêu?"); cho(xong, 90)
            r = w.chat._kq_ve
            co = [(p, x["ma"]) for p in r["phan"] for x in p["nguon"] if x["ma"].startswith("[L")] if r else []
            ok("câu hỏi luật: có căn cứ bấm được", co and any("<a href='L" in x.text() for x in w.chat.cuon.findChildren(QLabel)))
            if co:
                w.chat._doc_nguon(r, co[0][1]); cho(lambda: True)
                t = w.chat.hop_nguon.findChild(QTextBrowser).toPlainText()
                ok("  bấm vào: đọc được đoạn trích và cả điều", "Đoạn dùng làm căn cứ" in t and "Cả điều" in t and len(t) > 400)
                if anh:
                    w.chat.hop_nguon.grab().save(str(anh / "23_ca_dieu.png"))
                w.chat.hop_nguon.accept()
            w.moi(); w.chat.dp.luu = b.doc_so = False
        ok("không có hộp báo lỗi", not hop)

    if chay(7):
        from dien_ho_so import khach_moi, so_giay
        with khach_moi.dung_thu():
            ma = khach_moi.ma_ke()
            w.chat.dp.luu = b.doc_so = True
            w.moi()
            w.chat.gui("có khách mới tên Trần Văn Bình, 0912345678, muốn mua nhà dưới 3 tỷ ở Tây Hồ"); cho(xong)
            w.chat.gui("khách ưng căn HN-051"); cho(xong)
            w.chat.gui("khách đi công tác, để em trai ký thay"); cho(xong, 60)
            ok("nói vòng về ký thay: đề cử giấy ủy quyền", "ủy quyền" in chu().lower())
            w.chat.gui("soạn giúp giấy ủy quyền đi"); cho(xong, 60)
            cac = lambda: [p["giay"] for _, p in b.bangs]
            ok("bảo soạn: giấy ủy quyền mở bên phải", b.isVisible() and "uy_quyen" in cac())
            w.chat.gui("soạn hợp đồng thuê nhà"); cho(xong, 60)
            ok("kho không có mẫu: nói rõ rồi soạn theo dàn ý", "Kho không có mẫu" in chu() and "thue_nha" in cac())
            if "thue_nha" in cac():
                i = cac().index("thue_nha")
                b._doi_giay(i); cho(hien_trang)
                t, p = b.bangs[i]
                ok("  có trang xem trước, file nháp là Word", b.xem.trang and b.nhap[p["id"]].endswith(".docx"))
                than = [(r, k) for r, (k, _) in t.khoa.items() if k.startswith("than.")]
                ok("  từng đoạn nội dung sửa được, tên mục đọc được", than and all("than." not in t.item(r, 0).text() for r, _ in than))
                chup("24_giay_tu_soan"); b.hai.setCurrentIndex(1); cho(lambda: True); chup("25_giay_tu_soan_thong_tin")
                r, k = than[0]
                t.item(r, 1).setText("Bên A ủy quyền cho Bên B thay mặt Bên A ký giấy tờ mua nhà đất nêu trên."); b._cap_nhat(); cho(xong, 60)
                p = next(p for _, p in b.bangs if p["giay"] == "thue_nha")
                ok("  sửa một đoạn: giấy đổi theo", any(m["khoa"] == k and "ký giấy tờ mua nhà đất" in str(m["gia_tri"]) for m in p["muc"]))
                bans = so_giay.cac_ban(ma, "thue_nha", "HN-051")
                ok("  sổ giấy của khách có thêm bản", len(bans) > 1)
                if len(bans) > 1:
                    b._doi_giay(cac().index("thue_nha")); b.ban.setCurrentIndex(1); b._doi_ban(1); cho(hien_trang)
                    ok("  mở được bản cũ", b.cu and "than." not in b.bao.text()); chup("26_ban_cu_tu_soan")
                    b.ban.setCurrentIndex(0); b._doi_ban(0); cho(lambda: True)
                if not b.co_hoi:
                    b.viec.emit("dong_y", {}); cho(xong, 60)
                    ok("  lưu ra file Word", list((tm / "giay").rglob("*.docx")))
            w.moi()
            w.chat.gui("chọn nhà lạc long quân- tây hồ"); cho(xong)
            ok("chọn nhà bằng tên: giới thiệu thông số, cảnh báo vi bằng", "81,8 triệu/m²" in chu() and "vi bằng" in chu())
            w.chat.gui("soạn hợp đồng mua bán"); cho(xong, 60); cho(hien_trang)
            w.chat.gui("sửa dòng 2 trong điều 6 thành hồ sơ pháp lý luôn luôn phải có"); cho(xong, 60); cho(hien_trang)
            p = b.bangs[b.tab.currentIndex()][1]
            from docx import Document
            ok("nhắn sửa một dòng: bản nháp mở bên phải đổi theo, báo Trước / Sau", p["giay"] == "hdmb" and p.get("sua") and "Hồ sơ pháp lý luôn luôn phải có" in "\n".join(x.text for x in Document(b.nhap[p["id"]]).paragraphs) and "Trước:" in chu())
            ok("  dưới bản nháp nói rõ chỗ tô xanh", "Tô xanh" in b.bao.text())
            sb = w.chat.cuon.verticalScrollBar()
            cho(lambda: sb.value() >= sb.maximum() - 5, 3)
            ok(f"  chat cuộn tới câu trả lời mới ({sb.value()}/{sb.maximum()})", sb.value() >= sb.maximum() - 5)
            chup("27_sua_noi_dung")
            w.chat.gui("hoàn tác"); cho(xong, 60)
            ok("  hoàn tác: về như cũ", not b.bangs[b.tab.currentIndex()][1].get("sua"))
            w.chat.gui("làm giúp cái sổ đỏ"); cho(xong, 60)
            ok("sổ đỏ: không tự tạo", not any("so_do" in x for x in cac()) and "cơ quan" in chu().lower())
            w.moi(); w.chat.dp.luu = b.doc_so = False
        ok("không có hộp báo lỗi", not hop)

    if chay(8):
        from docx import Document
        from dien_ho_so import khach_moi, tro_ly_ho_so
        doc = lambda f: "\n".join(x.text for x in Document(f).paragraphs)

        def tat_mo_lai(phien):
            w.moi()
            tro_ly_ho_so._LUI[0] = None
            tro_ly_ho_so._PHIEN.clear()
            w.chat.dp.phien.clear()
            shutil.rmtree(U.NHAP, ignore_errors=True)
            ok("  cuộc mới: khung giấy ẩn", not b.isVisible())
            w._mo_cuoc(next(w.cuoc.item(i) for i in range(w.cuoc.count()) if w.cuoc.item(i).data(Qt.UserRole) == phien))
            cho(hien_trang)

        with khach_moi.dung_thu():
            w.moi()
            w.chat.gui("chọn căn HN-023"); cho(xong)
            w.chat.gui("soạn giấy giao nhận tiền"); cho(xong, 60); cho(hien_trang)
            w.chat.gui("sửa dòng giấy biên nhận thành giấy sẽ nhận"); cho(xong, 60); cho(hien_trang)
            p1, f1 = b.bangs[0][1], w.chat.phien
            ok("câu trong ảnh: bản nháp đổi đúng dòng", "Giấy sẽ nhận được lập" in doc(b.nhap[p1["id"]]))
            tat_mo_lai(f1)
            ok("mở lại cuộc cũ: bản nháp hiện bên phải", b.isVisible() and b.bangs and b.bangs[0][1]["ma_xac_nhan"] == p1["ma_xac_nhan"] and hien_trang())
            ok("  file Word dựng lại đúng nội dung đã sửa", b.bangs and "Giấy sẽ nhận được lập" in doc(b.nhap[b.bangs[0][1]["id"]]))
            ok("  có nút lưu, sửa, bỏ như lúc đang soạn", not b.n_ok.isHidden() and b.n_ok.isEnabled() and not b.n_huy.isHidden())
            t = the("Giấy giao nhận tiền")
            ok("  trong khung chat có đúng một thẻ file", len(t) == 1)
            chup("28_mo_lai_giay")
            b.hide()
            if t:
                t[0].click(); cho(hien_trang)
            ok("  đóng khung rồi bấm thẻ: mở lại được", b.isVisible() and b.xem_lai is None)
            w.chat.gui("sửa chữ người làm chứng thành người chứng kiến"); cho(xong, 60)
            w.chat.gui("tất cả"); cho(xong, 60); cho(hien_trang)
            ok("  sửa tiếp được", "NGƯỜI CHỨNG KIẾN" in doc(b.nhap[b.bangs[0][1]["id"]]))
            tat_mo_lai(f1)
            w.chat.gui("đồng ý"); cho(xong, 60)
            luu = [x for x in (tm / "giay").rglob("*.docx") if "_NHAP" not in x.name]
            ok("  mở lại rồi đồng ý: lưu file Word", luu and "Giấy sẽ nhận được lập" in doc(luu[-1]))
            tat_mo_lai(f1)
            ok("đã lưu: mở lại hiện file đã lưu, có nút Word", b.isVisible() and b.xem_lai and not b.bangs and not b.n_word.isHidden() and b.n_ok.isHidden())
            chup("29_mo_lai_da_luu")
            for x in luu:
                x.unlink()
            tat_mo_lai(f1)
            ok("file đã lưu bị xóa: báo rõ, không hiện khung trống", "không còn ở chỗ đã lưu" in chu() and not b.isVisible())
            w.moi()
            w.chat.gui("chọn căn HN-023"); cho(xong)
            w.chat.gui("soạn hợp đồng đặt cọc"); cho(xong, 60)
            w.chat.gui("hủy"); cho(xong, 60)
            f2 = w.chat.phien
            tat_mo_lai(f2)
            ok("đã bỏ bản nháp: mở lại không hiện", not b.isVisible() and not b.bangs)
            w.moi()
        ok("không có hộp báo lỗi", not hop)

    w.close()
    shutil.rmtree(tm, ignore_errors=True)
    raise SystemExit(0 if all(d for _, d in kq) else 1)


if __name__ == "__main__":
    main()
