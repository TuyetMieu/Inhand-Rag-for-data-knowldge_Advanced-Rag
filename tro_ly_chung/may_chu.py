import json
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tro_ly_chung import chia_cau
from tro_ly_chung.dieu_phoi import THU_TU, DieuPhoi
from tro_ly_chung.goi_api import chat

CONG, DAI = 8765, 64 * 1024


class SaiYeuCau(Exception):
    def __init__(self, ma, loi):
        super().__init__(loi)
        self.ma = ma


def doc_yeu_cau(d):
    if not isinstance(d, dict) or not isinstance(d.get("tin"), str) or not d["tin"].strip():
        raise SaiYeuCau(400, "Thiếu \"tin\": câu của người dùng")
    if len(d["tin"]) > 4000:
        raise SaiYeuCau(400, "\"tin\" dài quá 4000 ký tự")
    if d.get("truoc") not in (None, *THU_TU):
        raise SaiYeuCau(400, f"\"truoc\" phải là một trong {', '.join(THU_TU)}")
    ht = d.get("hoi_truoc") or []
    if not isinstance(ht, list) or len(ht) > 2 or not all(isinstance(x, str) for x in ht):
        raise SaiYeuCau(400, "\"hoi_truoc\" là danh sách tối đa 2 câu")
    if d.get("phien") is not None and (not isinstance(d["phien"], str) or not 0 < len(d["phien"]) <= 64):
        raise SaiYeuCau(400, "\"phien\" là chuỗi tối đa 64 ký tự")
    return {"tin": d["tin"].strip(), "truoc": d.get("truoc"), "hoi_truoc": ht, "phien": d.get("phien")}


def may_chu(cong=CONG, dp=None, goi=None, hom_nay=None):
    goi = goi or (dp.goi if dp else chat)
    dp, khoa = dp or DieuPhoi(goi=goi), {}
    khoa_chung = threading.Lock()

    class XuLy(BaseHTTPRequestHandler):
        timeout = 30

        def log_message(self, *_):
            pass

        def _tra(self, ma, d):
            b = json.dumps(d, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(ma)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(b)

        def _cua(self):
            ten = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if ten not in ("127.0.0.1", "localhost") or self.headers.get("Origin"):
                raise SaiYeuCau(403, "Chỉ nhận lệnh gọi từ chương trình trên máy này")

        def _lam(self, f):
            self.da_doc = False
            try:
                self._cua()
                self._tra(200, f())
            except SaiYeuCau as e:
                self.close_connection = True
                self._doc_bo()
                self._tra(e.ma, {"loi": str(e)})
            except Exception as e:
                self._tra(500, {"loi": f"{type(e).__name__}: {e}"})

        def _doc_bo(self):
            n = self.headers.get("Content-Length") or ""
            if not self.da_doc and n.isdigit() and int(n) <= DAI:
                self.connection.settimeout(2)
                try:
                    self.rfile.read(int(n))
                except OSError:
                    pass

        def _than(self):
            if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
                raise SaiYeuCau(415, "Content-Type phải là application/json")
            n = self.headers.get("Content-Length") or ""
            if not n.isdigit():
                raise SaiYeuCau(400, "Thiếu Content-Length")
            if int(n) > DAI:
                raise SaiYeuCau(413, "Yêu cầu quá lớn")
            self.da_doc = True
            try:
                return doc_yeu_cau(json.loads(self.rfile.read(int(n)).decode("utf-8")))
            except ValueError as e:
                raise SaiYeuCau(400, "Nội dung không phải JSON UTF-8") from e

        def do_GET(self):
            def f():
                if self.path != "/suc_khoe":
                    raise SaiYeuCau(404, "Không có đường dẫn này")
                return {"ok": True}
            self._lam(f)

        def do_POST(self):
            def f():
                if self.path not in ("/chia", "/hoi"):
                    raise SaiYeuCau(404, "Không có đường dẫn này")
                y = self._than()
                if self.path == "/chia":
                    return chia_cau.chia(y["tin"], y["truoc"], y["hoi_truoc"], goi)
                ph = "api_" + (y["phien"] or uuid.uuid4().hex[:12]).removeprefix("api_")
                with khoa_chung:
                    k = khoa.setdefault(ph, threading.Lock())
                with k:
                    r = dp.gui(y["tin"], ph, hom_nay=hom_nay and hom_nay())
                return {"tra_loi": r["tra_loi"], "phien": ph, "chia": r.get("chia") or [], "buoc": r["buoc"],
                        "phan": [{c: p[c] for c in ("tro_ly", "trang_thai", "tra_loi", "nguon", "canh_bao", "tep")} for p in r["phan"]]}
            self._lam(f)

    class May(ThreadingHTTPServer):
        daemon_threads, allow_reuse_address = True, False
    return May(("127.0.0.1", cong), XuLy)


def chay_nen(dp=None, cong=CONG, **k):
    try:
        m = may_chu(cong, dp, **k)
    except OSError:
        return None
    threading.Thread(target=m.serve_forever, daemon=True).start()
    return m


if __name__ == "__main__":
    from dien_ho_so import cau_hinh
    c = int(sys.argv[1]) if len(sys.argv) > 1 else CONG
    print(f"Đang nghe http://127.0.0.1:{c} (Ctrl+C để dừng)")
    may_chu(c, hom_nay=cau_hinh.hom_nay).serve_forever()
