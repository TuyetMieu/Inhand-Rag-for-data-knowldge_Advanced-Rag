"""Cửa sổ desktop của InHand RAG: 3 tab Chat, Hồ sơ khách hàng, OCR ảnh.

Giao diện là trang HTML trong QWebEngineView (Chromium nhúng của Qt), nói chuyện với Python qua QWebChannel
ngay trong tiến trình: không máy chủ web, không mở cổng mạng nào.

Chạy (từ gốc repo):
    .venv\\Scripts\\python -m inhand_rag.app        hoặc nhấp đúp run_app.bat
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import sys
import threading
import traceback
import uuid
from pathlib import Path


class _Tee:
    """Ghi mọi thứ in ra (kể cả lỗi) vào data/app/app.log; chạy bằng pythonw không có cửa sổ lệnh vẫn xem lại được."""

    def __init__(self, f, other):
        self.f, self.other = f, other

    def write(self, s):
        self.f.write(s)
        self.f.flush()
        if self.other is not None:
            self.other.write(s)
        return len(s)

    def flush(self):
        self.f.flush()
        if self.other is not None:
            self.other.flush()


LOG = Path(__file__).resolve().parents[3] / "data" / "app" / "app.log"
LOG.parent.mkdir(parents=True, exist_ok=True)
_log = LOG.open("w", encoding="utf-8")
sys.stdout = _Tee(_log, sys.stdout)
sys.stderr = _Tee(_log, sys.stderr)

# Tắt mọi kết nối mạng của Chromium nhúng (kiểm tra cập nhật, gợi ý chính tả...) và không bật cổng gỡ lỗi.
os.environ.pop("QTWEBENGINE_REMOTE_DEBUGGING", None)
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS",
                      "--disable-background-networking --disable-component-update --disable-domain-reliability "
                      "--disable-sync --no-pings --disable-features=SpellcheckService,AutofillServerCommunication")

from PySide6.QtCore import QObject, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWebChannel import QWebChannel  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings  # noqa: E402
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow  # noqa: E402

from inhand_rag.app import backend as B  # noqa: E402

UI_DIR = Path(__file__).resolve().parent / "ui"
UPLOAD_DIR = B.ROOT / "data" / "app" / "ocr_in"
IMAGE_TYPES = "Ảnh hoặc PDF (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.pdf)"


def _json(x) -> str:
    return json.dumps(x, ensure_ascii=False, default=str)


class Bridge(QObject):
    """Các hàm JS gọi được (window.api.*). Việc lâu chạy ở luồng nền và trả kết quả bằng signal."""

    event = Signal(str)  # {"req": id, "type": "step"|"token"|"done"|"error", ...}

    def __init__(self, window: QMainWindow) -> None:
        super().__init__()
        self.window = window

    def _emit(self, **kw) -> None:
        self.event.emit(_json(kw))

    def _background(self, req: str, fn) -> None:
        def run():
            try:
                self._emit(req=req, type="done", data=fn())
            except Exception as e:
                traceback.print_exc()
                self._emit(req=req, type="error", message="%s: %s" % (type(e).__name__, e))
        threading.Thread(target=run, daemon=True).start()

    # Trạng thái nạp model
    @Slot(result=str)
    def status(self) -> str:
        L = B.LOADER
        return _json({"state": L.state, "detail": L.detail, "error": L.error})

    # Khách hàng / hồ sơ
    @Slot(result=str)
    def customers(self) -> str:
        return _json(B.customers())

    @Slot(str, result=str)
    def customer(self, ma: str) -> str:
        return _json(B.customer(ma))

    @Slot(str, result=str)
    def docText(self, doc_id: str) -> str:
        return _json(B.doc_text(doc_id))

    # Chat
    @Slot(result=str)
    def sessions(self) -> str:
        return _json(B.sessions())

    @Slot(str, result=str)
    def newSession(self, ma: str) -> str:
        return B.new_session(ma)

    @Slot(str, result=str)
    def messages(self, sid: str) -> str:
        return _json(B.messages(sid))

    @Slot(str)
    def deleteSession(self, sid: str) -> None:
        B.delete_session(sid)

    @Slot(str, str, str, result=str)
    def ask(self, sid: str, ma: str, question: str) -> str:
        req = uuid.uuid4().hex[:8]
        history = [{"role": m["role"], "content": m["content"]} for m in B.messages(sid)][-6:]
        B.save_message(sid, ma, "user", question)

        def work():
            out = B.ask(question, ma, history,
                        on_step=lambda s: self._emit(req=req, type="step", text=s),
                        on_token=lambda t: self._emit(req=req, type="token", text=t))
            B.save_message(sid, ma, "assistant", out["answer"],
                           {k: out[k] for k in ("citations", "giay", "timing", "ma_ho_so", "nguon")})
            return out

        self._background(req, work)
        return req

    # OCR
    @Slot(result=str)
    def pickImage(self) -> str:
        path, _ = QFileDialog.getOpenFileName(self.window, "Chọn ảnh hồ sơ", str(Path.home()), IMAGE_TYPES)
        return _json(self._preview(path) if path else {})

    @Slot(str, str, result=str)
    def saveDropped(self, name: str, data_url: str) -> str:
        """Ảnh kéo thả từ Explorer: trang chỉ có nội dung (data URL), lưu ra file để OCR."""
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        raw = base64.b64decode(data_url.split(",", 1)[1])
        path = UPLOAD_DIR / ("%s_%s" % (uuid.uuid4().hex[:6], Path(name).name))
        path.write_bytes(raw)
        return _json(self._preview(str(path), data_url))

    def _preview(self, path: str, data_url: str | None = None) -> dict:
        p = Path(path)
        if data_url is None and p.suffix.lower() != ".pdf":
            mime = mimetypes.guess_type(p.name)[0] or "image/png"
            data_url = "data:%s;base64,%s" % (mime, base64.b64encode(p.read_bytes()).decode())
        return {"path": str(p), "name": p.name, "preview": data_url if p.suffix.lower() != ".pdf" else None}

    @Slot(str, result=str)
    def ocr(self, path: str) -> str:
        req = uuid.uuid4().hex[:8]
        self._background(req, lambda: B.ocr(path, on_step=lambda s: self._emit(req=req, type="step", text=s)))
        return req

    @Slot(str, str, str, result=str)
    def addDocument(self, ma: str, title: str, text: str) -> str:
        req = uuid.uuid4().hex[:8]
        self._background(req, lambda: B.add_document(ma, title, text))
        return req


class Page(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, message, line, source):  # in lỗi JS ra console để gỡ lỗi
        print("[js] %s (%s:%s)" % (message, Path(source).name, line))

    def acceptNavigationRequest(self, url, nav_type, is_main_frame):
        # Chỉ cho mở trang giao diện cục bộ, chặn mọi điều hướng ra ngoài.
        return url.scheme() in ("file", "qrc", "data", "about")


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("InHand RAG")
    win = QMainWindow()
    win.setWindowTitle("InHand RAG – Trợ lý hồ sơ bất động sản")
    icon = UI_DIR / "icon.svg"
    if icon.exists():
        win.setWindowIcon(QIcon(str(icon)))
    win.resize(1360, 860)

    profile = QWebEngineProfile("inhand", app)
    profile.setPersistentStoragePath(str(B.ROOT / "data" / "app" / "webengine"))
    profile.setCachePath(str(B.ROOT / "data" / "app" / "webengine_cache"))
    profile.setSpellCheckEnabled(False)
    page = Page(profile, win)
    s = page.settings()
    s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
    s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)

    view = QWebEngineView(win)
    view.setPage(page)
    bridge = Bridge(win)
    channel = QWebChannel(page)
    channel.registerObject("api", bridge)
    page.setWebChannel(channel)
    view.setUrl(QUrl.fromLocalFile(str(UI_DIR / "index.html")))
    win.setCentralWidget(view)
    win.show()

    B.LOADER.start()  # nạp Granite + embedding ở luồng nền, giao diện hiện màn hình chờ
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
