import datetime
import os
import threading
import time
from pathlib import Path

from dien_ho_so import cau_hinh, dien, tim_tai_lieu
from dien_ho_so.nhap_tai_lieu import api
from tro_ly_chung.dieu_phoi import BUOC, TEN, DieuPhoi, ghep, ho_so_chinh

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QLabel, QTextBrowser, QFrame, QHBoxLayout, QHeaderView, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSplitter, QTableWidget, QVBoxLayout, QWidget)

from desktop import giao_dien as G
from desktop.chung import chay_nen, nhan
from so_sanh_model import kho_chat
from so_sanh_model import ung_dung as U

LOC_FILE = "Tài liệu (*.pdf *.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.docx *.xlsx)"
GIAY_CO_THE_XEM = (".docx", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")


def mo_tai_lieu(p):
    try:
        U.mo(str(tim_tai_lieu.de_mo(p)))
    except (OSError, ValueError) as e:
        QMessageBox.warning(None, "Không mở được", str(e))


def luu_ban_sao(cha, p):
    dich = QFileDialog.getExistingDirectory(cha, "Lưu bản sao vào thư mục")
    if dich:
        try:
            U.mo(os.path.dirname(str(tim_tai_lieu.luu_ban_sao(p, dich))))
        except (OSError, ValueError) as e:
            QMessageBox.warning(cha, "Không lưu được", str(e))


CAC_BUOC = {k: v for k, v in BUOC.items() if k != "chon_can"}


class TrangChatChung(U.TrangChat):
    mo_nhap = Signal(str)
    da_luu_cuoc = Signal()
    _buoc_lam = Signal(str)
    _xong_phan = Signal(object)
    LUU_SO = True
    GOI_Y = ["Tìm nhà dưới 7 tỷ, có sổ đỏ ở Thanh Xuân hoặc Cầu Giấy", "Mua nhà bằng vi bằng có rủi ro gì?", "KH022 giờ cần giấy tờ gì?",
             "HN-051 pháp lý có ổn không, muốn mua thì cần giấy tờ gì?"]

    def __init__(self):
        self.dp = DieuPhoi(goi=self._goi_model, luu=self.LUU_SO)
        self.nhap_giay = {}
        self.nhat_ky, self.dang_ve_lai, self.kem_ds, self.cho_gui, self.da_co = [], False, [], None, []
        super().__init__()
        self._buoc_lam.connect(self._ve_dang_lam)
        self._xong_phan.connect(self._ve_phan)
        self.o.nhan_file = True
        self.o.dan.connect(self.them_kem)
        self.setAcceptDrops(True)
        self.bang.doc_so = self.dp.luu
        self.o.setPlaceholderText("Hỏi nhà đất, hỏi luật, hoặc nói việc cần làm cho khách… (Enter gửi, dán hoặc kéo thả ảnh, file vào đây)")
        k = QPushButton()
        k.setIcon(G.icon("cong", G.CHU, 18))
        k.setFixedSize(34, 34)
        k.setToolTip("Đính kèm giấy tờ: PDF, ảnh chụp, Word, Excel")
        k.setCursor(Qt.PointingHandCursor)
        k.clicked.connect(self.dinh_kem)
        self.n_kem = k
        self.buoc = nhan("", "phu")
        self.buoc.setTextFormat(Qt.RichText)
        hop = self.n_gui.parentWidget()
        hop.parentWidget().layout().insertWidget(hop.parentWidget().layout().indexOf(hop), self.buoc)
        self._ve_buoc()
        self.n_gui.parentWidget().layout().insertWidget(0, k, 0, Qt.AlignBottom)
        self.dai_kem = QWidget()
        self.dai_kem.setLayout(QHBoxLayout())
        self.dai_kem.layout().setContentsMargins(4, 4, 4, 4)
        hop.parentWidget().layout().insertWidget(hop.parentWidget().layout().indexOf(hop), self.dai_kem)
        self.dai_kem.hide()

    def _goi_model(self, tro_ly, messages, model=None, **k):
        self.da_goi = True
        return U.goi_chung(tro_ly, messages, model, **k)

    def moi(self):
        if self.dang_chay:
            return
        if hasattr(self, "phien"):
            self.dp.moi(self.phien)
        self.nhat_ky, self.nhap_giay, self.bang.ma_can = [], {}, ""
        super().moi()
        t = self.ds.itemAt(0).widget()
        t.setText("Bạn cần tìm nhà, hỏi luật hay làm hồ sơ?")
        self.ds.itemAt(1).widget().setText("Cứ nhắn như nói với đồng nghiệp. App tự chọn trợ lý phù hợp; câu có nhiều việc thì các trợ lý cùng trả lời.")

        if hasattr(self, "buoc"):
            self._ve_buoc()

    def mo_cuoc(self, phien):
        if self.dang_chay or phien == self.phien:
            return
        d = kho_chat.doc(phien)
        self.moi()
        self.phien = phien
        self.dp.nap_phien(phien, d["nho"], [x["chu"] for x in d["muc"] if x["vai"] == "nguoi"], datetime.date.fromtimestamp(d.get("luc") or time.time()))
        phieu, loi = self._dung_lai_nhap(phien)
        the = [(p, self.nhap_giay[p["id"]]) for p in phieu]
        cuoi = max((i for i, x in enumerate(d["muc"]) if x["vai"] != "nguoi" and any(p["tro_ly"] == "ho_so" for p in (x["r"] or {}).get("phan") or [])), default=len(d["muc"]) - 1)
        U.don(self.ds)
        self.trong, self.dang_ve_lai = False, True
        try:
            for i, x in enumerate(d["muc"]):
                if x["vai"] == "nguoi":
                    self._nguoi(x["chu"], x.get("anh") or ())
                else:
                    self._kq = x["r"]
                    mat = [os.path.basename(t) for t in x["tep"] if not Path(t).exists()]
                    self._may(x["chu"], "\n".join([*(f"File {t} không còn ở chỗ đã lưu, có thể đã bị xóa hoặc dời chỗ." for t in mat), x["phu"]]), [t for t in x["tep"] if Path(t).exists()], the if i == cuoi else (), (x["r"] or {}).get("goi_y") or [])
            if loi:
                self.ds.addWidget(nhan(loi, "phu", chon_duoc=True))
        finally:
            self.dang_ve_lai = False
        self.nhat_ky = d["muc"]
        self._hien_lai_giay(phieu, [t for x in d["muc"] for t in x.get("tep") or [] if Path(t).exists()])
        self.o.clear()
        self.da_luu_cuoc.emit()
        self._xuong()

    def _dung_lai_nhap(self, phien):
        phieu, can = self.dp.ban_nhap(phien)
        self.bang.ma_can = can or ""
        try:
            self.nhap_giay = {p["id"]: str(dien.xuat(p, p["ma_xac_nhan"], U.NHAP, nhap=True)) for p in phieu}
        except (OSError, ValueError, LookupError, dien.KhongDien) as e:
            self.nhap_giay = {}
            return [], f"Chưa dựng lại được bản nháp Word của cuộc này: {e}"
        return phieu, ""

    def _hien_lai_giay(self, phieu, tep):
        self.phieu = phieu
        if phieu:
            self.bang.hien(phieu, dict(self.nhap_giay))
            self.bang.show()
        elif tep:
            self.bang.mo_giay(tep[-1], os.path.basename(tep[-1]))

    def _luu_cuoc(self):
        if not self.nhat_ky:
            return
        try:
            kho_chat.luu(self.phien, {"ten": next((x["chu"] for x in self.nhat_ky if x["vai"] == "nguoi"), "Trò chuyện")[:80], "muc": self.nhat_ky, "nho": self.dp.xuat_phien(self.phien)})
            self.da_luu_cuoc.emit()
        except (OSError, ValueError, TypeError) as e:
            print("Không lưu được lịch sử trò chuyện:", type(e).__name__, e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.o.insertFromMimeData(e.mimeData())

    def them_kem(self, ds):
        self.kem_ds = list(dict.fromkeys([*self.kem_ds, *ds]))[:10]
        self._ve_kem()
        self.o.setFocus()

    def _bo_kem(self, f):
        self.kem_ds = [x for x in self.kem_ds if x != f]
        self._ve_kem()

    @staticmethod
    def _anh_nho(f, cao=54):
        a = QPixmap(f) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")) else QPixmap()
        n = QLabel()
        n.setPixmap(a.scaledToHeight(cao, Qt.SmoothTransformation) if not a.isNull() else G.icon("tai_lieu", G.CHU_PHU, 26).pixmap(26, 26))
        return n

    def _ve_kem(self):
        l = self.dai_kem.layout()
        while l.count():
            w = l.takeAt(0).widget()
            if w:
                w.deleteLater()
        for f in self.kem_ds:
            c = QFrame()
            c.setObjectName("the_goi_y")
            c.setToolTip(os.path.basename(f))
            h = QHBoxLayout(c)
            h.setContentsMargins(8, 6, 6, 6)
            h.addWidget(self._anh_nho(f, 44))
            ten = os.path.basename(f)
            if not ten.startswith("anh_dan_"):
                h.addWidget(nhan(ten if len(ten) < 28 else ten[:25] + "…", "phu", gap=False))
            b = U.nut("", lambda x=f: self._bo_kem(x), tip="Bỏ file này", icon="dong")
            b.setFixedSize(26, 26)
            h.addWidget(b)
            l.addWidget(c)
        if self.kem_ds:
            l.addWidget(nhan("App đọc chữ trong giấy tờ ngay trên máy, không gửi file lên mạng. Khi hỏi nội dung giấy, đoạn liên quan được che tên, số rồi mới gửi model.", "mo"), 1)
        self.dai_kem.setVisible(bool(self.kem_ds))

    def _ve_dang_lam(self, chu):
        self.dang_lam = chu
        self._ve_cho()

    def _ve_phan(self, r):
        self.da_co.append(r)
        self._ve_cho()

    def _ve_cho(self):
        if not self.dang_chay:
            return
        t = "".join(kho_chat.ve(f"{r['them'].get('tieu_de') or TEN[r['tro_ly']]}\n{r['tra_loi']}\n") for r in self.da_co)
        self.cho.setTextFormat(Qt.RichText)
        self.cho.setText(t + f"<p style='color:{G.CHU_MO}'>{getattr(self, 'dang_lam', '') or 'Đang xử lý…'}</p>")

    def _chu(self, chu):
        r = getattr(self, "_kq_ve", None)
        co = {n["ma"] for p in r["phan"] for n in p["nguon"]} if r else set()
        n = nhan("", chon_duoc=True)
        n.setProperty("chu_goc", chu)
        n.setTextFormat(Qt.RichText)
        n.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        n.setText(kho_chat.ve(chu, co))
        n.linkActivated.connect(lambda ma, r=r: self._doc_nguon(r, f"[{ma}]"))
        return n

    def _doc_nguon(self, r, ma):
        p, n = next(((p, n) for p in r["phan"] for n in p["nguon"] if n["ma"] == ma), (None, None))
        if not n:
            return
        chu = f"Đoạn dùng làm căn cứ\n{n['trich']}"
        js = (p["them"].get("doc_dieu") or {}).get(ma)
        ten, vt = n["tieu_de"], n["vi_tri"]
        if js:
            try:
                from luat_rag.tro_ly import ca_dieu
                d = ca_dieu(js)
                ten, vt, chu = d["tieu_de"], d["vi_tri"], chu + "\n\nCả điều\n" + d["chu"]
            except Exception as e:
                chu += f"\n\nChưa mở được cả điều: {e}"
        h = QDialog(self)
        h.setWindowTitle(f"{ma} {n['tieu_de']}")
        h.resize(720, 620)
        v = QVBoxLayout(h)
        v.setContentsMargins(20, 18, 20, 16)
        v.addWidget(nhan(ten, "tieu_de_nho", chon_duoc=True))
        v.addWidget(nhan(vt, "phu"))
        t = QTextBrowser()
        t.setPlainText(chu)
        v.addWidget(t, 1)
        v.addWidget(U.nut("Đóng", h.accept), 0, Qt.AlignRight)
        self.hop_nguon = h
        h.open()

    def _ve_buoc(self, b=None, can=None, kh=None):
        self.buoc.setVisible(bool(b))
        if b:
            b, ds = "dat_coc" if b == "chon_can" else b, list(CAC_BUOC)
            chu = " › ".join(f"<b style='color:{G.CHU}'>{t}</b>" if k == b else f"<span style='color:{G.CHU_PHU if ds.index(k) < ds.index(b) else G.CHU_MO}'>{t}</span>" for k, t in CAC_BUOC.items())
            self.buoc.setText(chu + "".join(f" &nbsp;·&nbsp; {x}" for x in (f"Căn {can}" if can else "", f"Khách {kh}" if kh else "") if x))

    def lam_moi(self):
        super().lam_moi()
        self.chu_y.setText("Ba trợ lý, mỗi trợ lý một model online miễn phí. Tin nhắn, và đoạn giấy đã che tên, số khi bạn hỏi nội dung giấy, được gửi lên mạng: chỉ dùng dữ liệu giả lập. Giấy tờ và hồ sơ khách không bị gửi đi. Thông tin luật chỉ để tham khảo.")

    def dien_giay(self, ma_kh, ten_giay, ma_giay):
        if ma_kh:
            self.gui(f"Điền {ten_giay} cho {ma_kh}", ep=["ho_so"])
        else:
            self.gui(f"Soạn {ten_giay}", soan_buoc={"giay": [ma_giay]})

    def dinh_kem(self):
        ds = QFileDialog.getOpenFileNames(self, "Chọn giấy tờ", "", LOC_FILE)[0]
        if ds:
            self.them_kem(ds)

    def kem(self, ds):
        if not self.dang_chay:
            self.gui("Đọc tài liệu: " + ", ".join(os.path.basename(x) for x in ds), tep=list(ds))

    def gui(self, tin=None, **k):
        if self.dang_chay:
            return
        chu = (tin if isinstance(tin, str) else self.o.toPlainText()).strip()
        if self.kem_ds and not k:
            ds, self.kem_ds = self.kem_ds, []
            self._ve_kem()
            self.o.clear()
            self.cho_gui = chu or None
            return self.kem(ds)
        self._them, self._tin_cuoi = k, chu
        super().gui(tin)

    def _nguoi(self, chu, anh=()):
        anh = list(anh) or [str(x) for x in (getattr(self, "_them", None) or {}).get("tep") or []]
        super()._nguoi(chu)
        if not self.dang_ve_lai:
            self.nhat_ky.append({"vai": "nguoi", "chu": chu, "anh": anh})
        anh = [f for f in anh if Path(f).exists() and f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))]
        if anh:
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(90, 0, 0, 0)
            for f in anh[:4]:
                h.addWidget(self._anh_nho(f, 130))
            h.addStretch()
            self.ds.addWidget(w)

    def mo_lai(self, id_, ten):
        self.gui(f"Mở lại {ten} để sửa", mo_lai=id_)

    def _gui(self, tin, **k):
        k = {**getattr(self, "_them", {}), **k}
        self._them = {}
        self.da_co, self.dang_lam = [], ""
        r = self.dp.gui(tin, self.phien, hom_nay=cau_hinh.hom_nay(), giay_xem=getattr(self, "_giay_xem", None), bao=self._buoc_lam.emit, xong=self._xong_phan.emit, **k)
        hs = ho_so_chinh(r["phan"])
        t = {}
        for x in r["phan"]:
            if x["tro_ly"] == "ho_so":
                t.update({a: b for a, b in x["them"].items() if b or a not in t})
        t.update({k: hs["them"][k] for k in ("phieu_soan", "cho_duyet") if hs and k in hs["them"]})
        phieu = t.get("phieu_soan") or [] if hs and hs["trang_thai"] != "loi" and ("phieu_soan" in t or not r["cho_duyet"]) else self.phieu
        if r["cho_duyet"]:
            for p in phieu:
                if p["id"] not in self.nhap_giay or not Path(self.nhap_giay[p["id"]]).exists():
                    self.nhap_giay[p["id"]] = str(dien.xuat(p, p["ma_xac_nhan"], U.NHAP, nhap=True))
        tl = t.get("tai_lieu") or []
        dau = [p for p in r["phan"] if p["them"].get("cach") == "dấu hiệu"]
        con = [p for p in r["phan"] if p not in dau]
        giu = ghep([p for p in con if p is not hs]) if len(con) > (hs is not None) else ""
        nhieu = len(r["phan"]) > 1
        doan = [{"i": i} if p in dau else {"chu": "\n".join(x for x in ((p["them"].get("tieu_de") or TEN[p["tro_ly"]], p["them"].get("noi")) if nhieu else ()) if x) + ("\n" if nhieu else "") + p["tra_loi"], "ho_so": p is hs} for i, p in enumerate(r["phan"])]
        so = r["luu_db"]
        chung = [so["chu"]] if so["chu"] else []
        return {"doan": doan, "so": so.get("ids") or [], "loi_so": so["loi"], "model_chu": "\n".join([*chung, self._model_chu(r["phan"])]), "tra_loi": (ghep(con) if con else "") if dau else r["tra_loi"], "giu": giu, "tu_soan": t.get("tu_soan"), "buoc": (r["buoc"], r["can"], r["phieu"].get("ma_kh")), "cho_duyet": r["cho_duyet"], "phieu": phieu if r["cho_duyet"] else [], "goi_y": [*(t.get("mau") or []), *(x for x in t.get("goi_y") or [] if x["giay"] not in [y["giay"] for y in t.get("mau") or []])],
                "tep": [] if tl else hs["tep"] if hs else [], "phan": r["phan"], "tai_lieu": tl, "nhap_file": t.get("nhap") or [], "mo_nhap": t.get("mo_nhap"), "giay_mo": t.get("giay_mo"),
                "dang_xem": t.get("tai_lieu_dang_xem"), "nhap": {p["id"]: self.nhap_giay[p["id"]] for p in phieu} if r["cho_duyet"] else {}}

    @staticmethod
    def _model_chu(phan):
        ds = {}
        for p in phan:
            ds.setdefault(p["tro_ly"], []).extend(p["them"].get("model_dung") or [])
        chu = []
        for t, m in ds.items():
            thay = next((x for _, x in m if x), None)
            chu.append(f"{TEN[t]}: " + (", ".join(dict.fromkeys(x.split(" (")[0] for x, _ in m)) + (f" (dự phòng, vì {thay[0].lower() + thay[1:] if thay.startswith('Hết') else thay})" if thay else "") if m else "không dùng model"))
        return " · ".join(chu)

    def _may(self, chu, phu="", tep=(), nhap=(), goi_y=()):
        r, self._kq = getattr(self, "_kq", None), None
        self._kq_ve = r
        if not self.dang_ve_lai:
            self.nhat_ky.append({"vai": "may", "chu": chu, "phu": phu, "tep": list(tep), "r": kho_chat.gon(r) if r else None})
        dau = [p for p in r["phan"] if p["them"].get("cach") == "dấu hiệu"] if r else []
        doan = r["doan"] if r else []
        if dau and chu == ghep([p for p in r["phan"] if p not in dau]):
            cuoi = max(i for i, x in enumerate(doan) if "chu" in x)
        else:
            cuoi = next((i for i, x in enumerate(doan) if "chu" in x), None)
            doan = [{**x, "chu": chu if i == cuoi else ""} if "chu" in x else x for i, x in enumerate(doan)]
        if cuoi is None and (chu or tep or nhap or goi_y or not dau):
            super()._may(chu, phu, tep, nhap, goi_y)
        for i, x in enumerate(doan):
            if "i" in x:
                self.ds.addWidget(self._khung_luat(r["phan"][x["i"]]))
            elif i == cuoi:
                super()._may(x["chu"], phu, tep, nhap, goi_y)
            elif x["chu"]:
                super()._may(x["chu"])
        if not self.dang_ve_lai:
            QTimer.singleShot(0, self._sau_luot)
        if not r:
            return
        self._ve_buoc(*r["buoc"])
        if r["phan"] and all(p["trang_thai"] == "loi" for p in r["phan"]) and not self.o.toPlainText():
            self.o.setPlainText(self._tin_cuoi)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(2, 0, 40, 0)
        v.setSpacing(6)
        if r.get("loi_so"):
            v.addWidget(nhan(r["loi_so"], "phu", chon_duoc=True))
        if self.dang_ve_lai:
            for id_, ten, ban in r.get("so") or []:
                b = U.nut(f"Mở lại {ten} (bản {ban}) để sửa", lambda i=id_, t=ten: self.mo_lai(i, t), icon="trang")
                b.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
                v.addWidget(b)
        cb = [c for c in dict.fromkeys(c for p in r["phan"] for c in p["canh_bao"]) if not any(c in p["tra_loi"] for p in r["phan"]) and c not in self.da_luu_y]
        if cb:
            v.addWidget(nhan("\n".join("Lưu ý: " + c for c in cb), "phu", chon_duoc=True))
        for x in r["tai_lieu"][:8]:
            v.addWidget(self._the_tai_lieu(x))
        if len(r["tai_lieu"]) > 8:
            v.addWidget(nhan(f"Còn {len(r['tai_lieu']) - 8} giấy nữa, nói rõ tên giấy để thu hẹp.", "phu"))
        ma = [x["ma"] for x in r["nhap_file"] if x["trang_thai"] == "cho_duyet"]
        if ma or r["mo_nhap"]:
            dau = ma[0] if ma else (r["dang_xem"] or {}).get("ma", "")
            b = U.nut(f"Xem và duyệt {len(ma)} tài liệu" if len(ma) > 1 else "Xem và duyệt tài liệu", lambda: self.mo_nhap.emit(dau), chinh=True, icon="tai_lieu")
            b.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            v.addWidget(b)
        ng = [(TEN[p["tro_ly"]], n) for p in r["phan"] for n in p["nguon"]]
        if ng:
            nd = nhan("\n\n".join(f"{n['ma']} {n['tieu_de']}\n{n['trich'][:600]}\n{n['vi_tri']}" for _, n in ng), "phu", chon_duoc=True)
            nd.hide()
            b = QPushButton(f"Xem {len(ng)} nguồn")
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

            def doi():
                nd.setVisible(nd.isHidden())
                b.setText("Ẩn nguồn" if not nd.isHidden() else f"Xem {len(ng)} nguồn")
            b.clicked.connect(lambda _=False: doi())
            v.addWidget(b)
            v.addWidget(nd)
        if v.count():
            self.ds.addWidget(w)
        else:
            w.deleteLater()

    def _khung_luat(self, p):
        do = p["them"].get("muc") == "canh_bao"
        f = QFrame()
        f.setObjectName("loi" if do else "canh_bao")
        v = QVBoxLayout(f)
        v.setContentsMargins(14, 10, 14, 12)
        v.setSpacing(4)
        t = nhan(p["them"].get("tieu_de") or "Lưu ý pháp lý", "tieu_de_nho")
        t.setStyleSheet(f"color:{G.DO if do else G.VANG}")
        v.addWidget(t)
        if p["them"].get("noi"):
            v.addWidget(nhan(p["them"]["noi"], "phu"))
        v.addWidget(self._chu(p["tra_loi"]))
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(2, 0, 40, 0)
        h.addWidget(f)
        return w

    def _the_tai_lieu(self, x):
        f = QFrame()
        f.setObjectName("the_goi_y")
        h = QHBoxLayout(f)
        h.setContentsMargins(12, 8, 12, 8)
        phu = " · ".join(str(y) for y in (x["nhan_nguon"], f"dự kiến {x['ngay']}" if x["du_kien"] else x["ngay"], f"Giai đoạn {x['giai_doan']}" if str(x["giai_doan"]).isdigit() else x["giai_doan"]) if y)
        h.addWidget(nhan(f"{x['ten']}\n{phu}"), 1)
        h.addWidget(U.nut("Mở", lambda: mo_tai_lieu(x["duong_dan"]), icon="ngoai"))
        h.addWidget(U.nut("Lưu bản sao", lambda: luu_ban_sao(self, x["duong_dan"])))
        return f

    def _chay(self, f, ten_model, tin=""):
        self._giay_xem = self.bang.giay_dang_xem()

        def g():
            r = f()
            self._kq = r
            self.bang.ma_can = r["buoc"][1] if r["buoc"][1] and r["buoc"][1][:2] in ("HN", "VS") else ""
            return r
        super()._chay(g, ten_model, tin)

    def _sau_luot(self):
        self._luu_cuoc()
        if self.cho_gui and not self.dang_chay:
            chu, self.cho_gui = self.cho_gui, None
            self.gui(chu)


class TrangHoSoKhach(QWidget):
    mo_lai = Signal(int, str)
    hoi = Signal(str)

    def __init__(self):
        super().__init__()
        ngoai = QHBoxLayout(self)
        ngoai.setContentsMargins(0, 0, 0, 0)
        chia = QSplitter(Qt.Horizontal)
        ngoai.addWidget(chia)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 20, 14, 18)
        v.addWidget(nhan("Hồ sơ khách", "tieu_de"))
        v.addWidget(nhan("Giấy tờ đã soạn được lưu theo từng khách, kể cả các lần sửa.", "phu"))
        self.ds = QListWidget()
        self.ds.setWordWrap(True)
        self.ds.currentItemChanged.connect(lambda i, _c: i and self.xem(i.data(Qt.UserRole)))
        v.addWidget(self.ds, 1)
        chia.addWidget(w)
        self.cuon = QScrollArea()
        self.cuon.setWidgetResizable(True)
        self.cuon.setFrameShape(QFrame.NoFrame)
        chia.addWidget(self.cuon)
        chia.setSizes([320, 880])
        chia.setChildrenCollapsible(False)
        self.ma = None
        self._trong()

    def _trong(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 24, 28, 18)
        v.setAlignment(Qt.AlignTop)
        v.addWidget(nhan("Chưa có khách nào làm giấy trong app. Khi bạn nhắn một khách sang bước đặt cọc, ký hợp đồng…, giấy soạn ra sẽ nằm ở đây.", "phu"))
        self.cuon.setWidget(w)

    def lam_moi(self):
        from dien_ho_so import so_giay
        ds = so_giay.ds_khach()
        chon = self.ma
        self.ds.blockSignals(True)
        self.ds.clear()
        for x in ds:
            i = QListWidgetItem(f"{x['ma_kh']} · {x['ho_ten'] or 'không còn trong dữ liệu khách'}\n" + " · ".join(y for y in (BUOC.get(x["buoc"]), f"căn {x['ma_can']}" if x["ma_can"] else None, f"{x['so_giay']} giấy") if y))
            i.setData(Qt.UserRole, x["ma_kh"])
            i.setSizeHint(QSize(0, 50))
            self.ds.addItem(i)
        self.ds.blockSignals(False)
        ma = [x["ma_kh"] for x in ds]
        if ma:
            self.ds.setCurrentRow(ma.index(chon) if chon in ma else 0)
            self.xem(ma[self.ds.currentRow()])
        else:
            self._trong()

    def xem(self, ma):
        from dien_ho_so import so_giay
        self.ma = ma
        b = so_giay.buoc(ma)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(20, 24, 28, 18)
        v.setSpacing(10)
        v.setAlignment(Qt.AlignTop)
        v.addWidget(nhan(self.ds.currentItem().text().split("\n")[0] if self.ds.currentItem() else ma, "tieu_de_nho"))
        if b:
            t = nhan(" › ".join(f"<b style='color:{G.CHU}'>{ten}</b>" if ten == BUOC.get(b["buoc"]) else f"<span style='color:{G.CHU_MO}'>{ten}</span>" for k, ten in CAC_BUOC.items()) + (f" &nbsp;·&nbsp; Căn {b['ma_can']}" if b["ma_can"] else ""), "phu")
            t.setTextFormat(Qt.RichText)
            v.addWidget(t)
        n = U.nut("Làm tiếp với khách này", lambda: self.hoi.emit(f"{ma} đang làm tới đâu"), chinh=True, icon="chat")
        n.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        v.addWidget(n)
        for x in so_giay.ds_giay(ma):
            v.addWidget(self._the(x, so_giay.cac_ban(ma, x["giay"], x["ma_can"]), so_giay.TRANG_THAI))
        self.cuon.setWidget(w)

    def _the(self, x, ban, ten_tt):
        f = QFrame()
        f.setObjectName("ngan")
        v = QVBoxLayout(f)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(4)
        v.addWidget(nhan(x["ten"] + (f" · căn {x['ma_can']}" if x["ma_can"] else ""), "tieu_de_nho"))
        for b in ban[:12]:
            h = QHBoxLayout()
            h.addWidget(nhan(f"Bản {b['phien_ban']} · {ten_tt[b['trang_thai']]} · {b['cap_nhat']:%d/%m/%Y %H:%M} · điền {b['o_dien']} ô, còn trống {b['o_trong']}", "phu"), 1)
            if b["tep"] and Path(b["tep"]).exists():
                h.addWidget(U.nut("Mở bằng Word", lambda t=b["tep"]: U.mo(t), icon="ngoai"))
            h.addWidget(U.nut("Mở để sửa", lambda i=b["id"], t=b["ten"]: self.mo_lai.emit(i, t), icon="trang"))
            v.addLayout(h)
        if len(ban) > 12:
            v.addWidget(nhan(f"Còn {len(ban) - 12} bản cũ hơn.", "mo"))
        return f


class _Cau(QObject):
    tien = Signal(dict)


class TrangTaiLieu(QWidget):
    da_duyet = Signal(str)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.ma, self.huy, self.dang_doc, self.dang_ve = None, None, False, False
        self.cau = _Cau()
        self.cau.tien.connect(self._tien)
        ngoai = QHBoxLayout(self)
        ngoai.setContentsMargins(0, 0, 0, 0)
        chia = QSplitter(Qt.Horizontal)
        ngoai.addWidget(chia)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 20, 14, 18)
        v.addWidget(nhan("Tài liệu", "tieu_de"))
        v.addWidget(nhan("Kéo thả PDF, ảnh chụp, Word hoặc Excel vào đây. App đọc chữ ngay trên máy, không gửi file lên mạng.", "phu"))
        self.n_them = U.nut("Thêm tài liệu", self.chon_file, chinh=True, icon="cong")
        v.addWidget(self.n_them)
        self.thanh = QProgressBar()
        self.thanh.setTextVisible(False)
        self.thanh.setFixedHeight(6)
        self.thanh.hide()
        v.addWidget(self.thanh)
        self.bao = nhan("", "phu", chon_duoc=True)
        v.addWidget(self.bao)
        self.n_huy = U.nut("Dừng đọc", self._dung)
        self.n_huy.hide()
        v.addWidget(self.n_huy)
        self.loai = QComboBox()
        self.loai.addItem("Chờ duyệt", "cho")
        self.loai.addItem("Đã duyệt", "xong")
        self.loai.activated.connect(lambda _i: self.lam_moi())
        v.addWidget(self.loai)
        self.ds = QListWidget()
        self.ds.setWordWrap(True)
        self.ds.currentItemChanged.connect(lambda i, _c: i and not self.dang_ve and self.mo(i.data(Qt.UserRole)))
        v.addWidget(self.ds, 1)
        chia.addWidget(w)
        self.phai = QWidget()
        p = QVBoxLayout(self.phai)
        p.setContentsMargins(10, 20, 24, 18)
        self.ten = nhan("Chọn một tài liệu để xem", "tieu_de_nho")
        p.addWidget(self.ten)
        self.phu = nhan("", "phu")
        p.addWidget(self.phu)
        hai = QSplitter(Qt.Horizontal)
        self.xem = U.XemGiay()
        hai.addWidget(self.xem)
        self.bang = U.bang(["Thông tin", "Giá trị", "Ghi chú"])
        self.bang.setEditTriggers(QTableWidget.DoubleClicked | QTableWidget.AnyKeyPressed)
        self.bang.setSelectionMode(QTableWidget.SingleSelection)
        self.bang.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.bang.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.bang.setColumnWidth(2, 250)
        self.bang.itemChanged.connect(self._sua)
        hai.addWidget(self.bang)
        hai.setSizes([340, 610])
        hai.setChildrenCollapsible(False)
        p.addWidget(hai, 1)
        self.con = nhan("", "phu")
        p.addWidget(self.con)
        h = QHBoxLayout()
        self.n_bo = U.nut("Không lưu tài liệu này", self._bo)
        self.n_mo = U.nut("Mở file", lambda: self.d and U.mo(self.d["duong_dan"]), icon="ngoai")
        self.n_duyet = U.nut("Duyệt và lưu", self._duyet, chinh=True, icon="xong")
        h.addWidget(self.n_bo)
        h.addStretch()
        h.addWidget(self.n_mo)
        h.addWidget(self.n_duyet)
        p.addLayout(h)
        chia.addWidget(self.phai)
        chia.setSizes([300, 900])
        chia.setChildrenCollapsible(False)
        self.d = None
        self._trong()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.nhan_file([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def chon_file(self):
        self.nhan_file(QFileDialog.getOpenFileNames(self, "Chọn giấy tờ", "", LOC_FILE)[0])

    def nhan_file(self, ds):
        if not ds or self.dang_doc:
            return
        self.dang_doc, self.huy = True, threading.Event()
        self.n_them.setEnabled(False)
        self.thanh.setRange(0, 0)
        self.thanh.show()
        self.n_huy.show()
        self.bao.setText("Đang đọc…")

        def het(chu):
            self.dang_doc = False
            self.n_them.setEnabled(True)
            self.thanh.hide()
            self.n_huy.hide()
            self.bao.setText(chu)

        def xong(kq):
            moi = [x["ma"] for x in kq if x["trang_thai"] == "cho_duyet"]
            dong = [f"Đã đọc {len(moi)}/{len(kq)} file."] + [f"{x['ten']}: " + (x["loi"] or {"trung": f"đã có trong kho ({x['trung_voi']})", "huy": "đã dừng"}.get(x["trang_thai"], "không đọc được"))
                                                               for x in kq if x["trang_thai"] != "cho_duyet"]
            het("\n".join(dong))
            self.loai.setCurrentIndex(0)
            self.lam_moi(moi[0] if moi else None)
        chay_nen(lambda _b: api.nhan_file(ds, tien_do=self.cau.tien.emit, huy=self.huy), xong, lambda e: het(f"Có lỗi khi đọc: {e}"))

    def _tien(self, d):
        if self.dang_doc:
            self.thanh.setRange(0, 100)
            tl = d.get("ti_le") or 0
            self.thanh.setValue(int(100 * tl))
            self.bao.setText(f"File {d['thu_tu']}/{d['tong']}: {os.path.basename(str(d['tep']))}\n{d['buoc']}")

    def _dung(self):
        if self.huy:
            self.huy.set()
            self.bao.setText("Đang dừng…")

    def lam_moi(self, chon=None):
        cho = self.loai.currentData() == "cho"
        ds = api.ds_cho_duyet() if cho else api.ds_da_duyet()
        self.loai.setItemText(0, f"Chờ duyệt ({len(api.ds_cho_duyet())})")
        chon = chon or self.ma
        self.dang_ve = True
        self.ds.clear()
        for x in ds:
            i = QListWidgetItem(f"{x['ten_loai'] or 'Chưa rõ loại giấy'} · {x['ma_kh'] or 'chưa rõ khách'}\n{x['ten']}" + (f"\n{x['con_hoi']} mục cần xem lại" if cho and x["con_hoi"] else ""))
            i.setData(Qt.UserRole, x["ma"])
            i.setSizeHint(QSize(0, 66 if cho and x["con_hoi"] else 50))
            self.ds.addItem(i)
        self.dang_ve = False
        ma = [x["ma"] for x in ds]
        if ma:
            self.ds.setCurrentRow(ma.index(chon) if chon in ma else 0)
            self.mo(ma[self.ds.currentRow()])
        else:
            self._trong()

    def _trong(self):
        self.ma = self.d = None
        self.ten.setText("Chọn một tài liệu để xem" if self.ds.count() else "Chưa có tài liệu nào ở mục này")
        for x in (self.phu, self.con):
            x.setText("")
        self.bang.setRowCount(0)
        self.xem.lan += 1
        self.xem.tep = None
        self.xem._chu("")
        for b in (self.n_bo, self.n_mo, self.n_duyet):
            b.setEnabled(False)

    def mo(self, ma):
        self.ma = ma
        self._ve(api.xem(ma))
        p = self.d["duong_dan"]
        if not p.lower().endswith(GIAY_CO_THE_XEM):
            self.xem.lan += 1
            self.xem.tep = None
            self.xem._chu("Loại file này không xem trước được ở đây, bấm Mở file.")
        else:
            self.xem.hien(p, ma)

    def _ve(self, d):
        self.d, self.dang_ve = d, True
        cho = d["trang_thai"] == "cho_duyet"
        self.ten.setText(f"{d['ten_loai'] or 'Chưa rõ loại giấy'} · {d['ma_kh'] or 'chưa rõ khách'} {d['khach'] or ''}")
        self.phu.setText(f"{d['ten']} · {d['so_trang']} trang" + "".join(f"\nLưu ý: {c}" for c in d["canh_bao"]))
        t = self.bang
        t.setRowCount(0)
        cao = {}
        for m in sorted(d["muc"], key=lambda m: m["trang_thai"] != "can_hoi"):
            r = t.rowCount()
            t.insertRow(r)
            hoi = m["trang_thai"] == "can_hoi"
            a, b = U.o(m["nhan"]), U.o(m["hien"], True, mau=G.CHU_MO if m["trang_thai"] == "bo" else None, nen=G.VANG_NEN if hoi else None)
            a.setFlags(Qt.ItemIsEnabled)
            a.setToolTip(f"Trang {m['trang']}: {m['trich']}" if m["trich"] else "")
            b.setData(Qt.UserRole, m["khoa"])
            b.setToolTip(str(m["hien"] or ""))
            if not cho:
                b.setFlags(Qt.ItemIsEnabled)
            t.setItem(r, 0, a)
            t.setItem(r, 1, b)
            c = U.o({"can_hoi": m["ly_do"], "da_xac_nhan": "Bạn đã xác nhận", "da_sua": "Bạn đã sửa", "bo": "Đã bỏ"}.get(m["trang_thai"], f"Trang {m['trang']}" if m["trang"] else ""), mau=G.VANG if hoi else G.CHU_PHU)
            c.setFlags(Qt.ItemIsEnabled)
            t.setItem(r, 2, c)
            if hoi and cho:
                w = QWidget()
                l = QVBoxLayout(w)
                l.setContentsMargins(8, 6, 8, 6)
                l.setSpacing(4)
                l.addWidget(nhan(m["ly_do"] or "", "phu"))
                h = QHBoxLayout()
                h.addWidget(U.nut("Đúng", lambda k=m["khoa"], v=m["gia_tri"]: self._ghi(k, v)))
                h.addWidget(U.nut("Bỏ mục", lambda k=m["khoa"]: self._ghi(k, None)))
                h.addStretch()
                l.addLayout(h)
                c.setText("")
                t.setCellWidget(r, 2, w)
                t.verticalHeader().setSectionResizeMode(r, QHeaderView.Fixed)
                cao[r] = 88 + 20 * (len(m["ly_do"] or "") // 27)
        self.dang_ve = False

        def cao_dong():
            t.resizeRowsToContents()
            for r, h in cao.items():
                t.setRowHeight(r, max(h, t.rowHeight(r) if not t.cellWidget(r, 2) else 0))
        QTimer.singleShot(0, cao_dong)
        n = d["con_hoi"]
        self.con.setText("" if not cho else f"Còn {n} mục cần xem lại: bấm Đúng, bấm đúp để sửa, hoặc Bỏ mục." if n else "Đã đủ. Duyệt xong, thông tin này được dùng khi điền giấy cho khách; dữ liệu gốc không bị thay đổi.")
        self.n_duyet.setVisible(cho)
        self.n_duyet.setEnabled(cho and n == 0)
        self.n_mo.setEnabled(True)
        self.n_bo.setEnabled(True)
        self.n_bo.setText("Không lưu tài liệu này" if cho else "Gỡ tài liệu khỏi kho")

    def _sua(self, i):
        if not self.dang_ve and i.column() == 1:
            k, v = i.data(Qt.UserRole), i.text().strip()
            QTimer.singleShot(0, lambda: self._ghi(k, v or None))

    def _ghi(self, khoa, v):
        try:
            d = api.sua_muc(self.ma, khoa, v)
        except (ValueError, KeyError) as e:
            QMessageBox.warning(self, "Chưa ghi được", str(e))
            d = api.xem(self.ma)
        self._ve(d)

    def _duyet(self):
        r = api.duyet(self.ma)
        if not r["ok"]:
            QMessageBox.warning(self, "Chưa duyệt được", r["loi"] or "Còn mục phải xem lại.")
            return self._ve(api.xem(self.ma))
        self.bao.setText(f"Đã lưu {self.d['ten']}.")
        kh = self.d["ma_kh"] or ""
        self.ma = None
        self.lam_moi()
        self.da_duyet.emit(kh)

    def _bo(self):
        cho = self.d["trang_thai"] == "cho_duyet"
        if QMessageBox.question(self, "Xóa khỏi kho?", f"Xóa bản chép của {self.d['ten']} khỏi kho của app? File gốc của bạn vẫn còn.") != QMessageBox.Yes:
            return
        (api.tu_choi if cho else api.go_bo)(self.ma)
        self.ma = None
        self.lam_moi()


class TrangNhaDat(QWidget):
    hoi = Signal(str)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 18)
        lay.addWidget(nhan("Nhà đất", "tieu_de"))
        self.dau = nhan("", "phu")
        lay.addWidget(self.dau)
        h = QHBoxLayout()
        self.quan, self.loai, self.phap_ly = QComboBox(), QComboBox(), QComboBox()
        self.gia = QLineEdit()
        self.gia.setPlaceholderText("Giá tối đa (tỷ)")
        self.gia.setFixedWidth(130)
        self.gia.returnPressed.connect(self.tim)
        for c, r in ((self.quan, 170), (self.loai, 210), (self.phap_ly, 250)):
            c.setMinimumWidth(r)
            c.activated.connect(lambda _i: self.tim())
            h.addWidget(c)
        h.addWidget(self.gia)
        h.addWidget(U.nut("Lọc", self.tim, chinh=True))
        h.addStretch()
        lay.addLayout(h)
        chia = QSplitter(Qt.Horizontal)
        self.bang = U.bang(["Tin", "Giá", "Diện tích", "Quận", "Pháp lý"])
        self.bang.setSelectionMode(QTableWidget.SingleSelection)
        self.bang.setSelectionBehavior(QTableWidget.SelectRows)
        self.bang.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.bang.horizontalHeader().setStretchLastSection(True)
        for i, r in enumerate((250, 105, 80, 115)):
            self.bang.setColumnWidth(i, r)
        self.bang.itemSelectionChanged.connect(self._chon)
        chia.addWidget(self.bang)
        w = QFrame()
        w.setObjectName("ngan")
        v = QVBoxLayout(w)
        v.setContentsMargins(16, 14, 16, 14)
        self.ct = nhan("Chọn một tin để xem chi tiết.", chon_duoc=True)
        self.ct.setAlignment(Qt.AlignTop)
        s = QScrollArea()
        s.setWidgetResizable(True)
        s.setFrameShape(QFrame.NoFrame)
        s.setWidget(self.ct)
        s.setStyleSheet("background:transparent")
        v.addWidget(s, 1)
        self.n_hoi = U.nut("Hỏi pháp lý và giấy tờ của tin này", lambda: self.hoi.emit(f"{self.ma} pháp lý có rủi ro gì, muốn mua thì cần giấy tờ gì?"), chinh=True, icon="chat")
        self.n_hoi.setEnabled(False)
        v.addWidget(self.n_hoi)
        chia.addWidget(w)
        chia.setSizes([780, 360])
        chia.setChildrenCollapsible(False)
        lay.addWidget(chia, 1)
        self.ma, self.T = None, None

    def lam_moi(self):
        if self.T:
            return
        from du_lieu_dat import tro_ly as T
        self.T = T
        b = T.bo_loc_co_san()
        self.quan.addItem("Mọi quận", None)
        for q, n in b["quan"].items():
            self.quan.addItem(f"{q} ({n})", q)
        for c, k, ten in ((self.loai, "loai", "Mọi loại"), (self.phap_ly, "phap_ly", "Mọi tình trạng sổ")):
            c.addItem(ten, None)
            for x in b[k]:
                c.addItem(f"{x['ten']} ({x['so_tin']})", x["ma"])
        self.ngay = b["ngay_tai"]
        self.tim()

    def tim(self):
        loc = {}
        if self.quan.currentData():
            loc["quan"] = [self.quan.currentData()]
        if self.loai.currentData():
            loc["loai"] = [self.loai.currentData()]
        if self.phap_ly.currentData():
            loc["phap_ly"] = self.phap_ly.currentData()
        g = self.gia.text().strip().replace(",", ".")
        if g:
            try:
                loc["gia_den"] = round(float(g) * 1e9)
            except ValueError:
                self.dau.setText("Giá tối đa phải là số, ví dụ 7 hoặc 6,5.")
                return
        d = self.T.danh_sach(loc, 1, 100)
        n = d["tong"]
        self.dau.setText(f"{n['khop']} tin khớp, {n['co_the']} tin có thể phù hợp, {n['thieu']} tin chưa nêu đủ thông tin. Dữ liệu tải ngày {'/'.join(reversed(self.ngay.split('-')))}.")
        t = self.bang
        t.setRowCount(0)
        for x in d["dong"]:
            r = t.rowCount()
            t.insertRow(r)
            gc = {"co_the": "\n(có thể phù hợp)", "thieu": "\n(chưa nêu đủ thông tin)"}.get(x["nhom"], "")
            for i, c in enumerate((f"{x['ma_bds']} · {x['tieu_de']}{gc}", x["gia_hien"], x["dien_tich_hien"], x["quan"], x["phap_ly"] or "Không nêu")):
                t.setItem(r, i, U.o(c, i == 0, mau=G.CHU_PHU if gc else None))
            t.item(r, 0).setData(Qt.UserRole, x["ma_bds"])

    def _chon(self):
        i = self.bang.currentRow()
        if i < 0 or not self.bang.selectedItems():
            return
        self.ma = self.bang.item(i, 0).data(Qt.UserRole)
        c = self.T.chi_tiet(self.ma)
        self.ct.setText(c["chu"].replace("[B1] ", "", 1) + "\n\nNguồn: " + c["nguon"]["vi_tri"])
        self.n_hoi.setEnabled(True)
