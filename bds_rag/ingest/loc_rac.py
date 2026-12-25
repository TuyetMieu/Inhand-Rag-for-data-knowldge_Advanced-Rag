import re
import unicodedata

SO = re.compile(r"\d[\d.,]{4,}\d")
BO_RAC = set("nNeErRsSuUhHgG¡|()[]{}/\\-_.,:;'\"°®$%&*~!^`") | set("0123456789")
CHU_RAC = set("nNeErRsSuUhHgG")
TU = re.compile(r"\S+")
LAP = re.compile(r"(?<!\S)(?:nen|nn|ne|en|nu|un|n|e|E|N)(?:\s+(?:nen|nn|ne|en|nu|un|n|e|E|N))+(?!\S)")
CHAM = re.compile(r"(?:[.…_]\s?){4,}")


def _co_dau(t):
    return any(unicodedata.decomposition(c) or c in "đĐ" for c in t if c.isalpha() and ord(c) > 127 and c != "¡")


def la_rac(tok):
    if len(tok) < 6 or tok.isdigit() or _co_dau(tok):
        return False
    chu = [c for c in tok if c.isalpha() and c != "¡"]
    if len(chu) < 3:
        return False
    ngoai = [c for c in chu if c not in CHU_RAC]
    if ngoai and not (len(tok) >= 15 and len(ngoai) <= 0.15 * len(chu)):
        return False
    if sum(c in "nNeE" for c in chu) < 0.5 * len(chu):
        return False
    rac = sum(c in BO_RAC or c in ngoai for c in tok)
    return rac / len(tok) >= 0.85


def loc(text, lech=()):
    dem, vd = {"so_lech": 0, "cum_rac": 0, "lap": 0}, []
    lech = set(lech)
    text = CHAM.sub("… ", text)
    if lech:
        def _so(m):
            if re.sub(r"\D", "", m.group(0)) in lech:
                dem["so_lech"] += 1
                vd.append(m.group(0))
                return ""
            return m.group(0)
        text = SO.sub(_so, text)

    def _tu(m):
        if la_rac(m.group(0)):
            dem["cum_rac"] += 1
            vd.append(m.group(0))
            return ""
        return m.group(0)
    text = TU.sub(_tu, text)

    def _lap(m):
        dem["lap"] += 1
        vd.append(m.group(0))
        return ""
    text = LAP.sub(_lap, text)
    text = "\n".join(re.sub(r"[ \t]{2,}", " ", l).strip() for l in text.split("\n"))
    return text, dem, vd


def loc_khoi(k):
    lech = [x["tesseract"] for x in (k.get("soat_so") or {}).get("lech", [])]
    return loc(k["text"], lech)


if __name__ == "__main__":
    import collections
    import glob
    import json
    import os
    import random
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tong, vds, theo_file = collections.Counter(), [], collections.Counter()
    for f in glob.glob(os.path.join(ROOT, "data", "ocr", "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        for k in d["khoi"]:
            if not k["text"]:
                continue
            t, dem, vd = loc_khoi(k)
            tong.update(dem)
            tong["ky_tu_truoc"] += len(k["text"])
            tong["ky_tu_sau"] += len(t)
            theo_file[d["duong_dan"].split("/")[-1]] += sum(dem.values())
            vds += vd
    print("OCR:", dict(tong))
    print("theo file:", theo_file.most_common())
    print("cụm bị xóa hay gặp:", collections.Counter(vds).most_common(25))
    random.seed(1)
    print("ví dụ ngẫu nhiên:", random.sample(vds, min(25, len(vds))))
    kc, kvd = collections.Counter(), []
    files = glob.glob(os.path.join(ROOT, "data", "text", "*.json"))
    random.shuffle(files)
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        for k in d.get("khoi", []):
            _, dem, vd = loc(k.get("text", ""))
            kc.update(dem)
            kc["ky_tu"] += len(k.get("text", ""))
            kvd += vd
    print("LỚP CHỮ (toàn bộ file, kiểm chứng):", dict(kc))
    print("  bị xóa nhầm:", collections.Counter(kvd).most_common(30))
