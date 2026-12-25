import json
import math
import re
import threading
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

THU_MUC = Path(__file__).resolve().parent
NGUON, DU_LIEU, MO_HINH = THU_MUC / "nguon", THU_MUC / "du_lieu", THU_MUC / "mo_hinh"
DAU_KHOAN = re.compile(r"^(\d+)([a-z]?)\.\s")
DAI_JINA = 600
TU = re.compile(r"[^\W_]+(?:[/.-][^\W_]+)*")


def kd(s):
    return "".join(c for c in unicodedata.normalize("NFD", unicodedata.normalize("NFC", str(s)).lower().replace("đ", "d")) if not unicodedata.combining(c))


def tach_tu(s):
    t = TU.findall(unicodedata.normalize("NFC", s).lower())
    return t + [f"{a}_{b}" for a, b in zip(t, t[1:])]


def cat_khoan(dong):
    ra, truoc = [[None, []]], 0
    for d in dong:
        m = DAU_KHOAN.match(d)
        if m and (int(m[1]) == truoc + 1 or m[2] and int(m[1]) == truoc):
            truoc = int(m[1])
            ra.append([m[1] + m[2], []])
        ra[-1][1].append(d)
    return [(k, "\n".join(x)) for k, x in ra if x]


def khoa_dieu(x):
    if x["loai"] == "phu_luc":
        return "Phụ lục, mẫu biểu" + (f": {x['de']}" if x["dieu"] else "")
    return f"Điều {x['dieu']}. {x['de']}".rstrip(". ")


def thiet_bi():
    import torch
    return "cuda" if torch.cuda.is_available() and torch.cuda.mem_get_info()[0] > 3 << 30 else "cpu"


class MaHoa:
    def __init__(self, tb=None):
        import torch
        from transformers import AutoConfig, AutoModel, AutoTokenizer
        p = str(MO_HINH / "embeddinggemma-2")
        ch = AutoConfig.from_pretrained(p, local_files_only=True)
        ch.vision_config = ch.audio_config = None
        self.tb, self.khoa = tb or "cpu", threading.Lock()
        self.tk = AutoTokenizer.from_pretrained(p, local_files_only=True)
        self.m = AutoModel.from_pretrained(p, config=ch, local_files_only=True, dtype=torch.float32).eval().to(self.tb)

    def _nhung(self, ds, lo):
        import torch
        ra, tt = np.zeros((len(ds), 768), dtype=np.float32), sorted(range(len(ds)), key=lambda i: len(ds[i]))
        with self.khoa, torch.inference_mode():
            a = 0
            while a < len(ds):
                n = max(1, min(lo, 16000 // max(1, len(ds[tt[min(a + lo, len(ds)) - 1]]))))
                i = tt[a:a + n]
                a += n
                if self.tb == "cuda" and torch.cuda.memory_reserved() > 3 << 30:
                    torch.cuda.empty_cache()
                x = self.tk([ds[j] for j in i], padding=True, truncation=True, max_length=8192, return_tensors="pt").to(self.tb)
                h = self.m(input_ids=x["input_ids"], attention_mask=x["attention_mask"]).last_hidden_state
                k = x["attention_mask"].unsqueeze(-1).to(h.dtype)
                ra[i] = torch.nn.functional.normalize((h * k).sum(1) / k.sum(1), dim=-1).float().cpu().numpy()
        return ra

    def cau(self, ds):
        return self._nhung(["task: search result | query: " + c for c in ds], 8)

    def tai_lieu(self, chu, de=None, lo=32):
        return self._nhung([f"title: {d} | text: {c}" for c, d in zip(chu, de or ["none"] * len(chu))], lo)


class Jina:
    def __init__(self, tb=None):
        import torch
        from transformers import AutoModel
        self.tb, self.khoa = tb or thiet_bi(), threading.Lock()
        self.m = AutoModel.from_pretrained(str(MO_HINH / "jina-reranker-v3.5"), trust_remote_code=True, local_files_only=True,
                                           dtype=torch.bfloat16 if self.tb == "cuda" else torch.float32).eval().to(self.tb)
        self.m._ensure_tokenizer()

    def xep(self, cau, chu):
        import torch
        ra = []
        with self.khoa:
            for a in range(0, len(chu), 10):
                ra += [(a + int(x["index"]), float(x["relevance_score"])) for x in self.m.rerank(cau, chu[a:a + 10])]
            if self.tb == "cuda":
                torch.cuda.empty_cache()
        if sorted(i for i, _ in ra) != list(range(len(chu))):
            raise ValueError("Jina trả thiếu hoặc trùng đoạn")
        return sorted(ra, key=lambda x: -x[1])


class BM25:
    def __init__(self, van, k1=1.2, b=0.75):
        from scipy.sparse import csc_matrix
        self.tu, d, c, g = {}, [], [], []
        dem = [Counter(v) for v in van]
        dai = np.array([sum(x.values()) for x in dem], dtype=float)
        for i, x in enumerate(dem):
            for t, n in x.items():
                d.append(i), c.append(self.tu.setdefault(t, len(self.tu))), g.append(n)
        d, c, g = np.array(d), np.array(c), np.array(g, dtype=float)
        df = np.bincount(c, minlength=len(self.tu))
        idf = np.log(1 + (len(van) - df + .5) / (df + .5))
        self.m = csc_matrix((idf[c] * g * (k1 + 1) / (g + k1 * (1 - b + b * dai[d] / dai.mean())), (d, c)), shape=(len(van), len(self.tu)), dtype=np.float32)

    def diem(self, tu):
        q = np.zeros(len(self.tu), dtype=np.float32)
        for t in tu:
            if t in self.tu:
                q[self.tu[t]] += 1
        return self.m @ q


class Kho:
    def __init__(self, bo="vec_goc"):
        self.doan = [json.loads(x) for x in open(DU_LIEU / "doan.jsonl", encoding="utf-8")]
        dm = json.loads((DU_LIEU / "danh_muc.json").read_text(encoding="utf-8"))
        self.vb, self.chua_co, self.sua_doi = dm["van_ban"], dm["chua_co"], dm["sua_doi"]
        self.vi_tri = {x["id"]: i for i, x in enumerate(self.doan)}
        self.theo_dieu = defaultdict(list)
        for i, x in enumerate(self.doan):
            if x["dieu"] and x["loai"] != "phu_luc":
                self.theo_dieu[x["vb"], x["dieu"].lower()].append(i)
        self.tu = np.array([x.get("tu") or self.vb[x["vb"]]["tu"] for x in self.doan])
        self.den = np.array([x.get("den") or self.vb[x["vb"]]["den"] or "9999-12-31" for x in self.doan])
        self.chu_tim = [f"{self.vb[x['vb']]['ten']} {khoa_dieu(x)}\n{x['chu']}" for x in self.doan]
        self._bm, self._bm_kd, self._mh, self._jina = None, None, None, None
        self._khoa = threading.RLock()
        self.nap_vec(bo)

    def nap_vec(self, bo):
        z = np.load(DU_LIEU / f"{bo}.npz")
        self.vec, self.tro = z["vec"], z["tro"]

    @property
    def mh(self):
        with self._khoa:
            if self._mh is None:
                self._mh = MaHoa()
            return self._mh

    @property
    def jina(self):
        with self._khoa:
            if self._jina is None:
                self._jina = Jina()
            return self._jina

    def bm(self, khong_dau=False):
        with self._khoa:
            if khong_dau:
                self._bm_kd = self._bm_kd or BM25([tach_tu(kd(c)) for c in self.chu_tim])
                return self._bm_kd
            self._bm = self._bm or BM25([tach_tu(c) for c in self.chu_tim])
            return self._bm

    def con_hieu_luc(self, ngay):
        return (self.tu <= ngay) & (ngay < self.den)

    def _hang(self, diem, loc, top):
        diem = np.where(loc, diem, -np.inf)
        top = min(top, int(loc.sum()))
        i = np.argpartition(-diem, top - 1)[:top] if top else np.array([], int)
        return [int(x) for x in i[np.argsort(-diem[i], kind="stable")]]

    def tim_tu(self, cau, loc, top=30):
        khong_dau = cau == kd(cau) and len(cau.split()) > 2
        d = self.bm(khong_dau).diem(tach_tu(cau))
        return [i for i in self._hang(d, loc, top) if d[i] > 0]

    def diem_nghia(self, q):
        d = np.full(len(self.doan), -1, dtype=np.float32)
        np.maximum.at(d, self.tro, self.vec @ q)
        return d

    def tim(self, cau, loc, bm=True, nghia=True, jina=True, top=5, so_ung_vien=20, vec=None):
        diem = defaultdict(float)
        hang = [self.tim_tu(cau, loc)] if bm else []
        if nghia:
            hang.append(self._hang(self.diem_nghia(self.mh.cau([cau])[0] if vec is None else vec), loc, 30))
        for ds in hang:
            for h, i in enumerate(ds, 1):
                diem[i] += 1 / (60 + h)
        ra = sorted(diem, key=lambda i: -diem[i])
        if jina and len(ra) > 1:
            uv = ra[:so_ung_vien]
            ra = [uv[k] for k, _ in self.jina.xep(cau, [self.cat(i, cau, DAI_JINA) for i in uv])] + ra[so_ung_vien:]
        return ra[:top]

    def tim_nhieu(self, cau, them, loc, top=12, vec=None, dau=3, **ch):
        chinh = self.tim(cau, loc, top=top, vec=None if vec is None else vec[0], **ch)
        phu = [self.tim(c, loc, top=2, so_ung_vien=10, vec=None if vec is None else vec[n], **ch) for n, c in enumerate(them, 1)]
        ra = chinh[:dau] + [x[0] for x in phu if x] + chinh[dau:5] + [x[1] for x in phu if len(x) > 1] + chinh[5:]
        return list(dict.fromkeys(ra))[:top]

    def cat(self, i, cau, dai):
        x = self.doan[i]
        return f"{self.vb[x['vb']]['ten']} - {khoa_dieu(x)}\n{khuc(x['chu'], cau, dai)}"


def khuc(chu, cau, dai):
    if len(chu) <= dai:
        return chu
    dong = [d for d in re.split(r"(?<=\n)|(?<=; )|(?<=\. )", chu) if d]
    q = {t for t in tach_tu(cau) if "_" in t or t.isdigit()}
    co = [set(tach_tu(d)) & q for d in dong]
    n = Counter(t for c in co for t in c)
    tot, chon = -1.0, (0, 1)
    for a in range(len(dong)):
        dd, gop, b = 0, set(), a
        while b < len(dong) and (dd + len(dong[b]) <= dai or b == a):
            dd += len(dong[b])
            gop |= co[b]
            b += 1
        d = sum(1 / math.sqrt(n[t]) for t in gop)
        if d > tot + 1e-9:
            tot, chon = d, (a, b)
    return ("… " if chon[0] else "") + "".join(dong[chon[0]:chon[1]]).strip()[:dai] + (" …" if chon[1] < len(dong) else "")
