import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

GOC = Path(__file__).resolve().parent.parent
MO_HINH = GOC / "so_sanh_model" / "mo_hinh.json"
ENV = GOC / "bds_rag" / ".env"
NOI = {"openrouter.ai": "OpenRouter", "api.groq.com": "Groq", "integrate.api.nvidia.com": "NVIDIA"}
TRANG_THAI = GOC / "so_sanh_model" / "khoa_het_luot.json"
PHAN_CONG = {"luat": ["nemotron", "kimi", "qwen4"], "dat": ["nemotron", "qwen4", "groq_qwen"], "ho_so": ["groq_qwen", "qwen4", "nemotron"],
             "dieu_phoi": ["qwen4", "groq_qwen", "nemotron"]}
BAT_DAU = {"dat": 0, "luat": 1, "ho_so": 1, "dieu_phoi": 1}
NGHI = 600
_HONG, _NGHI, _GHI = set(), {}, threading.Lock()
MAC_DINH = "nemotron"


class LoiModel(Exception):
    pass


class HetMienPhi(LoiModel):
    def __init__(self, loai, chu, den=None):
        super().__init__(chu)
        self.loai, self.den = loai, den


def noi_chay(m):
    return NOI.get(urlparse(m["url"]).hostname, "nơi không được phép")


def co_lai(chu):
    m, nay = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)s)?", chu), time.time()
    if m and any(m.groups()):
        return nay + max(60, int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + float(m[3] or 0))
    m = re.search(r'X-RateLimit-Reset"?\s*:\s*"?(\d{13})', chu)
    den = int(m[1]) / 1000 if m else 0
    return den if nay < den < nay + 2 * 86400 else (nay // 86400 + 1) * 86400


def mo_hinh(ten=None):
    ds = json.loads(MO_HINH.read_text(encoding="utf-8"))
    ten = ten or os.getenv("DIEN_HO_SO_MODEL") or MAC_DINH
    if ten not in ds:
        raise LoiModel(f"Không có model {ten!r}. Chọn: {', '.join(ds)}")
    return ds[ten]


def ten_khoa(m, tro_ly="ho_so"):
    return next(iter(ds_khoa(m, tro_ly)), m["khoa"])


def lay_khoa(ten):
    from dotenv import dotenv_values
    k = (os.getenv(ten) or dotenv_values(ENV).get(ten) or "").strip()
    if not k:
        raise LoiModel(f"Chưa có {ten} trong bds_rag/.env")
    return k


def kiem_mien_phi(m):
    if noi_chay(m) not in NOI.values() or not m["url"].startswith("https://"):
        raise HetMienPhi("model", f"{m['ten']}: chỉ được gọi NVIDIA, Groq hoặc OpenRouter")
    if noi_chay(m) == "OpenRouter" and not m["model"].endswith(":free"):
        raise HetMienPhi("model", f"{m['ten']} không phải bản miễn phí trên OpenRouter nên không gọi, tránh mất tiền")


def doc_json(s):
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", (s or "").strip())
    try:
        d = json.loads(s)
    except json.JSONDecodeError:
        return None
    return d if isinstance(d, dict) else None


def ds_khoa(m, tro_ly="ho_so"):
    from dotenv import dotenv_values
    dau = noi_chay(m).upper() + "_API_KEY"
    co = sorted(k for k, v in {**dotenv_values(ENV), **os.environ}.items() if re.fullmatch(dau + r"(?:_\d+)?", k) and (v or "").strip())
    i = BAT_DAU.get(tro_ly, 0) % len(co) if co else 0
    return co[i:] + co[:i]


def _trang_thai(moi=None):
    with _GHI:
        try:
            d = json.loads(TRANG_THAI.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        if moi:
            d = {k: v for k, v in {**d, **moi}.items() if v > time.time()}
            TRANG_THAI.write_text(json.dumps(d), encoding="utf-8")
        return d


def _ma_luot(m, tk):
    return tk if noi_chay(m) == "OpenRouter" else f"{tk}|{m['model']}"


def chuoi(tro_ly, chinh=None):
    ds = json.loads(MO_HINH.read_text(encoding="utf-8"))
    return [x for x in dict.fromkeys([chinh or PHAN_CONG[tro_ly][0], *PHAN_CONG[tro_ly]]) if x in ds]


def nghi(ten):
    den = _NGHI.get(ten)
    if den and time.time() > den:
        _NGHI[ten] = time.time() + NGHI
        threading.Thread(target=thu_lai, args=(ten,), daemon=True).start()
    return bool(den)


def thu_lai(ten):
    _NGHI[ten] = time.time() + NGHI
    try:
        chat("dieu_phoi", [{"role": "user", "content": "Trả lời đúng một chữ: có"}], ten, max_tokens=5, so_lan=1)
        _NGHI.pop(ten, None)
        return True
    except LoiModel:
        _NGHI[ten] = time.time() + NGHI
        return False


def chat(tro_ly, messages, model=None, json_out=False, max_tokens=1024, timeout=90, so_lan=3, chinh=None, chan=None, ghi=None):
    if model:
        return _goi(tro_ly, model, messages, json_out, max_tokens, timeout, so_lan)
    ds, loi = chuoi(tro_ly, chinh), []
    for i, ten in enumerate(ds):
        e = chan(ten) if chan else None
        if not e and nghi(ten):
            e = LoiModel(f"{mo_hinh(ten)['ten'].split(' (')[0]} đang không phản hồi")
        if not e:
            try:
                r = _goi(tro_ly, ten, messages, json_out, max_tokens, timeout, so_lan if i == len(ds) - 1 else 1)
                if not json_out or r["json"] is not None or i == len(ds) - 1:
                    return {**r, "thay": str(loi[0]) if loi else None}
                e = LoiModel(f"{r['model'].split(' (')[0]} trả lời không đúng dạng")
            except HetMienPhi as x:
                e = x
                if ghi:
                    ghi(ten, x)
            except LoiModel as x:
                e = x
        loi.append(e)
    raise next((e for e in loi if not isinstance(e, HetMienPhi)), loi[0])


def _goi(tro_ly, ten, messages, json_out, max_tokens, timeout, so_lan):
    m = mo_hinh(ten)
    kiem_mien_phi(m)
    noi, body = noi_chay(m), {"model": m["model"], "temperature": 0, "max_tokens": max_tokens, "messages": messages,
                              **({"response_format": {"type": "json_object"}} if json_out else {}), **m["them"]}
    ds = ds_khoa(m, tro_ly)
    if not ds:
        raise LoiModel(f"Chưa có khóa {noi} trong bds_rag/.env")
    for lan in range(so_lan):
        ban, hong, het, cho = 0, [], [], 0
        for tk in ds:
            khoa, den = lay_khoa(tk), _trang_thai().get(_ma_luot(m, tk), 0)
            if den > time.time():
                het.append(den)
                continue
            if khoa in _HONG:
                hong.append(tk)
                continue
            t0 = time.time()
            try:
                dau = {"Content-Type": "application/json", "User-Agent": "tro-ly-bds/1.0", "Authorization": f"Bearer {khoa}"}
                with urllib.request.urlopen(urllib.request.Request(m["url"] + "/chat/completions", json.dumps(body).encode(), dau), timeout=min(timeout, m.get("cho", timeout))) as r:
                    d = json.loads(r.read())
                if "error" in d:
                    raise LoiModel(str(d["error"])[:300])
                chu, u = d["choices"][0]["message"].get("content") or "", d.get("usage") or {}
                return {"chu": chu, "json": doc_json(chu) if json_out else None, "giay": round(time.time() - t0, 2),
                        "vao": u.get("prompt_tokens"), "ra": u.get("completion_tokens"), "model": m["ten"]}
            except urllib.error.HTTPError as e:
                nd = e.read().decode("utf-8", "replace")
                if e.code == 429 and re.search(r"per[- ]day", nd):
                    het.append(co_lai(nd))
                    _trang_thai({_ma_luot(m, tk): het[-1]})
                elif e.code == 401 or (e.code == 403 and noi == "NVIDIA"):
                    _HONG.add(khoa)
                    hong.append(tk)
                elif e.code in (402, 404):
                    raise HetMienPhi("model", f"{m['ten']} không còn dùng miễn phí được trên {noi} (mã {e.code})") from None
                elif e.code in (429, 502, 503, 504):
                    ban += 1
                    try:
                        cho = max(cho, float(e.headers.get("Retry-After") or 0))
                    except ValueError:
                        pass
                else:
                    raise LoiModel(f"HTTP {e.code}: {nd[:300]}") from None
            except (urllib.error.URLError, OSError) as e:
                if "timed out" in str(e):
                    _NGHI[ten] = time.time() + NGHI
                    raise LoiModel(f"{m['ten'].split(' (')[0]} không phản hồi") from None
                raise LoiModel(f"Không kết nối được {m['ten']} ({noi}): {e}") from None
            except (KeyError, IndexError, TypeError, ValueError) as e:
                raise LoiModel(f"{noi} trả dữ liệu không đúng dạng: {type(e).__name__}") from None
        if not ban:
            if het:
                raise HetMienPhi("luot", f"Hết lượt miễn phí hôm nay của {noi}" + (f" ở cả {len(het)} khóa" if len(het) > 1 else ""), min(het))
            raise LoiModel(f"{noi}: khóa {', '.join(hong)} không được chấp nhận hoặc đã hết hạn (bds_rag/.env)")
        if lan < so_lan - 1:
            time.sleep(min(cho or 10 * (lan + 1), 30))
    raise LoiModel(f"{noi} đang quá tải hoặc gửi quá nhanh; chờ khoảng một phút rồi gửi lại")


def khoa_hong():
    from dotenv import dotenv_values
    return [k for k, v in dotenv_values(ENV).items() if (v or "").strip() in _HONG]
