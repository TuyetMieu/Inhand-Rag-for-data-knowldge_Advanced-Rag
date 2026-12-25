import io
import json
import os
import tempfile
import threading
import time
import urllib.error
from pathlib import Path

from tro_ly_chung import goi_api as A
from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.hop_dong import ket_qua

hong, GOI, LUAT = [], [], {}
TAM = Path(tempfile.mkdtemp())
A.TRANG_THAI, A.ENV = TAM / "tt.json", TAM / ".env"
for k in [k for k in os.environ if "_API_KEY" in k]:
    del os.environ[k]
A.ENV.write_text("".join(f"{n}_API_KEY{h}={n[0]}{h or '0'}-gia\n" for n, ds in {"OPENROUTER": ("_1", "_2", "_3"), "NVIDIA": ("_1", "_2"), "GROQ": ("",)}.items() for h in ds), encoding="utf-8")


def ok(ten, dk):
    print("đạt " if dk else "HỎNG", ten)
    if not dk:
        hong.append(ten)


def mang(yc, timeout=None):
    khoa, ma = yc.headers["Authorization"][7:], json.loads(yc.data)["model"]
    GOI.append((khoa, ma))
    x = LUAT.get(khoa) or LUAT.get(ma)
    if x == "treo":
        raise TimeoutError("The read operation timed out")
    if x:
        chu = {"429ngay": "Rate limit exceeded: free-models-per-day", "429phut": "per-minute", "401": "Unauthorized"}[x]
        raise urllib.error.HTTPError(yc.full_url, int(x[:3]), "", {}, io.BytesIO(chu.encode()))
    return io.BytesIO(json.dumps({"choices": [{"message": {"content": '{"a": 1}'}}], "usage": {}}).encode())


A.urllib.request.urlopen = mang
A.time.sleep, ngu = lambda s: None, time.sleep


def goi(t, **k):
    GOI.clear()
    try:
        return A.chat(t, [{"role": "user", "content": "x"}], json_out=True, **k)
    except A.LoiModel as e:
        return e


def moi(**k):
    LUAT.clear(); LUAT.update(k); A._HONG.clear(); A._NGHI.clear(); A.TRANG_THAI.unlink(missing_ok=True)


NEMO, GROQ = (A.mo_hinh(x)["model"] for x in ("nemotron", "groq_qwen"))
moi()
ok("Luật và Nhà đất dùng Nemotron, Hồ sơ Qwen Groq", [goi(t) and GOI[-1][1] for t in ("luat", "dat", "ho_so")] == [NEMO, NEMO, GROQ])
goi("dat"); a = GOI[0][0]; goi("luat")
ok("Luật và Nhà đất cùng model thì bắt đầu ở hai khóa khác nhau", a == "O_1-gia" and GOI[0][0] == "O_2-gia")
moi(**{"O_1-gia": "429ngay"})
r = goi("dat")
ok("khóa hết lượt ngày: sang khóa kế, vẫn model đó", [x[0] for x in GOI] == ["O_1-gia", "O_2-gia"] and "Nemotron" in r["model"] and r["thay"] is None)
goi("dat")
ok("  lần sau bỏ qua khóa đã hết, không gửi thừa", [x[0] for x in GOI] == ["O_2-gia"])
ok("  file ghi nhớ chỉ có tên khóa", "gia" not in A.TRANG_THAI.read_text() and "OPENROUTER_API_KEY_1" in A.TRANG_THAI.read_text())
A.TRANG_THAI.write_text(json.dumps({"OPENROUTER_API_KEY_1": time.time() - 1}))
goi("dat")
ok("  tới giờ có lại lượt thì dùng lại khóa đầu", GOI[0][0] == "O_1-gia")
moi(**{"O_1-gia": "429ngay", "O_2-gia": "429ngay", "O_3-gia": "429ngay"})
r = goi("dat")
ok("cả ba khóa hết: Nhà đất sang model dự phòng và ghi lý do", "Qwen4" in r["model"] and "cả 3 khóa" in r["thay"])
r = goi("dat", model="nemotron")
ok("  chỉ định đúng model (khi đo) thì không tự đổi", isinstance(r, A.HetMienPhi) and not GOI)
moi(**{"N_2-gia": "401"})
r = goi("dieu_phoi")
ok("khóa bị từ chối: bỏ qua, dùng khóa kế", [x[0] for x in GOI] == ["N_2-gia", "N_1-gia"] and "Qwen4" in r["model"] and A.khoa_hong() == ["NVIDIA_API_KEY_2"])
moi(**{"N_2-gia": "429phut"})
ok("quá nhanh ở một khóa: dùng khóa kế ngay, không chờ", "Qwen4" in goi("dieu_phoi")["model"] and len(GOI) == 2)
moi(**{NEMO: "treo"})
r = goi("luat")
ok("Nemotron treo: Luật sang model dự phòng đầu tiên là Kimi", "Kimi" in r["model"] and "không phản hồi" in r["thay"])
goi("luat")
ok("  câu sau không chờ Nemotron nữa", NEMO not in [x[1] for x in GOI])
LUAT.clear(); A._NGHI["nemotron"] = time.time() - 1
goi("luat"); ngu(0.3)
ok("  hết giờ nghỉ: thử nền, có lại thì quay về Nemotron", "Nemotron" in goi("luat")["model"])
moi(**{x: "429ngay" for x in ("O_1-gia", "O_2-gia", "O_3-gia", "N_1-gia", "N_2-gia", "G0-gia")})
ok("mọi nơi đều hết: báo hết miễn phí", isinstance(goi("ho_so"), A.HetMienPhi))

moc, khoa = {}, threading.Lock()


def tl(t, bds=()):
    def f(yc, goi):
        a = time.time(); goi(t, []); ngu(0.3)
        with khoa:
            moc[t] = (a, time.time(), [b["ma_bds"] for b in yc["phieu"].get("bds") or []])
        return ket_qua(t, t, phieu={"bds": list(bds)} if bds else {})
    return f


def chia(**cau):
    def m(t, *_a, **_k):
        return {"json": {"viec": [{"tro_ly": k, "cau": v} for k, v in cau.items()]}} if t == "dieu_phoi" else {"model": "m " + t, "thay": None}
    return m


def chay(tin, **cau):
    moc.clear()
    return DieuPhoi({"dat": tl("dat", [{"ma_bds": "HN-051"}]), "luat": tl("luat"), "ho_so": tl("ho_so")}, chia(**cau), soi=False).gui(tin, "s", "2026-12-24")


cung = lambda a, b: moc[a][0] < moc[b][1] and moc[b][0] < moc[a][1]
r = chay("tìm nhà dưới 3 tỷ, thuế trước bạ bao nhiêu, KH022 cần giấy tờ gì", dat="tìm nhà dưới 3 tỷ", luat="thuế trước bạ bao nhiêu", ho_so="KH022 cần giấy tờ gì")
ok("ba việc độc lập: cả ba chạy cùng lúc", len(moc) == 3 and cung("dat", "luat") and cung("dat", "ho_so") and cung("luat", "ho_so"))
ok("  ghi đúng model của từng phần", [p["them"]["model_dung"] for p in r["phan"]] == [[(f"m {p['tro_ly']}", None)] for p in r["phan"]])
chay("tìm nhà dưới 3 tỷ, căn đó pháp lý ổn không, cần giấy tờ gì để mua", dat="tìm nhà dưới 3 tỷ", luat="căn đó pháp lý ổn không", ho_so="cần giấy tờ gì để mua")
ok("việc cần căn vừa tìm: chờ Đất, nhận đúng căn, rồi Luật và Hồ sơ chạy cùng lúc", moc["luat"][0] >= moc["dat"][1] and moc["luat"][2] == moc["ho_so"][2] == ["HN-051"] and cung("luat", "ho_so"))
chay("HN-051 pháp lý có ổn không, muốn mua thì cần giấy tờ gì?", luat="HN-051 pháp lý có ổn không", ho_so="muốn mua thì cần giấy tờ gì")
ok("nêu thẳng mã căn: tự lấy tin rao trước cho Luật và Hồ sơ", set(moc) == {"dat", "luat", "ho_so"} and moc["luat"][2] == moc["ho_so"][2] == ["HN-051"])
raise SystemExit(bool(hong))
