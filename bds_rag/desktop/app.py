import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ.setdefault("TQDM_DISABLE", "1")
LOG = os.path.join(ROOT, "data", "desktop_app.log")
if sys.stdout is None or sys.stderr is None:
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    sys.stdout = sys.stderr = open(LOG, "a", encoding="utf-8", buffering=1)

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QFont, QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QMenu, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from desktop import giao_dien as G
from desktop.chung import bat_hang_doi, chay_nen, nhan

ICON = os.path.join(ROOT, "desktop", "bieu_tuong.ico")
PNG = os.path.join(ROOT, "desktop", "bieu_tuong.png")


def anh_bieu_tuong(co):
    pm = QPixmap(PNG)
    return pm.scaled(co, co, Qt.KeepAspectRatio, Qt.SmoothTransformation) if not pm.isNull() else pm


class ManHinhCho(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Trợ lý hồ sơ BĐS")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setFixedSize(560, 400)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 34, 40, 26)
        lay.setSpacing(6)
        logo = QLabel()
        logo.setPixmap(anh_bieu_tuong(52))
        lay.addWidget(logo, 0, Qt.AlignHCenter)
        t = nhan("Trợ lý hồ sơ BĐS", "tieu_de")
        t.setAlignment(Qt.AlignHCenter)
        lay.addWidget(t)
        p = nhan("Đang chuẩn bị. Lần đầu sau khi mở máy mất 1–3 phút.", "phu")
        p.setAlignment(Qt.AlignHCenter)
        lay.addWidget(p)
        lay.addSpacing(14)
        khung = QFrame()
        khung.setObjectName("the")
        self.khu = QVBoxLayout(khung)
        self.khu.setContentsMargins(18, 12, 18, 12)
        self.khu.setSpacing(8)
        lay.addWidget(khung)
        lay.addStretch()
        self.nut = QPushButton("Vào app")
        self.nut.setObjectName("chinh")
        self.nut.hide()
        self.nut.clicked.connect(self.accept)
        lay.addWidget(self.nut, 0, Qt.AlignRight)
        self.dong = {}
        self.loi = False
        from desktop.khoi_dong import bat_tat_ca
        chay_nen(lambda bao: bat_tat_ca(lambda *x: bao(x)), self._xong, self._hong, self._bao)

    def _bao(self, x):
        ten, ok, ct = x
        if ten not in self.dong:
            h = QHBoxLayout()
            h.setSpacing(10)
            xoay = G.VongXoay()
            xoay.setFixedWidth(18)
            ic = QLabel()
            ic.setFixedWidth(18)
            ic.hide()
            ten_lb = QLabel(ten)
            ten_lb.setStyleSheet("font-weight:600")
            ten_lb.setFixedWidth(120)
            ct_lb = nhan("", "phu", gap=False)
            h.addWidget(xoay)
            h.addWidget(ic)
            h.addWidget(ten_lb)
            h.addWidget(ct_lb, 1)
            self.khu.addLayout(h)
            self.dong[ten] = (xoay, ic, ct_lb)
        xoay, ic, ct_lb = self.dong[ten]
        ct_lb.setText(ct if len(ct) < 60 else ct[:57] + "…")
        ct_lb.setToolTip(ct)
        if ok is not None:
            xoay.dung()
            ic.setPixmap(G.icon("xong" if ok else "dong", G.XANH if ok else G.DO, 18).pixmap(18, 18))
            ic.show()
        if ok is False:
            self.loi = True

    def _xong(self, _):
        if not self.loi:
            QTimer.singleShot(500, self.accept)
        else:
            self.nut.setText("Vẫn vào app")
            self.nut.show()

    def _hong(self, e):
        self._bao(("Khởi động", False, e))
        self.nut.show()


class ThanhBen(QWidget):
    TRANG = [("chat", "Hỏi đáp"), ("tien_do", "Tiến độ khách"), ("tai_lieu", "Tài liệu"), ("tong_quan", "Tổng quan")]

    def __init__(self, cua_so):
        super().__init__()
        self.cs = cua_so
        self.setObjectName("ben")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setFixedWidth(256)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 14, 12, 12)
        lay.setSpacing(2)
        dau = QHBoxLayout()
        dau.setContentsMargins(6, 0, 0, 10)
        logo = QLabel()
        logo.setPixmap(anh_bieu_tuong(26))
        dau.addWidget(logo)
        dau.addWidget(nhan("Trợ lý hồ sơ BĐS", "ten_app", gap=False))
        dau.addStretch()
        lay.addLayout(dau)
        moi = QPushButton("  Trò chuyện mới")
        moi.setObjectName("moi")
        moi.setIcon(G.icon("cong", G.CHU, 16))
        moi.setIconSize(QSize(16, 16))
        moi.setCursor(Qt.PointingHandCursor)
        moi.setToolTip("Bắt đầu cuộc trò chuyện mới (Ctrl+N)")
        moi.setShortcut("Ctrl+N")
        moi.clicked.connect(self.cs.tro_chuyen_moi)
        lay.addWidget(moi)
        lay.addSpacing(8)
        self.nhom = QButtonGroup(self)
        self.nut = []
        for i, (ic, ten) in enumerate(self.TRANG + [("cai_dat", "Cài đặt")]):
            b = QPushButton(f"  {ten}")
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setIcon(G.icon(ic, G.CHU_PHU, 17))
            b.setIconSize(QSize(17, 17))
            b.setCursor(Qt.PointingHandCursor)
            self.nhom.addButton(b, i)
            self.nut.append(b)
            if i < len(self.TRANG):
                lay.addWidget(b)
        self.nhom.idClicked.connect(self.cs.chuyen)
        lay.addWidget(nhan("Gần đây", "nhom"))
        self.ds_gan = QVBoxLayout()
        self.ds_gan.setSpacing(1)
        self.ds_gan.setContentsMargins(0, 0, 0, 0)
        w = QWidget()
        w.setObjectName("ben")
        w.setStyleSheet("QWidget#ben{border:none}")
        vl = QVBoxLayout(w)
        vl.setContentsMargins(0, 0, 4, 0)
        vl.addLayout(self.ds_gan)
        vl.addStretch()
        s = QScrollArea()
        s.setWidgetResizable(True)
        s.setFrameShape(QFrame.NoFrame)
        s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        s.setStyleSheet(f"QScrollArea{{background:{G.NEN_BEN}}}")
        s.setWidget(w)
        lay.addWidget(s, 1)
        lay.addSpacing(6)
        lay.addWidget(self.nut[-1])
        vach = QFrame()
        vach.setObjectName("vach")
        lay.addSpacing(6)
        lay.addWidget(vach)
        lay.addSpacing(6)
        tt = QHBoxLayout()
        tt.setContentsMargins(10, 0, 0, 0)
        self.cham = QLabel("●")
        self.trang_thai = nhan("Đang khởi động…", "phu", gap=False)
        self.trang_thai.setStyleSheet("font-size:9.5pt")
        tt.addWidget(self.cham)
        tt.addWidget(self.trang_thai, 1)
        lay.addLayout(tt)
        self.ngay = nhan("", "mo")
        self.ngay.setContentsMargins(10, 2, 0, 0)
        lay.addWidget(self.ngay)
        self.dat_trang_thai("vang", "Đang khởi động…")

    def dat_trang_thai(self, mau, chu):
        self.cham.setStyleSheet(f"color:{ {'xanh': G.XANH, 'vang': '#D49A1F', 'do': G.DO}[mau] }; font-size:9pt")
        self.trang_thai.setText(chu)

    def chon(self, i):
        self.nut[i].setChecked(True)

    def ve_gan_day(self, phien_hien_tai=None):
        from desktop import lich_su as LS
        while self.ds_gan.count():
            w = self.ds_gan.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        try:
            ds = LS.gan_day(30)
        except Exception:
            ds = []
        if not ds:
            self.ds_gan.addWidget(nhan("Chưa có cuộc trò chuyện nào.", "mo"))
        for r in ds:
            t = r["tieu_de"] or "Cuộc trò chuyện"
            b = QPushButton(t if len(t) <= 30 else t[:29] + "…")
            b.setObjectName("gan_day")
            b.setToolTip(t)
            b.setCheckable(True)
            b.setChecked(r["phien"] == phien_hien_tai)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, p=r["phien"]: self.cs.mo_tro_chuyen(p))
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos, p=r["phien"], bb=b: self._menu(bb, pos, p))
            self.ds_gan.addWidget(b)

    def _menu(self, b, pos, phien):
        m = QMenu(self)
        xoa = m.addAction("Xóa cuộc trò chuyện")
        if m.exec(b.mapToGlobal(pos)) == xoa:
            self.cs.xoa_tro_chuyen(phien)


class CuaSoChinh(QMainWindow):
    def __init__(self):
        super().__init__()
        from desktop.trang_dashboard import TrangDashboard
        from desktop.trang_hoi_dap import TrangHoiDap
        from desktop.trang_tai_lieu import TrangTaiLieu
        from desktop.trang_tien_do import TrangTienDo
        self.setWindowTitle("Trợ lý hồ sơ BĐS")
        if os.path.exists(ICON):
            self.setWindowIcon(QIcon(ICON))
        self.resize(1440, 920)
        goc = QWidget()
        h = QHBoxLayout(goc)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.ben = ThanhBen(self)
        h.addWidget(self.ben)
        self.stack = QStackedWidget()
        h.addWidget(self.stack, 1)
        self.hoi_dap = TrangHoiDap(sang_tai_lieu=lambda: self.chuyen(2))
        self.hoi_dap.da_doi_lich_su.connect(lambda: self.ben.ve_gan_day(self.hoi_dap.phien))
        self.tien_do = TrangTienDo(hoi_ve_khach=self._hoi_ve_khach)
        self.tai_lieu = TrangTaiLieu()
        self.tong_quan = TrangDashboard(khi_doi_thong_so=self._ve_ngay, phan="tong_quan")
        self.cai_dat = TrangDashboard(khi_doi_thong_so=self._ve_ngay, phan="cai_dat")
        for w in (self.hoi_dap, self.tien_do, self.tai_lieu, self.tong_quan, self.cai_dat):
            w.setObjectName("trang")
            self.stack.addWidget(w)
        self.setCentralWidget(goc)
        self.chuyen(0)
        self.ben.ve_gan_day()
        self._ve_ngay()
        bat_hang_doi()
        self.hen_tl = QTimer(self, interval=5000, timeout=self._dem_cho_duyet)
        self.hen_tl.start()
        self._dem_cho_duyet()
        if os.environ.get("BDS_KHONG_NAP_SAN"):
            self.ben.dat_trang_thai("xanh", "Sẵn sàng")
            return
        from desktop.chung import do_thi
        from rag import cai_dat as CD
        cd = "thang" if CD.lay()["che_do_mac_dinh"] == "thang" else "day_du"
        self.ben.dat_trang_thai("vang", "Đang nạp mô hình tìm kiếm…")
        chay_nen(lambda _b: do_thi(cd), lambda _: self.ben.dat_trang_thai("xanh", "Hệ thống sẵn sàng"),
                 lambda e: self.ben.dat_trang_thai("do", f"Chưa nạp được mô hình: {e[:60]}"))

    def _ve_ngay(self):
        try:
            import datetime as dt

            from app.du_lieu import ngay_chot
            from rag.cai_dat import lay
            nc = ngay_chot()
            ntc = dt.date.fromisoformat(lay()["ngay_tham_chieu"])
            chu = f"Dữ liệu chốt ngày {nc:%d/%m/%Y}"
            if ntc != nc:
                chu += f"\nHỏi đáp tính theo ngày {ntc:%d/%m/%Y}"
            self.ben.ngay.setText(chu)
        except Exception as e:
            self.ben.ngay.setText(f"Không đọc được CSDL ({type(e).__name__}). Kiểm tra PostgreSQL.")

    def _dem_cho_duyet(self):
        try:
            from app import hang_doi as Q
            n = len(Q.ds(["cho_duyet"]))
        except Exception:
            n = 0
        self.ben.nut[2].setText(f"  Tài liệu  ·  {n} chờ duyệt" if n else "  Tài liệu")

    def chuyen(self, i):
        self.ben.chon(i)
        self.stack.setCurrentIndex(i)
        w = self.stack.widget(i)
        if hasattr(w, "lam_moi"):
            try:
                w.lam_moi()
            except Exception as e:
                traceback.print_exc()
                self.ben.dat_trang_thai("do", f"Lỗi đọc dữ liệu: {type(e).__name__}")

    def tro_chuyen_moi(self):
        if self.hoi_dap.hoi_thoai_moi():
            self.ben.ve_gan_day()
        self.chuyen(0)

    def mo_tro_chuyen(self, phien):
        self.chuyen(0)
        self.hoi_dap.mo_phien(phien)
        self.ben.ve_gan_day(self.hoi_dap.phien)

    def xoa_tro_chuyen(self, phien):
        from desktop import lich_su as LS
        LS.xoa(phien)
        if phien == self.hoi_dap.phien:
            self.hoi_dap.hoi_thoai_moi()
        self.ben.ve_gan_day(self.hoi_dap.phien)

    def _hoi_ve_khach(self, ma):
        self.chuyen(0)
        self.hoi_dap.dien_khach(ma)


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Trợ lý hồ sơ BĐS")
    app.setStyle("Fusion")
    app.setFont(QFont(G.FONT, 10))
    app.setStyleSheet(G.QSS)
    if os.path.exists(ICON):
        app.setWindowIcon(QIcon(ICON))
    if "--bo-khoi-dong" not in sys.argv:
        if ManHinhCho().exec() != QDialog.Accepted:
            return 0
    w = CuaSoChinh()
    from PySide6.QtWidgets import QAbstractSpinBox
    for sp in w.findChildren(QAbstractSpinBox):
        if not hasattr(sp, "calendarPopup") or not sp.calendarPopup():
            sp.setButtonSymbols(QAbstractSpinBox.NoButtons)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
