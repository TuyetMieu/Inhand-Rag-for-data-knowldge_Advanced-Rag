import csv
import datetime
import os
import shutil
import sys
import tempfile

import docx
import pythoncom
import win32com.client

LP = "\\\\?\\"
LOGP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "nhat_ky_chuyen_doc.csv")
WD_FORMAT_DOCX = 16


def text_of(path):
    d = docx.Document(path)
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for r in t.rows:
            parts.append("|".join(c.text for c in r.cells))
    return "\n".join(parts).strip()


def word_pids():
    import subprocess
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq WINWORD.EXE", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    return {int(l.split('","')[1]) for l in out.splitlines() if l.startswith('"WINWORD')}


def convert_one(tin, out):
    pythoncom.CoInitialize()
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    word.AutomationSecurity = 3
    try:
        d = word.Documents.Open(tin, ReadOnly=True, AddToRecentFiles=False, ConfirmConversions=False,
                                NoEncodingDialog=True, Visible=False)
        d.SaveAs2(out, FileFormat=WD_FORMAT_DOCX)
        d.Close(False)
    finally:
        word.Quit()


def run_isolated(tin, out, timeout=30):
    import subprocess
    before = word_pids()
    pr = subprocess.Popen([sys.executable, "-m", "tools.convert_doc", "--one", tin, out],
                          cwd=os.path.join(os.path.dirname(__file__), ".."))
    try:
        pr.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        pr.kill()
        for pid in word_pids() - before:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
        raise TimeoutError(f"Word không phản hồi sau {timeout}s (có thể bật hộp thoại)")
    if pr.returncode != 0 or not os.path.exists(out):
        raise RuntimeError(f"Word lỗi, mã {pr.returncode}")


def main(root, dry=False):
    root = os.path.abspath(root)
    todo = []
    for dp, dn, fn in os.walk(LP + root):
        for f in fn:
            if f.lower().endswith(".doc"):
                todo.append(os.path.join(dp, f))
    print(len(todo), "file .doc")
    if dry:
        return
    tmp = tempfile.mkdtemp(prefix="cv_", dir=os.environ.get("CV_TMP"))
    log, now = [], datetime.datetime.now().isoformat(timespec="seconds")
    try:
        for i, src in enumerate(todo):
            rel = src[len(LP + root) + 1:]
            target = src[:-4] + ".docx"
            out = os.path.join(tmp, f"{i}.docx")
            try:
                if open(src, "rb").read(2) == b"PK":
                    shutil.copyfile(src, out)
                    how = "đổi đuôi (file vốn là docx)"
                else:
                    tin = os.path.join(tmp, f"{i}.doc")
                    shutil.copyfile(src, tin)
                    run_isolated(tin, out)
                    how = "chuyển bằng Word"
                new_text = text_of(out)
                if os.path.exists(target):
                    if text_of(target) == new_text:
                        os.remove(src)
                        log.append([now, rel, "", "đã có .docx cùng nội dung chữ -> chỉ xóa .doc"])
                        continue
                    target = src[:-4] + " (bản .doc).docx"
                    how += "; đã có .docx khác nội dung -> lưu tên mới"
                shutil.copyfile(out, target)
                os.remove(src)
                log.append([now, rel, target[len(LP + root) + 1:], f"{how}; {len(new_text)} ký tự"])
            except Exception as e:
                log.append([now, rel, "", f"LỖI: {e}"])
            with open(LOGP, "a", newline="", encoding="utf-8-sig") as fh:
                csv.writer(fh).writerow(log[-1])
            print(f"{i + 1}/{len(todo)} {log[-1][3][:70]} | {rel[-60:]}", flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("lỗi:", sum(1 for r in log if r[3].startswith("LỖI")))


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        convert_one(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1], "--dry" in sys.argv)
