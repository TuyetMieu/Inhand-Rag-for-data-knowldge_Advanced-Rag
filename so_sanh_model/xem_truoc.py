import subprocess
import sys
import threading
from pathlib import Path

GOC = Path(__file__).resolve().parent
KHOA = threading.Lock()


def _word_pids():
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq WINWORD.EXE", "/FO", "CSV", "/NH"], capture_output=True, creationflags=0x08000000).stdout.decode("ascii", "ignore")
    return {int(x.split('","')[1]) for x in r.splitlines() if x.startswith('"WINWORD')}


def doi_pdf(tep, cho=60, con_can=lambda: True):
    with KHOA:
        can = [Path(t) for t in tep if not Path(t).with_suffix(".pdf").exists()]
        if can and con_can():
            truoc = _word_pids()
            p = subprocess.Popen([sys.executable.replace("pythonw.exe", "python.exe"), "-X", "utf8", "-m", "so_sanh_model.xem_truoc", *map(str, can)], cwd=GOC.parent,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=0x08000000)
            try:
                ra = p.communicate(timeout=cho)[0].decode("utf-8", "replace")
            except subprocess.TimeoutExpired:
                p.kill()
                ra = f"Word không phản hồi sau {cho} giây"
            if p.returncode != 0:
                for f in can:
                    f.with_suffix(".pdf").unlink(missing_ok=True)
                for pid in _an(_word_pids() - truoc):
                    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=0x08000000)
                raise RuntimeError(ra.strip().splitlines()[-1] if ra.strip() else "Word lỗi")
    return [Path(t).with_suffix(".pdf") for t in tep]


def _an(pids):
    import ctypes
    co = set()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def xem(h, _):
        if ctypes.windll.user32.IsWindowVisible(ctypes.c_void_p(h)):
            n = ctypes.c_ulong()
            ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(n))
            co.add(n.value)
        return True
    ctypes.windll.user32.EnumWindows(xem, None)
    return pids - co


def anh_trang(pdf, phong=1.7):
    import pymupdf as fitz
    with fitz.open(pdf) as d:
        ra = []
        for t in d:
            a = t.get_pixmap(matrix=fitz.Matrix(phong, phong), alpha=False)
            ra.append((a.width, a.height, bytes(a.samples), a.stride))
        return ra


def main(tep):
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    w = win32com.client.DispatchEx("Word.Application")
    w.Visible, w.DisplayAlerts, w.AutomationSecurity = False, 0, 3
    try:
        for t in tep:
            t = Path(t).resolve()
            d = w.Documents.Open(str(t), ReadOnly=True, AddToRecentFiles=False, ConfirmConversions=False, Visible=False)
            d.SaveAs2(str(t.with_suffix(".pdf")), FileFormat=17)
            d.Close(False)
    finally:
        if w.Documents.Count:
            w.Visible = True
        else:
            w.Quit(False)


if __name__ == "__main__":
    main(sys.argv[1:])
