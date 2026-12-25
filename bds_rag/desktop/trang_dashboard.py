import datetime as dt
import time

from PySide6.QtCore import QDate, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QFormLayout, QGridLayout, QHBoxLayout, QLineEdit,
                               QMessageBox, QPushButton, QRadioButton, QSpinBox, QTabWidget, QToolTip, QVBoxLayout,
                               QWidget)

from desktop import giao_dien as G
from desktop.chung import (MAU, TRANG_THAI_NHAN, bang, chay_nen, cuon, khung, nhan, the_so, vua_cot)

BUOC = ["Chưa giữ chỗ", "Giữ chỗ", "Đặt cọc", "Ký HĐMB", "Bàn giao", "Nộp hồ sơ sang tên", "Nhận GCN"]
NGAY_SUA = ["Ngày dự kiến bàn giao", "Ngày bàn giao", "Ngày nộp hồ sơ dự kiến", "Ngày nộp hồ sơ sang tên",
            "Ngày nhận GCN dự kiến", "Ngày nhận GCN"]
CHU_SUA = ["Trạng thái hồ sơ", "Bước đang dừng", "Lý do vướng", "Việc cần làm để tiếp tục", "Ghi chú ngày nộp hồ sơ"]


def ty(n):
    return f"{n / 1e9:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + " tỷ"


class BieuDoCot(QWidget):
    def __init__(self):
        super().__init__()
        self.du_lieu = []
        self.cot = []
        self.setMinimumHeight(260)
        self.setMouseTracking(True)

    def dat(self, du_lieu):
        self.du_lieu = du_lieu
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        trai, duoi, tren = 36, 40, 20
        if not self.du_lieu:
            return
        lon = max(v for _, v in self.du_lieu) or 1
        buoc_y = max(1, round(lon / 4))
        p.setFont(QFont("Segoe UI", 9))
        for y in range(0, lon + buoc_y, buoc_y):
            yy = h - duoi - (h - duoi - tren) * y / lon
            p.setPen(QColor(G.VIEN))
            p.drawLine(trai, int(yy), w - 10, int(yy))
            p.setPen(QColor(G.CHU_MO))
            p.drawText(QRectF(0, yy - 8, trai - 6, 16), Qt.AlignRight | Qt.AlignVCenter, str(y))
        n = len(self.du_lieu)
        o = (w - trai - 10) / n
        rong = min(48, o * 0.6)
        self.cot = []
        for i, (ten, v) in enumerate(self.du_lieu):
            x = trai + o * i + (o - rong) / 2
            cao = (h - duoi - tren) * v / lon
            r = QRectF(x, h - duoi - cao, rong, cao)
            self.cot.append((r, ten, v))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(MAU))
            p.drawRoundedRect(r, 4, 4)
            p.drawRect(QRectF(x, h - duoi - min(cao, 4), rong, min(cao, 4)))
            p.setPen(QColor(G.CHU_MO))
            p.drawText(QRectF(x - 10, r.top() - 18, rong + 20, 16), Qt.AlignCenter, str(v))
            p.setPen(QColor(G.CHU_PHU))
            p.drawText(QRectF(trai + o * i, h - duoi + 4, o, duoi - 4), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                       ten)

    def mouseMoveEvent(self, e):
        for r, ten, v in self.cot:
            if r.adjusted(-6, -20, 6, 0).contains(e.position()):
                QToolTip.showText(e.globalPosition().toPoint(), f"{ten}: {v} khách", self)
                return
        QToolTip.hideText()


class TrangDashboard(QWidget):
    def __init__(self, khi_doi_thong_so=None, phan="tong_quan"):
        super().__init__()
        self.khi_doi_thong_so = khi_doi_thong_so
        self.phan = phan
        self.ds = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 24, 32, 16)
        lay.setSpacing(4)
        if phan == "tong_quan":
            lay.addWidget(nhan("Tổng quan", "tieu_de"))
            lay.addWidget(nhan("Số liệu chung của 50 khách theo ngày chốt dữ liệu.", "phu"))
        else:
            lay.addWidget(nhan("Cài đặt", "tieu_de"))
            lay.addWidget(nhan("Sửa dữ liệu khách, thông số hỏi đáp, trạng thái dịch vụ và nhật ký.", "phu"))
        lay.addSpacing(10)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        lay.addWidget(self.tabs, 1)
        if phan == "tong_quan":
            self._tab_tong_quan()
            self.tabs.tabBar().hide()
        else:
            self._tab_sua()
            self._tab_thong_so()
            self._tab_he_thong()
            self._tab_nhat_ky()
        self.tabs.currentChanged.connect(self._doi_tab)
        self.hen_ht = QTimer(self, interval=3000, timeout=self._viec_nen)

    def lam_moi(self):
        from app import du_lieu as D
        self.ds = D.tong_quan()
        if self.phan == "tong_quan":
            self._ve_tong_quan()
        else:
            self._nap_khach()
        self._doi_tab(self.tabs.currentIndex())

    def _doi_tab(self, i):
        ten = self.tabs.tabText(i)
        if ten == "Hệ thống và nạp lại":
            self._ve_he_thong()
            self.hen_ht.start()
        else:
            self.hen_ht.stop()
        if ten == "Nhật ký":
            self._ve_nhat_ky()
        if ten == "Thông số":
            self._nap_thong_so()

    def _tab_tong_quan(self):
        w = QWidget()
        self.tq = QVBoxLayout(w)
        self.tq.setContentsMargins(0, 0, 8, 0)
        self.tq.setSpacing(10)
        self.o_so = QGridLayout()
        self.o_so.setSpacing(12)
        self.tq.addLayout(self.o_so)
        self.tq.addWidget(nhan("Khách đang ở mốc nào", "tieu_de_nho"))
        self.bieu_do = BieuDoCot()
        self.tq.addWidget(self.bieu_do)
        h = QHBoxLayout()
        h.addWidget(nhan("Tiến độ từng khách", "tieu_de_nho", gap=False))
        h.addStretch()
        h.addWidget(nhan("Sắp xếp", "phu", gap=False))
        self.sx = QComboBox()
        self.sx.addItems(["Mã khách", "Mốc ít nhất trước", "Tiền đã nộp ít nhất trước"])
        self.sx.currentIndexChanged.connect(self._ve_bang_tq)
        h.addWidget(self.sx)
        self.tq.addLayout(h)
        self.bang_tq, self.m_tq = bang([("ma_kh", "Mã KH"), ("ho_ten", "Khách"), ("tt", "Trạng thái"),
                                        ("pt_moc", "Mốc đã xong"), ("pt_tien", "Đã nộp tiền"),
                                        ("da_nop_den_dot", "Đã nộp đến đợt"), ("con", "Còn phải nộp"),
                                        ("so_giay", "Giấy tờ"), ("vuong", "Vướng")], pt_cot=("pt_moc", "pt_tien"), cao=420)
        self.tq.addWidget(self.bang_tq)
        self.tabs.addTab(cuon(w), "Tổng quan")

    def _ve_tong_quan(self):
        from app import du_lieu as D
        cs = D.chi_so(self.ds)
        while self.o_so.count():
            self.o_so.takeAt(0).widget().deleteLater()
        tt = cs["theo_trang_thai"]
        o = [("Khách hàng", cs["so_khach"], None), ("Đã hoàn tất", tt.get("Đã hoàn tất", 0), None),
             ("Đang làm", tt.get("Đang làm", 0), None), ("Bị vướng", tt.get("Bị vướng", 0), None),
             ("Tổng giá trị HĐMB", ty(cs["tong_hdmb"]), f"{D.tien(cs['tong_hdmb'])} đồng"),
             ("Đã thu", ty(cs["da_thu"]), f"{D.tien(cs['da_thu'])} đồng "
              f"({cs['da_thu'] / cs['tong_hdmb'] * 100:.1f}% tổng HĐMB)" if cs["tong_hdmb"] else None),
             ("Còn phải thu", ty(cs["con_phai_thu"]), f"{D.tien(cs['con_phai_thu'])} đồng"),
             ("Khách vay ngân hàng", f"{cs['so_vay']} khách", f"Tổng tiền vay {D.tien(cs['tong_vay'])} đồng")]
        for i, (a, b, c) in enumerate(o):
            self.o_so.addWidget(the_so(a, b, c), i // 4, i % 4)
        self.bieu_do.dat([(b, n) for b, n in ((b, sum(1 for r in self.ds if r["so_moc_xong"] == i))
                                              for i, b in enumerate(BUOC)) if n > 0])
        self._ve_bang_tq()

    def _ve_bang_tq(self):
        from app import du_lieu as D
        key = {1: lambda r: (r["pt_moc"], r["ma_kh"]), 2: lambda r: (r["pt_tien"] or 0, r["ma_kh"])}.get(
            self.sx.currentIndex(), lambda r: r["ma_kh"])
        self.m_tq.dat([dict(r, tt=TRANG_THAI_NHAN[r["trang_thai"]], con=D.tien(r["con_phai_nop"]),
                            vuong=r["ly_do_vuong"] or "") for r in sorted(self.ds, key=key)])
        vua_cot(self.bang_tq)

    def _tab_sua(self):
        w = QWidget()
        w.setMaximumWidth(920)
        l = QVBoxLayout(w)
        l.addWidget(nhan("Sửa mốc tiến độ, trạng thái hồ sơ và đợt đã nộp. Thay đổi được ghi vào file Excel nguồn "
                         "(dataset/Data/Du_lieu_mau_100_final.xlsx) rồi nạp lại CSDL, nên Excel và CSDL luôn khớp nhau. "
                         "Mỗi lần lưu được ghi vào Nhật ký. Ô ngày bỏ tích = để trống.", "phu"))
        self.chon_kh = QComboBox()
        self.chon_kh.currentIndexChanged.connect(self._doc_khach)
        l.addWidget(self.chon_kh)
        self.bao_excel = nhan("", "phu")
        l.addWidget(self.bao_excel)
        form = QFormLayout()
        self.o_ngay = {}
        for t in NGAY_SUA:
            h = QHBoxLayout()
            c = QCheckBox()
            d = QDateEdit(calendarPopup=True)
            d.setDisplayFormat("dd/MM/yyyy")
            d.setDateRange(QDate(2024, 1, 1), QDate(2030, 12, 31))
            c.toggled.connect(d.setEnabled)
            h.addWidget(c)
            h.addWidget(d)
            h.addStretch()
            self.o_ngay[t] = (c, d)
            form.addRow(t, h)
        self.o_chu = {t: QLineEdit() for t in ["Số hồ sơ đăng ký biến động", "Số GCN mới"] + CHU_SUA}
        self.dot = QSpinBox()
        self.dot.setRange(0, 5)
        self.nhom = QComboBox()
        for t in ["Số hồ sơ đăng ký biến động", "Số GCN mới"]:
            form.addRow(t, self.o_chu[t])
        form.addRow("Đã nộp đến đợt", self.dot)
        form.addRow("Nhóm trạng thái", self.nhom)
        for t in CHU_SUA:
            form.addRow(t, self.o_chu[t])
        self.ly_do = QLineEdit()
        form.addRow("Lý do sửa (ghi vào nhật ký)", self.ly_do)
        self.form_sua = QWidget()
        self.form_sua.setLayout(form)
        self.form_sua.setEnabled(False)
        l.addWidget(self.form_sua)
        self.nut_luu = QPushButton("Lưu vào Excel và nạp lại CSDL")
        self.nut_luu.setObjectName("chinh")
        self.nut_luu.setEnabled(False)
        self.nut_luu.clicked.connect(self._luu_khach)
        l.addWidget(self.nut_luu, 0, Qt.AlignLeft)
        self.kq_sua = nhan("")
        l.addWidget(self.kq_sua)
        self.bang_doi, self.m_doi = bang([("truong", "Trường"), ("cu", "Cũ"), ("moi", "Mới")])
        self.bang_doi.setVisible(False)
        self.bang_doi.setMinimumHeight(140)
        l.addWidget(self.bang_doi)
        l.addStretch()
        self.tabs.addTab(cuon(w), "Sửa dữ liệu khách")

    def _nap_khach(self):
        from app import dieu_khien as K
        if self.nhom.count() == 0:
            self.nhom.addItems(K.NHOM_TRANG_THAI)
        cu = self.chon_kh.currentData()
        self.chon_kh.blockSignals(True)
        self.chon_kh.clear()
        self.chon_kh.addItem("Chọn khách", None)
        for r in self.ds:
            self.chon_kh.addItem(f"{r['ma_kh']} – {r['ho_ten']}", r["ma_kh"])
        if cu:
            self.chon_kh.setCurrentIndex(self.chon_kh.findData(cu))
        self.chon_kh.blockSignals(False)

    def _doc_khach(self):
        from app import dieu_khien as K
        ma = self.chon_kh.currentData()
        self.form_sua.setEnabled(bool(ma))
        self.nut_luu.setEnabled(bool(ma))
        self.kq_sua.setText("")
        self.bang_doi.setVisible(False)
        if not ma:
            return
        self.bao_excel.setText("🔒 File Excel nguồn đang mở ở chương trình khác: đóng file trước khi sửa."
                               if K.excel_dang_mo() else "")
        cu = K.doc(ma)
        for t, (c, d) in self.o_ngay.items():
            v = cu.get(t)
            c.setChecked(isinstance(v, dt.date))
            d.setEnabled(isinstance(v, dt.date))
            d.setDate(QDate(v.year, v.month, v.day) if isinstance(v, dt.date) else QDate.currentDate())
        for t, o in self.o_chu.items():
            o.setText(str(cu.get(t) or ""))
        self.dot.setValue(int(cu.get("Đã nộp đến đợt") or 0))
        nh = cu.get("Nhóm trạng thái")
        self.nhom.setCurrentIndex(K.NHOM_TRANG_THAI.index(nh) if nh in K.NHOM_TRANG_THAI else 1)
        self.ly_do.clear()

    def _luu_khach(self):
        from app import dieu_khien as K
        ma = self.chon_kh.currentData()
        moi = {t: (d.date().toPython() if c.isChecked() else None) for t, (c, d) in self.o_ngay.items()}
        moi.update({t: o.text().strip() for t, o in self.o_chu.items()})
        moi["Đã nộp đến đợt"] = self.dot.value()
        moi["Nhóm trạng thái"] = self.nhom.currentText()
        ly_do = self.ly_do.text().strip()
        self.nut_luu.setEnabled(False)
        self.kq_sua.setText("Đang ghi Excel và nạp lại CSDL…")

        def xong(doi):
            self.nut_luu.setEnabled(True)
            if doi:
                self.kq_sua.setText(f"Đã lưu {len(doi)} thay đổi của {ma} và nạp lại CSDL.")
                self.m_doi.dat([{"truong": x["truong"], "cu": x["cu"], "moi": x["moi"]} for x in doi])
                vua_cot(self.bang_doi)
                self.bang_doi.setVisible(True)
                from app import du_lieu as D
                self.ds = D.tong_quan()
                self._ve_tong_quan()
            else:
                self.kq_sua.setText("Không có gì thay đổi.")

        def loi(e):
            self.nut_luu.setEnabled(True)
            self.kq_sua.setText(f"Không lưu được: {e}")

        chay_nen(lambda _b: K.sua(ma, moi, ly_do=ly_do), xong, loi)

    def _tab_thong_so(self):
        from rag import cai_dat as CD
        w = QWidget()
        w.setMaximumWidth(920)
        l = QVBoxLayout(w)
        l.addWidget(nhan("Có hiệu lực ngay với câu hỏi tiếp theo, không cần khởi động lại. Lưu ở data/cai_dat.json "
                         "(và chép vào bảng cau_hinh mỗi lần nạp lại CSDL).", "phu"))
        f = QFormLayout()
        self.ts_ngay = QDateEdit(calendarPopup=True)
        self.ts_ngay.setDisplayFormat("dd/MM/yyyy")
        self.ts_ngay.setToolTip("Không chọn được sau ngày chốt dữ liệu: sau ngày đó bộ dữ liệu chưa có.")
        self.ts_so_ngay = QSpinBox()
        self.ts_so_ngay.setRange(1, 365)
        cd = QHBoxLayout()
        self.ts_day_du = QRadioButton("Đầy đủ (có tự kiểm)")
        self.ts_nhanh = QRadioButton("Nhanh")
        cd.addWidget(self.ts_day_du)
        cd.addWidget(self.ts_nhanh)
        cd.addStretch()
        self.ts_tim_lai = QSpinBox()
        self.ts_tim_lai.setRange(0, 5)
        self.ts_sinh_lai = QSpinBox()
        self.ts_sinh_lai.setRange(0, 5)
        f.addRow(CD.MO_TA["ngay_tham_chieu"], self.ts_ngay)
        f.addRow(CD.MO_TA["so_ngay_canh_bao"], self.ts_so_ngay)
        f.addRow(CD.MO_TA["che_do_mac_dinh"], cd)
        f.addRow(CD.MO_TA["toi_da_tim_lai"], self.ts_tim_lai)
        f.addRow(CD.MO_TA["toi_da_sinh_lai"], self.ts_sinh_lai)
        l.addLayout(f)
        h = QHBoxLayout()
        luu = QPushButton("Lưu thông số")
        luu.setObjectName("chinh")
        luu.clicked.connect(self._luu_thong_so)
        md = QPushButton("Về mặc định")
        md.clicked.connect(lambda: (CD.luu(CD.MAC_DINH), self._nap_thong_so(), self.ts_bao.setText("Đã về mặc định"),
                                    self.khi_doi_thong_so and self.khi_doi_thong_so()))
        h.addWidget(luu)
        h.addWidget(md)
        h.addStretch()
        l.addLayout(h)
        self.ts_bao = nhan("", "phu")
        l.addWidget(self.ts_bao)
        l.addStretch()
        self.tabs.addTab(w, "Thông số")

    def _nap_thong_so(self):
        from app import du_lieu as D
        from rag import cai_dat as CD
        ts = CD.lay()
        nc = D.ngay_chot()
        self.ts_ngay.setDateRange(QDate(2025, 1, 1), QDate(nc.year, nc.month, nc.day))
        self.ts_ngay.setDate(QDate.fromString(ts["ngay_tham_chieu"], "yyyy-MM-dd"))
        self.ts_so_ngay.setValue(int(ts["so_ngay_canh_bao"]))
        (self.ts_day_du if ts["che_do_mac_dinh"] == "day_du" else self.ts_nhanh).setChecked(True)
        self.ts_tim_lai.setValue(int(ts["toi_da_tim_lai"]))
        self.ts_sinh_lai.setValue(int(ts["toi_da_sinh_lai"]))

    def _luu_thong_so(self):
        from rag import cai_dat as CD
        CD.luu({"ngay_tham_chieu": self.ts_ngay.date().toString("yyyy-MM-dd"),
                "so_ngay_canh_bao": self.ts_so_ngay.value(),
                "che_do_mac_dinh": "day_du" if self.ts_day_du.isChecked() else "thang",
                "toi_da_tim_lai": self.ts_tim_lai.value(), "toi_da_sinh_lai": self.ts_sinh_lai.value()})
        self.ts_bao.setText("Đã lưu thông số")
        if self.khi_doi_thong_so:
            self.khi_doi_thong_so()

    def _tab_he_thong(self):
        from app import dieu_khien as K
        w = QWidget()
        l = QVBoxLayout(w)
        self.o_dv = QHBoxLayout()
        l.addLayout(self.o_dv)
        self.o_tn = QHBoxLayout()
        l.addLayout(self.o_tn)
        l.addWidget(nhan("Nạp lại dữ liệu", "tieu_de_nho"))
        l.addWidget(nhan("Chạy nền, mỗi lúc một việc. Nạp lại CSDL: đọc lại Excel nguồn (vài giây). Cắt và nhúng lại: "
                         "cắt toàn bộ hồ sơ + luật rồi chỉ nhúng đoạn mới hoặc đã đổi (lâu nếu dữ liệu đổi nhiều; hỏi đáp "
                         "chậm lại trong lúc chạy vì dùng chung GPU).", "phu"))
        h = QHBoxLayout()
        self.nut_viec = {}
        for ten, (nh, _) in K.VIEC.items():
            b = QPushButton(nh)
            b.clicked.connect(lambda _=False, t=ten: self._chay_viec(t))
            self.nut_viec[ten] = b
            h.addWidget(b)
        h.addStretch()
        l.addLayout(h)
        self.tt_viec = nhan("")
        l.addWidget(self.tt_viec)
        self.nk_viec = nhan("", "phu", chon_duoc=True)
        l.addWidget(self.nk_viec)
        lm = QPushButton("Kiểm tra lại dịch vụ")
        lm.clicked.connect(self._ve_he_thong)
        l.addWidget(lm, 0, Qt.AlignLeft)
        l.addStretch()
        self.tabs.addTab(cuon(w), "Hệ thống và nạp lại")

    def _ve_he_thong(self):
        from app import he_thong as H

        def lay(_b):
            return H.dich_vu(), H.tai_nguyen()

        def ve(kq):
            dv, tn = kq
            for o in (self.o_dv, self.o_tn):
                while o.count():
                    o.takeAt(0).widget().deleteLater()
            for d in dv:
                f, fl = khung()
                fl.addWidget(nhan(f"<span style='color:{G.XANH if d['ok'] else G.DO}'>●</span> <b>{d['ten']}</b> – "
                                  f"{'đang chạy' if d['ok'] else 'không kết nối được'}"))
                fl.addWidget(nhan(d["chi_tiet"], "phu"))
                self.o_dv.addWidget(f)
            self.o_tn.addWidget(the_so("RAM còn trống", f"{tn['ram_trong_gb']} / {tn['ram_tong_gb']} GB".replace(".", ",")))
            if tn["gpu_dung_mb"] is not None:
                self.o_tn.addWidget(the_so("GPU đang dùng", f"{tn['gpu_dung_mb'] / 1024:.1f} / "
                                                            f"{tn['gpu_tong_mb'] / 1024:.1f} GB".replace(".", ",")))
            self._viec_nen()

        chay_nen(lay, ve)

    def _chay_viec(self, ten):
        from app import dieu_khien as K
        if ten == "nap_csdl" and QMessageBox.question(
                self, "Nạp lại CSDL", "Nạp lại CSDL từ Excel nguồn? (vài giây; đừng hỏi đáp trong lúc nạp)") != QMessageBox.Yes:
            return
        K.chay_nen(ten)
        self._viec_nen()

    def _viec_nen(self):
        from app import dieu_khien as K
        v = K.viec_nen()
        for b in self.nut_viec.values():
            b.setEnabled(v["trang_thai"] != "dang_chay")
        if not v["ten"]:
            self.tt_viec.setText("Chưa chạy việc nào từ khi mở ứng dụng.")
            return
        ten = K.VIEC[v["ten"]][0]
        giay = (v["ket_thuc"] or time.time()) - v["bat_dau"]
        self.tt_viec.setText({"dang_chay": f"⚙️ Đang chạy: {ten} · {giay:.0f} giây",
                              "xong": f"Xong: {ten} · {giay:.0f} giây"}.get(v["trang_thai"],
                                                                             f"Lỗi: {ten} – {v['loi']}"))
        self.nk_viec.setText(v["nhat_ky"] or "")

    def _tab_nhat_ky(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.addWidget(nhan("Câu hỏi gần đây", "tieu_de_nho"))
        self.bang_hd, self.m_hd = bang([("tg", "Thời gian"), ("cau", "Câu hỏi"), ("cd", "Chế độ"), ("giay", "Giây"),
                                        ("llm", "Lần gọi LLM"), ("kt", "Tự kiểm"), ("ng", "Số nguồn"), ("dk", "Đính kèm"),
                                        ("loi", "Lỗi")], cao=260)
        l.addWidget(self.bang_hd)
        self.tb_hd = nhan("", "phu")
        l.addWidget(self.tb_hd)
        l.addWidget(nhan("Nhật ký sửa dữ liệu", "tieu_de_nho"))
        self.bang_sk, self.m_sk = bang([("tg", "Thời gian"), ("kh", "Khách"), ("nguoi", "Người sửa"), ("ly_do", "Lý do"),
                                        ("doi", "Thay đổi")], cao=200)
        l.addWidget(self.bang_sk)
        self.tabs.addTab(cuon(w), "Nhật ký")

    def _ve_nhat_ky(self):
        from app import dieu_khien as K
        hd = K.cau_hoi_gan_day(50)
        self.m_hd.dat([{"tg": x["thoi_gian"].replace("T", " ")[:16], "cau": x["cau_hoi"],
                        "cd": "Nhanh" if x["che_do"] == "thang" else "Đầy đủ",
                        "giay": f"{x['giay']:.0f}" if x["giay"] is not None else "", "llm": x["so_lan_llm"],
                        "kt": x["kiem_tra"] or "", "ng": x["so_nguon"], "dk": "có" if x["co_dinh_kem"] else "",
                        "loi": x["loi"] or ""} for x in hd])
        vua_cot(self.bang_hd)
        self.tb_hd.setText(f"{len(hd)} câu gần nhất · trung bình {sum(x['giay'] or 0 for x in hd) / len(hd):.0f} giây/câu"
                           if hd else "Chưa có câu hỏi nào.")
        sk = K.nhat_ky_sua(50)
        self.m_sk.dat([{"tg": x["thoi_gian"].replace("T", " ")[:16], "kh": x["ma_kh"], "nguoi": x["nguoi"],
                        "ly_do": x["ly_do"],
                        "doi": "; ".join(f"{d['truong']}: {d['cu']} → {d['moi']}" for d in x["thay_doi"])} for x in sk])
        vua_cot(self.bang_sk)
