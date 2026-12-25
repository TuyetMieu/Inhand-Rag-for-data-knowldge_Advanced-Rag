import collections
import json
import math
import os
import pickle
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
CLEAN = os.path.join(ROOT, "data", "clean", "luat")
CACHE = os.path.join(ROOT, "data", "ocr")
TU = re.compile(r"[^\W\d_]+")
BANG_CHUNG = 10
NGUONG, NGUONG_LA = math.log(1000), math.log(2)


def bo_dau(s):
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


class MoHinh:
    def __init__(self, texts):
        self.uni, self.bi = collections.Counter(), collections.Counter()
        self.hieu = collections.Counter()
        self.hieu_day = collections.Counter()
        for t in texts:
            for line in t.split("\n"):
                ws = [w.lower() for w in TU.findall(line)]
                self.uni.update(ws)
                self.bi.update(zip(ws, ws[1:]))
            for m in re.finditer(r"(\d{1,4}/\d{4})/([A-ZĐ][A-ZĐ0-9\-]{1,14})", t):
                self.hieu[m.group(2)] += 1
                self.hieu_day[m.group(1) + "/" + m.group(2)] += 1
        self.N, self.V = sum(self.uni.values()), len(self.uni)
        self.theo_goc = collections.defaultdict(set)
        self.xoa1 = collections.defaultdict(set)
        for w in self.uni:
            g = bo_dau(w)
            self.theo_goc[g].add(w)
            for i in range(len(g)):
                self.xoa1[g[:i] + g[i + 1:]].add(w)
        self.hieu_chuan = [h for h, c in self.hieu.items() if c >= 3]

    def pu(self, w):
        return (self.uni[w] + 0.5) / (self.N + 0.5 * self.V)

    def p(self, a, b):
        return (self.bi[(a, b)] + self.pu(b)) / (self.uni[a] + 1)

    def diem(self, w, truoc, sau):
        s = math.log(self.pu(w))
        if truoc:
            s += math.log(self.p(truoc, w)) - math.log(self.pu(w))
        if sau:
            s += math.log(self.p(w, sau)) - math.log(self.pu(sau))
        return s

    def ung_vien(self, w):
        g = bo_dau(w)
        c = set(self.theo_goc.get(g, ()))
        if self.uni[w] == 0 and len(g) >= 3:
            c |= self.xoa1.get(g, set())
            for i in range(len(g)):
                x = g[:i] + g[i + 1:]
                c |= self.theo_goc.get(x, set())
                c |= {v for v in self.xoa1.get(x, ()) if _lev1(bo_dau(v), g)}
        return c


def _lev1(a, b):
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


def _giu_kieu(goc, moi):
    if goc.isupper() and len(goc) > 1:
        return moi.upper()
    if goc[0].isupper():
        return moi[0].upper() + moi[1:]
    return moi


def chu_hoso_lop_chu(bo_duong_dan=(), bo_kh=()):
    import csv
    out, da = [], set()
    for r in csv.DictReader(open(os.path.join(ROOT, "data", "data_manifest.csv"), encoding="utf-8-sig")):
        if r["nap"] != "co" or r["dich"] != "qdrant:hoso" or r["sha256"] in da:
            continue
        if r["duong_dan"] in bo_duong_dan or r["ma_kh"] in bo_kh:
            continue
        f = os.path.join(ROOT, "data", "text", r["sha256"] + ".json")
        if os.path.exists(f):
            t = json.load(open(f, encoding="utf-8"))
            if t.get("trang_thai") == "ok":
                da.add(r["sha256"])
                out.append("\n".join(k["text"] for k in t["khoi"]))
    return out


def mo_hinh(bo_qua=(), them=(), ten=""):
    import hashlib
    import yaml
    reg = yaml.safe_load(open(os.path.join(ROOT, "registry_luat.yaml"), encoding="utf-8"))["van_ban"]
    ids = [v["id"] for v in reg if not v.get("can_ocr") and v["id"] not in bo_qua]
    key = "lm_" + hashlib.sha1(("|".join(sorted(ids)) + ten + str(len(them))).encode()).hexdigest()[:12] + ".pkl"
    p = os.path.join(CACHE, key)
    if os.path.exists(p):
        m = MoHinh.__new__(MoHinh)
        m.__dict__.update(pickle.load(open(p, "rb")))
        return m
    texts = []
    for i in ids:
        d = json.load(open(os.path.join(CLEAN, i + ".json"), encoding="utf-8"))
        texts.append("\n".join(t["text"] for t in d["trang"]))
    m = MoHinh(texts + list(them))
    pickle.dump(m.__dict__, open(p, "wb"))
    return m


_AM_TIET = None


def am_tiet():
    global _AM_TIET
    if _AM_TIET is None:
        f = os.path.join(ROOT, ".cache", "vie_tu", "lstm-word-dawg.txt")
        _AM_TIET = {unicodedata.normalize("NFC", w.strip().lower()) for w in open(f, encoding="utf-8")} \
            if os.path.exists(f) else set()
    return _AM_TIET


BANG_CHUNG_MANH = 100


def _rat_manh(m, lw, toks, ks, k):
    i_k = ks.index(k)
    tr = toks[ks[i_k - 1]].group(0).lower() if i_k else None
    sa = toks[ks[i_k + 1]].group(0).lower() if i_k + 1 < len(ks) else None
    return any((tr and m.bi[(tr, v)] >= BANG_CHUNG_MANH) or (sa and m.bi[(v, sa)] >= BANG_CHUNG_MANH)
               for v in m.ung_vien(lw) if v != lw)


def co_nghia(m, w):
    return m.uni[w] > 0 or w in am_tiet()
DANH_MUC = os.path.join(ROOT, "data", "danh_muc_so_hieu.csv")
HIEU = re.compile(r"(?P<dau>[sS][ốôoỐÔO]\s*\.?\s*)?(?P<so>\d{1,4}(?: \d{1,3})?)\s*/\s*(?P<nam>\d{4})\s*/\s*"
                  r"(?P<hau>[A-ZĐ][A-ZĐa-z0-9|!]*(?:(?:\s*-+\s*-*\s*|[–—])[A-ZĐa-z0-9|!]+)*(?: \d\b)?)")
LOAI_TU = re.compile(r"(Bộ\s*luật|Luật|Nghị\W{0,2}quyết|Nghị\W{0,2}định|Thông\s*tư|Quyết\s*định|Pháp\s*lệnh)", re.I)


def _loai_truoc(text, vt):
    w = text[max(0, vt - 70):vt]
    w = re.split(r"[;]|\.\s", w)[-1]
    ds = list(LOAI_TU.finditer(w))
    return ds[-1].group(1) if ds and re.search(r"[sS][ốôoỐÔO]\W{0,3}\S{0,2}\s*$", w) else ""
_DM = None


def _nhom_loai(x):
    b = bo_dau(re.sub(r"\W", "", x or "")).lower()
    return {"boluat": "luat", "luat": "luat", "nghiquyet": "nq", "nghidinh": "nd", "thongtu": "tt",
            "quyetdinh": "qd", "phaplenh": "pl", "nghi_quyet": "nq", "nghi_dinh": "nd", "thong_tu": "tt"}.get(b, "")


def lap_danh_muc():
    import csv
    import yaml
    dm = {}

    def them(sh, loai, ten, ngay, nguon):
        r = dm.setdefault(sh, {"so_hieu": sh, "loai": "", "ten": "", "ngay_ban_hanh": "", "nguon": []})
        r["loai"] = r["loai"] or loai
        r["ten"] = r["ten"] or ten
        r["ngay_ban_hanh"] = r["ngay_ban_hanh"] or ngay
        if nguon not in r["nguon"]:
            r["nguon"].append(nguon)
    reg = yaml.safe_load(open(os.path.join(ROOT, "registry_luat.yaml"), encoding="utf-8"))["van_ban"]
    ten_loai = {"luat": "Luật", "nghi_dinh": "Nghị định", "nghi_quyet": "Nghị quyết", "thong_tu": "Thông tư"}
    for v in reg:
        if v.get("so_hieu"):
            them(v["so_hieu"], ten_loai.get(v.get("loai"), ""), v.get("ten", ""), str(v.get("ban_hanh") or ""),
                 "registry_luat.yaml")
    P = re.compile(r"(\d{1,4}/\d{4}/[A-ZĐ][A-ZĐ0-9]*(?:-[A-ZĐ0-9]+)*)")
    for v in reg:
        if v.get("can_ocr"):
            continue
        d = json.load(open(os.path.join(CLEAN, v["id"] + ".json"), encoding="utf-8"))
        for t in d["trang"]:
            for mm in P.finditer(t["text"]):
                loai = _loai_truoc(t["text"], mm.start())
                them(mm.group(1), loai, "", "", "van_ban_lop_chu:" + v["id"])
    vb = json.load(open(os.path.join(ROOT, "data", "so_hieu_vbpl.json"), encoding="utf-8"))
    for x in vb["co"]:
        them(x["so_hieu"], x["loai"], x["ten"], x["ngay_ban_hanh"], "vbpl.vn")
        dm[x["so_hieu"]]["loai"] = x["loai"]
    with open(DANH_MUC, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["so_hieu", "loai", "ten", "ngay_ban_hanh", "nguon"])
        w.writeheader()
        for r in sorted(dm.values(), key=lambda r: (r["so_hieu"].split("/")[1], r["so_hieu"])):
            w.writerow(dict(r, nguon="; ".join(r["nguon"])))
    return len(dm)


def danh_muc():
    global _DM
    if _DM is None:
        import csv
        _DM = {}
        if os.path.exists(DANH_MUC):
            for r in csv.DictReader(open(DANH_MUC, encoding="utf-8-sig")):
                so, nam, hau = r["so_hieu"].split("/", 2)
                _DM.setdefault((int(so), nam), []).append(dict(r, hau=hau))
    return _DM


def _ho_hau(h):
    return re.sub(r"\d", "", h)


def _gon_hau(h):
    h = re.sub(r"\s", "", h)
    h = re.sub(r"[-–—]+", "-", h).strip("-")
    h = re.sub(r"^N[DE]-", "NĐ-", h)
    return re.sub(r"(?<=QH)[Il|!]", "1", h)


def _xac_minh(so, nam, hau, loai_ocr, chi_chinh_xac=False):
    from rapidfuzz.distance import Levenshtein
    dm = danh_muc()
    g = _gon_hau(hau)

    def _loc(rows):
        ex = [r for r in rows if r["hau"] == g]
        if ex or chi_chinh_xac:
            return ex
        ho = _ho_hau(g)
        return [r for r in rows if Levenshtein.distance(_ho_hau(r["hau"]), ho) <= 1
                and len(re.sub(r"\D", "", hau)) <= len(re.sub(r"\D", "", r["hau"]))]
    hop = _loc(dm.get((int(so), nam), []))
    if not hop and not chi_chinh_xac:
        hop = [r for (s2, n2), rows in dm.items() if s2 == int(so) and n2 != nam
               and sum(a != b for a, b in zip(n2, nam)) == 1 for r in _loc(rows)]
    if not hop:
        return None, "không có trong danh mục (đã tra vbpl.vn)" if f"{so}/{nam}" else ""
    if len(hop) > 1:
        return None, "nhiều văn bản khớp: " + ", ".join(r["so_hieu"] for r in hop)
    r = hop[0]
    if loai_ocr and _nhom_loai(r["loai"]) and _nhom_loai(loai_ocr) != _nhom_loai(r["loai"]):
        return None, f"loại không khớp: chữ OCR gọi là '{loai_ocr}', {r['so_hieu']} là {r['loai']}"
    return r["so_hieu"], "nguồn: " + r["nguon"]


def sua_so_hieu(text, nk, vi_tri, chi_kiem=False):
    co = []
    out, last = [], 0
    for mm in HIEU.finditer(text):
        so = mm.group("so")
        if " " in so and not mm.group("dau"):
            continue
        so_ghep = so.replace(" ", "")
        hau = mm.group("hau")
        bd = mm.start() + len(mm.group("dau") or "")
        loai_ocr = _loai_truoc(text, bd)
        goc = mm.group(0)[len(mm.group("dau") or ""):]
        if not mm.group("dau") and re.search(r"(?:^|\s)[^\W\d_|!\]\[}{]\s?$|(?:^|\s)[|!\]\[}{]\s?$", text[max(0, mm.start() - 3):mm.start()]) \
                and re.search(r"[sS][ốôoỐÔO]\W{0,2}\s*$", text[max(0, mm.start() - 8):mm.start() - 2]):
            ly = "ký tự lạ ngay trước số, có thể mất chữ số đầu"
            co.append({"so_hieu_ocr": goc.strip(), "ly_do": ly})
            nk.append({"o": vi_tri, "cu": text[max(0, mm.start() - 2):mm.end()].strip(), "moi": goc.strip(),
                       "quy_tac": "so_hieu_chua_xac_minh", "ly_do": ly})
            continue
        thu = [(hau, False, 0)]
        if re.search(r" \d$", hau):
            thu = [(hau[:-2], True, 2), (hau, False, 0), (hau[:-2], False, 2)]
        moi, ly_do = None, ""
        for h, cx, cat in thu:
            moi, ly = _xac_minh(so_ghep, mm.group("nam"), h, loai_ocr, chi_chinh_xac=cx)
            ly_do = ly_do or ly
            if moi:
                ly_do = ly
                goc = goc[:-cat] if cat else goc
                break
        if moi is None:
            co.append({"so_hieu_ocr": goc.strip(), "ly_do": ly_do})
            nk.append({"o": vi_tri, "cu": goc.strip(), "moi": goc.strip(), "quy_tac": "so_hieu_chua_xac_minh",
                       "ly_do": ly_do})
            continue
        if moi != goc and not chi_kiem:
            bat_dau = mm.start() + len(mm.group("dau") or "")
            out.append(text[last:bat_dau] + moi)
            last = bat_dau + len(goc)
            nk.append({"o": vi_tri, "cu": goc, "moi": moi, "quy_tac": "so_hieu", "ly_do": ly_do})
    out.append(text[last:])
    return co if chi_kiem else "".join(out)


THUAT_NGU = re.compile(r"\b([ĐDđd][iìíỉĩịl][eêềếểễệẻéèẽẹ]u|[Kk]ho[aáàảãạăắằẳẵặâấầẩẫậ]n|[đd]i[eêềếểễệ]m)"
                       r"(?=\s+(?:\d{1,3}|[a-zđ]\)|[a-zđ]\s+khoản))")


def _thuat_ngu(w):
    b = bo_dau(w).lower()
    chuan = "điều" if b in ("dieu", "dleu") else "khoản" if b == "khoan" else "điểm"
    return chuan[0].upper() + chuan[1:] if w[0].isupper() else chuan


DINH_SO = re.compile(r"^(Mục|MỤC|Chương|CHƯƠNG)(\d+|[IVXLC]+\b)")


def sua_dong(line, m, nk, vi_tri):
    def _tn(mm):
        moi = _thuat_ngu(mm.group(1))
        if moi != mm.group(1):
            nk.append({"o": vi_tri, "cu": mm.group(1), "moi": moi, "quy_tac": "thuat_ngu"})
        return moi
    line = THUAT_NGU.sub(_tn, line)
    mm = DINH_SO.match(line)
    if mm:
        line = mm.group(1) + " " + line[len(mm.group(1)):]
        nk.append({"o": vi_tri, "cu": mm.group(0), "moi": mm.group(1) + " " + mm.group(2), "quy_tac": "tach_so"})
    return line


def sua_tu(line, m, nk, vi_tri):
    toks = list(TU.finditer(line))
    if not toks:
        return line
    doan, cur = [], [0]
    for k in range(1, len(toks)):
        if re.search(r"[.;:!?()\[\]\d\"“”/]", line[toks[k - 1].end():toks[k].start()]):
            doan.append(cur)
            cur = []
        cur.append(k)
    doan.append(cur)
    moi = [t.group(0) for t in toks]
    for ks in doan:
        cands = []
        for k in ks:
            w = toks[k].group(0)
            lw = w.lower()
            dau_cau = k == ks[0]
            hoa = lambda q: 0 <= q < len(toks) and toks[q].group(0)[0].isupper()
            if w[0].isupper() and (hoa(k - 1) and k - 1 in ks or hoa(k + 1) and k + 1 in ks):
                cands.append([(lw, 0.0)])
                continue
            cn = co_nghia(m, lw)
            co_dinh = (w[0].isupper() and not w.isupper() and not dau_cau) or (w.isupper() and len(w) <= 4) \
                or len(ks) < 2 \
                or (w.isupper() and len(w) > 1 and cn) \
                or (m.uni[lw] == 0 and lw in am_tiet() and not _rat_manh(m, lw, toks, ks, k))
            c = [] if co_dinh else [v for v in m.ung_vien(lw) if v != lw and m.uni[v] >= 3]
            if c:
                i_k = ks.index(k)
                tr = toks[ks[i_k - 1]].group(0).lower() if i_k else None
                sa = toks[ks[i_k + 1]].group(0).lower() if i_k + 1 < len(ks) else None
                if (tr and m.bi[(tr, lw)]) or (sa and m.bi[(lw, sa)]):
                    c = []
                else:
                    c = [v for v in c if (tr and m.bi[(tr, v)] >= BANG_CHUNG) or (sa and m.bi[(v, sa)] >= BANG_CHUNG)]
            c.sort(key=lambda v: -m.uni[v])
            pen = NGUONG if cn else NGUONG_LA
            cands.append([(lw, 0.0)] + [(v, pen) for v in c[:8]])
        best = {w: (math.log(m.pu(w)) - pen, [w], cands[0][0][0]) for w, pen in cands[0]}
        for cs in cands[1:]:
            nb = {}
            o = cs[0][0]
            for w, pen in cs:
                tr = [(v[0] + math.log(m.p(a, w)), v[1]) for a, v in best.items()
                      if not (w != o and a != v[2] and co_nghia(m, o) and co_nghia(m, v[2]))]
                if not tr:
                    continue
                sc, path = max(tr, key=lambda x: x[0])
                nb[w] = (sc - pen, path + [w], o)
            best = nb
        path = max(best.values(), key=lambda x: x[0])[1]
        for k, w in zip(ks, path):
            if w != toks[k].group(0).lower():
                goc = toks[k].group(0)
                moi[k] = _giu_kieu(goc, w)
                nk.append({"o": vi_tri, "cu": goc, "moi": moi[k], "quy_tac": "tu",
                           "ngu_canh": " ".join(toks[x].group(0) for x in ks[max(0, ks.index(k) - 2):ks.index(k) + 3])})
    out, last = [], 0
    for k, t in enumerate(toks):
        out.append(line[last:t.start()] + moi[k])
        last = t.end()
    out.append(line[last:])
    return "".join(out)


def sua_van_ban_tho(text, m, nk, vi_tri):
    text = sua_so_hieu(text, nk, vi_tri)
    text = "\n".join(sua_dong(l, m, nk, vi_tri) for l in text.split("\n"))
    phan = re.split(r"(\n\s*\n)", text)
    return "".join(p if i % 2 else sua_tu(p, m, nk, vi_tri) for i, p in enumerate(phan))


LONG = re.compile(r"^[_\W]{0,3}(?:[ĐDđd][iìíỉĩịl1Iy][eêềếểễệẻéèẽẹ]u|ĐIỀU|DIEU|ĐIÊU|ĐIỂU)[.,]?\s*([\dSOoIl|$%§]{1,3})([a-zđ]?)"
                  r"\s*([.,:;])\s*(.*)$")
CHUAN = re.compile(r"^Điều\s+(\d+)([a-zđ]?)\.\s")


def _la_tieu_de(m):
    rest = m.group(4)
    return bool(rest) and rest[0].isupper() and not re.match(r"(Điều|Khoản|Điểm|Chương|Mục)\b", rest) \
        and any(c.isdigit() for c in m.group(1))


def _khop_so(tok, so):
    s = str(so)
    if len(tok) != len(s):
        return False
    return sum(1 for a, b in zip(tok, s) if a.isdigit() and a != b) <= 1


def _so(tok):
    return int(tok) if tok.isdigit() else None


def sua_dieu(trang, nk):
    cand = []
    for i, t in enumerate(trang):
        for j, l in enumerate(t["text"].split("\n")):
            mm = LONG.match(l.strip())
            if mm and _la_tieu_de(mm) and not re.match(r"\s*[“\"'‘]", l):
                cand.append((i, j, mm.group(1), mm.group(2), mm))
    prev = 0
    sua = {}
    for k, (i, j, tok, chu, mm) in enumerate(cand):
        n = _so(tok)
        nxt = _so(cand[k + 1][2]) if k + 1 < len(cand) else None
        so = None
        if n is not None and chu and n == prev:
            so = n
        elif n == prev + 1 or (n is not None and prev + 1 < n <= prev + 3 and nxt in (None, n + 1)):
            so = n
        elif _khop_so(tok, prev + 1) and nxt in (None, prev + 2):
            so = prev + 1
            nk.append({"o": (trang[i]["file"], trang[i]["trang"]), "cu": f"Điều {tok}{chu}", "moi": f"Điều {so}{chu}",
                       "quy_tac": "so_dieu_theo_thu_tu", "ngu_canh": f"sau Điều {prev}, trước Điều {nxt}"})
        if so is None:
            continue
        moi = f"Điều {so}{chu}. {mm.group(4)}"
        if moi != mm.group(0):
            if so == n:
                nk.append({"o": (trang[i]["file"], trang[i]["trang"]), "cu": mm.group(0)[:30], "moi": moi[:30],
                           "quy_tac": "tieu_de_dieu"})
            sua[(i, j)] = moi
        prev = so
    for (i, j), moi in sua.items():
        ls = trang[i]["text"].split("\n")
        ls[j] = moi
        trang[i]["text"] = "\n".join(ls)
    return trang


def chuan_hoa_van_ban(d, m):
    nk = []
    for t in d["trang"]:
        t["text"] = sua_van_ban_tho(t["text"], m, nk, (t["file"], t["trang"]))
    sua_dieu(d["trang"], nk)
    return d, nk


_MH = {}
SUA = os.path.join(CACHE, "sua")


def mh(loai):
    if loai not in _MH:
        _MH[loai] = mo_hinh() if loai == "luat" else mo_hinh(them=chu_hoso_lop_chu(), ten="hoso")
    return _MH[loai]


def ghi_nhat_ky(ten, nk):
    os.makedirs(SUA, exist_ok=True)
    json.dump({"so_cho_sua": len(nk), "theo_quy_tac": dict(collections.Counter(x["quy_tac"] for x in nk)), "sua": nk},
              open(os.path.join(SUA, ten + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)


SO_TIEU_DE = re.compile(r"(?m)^\W{0,3}Đi[eêề]u\.?\s*(\d{1,3})[a-zđ]?\s*[.,]\s+[A-ZĐ]")


def doc_lai_neu_dao(rel, sha, pages, nk):
    from ingest.loc_rac import loc
    out = []
    for so, txt in pages:
        ns = [int(x) for x in SO_TIEU_DE.findall(txt)]
        if any(b < a for a, b in zip(ns, ns[1:])):
            ck = os.path.join(SUA, "psm6", f"{sha}_{so}.txt")
            if not os.path.exists(ck):
                import subprocess
                import tempfile
                import pymupdf
                from config import DATASET_DIR, long_path
                from ingest.ocr import TESS, TESSDATA
                pdf = pymupdf.open(long_path(os.path.join(str(DATASET_DIR), "Dataset Luật", rel)))
                png = pdf[so - 1].get_pixmap(dpi=300, colorspace=pymupdf.csGRAY).tobytes("png")
                with tempfile.TemporaryDirectory() as td:
                    open(os.path.join(td, "p.png"), "wb").write(png)
                    subprocess.run([TESS, os.path.join(td, "p.png"), os.path.join(td, "o"), "-l", "vie", "--psm", "6"],
                                   capture_output=True, check=True, env=dict(os.environ, TESSDATA_PREFIX=TESSDATA))
                    t6 = open(os.path.join(td, "o.txt"), encoding="utf-8").read()
                os.makedirs(os.path.dirname(ck), exist_ok=True)
                open(ck, "w", encoding="utf-8").write(t6)
            t6 = loc(open(ck, encoding="utf-8").read())[0]
            n6 = [int(x) for x in SO_TIEU_DE.findall(t6)]
            if sorted(n6) == n6 and set(n6) >= set(ns):
                nk.append({"o": (rel, so), "cu": f"thứ tự Điều {ns}", "moi": f"đọc lại psm 6: {n6}",
                           "quy_tac": "doc_lai_trang_dao_thu_tu"})
                txt = t6
        out.append((so, txt))
    return out


def _do(cap):
    from ingest.ocr_bench import SO, _norm, _tu
    dung = tong = sd = st = 0
    for ocr, ref in cap:
        a, b = collections.Counter(_tu(_norm(ocr))), collections.Counter(_tu(_norm(ref)))
        dung += sum((a & b).values())
        tong += sum(b.values())
        so_ref = SO.findall(ref)
        st += len(so_ref)
        sd += sum(1 for x in so_ref if x in ocr)
    return round(100 * dung / tong, 2), (round(100 * sd / st, 1) if st else None), st


def _cham_can(truoc, sau, ref):
    import difflib
    a = [w.lower() for w in TU.findall(truoc)]
    b = [w.lower() for w in TU.findall(sau)]
    r = [w.lower() for w in TU.findall(ref)]
    if len(a) != len(b):
        return 0, 0, 0, []
    ghep = {}
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, r, autojunk=False).get_opcodes():
        if tag in ("equal", "replace") and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                ghep[i1 + k] = r[j1 + k]
    d = s = k = 0
    vd = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x == y:
            continue
        g = ghep.get(i)
        if g == y:
            d += 1
        elif g == x:
            s += 1
            vd.append(" ".join(a[max(0, i - 2):i + 3]) + f"  [{x} -> {y}]")
        else:
            k += 1
    return d, s, k, vd


def _dem_sua(nk, cap_ref):
    from ingest.ocr_bench import _tu
    ref = collections.Counter(w for r in cap_ref for w in _tu(r))
    d = s = k = 0
    vd_sai = []
    for x in nk:
        if x["quy_tac"] != "tu":
            continue
        cu, moi = x["cu"].lower(), x["moi"].lower()
        if ref[moi] and not ref[cu]:
            d += 1
        elif ref[cu] and not ref[moi]:
            s += 1
            vd_sai.append(x.get("ngu_canh", "") + " -> " + x["moi"])
        else:
            k += 1
    return d, s, k, vd_sai[:15]


def kiem():
    import random
    from ingest.loc_rac import loc
    B = os.path.join(ROOT, "data", "ocr_bench")
    kq_out = {}
    bt = json.load(open(os.path.join(B, "bo_thu.json"), encoding="utf-8"))
    m = mo_hinh(them=chu_hoso_lop_chu({x["duong_dan"] for x in bt}, {x["ma_kh"] for x in bt}), ten="hoso_kiem")
    print("từ điển hồ sơ:", m.V, "từ,", m.N, "lượt", flush=True)
    dap = {}
    for f in os.listdir(os.path.join(B, "dap_an")):
        dap[f[:-5]] = json.load(open(os.path.join(B, "dap_an", f), encoding="utf-8"))
    kq = json.load(open(os.path.join(B, "kq_tesseract.json"), encoding="utf-8"))
    for kieu in ("sach", "gia_scan"):
        truoc, sau, nk_all, refs = [], [], [], []
        for key, v in kq.items():
            if not key.startswith(kieu + "/"):
                continue
            ma, so = key.split("/")[1].rsplit("_", 1)
            ref = dap[ma][int(so) - 1]
            t0 = v["text"]
            t1 = loc(t0)[0]
            nk = []
            t2 = sua_van_ban_tho(t1, m, nk, key)
            truoc.append((t1, ref))
            sau.append((t2, ref))
            nk_all += nk
            refs.append(ref)
        a, b = _do(truoc), _do(sau)
        d = s = k = 0
        vd = []
        for (t1, ref), (t2, _) in zip(truoc, sau):
            x = _cham_can(t1, t2, ref)
            d, s, k, vd = d + x[0], s + x[1], k + x[2], vd + x[3]
        kq_out[f"bo_thu_{kieu}"] = {"truoc": a, "sau": b, "so_cho_sua": len(nk_all), "sua_dung": d, "sua_sai": s,
                                    "khong_ro": k, "vd_sai": vd}
        print(f"BỘ THỬ {kieu}: từ đúng {a[0]}% -> {b[0]}% | số đúng {a[1]}% -> {b[1]}% ({a[2]} số) | "
              f"{len(nk_all)} chỗ sửa: đúng {d}, làm hỏng {s}, vẫn sai {k} -> chính xác {round(100 * d / max(1, d + s), 1)}%", flush=True)
        for x in vd[:8]:
            print("    sai:", x)
    import pymupdf
    from config import DATASET_DIR, long_path
    from ingest.ocr import tesseract
    cp = os.path.join(CACHE, "thu_an_tesseract.json")
    cache = json.load(open(cp, encoding="utf-8")) if os.path.exists(cp) else {}
    import numpy as np
    from PIL import Image, ImageFilter
    import io

    def _gia_scan(png, k):
        img = Image.open(io.BytesIO(png)).convert("L")
        img = img.rotate(random.Random(k).uniform(-0.8, 0.8), expand=False, fillcolor=255, resample=Image.BICUBIC)
        a = np.asarray(img, dtype=np.float32)
        a = np.clip(a * 0.92 + 10 + np.random.default_rng(k).normal(0, 12, a.shape), 0, 255)
        img = Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=60)
        buf2 = io.BytesIO()
        Image.open(buf).save(buf2, format="PNG")
        return buf2.getvalue()
    for vid in ("luat_nha_o_2023", "nd_95_2024", "luat_dat_dai_2024"):
        import yaml
        vb = next(v for v in yaml.safe_load(open(os.path.join(ROOT, "registry_luat.yaml"), encoding="utf-8"))["van_ban"]
                  if v["id"] == vid)
        pdf = pymupdf.open(long_path(os.path.join(str(DATASET_DIR), "Dataset Luật", vb["files"][0])))
        random.seed(7)
        pages = sorted(random.sample(range(2, len(pdf) - 1), min(40, len(pdf) - 3)))
        m2 = mo_hinh(bo_qua=(vid,))
        truoc, sau, nk_all, refs = [], [], [], []
        for p in pages:
            ref = pdf[p].get_text()
            ck = f"{vid}/{p}/gia_scan"
            if ck not in cache:
                png = pdf[p].get_pixmap(dpi=200, colorspace=pymupdf.csGRAY).tobytes("png")
                cache[ck] = tesseract(_gia_scan(png, p))[0]
                json.dump(cache, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
            t0 = cache[ck]
            t1 = loc(t0)[0]
            nk = []
            t2 = sua_van_ban_tho(t1, m2, nk, (vid, p + 1))
            truoc.append((t1, ref))
            sau.append((t2, ref))
            nk_all += nk
            refs.append(ref)
        a, b = _do(truoc), _do(sau)
        d = s = k = 0
        vd = []
        for (t1, ref), (t2, _) in zip(truoc, sau):
            x = _cham_can(t1, t2, ref)
            d, s, k, vd = d + x[0], s + x[1], k + x[2], vd + x[3]
        kq_out[f"thu_an_{vid}"] = {"trang": [p + 1 for p in pages], "truoc": a, "sau": b, "so_cho_sua": len(nk_all),
                                   "sua_dung": d, "sua_sai": s, "khong_ro": k, "vd_sai": vd}
        print(f"THỬ ẨN {vid} ({len(pages)} trang, từ điển bỏ văn bản này): từ đúng {a[0]}% -> {b[0]}% | số đúng {a[1]}% -> "
              f"{b[1]}% | {len(nk_all)} chỗ sửa: đúng {d}, làm hỏng {s}, vẫn sai {k} -> chính xác {round(100 * d / max(1, d + s), 1)}%", flush=True)
        for x in vd[:8]:
            print("    sai:", x)
    json.dump(kq_out, open(os.path.join(CACHE, "kiem_chuan_hoa.json"), "w", encoding="utf-8"), ensure_ascii=False,
              indent=1)


if __name__ == "__main__":
    if sys.argv[1:] == ["kiem"]:
        kiem()
    elif sys.argv[1:] == ["danh_muc"]:
        print("danh mục số hiệu:", lap_danh_muc(), "->", DANH_MUC)
