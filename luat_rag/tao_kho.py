import json
import re
import sys
from collections import defaultdict

import numpy as np
import yaml

from luat_rag.kho import DU_LIEU, NGUON, THU_MUC, MaHoa, cat_khoan, kd, khoa_dieu

BDS = THU_MUC.parent / "bds_rag"
CUA_SO = 1500


def lam_sach(chu):
    ra = []
    for d in chu.split("\n"):
        d = d.strip()
        if not d or re.fullmatch(r"\d{1,3}", d) or re.search(r"CÔNG BÁO/Số \d+", d):
            continue
        tieu_de = len(ra) == 1 and re.match(r"Điều \d+", ra[0])
        if ra and not (tieu_de and d[0].isupper()) and not re.search(r"[.;:]$", ra[-1]) and not re.match(r"(?:\d+[a-z]?\.|[a-zđ]\d?\)|[-+“•*(]|Điều \d+[a-z]?\.|Mẫu số|Chương|Mục|PHỤ LỤC)", d):
            ra[-1] += " " + d
        else:
            ra.append(d)
    return "\n".join(ra)


def doc_jsonl(p):
    return [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]


def danh_muc():
    reg = yaml.safe_load((BDS / "registry_luat.yaml").read_text(encoding="utf-8"))
    vb = {}
    for v in reg["van_ban"]:
        ten = v["ten"]
        loai = {"nghi_dinh": "Nghị định", "nghi_dinh_sua_doi": "Nghị định", "thong_tu": "Thông tư"}.get(v["loai"])
        vb[v["id"]] = {"id": v["id"], "so_hieu": v["so_hieu"], "ten": f"{loai} {v['so_hieu']} ({ten})" if loai else f"{ten} {v['so_hieu']}",
                       "tu": str(v["hieu_luc_tu"]), "den": str(v["het_hieu_luc"]) if v.get("het_hieu_luc") else None,
                       "sua_boi": v.get("sua_doi_boi", []), "uu_tien_hon": v.get("uu_tien_hon", []), "huong_dan_cho": v.get("huong_dan_cho", []), "ocr": bool(v.get("can_ocr"))}
    for k, x in SUA_THEM.items():
        vb[k]["sua_boi"] = vb[k]["sua_boi"] + x
    return {"van_ban": vb, "chua_co": [{**c, "hieu_luc_tu": str(c["hieu_luc_tu"])} for c in reg["chua_co"]]}


def tu_repo(vb):
    so = {v["so_hieu"]: v for v in vb.values()}
    tep = {f["file_id"]: f["original_filename"] for f in doc_jsonl(NGUON / "files.jsonl")}
    ra = []
    for r in doc_jsonl(NGUON / "chunks_legal.jsonl"):
        lan = int(re.search(r"article_\w+?_(\d+)__", r["chunk_id"])[1])
        s = r["source_spans"][0]
        x = {"id": r["chunk_id"], "vb": so[r["document_number"]]["id"], "dieu": r["article_number"], "khoan": r["clause"], "de": "",
             "chu": lam_sach(r["text"]), "loai": {"article_intro": "dau_dieu", "clause_candidate": "khoan"}.get(r["chunk_type"], "dieu"),
             "tep": tep[s["file_id"]].replace(":", "_"), "trang": s["page_number"], "tu_nguon": "repo"}
        if r["appendix_of"] or lan > 1 and r["document_id"] != "decree_226_2025":
            x["loai"] = "phu_luc"
        if x["vb"] == "nd_96_2024" and x["loai"] != "phu_luc":
            x["den"] = vb["nd_54_2026"]["tu"]
        ra.append(x)
    de = {}
    for x, r in zip(ra, doc_jsonl(NGUON / "chunks_legal.jsonl")):
        if m := re.match(r"Điều \d+[a-zđ]?\.?\s*(.+)", x["chu"].split("\n")[0]):
            t = re.split(r"\. (?=[A-ZĐ])", m[1])[0]
            de[r["source_unit_id"]] = t if len(t) <= 250 else (r["article_title"] or "").strip()
        x["de"] = de.get(r["source_unit_id"], (r["article_title"] or "").strip())
    return ra


def tu_bds(co_dieu):
    so_repo, gom = {s for s, _ in co_dieu}, defaultdict(list)
    for r in doc_jsonl(BDS / "data/chunks/luat.jsonl"):
        hop_nhat = r["so_hieu"] == "96/2024/NĐ-CP"
        sot = r["so_hieu"] in so_repo and not hop_nhat
        if r["phan"] == "mo_dau" or sot and (r["phan"] != "dieu" or (r["so_hieu"], r["dieu"]) in co_dieu) or hop_nhat and r["phan"] != "dieu":
            continue
        khoa = (r["van_ban_id"], r["phan"], r["dieu"] or r["stt"], r["tieu_de_dieu"] if r["dieu"] else "")
        gom[khoa].append(r)
    ra, dem = [], defaultdict(int)
    for (v, phan, dieu, _), ds in gom.items():
        ds.sort(key=lambda r: r["stt"])
        r0, than = ds[0], []
        for r in ds:
            d = r["text"].split("\n")[1:]
            than += [x for x in (d[1:] if r["dieu"] else d) if not re.match(r"(?:Chương [IVXLC]+|Mục \d+)\b", x)]
        chung = {"vb": v, "dieu": r0["dieu"], "de": (r0["tieu_de_dieu"] or "")[:300], "chuong": r0["chuong"] or "", "tep": r0["file"], "trang": r0["trang_tu"], "tu_nguon": "bds_rag"}
        if v == "nd_96_2024":
            chung["tu"] = "2026-02-09"
        if not r0["dieu"]:
            ra.append({**chung, "id": f"bds_{v}_pl_{dieu}", "khoan": None, "de": "Phụ lục, mẫu biểu", "chu": "\n".join(than), "loai": "phu_luc"})
            continue
        dem[v, dieu] += 1
        goc = f"bds_{v}_d{dieu}_{dem[v, dieu]}"
        dau = f"Điều {r0['dieu']}. {r0['tieu_de_dieu'] or ''}".strip()
        phan_ = cat_khoan(than)
        if phan == "van_ban_sua_doi" or dem[v, dieu] > 1:
            ra.append({**chung, "id": goc, "khoan": None, "chu": "\n".join([dau, *than]), "loai": "phu_luc"})
        elif not any(k for k, _ in phan_):
            ra.append({**chung, "id": goc, "khoan": None, "chu": "\n".join([dau, *than]), "loai": "dieu"})
        else:
            mo = phan_.pop(0)[1] if phan_[0][0] is None else ""
            ra.append({**chung, "id": goc + "_dau", "khoan": None, "chu": f"{dau}\n{mo}".strip(), "loai": "dau_dieu"})
            for k, chu in phan_:
                ra.append({**chung, "id": f"{goc}_k{k}", "khoan": k, "chu": chu, "loai": "khoan"})
    return ra


def chu_sach_hon(a, vb):
    from difflib import SequenceMatcher

    from luat_rag.soan import _so
    quet, dong = {v["id"] for v in vb.values() if v["ocr"]}, defaultdict(list)
    for r in doc_jsonl(BDS / "data/chunks/luat.jsonl"):
        if r["van_ban_id"] in quet and r["phan"] == "dieu":
            t = r["text"].split("\n")[1:]
            dong[r["van_ban_id"], r["dieu"]] += t[1:] if "(tiếp)" in t[0] else t
    khoan = {k: {kh: c for kh, c in cat_khoan(ds)} for k, ds in dong.items()}
    trang, dem = lambda t: re.sub(r"\W", "", kd(t)), defaultdict(int)
    for x in a:
        k = (x["vb"], x["dieu"])
        if x["loai"] in ("phu_luc", "dau_dieu") or k not in dong:
            continue
        cu, moi = x["chu"], "\n".join(dong[k]) if x["loai"] == "dieu" else khoan[k].get(x["khoan"])
        dem["đoạn"] += 1
        if not moi or len(trang(moi)) < .9 * len(trang(cu)):
            dem["giữ chữ repo"] += 1
            if moi and _so(moi) - _so(cu):
                x["so_lech"] = sorted(_so(moi) - _so(cu))
            continue
        x["chu"], x["chu_tu"] = moi, "bds_rag"
        if _so(cu) - _so(moi):
            x["so_lech"] = sorted(_so(cu) - _so(moi))
            dem["số lệch"] += 1
        if SequenceMatcher(None, kd(cu), kd(moi), autojunk=False).ratio() < .85:
            x["khac"] = True
            dem["khác nhiều, nhúng lại"] += 1
    print("văn bản quét:", dict(dem))


SUA = re.compile(r"(?:[Ss]ửa đổi|[Bb]ổ sung|[Bb]ãi bỏ|[Tt]hay (?:thế|cụm từ))[^\n“\"]{0,160}?Điều (\d+[a-zđ]?)")
SUA_THEM = {"nd_151_2025": ["nd_226_2025"]}


def sua_doi(doan, vb):
    ra = defaultdict(list)
    so = {k: re.match(r"\d+/\d+", v["so_hieu"])[0] for k, v in vb.items()}
    dich = defaultdict(list)
    for k, v in vb.items():
        for s in v["sua_boi"]:
            dich[s].append(k)
    goc = lambda x: re.sub(r"(?:__.*|_dau|_k\w+)$", "", x["id"])
    dau = defaultdict(str)
    for x in doan:
        if x["vb"] in dich and x["loai"] in ("dau_dieu", "dieu"):
            dau[goc(x)] += x.get("chuong", "") + " " + x["de"] + " " + x["chu"][:400]
    for x in doan:
        for k in dich.get(x["vb"], []):
            if len(dich[x["vb"]]) == 1 or so[k] in dau[goc(x)]:
                for n in SUA.findall(f"{x['de']}\n{x['chu']}"):
                    ra[f"{k}|{n}"].append(x["id"])
        for k in vb[x["vb"]]["uu_tien_hon"]:
            for n in re.findall(r"Điều (\d+[a-zđ]?) (?:của )?Luật Đất đai", x["chu"]):
                ra[f"{k}|{n}"].append(x["id"])
    return {k: list(dict.fromkeys(x)) for k, x in ra.items()}


def cua_so(chu):
    if len(chu) <= CUA_SO * 1.4:
        return [chu]
    ra, tam = [], ""
    for d in re.split(r"(?<=\n)|(?<=[.;] )", chu):
        if tam and len(tam) + len(d) > CUA_SO:
            ra.append(tam)
            tam = ""
        tam += d
    return ra + [tam] if tam.strip() else ra


def main():
    DU_LIEU.mkdir(exist_ok=True)
    dm = danh_muc()
    vb = dm["van_ban"]
    a = tu_repo(vb)
    chu_sach_hon(a, vb)
    b = tu_bds({(vb[x["vb"]]["so_hieu"], x["dieu"]) for x in a if x["loai"] != "phu_luc"})
    doan = a + b
    assert len({x["id"] for x in doan}) == len(doan), "trùng mã đoạn"
    dm["sua_doi"] = sua_doi(doan, vb)
    (DU_LIEU / "danh_muc.json").write_text(json.dumps(dm, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(DU_LIEU / "doan.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in doan)
    print(f"{len(a)} đoạn từ repo + {len(b)} đoạn từ bds_rag; {len(dm['sua_doi'])} Điều có văn bản sửa")
    if "--khong_vector" in sys.argv:
        return

    mh = MaHoa("cuda")
    meta = doc_jsonl(NGUON / "embeddings_metadata.jsonl")
    tro_a = [m["source_chunk_index"] for m in meta] + list(range(len(a), len(doan)))
    vec_a = np.concatenate([np.load(NGUON / "embeddings.npy"), mh.tai_lieu([x["chu"] for x in b])])
    khac = [i for i, x in enumerate(a) if x.get("khac")]
    for i, v in zip(khac, mh.tai_lieu([a[i]["chu"] for i in khac])):
        vec_a[[n for n, t in enumerate(tro_a) if t == i]] = v
    np.savez(DU_LIEU / "vec_goc.npz", vec=vec_a, tro=np.array(tro_a))
    chu, de, tro = [], [], []
    for i, x in enumerate(doan):
        for w in cua_so(x["chu"]):
            chu.append(w), de.append(f"{vb[x['vb']]['ten']} - {khoa_dieu(x)}"), tro.append(i)
    np.savez(DU_LIEU / "vec_de.npz", vec=mh.tai_lieu(chu, de), tro=np.array(tro))
    print(f"vector: bộ A {len(tro_a)}, bộ B {len(tro)}")


if __name__ == "__main__":
    main()
