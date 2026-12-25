import os
import re

from PySide6.QtCore import QDate, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from desktop import giao_dien as G
from desktop.chung import XemAnh, bang, bat_hang_doi, cuon, khung, nhan, vua_cot

GIAI_DOAN = {0: "0 – Quản lý hồ sơ", 1: "1 – Giữ chỗ và đặt cọc", 2: "2 – Ký HĐMB", 3: "3 – Thanh toán theo tiến độ",
             4: "4 – Bàn giao", 5: "5 – Nhận sổ hồng"}
NHAN_TT = {"cho_xu_ly": "Chờ xử lý", "dang_xu_ly": "Đang trích chữ/OCR", "cho_duyet": "Chờ duyệt",
           "cho_nap": "Chờ nạp kho", "dang_nap": "Đang nạp kho", "da_nap": "Đã nạp kho",
           "tu_choi": "Đã từ chối", "loi": "Lỗi", "da_go": "Đã gỡ khỏi kho"}
DUOI = ["docx", "pdf", "xlsx", "png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"]
TACH = "=== Trang {} ==="


def ghep_khoi(khoi):
    if len(khoi) == 1:
        return khoi[0]["text"]
    return "\n\n".join(f"{TACH.format(k.get('trang', i + 1))}\n{k['text']}" for i, k in enumerate(khoi))


def tach_khoi(chu, khoi_cu):
    phan = re.split(r"^=== Trang (\d+) ===$", chu, flags=re.M)
    if len(khoi_cu) == 1 or len(phan) < 3:
        loai = khoi_cu[0].get("loai", "doan") if khoi_cu else "doan"
        return [{"loai": loai, "trang": 1, "text": chu.strip()}]
    cu = {str(k.get("trang")): k for k in khoi_cu}
    return [dict(cu.get(phan[i], {"loai": "trang"}), trang=int(phan[i]), text=phan[i + 1].strip())
            for i in range(1, len(phan) - 1, 2) if phan[i + 1].strip()]


class TheDuyet(QWidget):
    def __init__(self, v, khach, xong):
        super().__init__()
        from app import du_lieu as D
        from app import nguon as N
        self.v, self.xong = v, xong
        t = v["truong"] or {}
        f, fl = khung()
        fl.setContentsMargins(20, 16, 20, 16)
        fl.setSpacing(10)
        ngoai = QVBoxLayout(self)
        ngoai.setContentsMargins(0, 0, 0, 0)
        ngoai.addWidget(f)
        dau = QHBoxLayout()
        ten_f = QLabel(v["ten_file"])
        ten_f.setStyleSheet("font-weight:600; font-size:11pt")
        dau.addWidget(ten_f)
        dau.addWidget(G.nhan_mau("Chờ duyệt", "vang"))
        dau.addStretch()
        fl.addLayout(dau)
        fl.addWidget(nhan(f"Tải lên {v['tao_luc'][11:16]}{' từ khung chat' if v['nguon'] == 'chat' else ''} · chữ "
                          + ("OCR" + (f", độ tin cậy {v['tin_cay']:.0f}/100" if v["tin_cay"] else "")
                             if v["nguon_chu"] == "ocr" else "có sẵn trong file"), "phu"))
        if v["nguon_chu"] == "ocr" and (v["tin_cay"] or 0) < 80:
            c, cl = khung("canh_bao")
            cl.addWidget(nhan("<b>Độ tin cậy OCR thấp.</b> Soát kỹ số tiền, ngày tháng trước khi duyệt."))
            fl.addWidget(c)
        hang = QHBoxLayout()
        hang.setSpacing(24)
        fl.addLayout(hang)
        trai = QVBoxLayout()
        duoi = v["ten_file"].rsplit(".", 1)[-1].lower()
        anh = QLabel()
        pm = QPixmap()
        try:
            if duoi in ("png", "jpg", "jpeg", "bmp", "webp"):
                pm.load(v["duong_dan_tam"])
            elif duoi == "pdf":
                du = N.anh_trang_pdf(v["duong_dan_tam"], 1, zoom=1.2)
                if du:
                    pm.loadFromData(du)
        except Exception:
            pass
        if pm.isNull():
            anh.setText(f"Không xem trước được .{duoi}; xem chữ trích được bên phải.")
        else:
            anh.setPixmap(pm.scaledToWidth(380, Qt.SmoothTransformation))
            anh.setStyleSheet(f"border:1px solid {G.VIEN}; border-radius:6px")
            anh.setCursor(Qt.PointingHandCursor)
            anh.setToolTip("Bấm để xem lớn")
            anh.mousePressEvent = lambda _e: XemAnh(v["ten_file"], duong_dan=v["duong_dan_tam"] if duoi != "pdf" else None,
                                                    du_lieu_png=N.anh_trang_pdf(v["duong_dan_tam"], 1, zoom=1.8)
                                                    if duoi == "pdf" else None, parent=self).exec()
        trai.addWidget(anh)
        goi_y = {k: t[k] for k in ("so_tien_lon_nhat", "so_hop_dong", "lai_suat") if t.get(k)}
        if goi_y:
            trai.addWidget(nhan("Rút được từ chữ (để đối chiếu): " + "; ".join(
                f"số tiền lớn nhất {D.tien(x)}" if k == "so_tien_lon_nhat" else f"{k.replace('_', ' ')} {x}"
                for k, x in goi_y.items()), "phu"))
        trai.addStretch()
        hang.addLayout(trai, 2)
        phai = QVBoxLayout()
        form = QFormLayout()
        self.kh = QComboBox()
        self.kh.addItem("Chọn khách", None)
        for ma, ten in khach.items():
            self.kh.addItem(ten, ma)
        if t.get("ma_kh") in khach:
            self.kh.setCurrentIndex(self.kh.findData(t["ma_kh"]))
        self.ten = QLineEdit(t.get("ten_giay", "") or "")
        self.gd = QComboBox()
        self.gd.addItem("Chọn", None)
        for k, x in GIAI_DOAN.items():
            self.gd.addItem(x, k)
        self.dot = QLineEdit()
        ngay_h = QHBoxLayout()
        self.co_ngay = QCheckBox("có ngày")
        self.ngay = QDateEdit(calendarPopup=True)
        self.ngay.setDisplayFormat("dd/MM/yyyy")
        if t.get("ngay_giay"):
            self.co_ngay.setChecked(True)
            self.ngay.setDate(QDate.fromString(t["ngay_giay"][:10], "yyyy-MM-dd"))
        else:
            self.ngay.setDate(QDate.currentDate())
        self.ngay.setEnabled(self.co_ngay.isChecked())
        self.co_ngay.toggled.connect(self.ngay.setEnabled)
        ngay_h.addWidget(self.co_ngay)
        ngay_h.addWidget(self.ngay)
        ngay_h.addStretch()
        form.addRow("Khách", self.kh)
        form.addRow("Tên giấy", self.ten)
        form.addRow("Giai đoạn", self.gd)
        form.addRow("Đợt thanh toán (nếu có)", self.dot)
        form.addRow("Ngày của giấy", ngay_h)
        phai.addLayout(form)
        phai.addWidget(nhan("<b>Chữ trích được</b> · sửa lại nếu OCR sai", "phu"))
        self.chu = QPlainTextEdit(ghep_khoi(v["khoi"] or []))
        self.chu.setMinimumHeight(260)
        phai.addWidget(self.chu)
        nut = QHBoxLayout()
        self.ok = QPushButton("Duyệt và nạp vào kho")
        self.ok.setObjectName("chinh")
        self.ok.clicked.connect(self.duyet)
        no = QPushButton("Từ chối")
        no.clicked.connect(self.tu_choi)
        nut.addWidget(self.ok)
        nut.addWidget(no)
        nut.addStretch()
        phai.addLayout(nut)
        self.goi_y = nhan("Cần chọn khách và ghi tên giấy trước khi duyệt.", "phu")
        phai.addWidget(self.goi_y)
        hang.addLayout(phai, 3)
        self.kh.currentIndexChanged.connect(self._kiem)
        self.ten.textChanged.connect(self._kiem)
        self._kiem()

    def _kiem(self):
        du = bool(self.kh.currentData() and self.ten.text().strip())
        self.ok.setEnabled(du)
        self.goi_y.setVisible(not du)

    def duyet(self):
        from app import hang_doi as Q
        ng = self.ngay.date().toString("yyyy-MM-dd") if self.co_ngay.isChecked() else None
        Q.duyet(self.v["id"], {"ma_kh": self.kh.currentData(), "ten_giay": self.ten.text().strip(),
                               "giai_doan": self.gd.currentData(), "dot": self.dot.text().strip() or None,
                               "ngay_giay": ng}, tach_khoi(self.chu.toPlainText(), self.v["khoi"] or []))
        self.xong(f"Đã duyệt {self.ten.text().strip()} – đang nạp kho ở nền")

    def tu_choi(self):
        from app import hang_doi as Q
        Q.tu_choi(self.v["id"], "Nhân viên từ chối")
        self.xong("Đã từ chối")


class TrangTaiLieu(QWidget):
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.dau_cu = None
        noi = QWidget()
        lay = QVBoxLayout(noi)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(10)
        ngoai = QVBoxLayout(self)
        ngoai.setContentsMargins(0, 0, 0, 0)
        ngoai.addWidget(cuon(noi))
        lay.addWidget(nhan("Tài liệu", "tieu_de"))
        lay.addWidget(nhan("Tải giấy tờ mới của khách. Hệ thống trích chữ ở nền (OCR nếu là ảnh hoặc bản scan); bạn soát "
                           "chữ, sửa thông tin rồi Duyệt thì giấy mới vào kho để hỏi đáp. File gốc lưu riêng ở "
                           "data/bo_sung, không sửa Mock Data.", "phu"))
        lay.addSpacing(6)
        tha, tl = khung()
        tha.setStyleSheet(f"QFrame#the{{border:1.5px dashed {G.VIEN_DAM}; background:{G.TRANG}; border-radius:14px}}")
        tl.setContentsMargins(20, 26, 20, 26)
        tl.setSpacing(8)
        ic = QLabel()
        ic.setPixmap(G.icon("tai_lieu", G.CHU_MO, 30).pixmap(30, 30))
        tl.addWidget(ic, 0, Qt.AlignHCenter)
        tl.addWidget(nhan("<b>Kéo-thả ảnh, PDF, Word vào đây</b>", gap=False), 0, Qt.AlignHCenter)
        tl.addWidget(nhan("JPG, PNG, TIFF, PDF, DOCX, XLSX", "mo", gap=False), 0, Qt.AlignHCenter)
        chon = QPushButton("Chọn file…")
        chon.setCursor(Qt.PointingHandCursor)
        chon.clicked.connect(self.chon_tep)
        tl.addWidget(chon, 0, Qt.AlignHCenter)
        lay.addWidget(tha)
        self.thong_bao = nhan("", "phu")
        self.thong_bao.hide()
        lay.addWidget(self.thong_bao)
        self.dang_chay = nhan("")
        self.dang_chay.hide()
        lay.addWidget(self.dang_chay)
        lay.addSpacing(8)
        self.tieu_cho = nhan("Chờ duyệt", "tieu_de_nho")
        lay.addWidget(self.tieu_cho)
        self.vung_cho = QVBoxLayout()
        lay.addLayout(self.vung_cho)
        lay.addSpacing(8)
        lay.addWidget(nhan("Lịch sử", "tieu_de_nho"))
        self.bang_ls, self.m_ls = bang([("tg", "Thời gian"), ("file", "File"), ("tt", "Trạng thái"), ("kh", "Khách"),
                                        ("ten", "Tên giấy"), ("sd", "Số đoạn nạp"), ("gc", "Ghi chú")], cao=220)
        lay.addWidget(self.bang_ls)
        go = QHBoxLayout()
        go.addWidget(nhan("Duyệt nhầm? Gỡ khỏi kho:", "phu", gap=False))
        self.chon_go = QComboBox()
        self.chon_go.setMinimumWidth(420)
        go.addWidget(self.chon_go, 1)
        self.nut_go = QPushButton("Gỡ khỏi kho")
        self.nut_go.setToolTip("Xóa các đoạn trong kho tìm kiếm, dòng trong bảng tai_lieu và file đã chép; "
                               "không đụng Mock Data")
        self.nut_go.clicked.connect(self.go)
        go.addWidget(self.nut_go)
        lay.addLayout(go)
        lay.addStretch()
        self.hen = QTimer(self, interval=3000, timeout=self.lam_moi)

    def showEvent(self, e):
        super().showEvent(e)
        bat_hang_doi()
        self.dau_cu = None
        self.lam_moi()
        self.hen.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.hen.stop()

    def them(self, ds):
        from app import hang_doi as Q
        n = 0
        for p in ds:
            if p.rsplit(".", 1)[-1].lower() in DUOI:
                with open(p, "rb") as f:
                    Q.them(f.read(), os.path.basename(p), nguon="trang3")
                n += 1
        self.thong_bao.setText(f"Đã đưa {n} file vào hàng đợi." if n else "Không có file đúng định dạng.")
        self.thong_bao.show()
        self.lam_moi()

    def chon_tep(self):
        ds, _ = QFileDialog.getOpenFileNames(self, "Chọn file", "", "Tài liệu (" + " ".join(f"*.{d}" for d in DUOI) + ")")
        if ds:
            self.them(ds)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.them([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def lam_moi(self):
        from app import hang_doi as Q
        dang = Q.ds(["cho_xu_ly", "dang_xu_ly", "cho_nap", "dang_nap"])
        self.dang_chay.setText(("Đang xử lý ở nền: " + ", ".join(f"{v['ten_file']} ({NHAN_TT[v['trang_thai']]})"
                                                                  for v in dang)) if dang else "")
        self.dang_chay.setVisible(bool(dang))
        cho = Q.ds(["cho_duyet"])
        xong = Q.ds(["da_nap", "tu_choi", "loi", "da_go"])
        dau = tuple(sorted((v["id"], v["trang_thai"]) for v in cho + xong))
        if dau == self.dau_cu:
            return
        self.dau_cu = dau
        self.ve_cho(cho)
        self.ve_lich_su(xong)

    def ve_cho(self, cho):
        from app import du_lieu as D
        while self.vung_cho.count():
            it = self.vung_cho.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.tieu_cho.setText(f"Chờ duyệt · {len(cho)}")
        if not cho:
            self.vung_cho.addWidget(nhan("Không có tài liệu nào chờ duyệt.", "phu"))
            return
        khach = {r["ma_kh"]: f"{r['ma_kh']} – {r['ho_ten']}" for r in D.tong_quan()}
        for v in cho:
            self.vung_cho.addWidget(TheDuyet(v, khach, self._sau_thao_tac))

    def _sau_thao_tac(self, tb):
        self.thong_bao.setText(tb)
        self.thong_bao.show()
        self.dau_cu = None
        self.lam_moi()

    def ve_lich_su(self, xong):
        self.m_ls.dat([{"tg": v["cap_nhat_luc"].replace("T", " ")[:16], "file": v["ten_file"],
                        "tt": NHAN_TT[v["trang_thai"]], "kh": (v["truong"] or {}).get("ma_kh", ""),
                        "ten": (v["ket_qua"] or {}).get("ten_giay") or (v["truong"] or {}).get("ten_giay", ""),
                        "sd": (v["ket_qua"] or {}).get("so_doan", ""), "gc": v["loi"] or ""} for v in xong])
        vua_cot(self.bang_ls)
        self.chon_go.clear()
        for v in (x for x in xong if x["trang_thai"] == "da_nap"):
            kq = v["ket_qua"] or {}
            self.chon_go.addItem(f"{kq.get('ma_kh', '')} – {kq.get('ten_giay', v['ten_file'])} "
                                 f"(duyệt {v['cap_nhat_luc'][:16].replace('T', ' ')})", v["id"])
        self.nut_go.setEnabled(self.chon_go.count() > 0)

    def go(self):
        from app import hang_doi as Q
        vid = self.chon_go.currentData()
        if not vid:
            return
        if QMessageBox.question(self, "Gỡ khỏi kho", f"Gỡ «{self.chon_go.currentText()}» khỏi kho tìm kiếm?") \
                != QMessageBox.Yes:
            return
        Q.go_bo(vid)
        self._sau_thao_tac("Đã gỡ khỏi kho")
