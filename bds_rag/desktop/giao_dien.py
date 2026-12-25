from PySide6.QtCore import QByteArray, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel

NEN = "#FAF9F6"
NEN_BEN = "#F2F0EB"
TRANG = "#FFFFFF"
CHU = "#262522"
CHU_PHU = "#6B6862"
CHU_MO = "#9A968F"
VIEN = "#E6E3DC"
VIEN_DAM = "#D6D2C9"
RE = "#EDEAE3"
CHON = "#E7E4DC"
CHINH = "#1F1E1C"
NHAN = "#2F6BD8"
NHAN_NHAT = "#E9F0FC"
XANH, XANH_NEN = "#24764A", "#E5F3EA"
VANG, VANG_NEN = "#8A5D00", "#FBF0D6"
DO, DO_NEN = "#B3261E", "#FCE9E7"
FONT = "Segoe UI"

QSS = f"""
* {{ font-family: '{FONT}'; font-size: 10.5pt; color: {CHU}; }}
QMainWindow, QWidget#trang, QScrollArea, QScrollArea > QWidget > QWidget, QStackedWidget {{ background: {NEN}; }}
QWidget#ben {{ background: {NEN_BEN}; border-right: 1px solid {VIEN}; }}
QLabel {{ background: transparent; }}
QLabel#tieu_de {{ font-size: 19pt; font-weight: 600; }}
QLabel#tieu_de_nho {{ font-size: 12.5pt; font-weight: 600; }}
QLabel#phu {{ color: {CHU_PHU}; }}
QLabel#mo {{ color: {CHU_MO}; font-size: 9.5pt; }}
QLabel#ten_app {{ font-size: 12pt; font-weight: 600; }}
QLabel#nhom {{ color: {CHU_MO}; font-size: 9pt; padding: 8px 10px 2px 10px; }}

QPushButton {{ background: {TRANG}; border: 1px solid {VIEN_DAM}; border-radius: 8px; padding: 6px 14px; }}
QPushButton:hover {{ background: {RE}; }}
QPushButton:pressed {{ background: {CHON}; }}
QPushButton:disabled {{ color: {CHU_MO}; border-color: {VIEN}; }}
QPushButton#chinh {{ background: {CHINH}; color: white; border: none; }}
QPushButton#chinh:hover {{ background: #3A3936; }}
QPushButton#chinh:disabled {{ background: #BDB9B1; color: white; }}
QPushButton#ma {{ background: transparent; border: none; padding: 6px 8px; color: {CHU_PHU}; }}
QPushButton#ma:hover {{ background: {RE}; color: {CHU}; }}
QPushButton#vien_tron {{ background: transparent; border: 1px solid {VIEN_DAM}; border-radius: 13px; padding: 3px 12px;
                         color: {CHU_PHU}; font-size: 9.5pt; }}
QPushButton#vien_tron:hover {{ background: {RE}; color: {CHU}; }}
QPushButton#vien_tron:checked {{ background: {CHON}; color: {CHU}; }}
QPushButton#nav {{ background: transparent; border: none; border-radius: 8px; text-align: left; padding: 8px 10px;
                   color: {CHU_PHU}; }}
QPushButton#nav:hover {{ background: {RE}; color: {CHU}; }}
QPushButton#nav:checked {{ background: {CHON}; color: {CHU}; font-weight: 600; }}
QPushButton#moi {{ background: {TRANG}; text-align: left; padding: 8px 10px; }}
QPushButton#gan_day {{ background: transparent; border: none; border-radius: 6px; text-align: left; padding: 5px 10px;
                       color: {CHU_PHU}; font-size: 9.5pt; }}
QPushButton#gan_day:hover {{ background: {RE}; color: {CHU}; }}
QPushButton#gan_day:checked {{ background: {CHON}; color: {CHU}; }}
QPushButton#the_goi_y {{ background: {TRANG}; border: 1px solid {VIEN}; border-radius: 12px; padding: 12px 14px;
                         text-align: left; color: {CHU_PHU}; }}
QPushButton#the_goi_y:hover {{ border-color: {VIEN_DAM}; background: #FDFCFA; color: {CHU}; }}
QPushButton#gui {{ background: {CHINH}; border: none; border-radius: 9px; padding: 0; }}
QPushButton#gui:hover {{ background: #3A3936; }}
QPushButton#gui:disabled {{ background: #CFCBC3; }}
QPushButton#loc {{ border-radius: 10px; padding: 10px 14px; text-align: left; font-weight: 600; }}

QFrame#the {{ background: {TRANG}; border: 1px solid {VIEN}; border-radius: 12px; }}
QFrame#o_so {{ background: {TRANG}; border: 1px solid {VIEN}; border-radius: 12px; }}
QFrame#hop_hoi {{ background: {TRANG}; border: 1px solid {VIEN_DAM}; border-radius: 18px; }}
QFrame#bong {{ background: {CHON}; border-radius: 16px; }}
QFrame#canh_bao {{ background: {VANG_NEN}; border: none; border-radius: 10px; }}
QFrame#loi {{ background: {DO_NEN}; border: none; border-radius: 10px; }}
QFrame#ngan {{ background: {TRANG}; border-left: 1px solid {VIEN}; }}
QFrame#vach {{ background: {VIEN}; max-height: 1px; min-height: 1px; border: none; }}
QFrame#chip {{ background: {NEN_BEN}; border: 1px solid {VIEN}; border-radius: 10px; }}

QLineEdit, QPlainTextEdit, QComboBox, QDateEdit, QSpinBox {{ background: {TRANG}; border: 1px solid {VIEN_DAM};
    border-radius: 8px; padding: 6px 9px; selection-background-color: {NHAN_NHAT}; selection-color: {CHU}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{ border: 1px solid {NHAN}; }}
QPlainTextEdit#o_hoi {{ border: none; background: transparent; padding: 2px; font-size: 11pt; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 22px; }}
QComboBox#che_do {{ border: none; background: transparent; color: {CHU_PHU}; padding: 2px 6px; font-size: 9.5pt; }}
QComboBox#che_do:hover {{ background: {RE}; }}
QComboBox QAbstractItemView {{ background: {TRANG}; border: 1px solid {VIEN}; selection-background-color: {CHON};
    selection-color: {CHU}; outline: none; padding: 4px; }}
QCheckBox, QRadioButton {{ spacing: 6px; }}

QTableView {{ background: {TRANG}; border: 1px solid {VIEN}; border-radius: 10px; gridline-color: transparent;
    alternate-background-color: #FBFAF8; selection-background-color: {NHAN_NHAT}; selection-color: {CHU}; }}
QTableView::item {{ padding: 4px 8px; border-bottom: 1px solid #F1EFEA; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {TRANG}; color: {CHU_PHU}; border: none; border-bottom: 1px solid {VIEN};
    padding: 7px 8px; font-size: 9.5pt; font-weight: 600; }}
QTableCornerButton::section {{ background: {TRANG}; border: none; }}

QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ border-radius: 8px; margin: 1px 0; }}
QListWidget::item:hover {{ background: {RE}; }}
QListWidget::item:selected {{ background: {CHON}; }}

QTabWidget::pane {{ border: none; top: 4px; }}
QTabBar::tab {{ background: transparent; border: none; border-radius: 8px; padding: 7px 14px; margin-right: 4px;
    color: {CHU_PHU}; }}
QTabBar::tab:hover {{ background: {RE}; color: {CHU}; }}
QTabBar::tab:selected {{ background: {CHON}; color: {CHU}; font-weight: 600; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #D3CFC6; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #BDB8AE; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #D3CFC6; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; width: 0;
    height: 0; }}
QToolTip {{ background: {CHINH}; color: white; border: none; padding: 5px 8px; border-radius: 6px; }}
QStatusBar {{ background: {NEN}; color: {CHU_MO}; }}
QSplitter::handle {{ background: {VIEN}; }}
QMessageBox, QDialog {{ background: {NEN}; }}
"""

_P = {
    "chat": '<path d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9l-5 4z"/>',
    "tien_do": '<path d="M4 18h16"/><circle cx="6" cy="12" r="2"/><circle cx="12" cy="9" r="2"/><circle cx="18" cy="6" r="2"/><path d="M7.7 10.9l2.6-1.2M13.8 8l2.4-1.2"/>',
    "tai_lieu": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M12 17v-6M9.5 13.5 12 11l2.5 2.5"/>',
    "tong_quan": '<rect x="4" y="4" width="7" height="9" rx="1.5"/><rect x="13" y="4" width="7" height="5" rx="1.5"/><rect x="4" y="15" width="7" height="5" rx="1.5"/><rect x="13" y="11" width="7" height="9" rx="1.5"/>',
    "cai_dat": '<circle cx="12" cy="12" r="3"/><path d="M12 3v2.5M12 18.5V21M3 12h2.5M18.5 12H21M5.6 5.6l1.8 1.8M16.6 16.6l1.8 1.8M5.6 18.4l1.8-1.8M16.6 7.4l1.8-1.8"/>',
    "cong": '<path d="M12 5v14M5 12h14"/>',
    "kep": '<path d="M15.5 7.5 9 14a2 2 0 0 0 2.8 2.8l7-7a4 4 0 0 0-5.6-5.6l-7 7a6 6 0 0 0 8.5 8.5L19 15"/>',
    "len": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "chep": '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
    "sach": '<path d="M5 4h4v16H5zM10 4h4v16h-4z"/><path d="m15 5 3.8-1 3.2 15.5-3.9.9z"/>',
    "buoc": '<path d="M9 6h11M9 12h11M9 18h11"/><path d="m3.5 6 1 1 2-2M3.5 12l1 1 2-2M3.5 18l1 1 2-2"/>',
    "tim": '<circle cx="11" cy="11" r="6"/><path d="m20 20-4.5-4.5"/>',
    "dong": '<path d="M6 6l12 12M18 6 6 18"/>',
    "xong": '<path d="m5 12 5 5 9-10"/>',
    "ngoai": '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    "trang": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    "nguoi": '<circle cx="12" cy="8" r="4"/><path d="M5 20a7 7 0 0 1 14 0"/>',
    "lam_moi": '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 5v6h-6"/>',
    "canh_bao": '<path d="M12 4 2.5 20h19z"/><path d="M12 10v4M12 17.5v.5"/>',
    "dong_ho": '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>',
    "lich": '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
    "thu_gon": '<path d="M9 4v16"/><rect x="4" y="4" width="16" height="16" rx="2"/>',
}


def icon(ten, mau=CHU, co=18):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{mau}" stroke-width="1.7" '
           f'stroke-linecap="round" stroke-linejoin="round">{_P[ten]}</svg>')
    r = QSvgRenderer(QByteArray(svg.encode()))
    pm = QPixmap(QSize(co * 2, co * 2))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    r.render(p)
    p.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


class VongXoay(QLabel):
    KHUNG = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.i = 0
        self.setStyleSheet(f"color:{NHAN}; font-size: 12pt;")
        self.hen = QTimer(self, interval=90, timeout=self._quay)
        self.hen.start()
        self._quay()

    def _quay(self):
        self.setText(self.KHUNG[self.i % len(self.KHUNG)])
        self.i += 1

    def dung(self):
        self.hen.stop()
        self.hide()


def nhan_mau(chu, loai="xam"):
    mau = {"xanh": (XANH, XANH_NEN), "vang": (VANG, VANG_NEN), "do": (DO, DO_NEN),
           "lam": (NHAN, NHAN_NHAT), "xam": (CHU_PHU, NEN_BEN)}[loai]
    lb = QLabel(chu)
    lb.setStyleSheet(f"color:{mau[0]}; background:{mau[1]}; border-radius:9px; padding:2px 9px; font-size:9pt;")
    return lb
