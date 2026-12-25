def cham(cau, r):
    d, them, sai = cau["dap_an"], r["them"], []
    if cau["kieu"] == "tim":
        for n in ("khop", "co_the", "thieu"):
            a, b = set(them.get("ma_" + n) or ()), set(d[n])
            if a != b or "ma_khop" not in them:
                sai.append(f"{n}: thừa {sorted(a - b)}, sót {sorted(b - a)}")
        return {"dung": not sai, "khop_dung": "ma_khop" in them and set(them["ma_khop"]) == set(d["khop"]), "sai": "; ".join(sai)}
    if cau["kieu"] == "ma":
        co = [b["ma_bds"] for b in r["phieu"].get("bds") or []]
        if sorted(co) != sorted(d["ma"]):
            sai.append(f"mã {co}")
        sai += [f"thiếu chữ {x!r}" for x in d.get("co_chu", []) if x not in r["tra_loi"]] + [f"có chữ cấm {x!r}" for x in d.get("khong_chu", []) if x in r["tra_loi"]]
        if "gia_vnd" in d and [b["gia_vnd"] for b in r["phieu"].get("bds") or []] != d["gia_vnd"]:
            sai.append("sai gia_vnd")
    elif cau["kieu"] == "so":
        x = (them.get("dong") or [{}])[0]
        if x.get("so_tin") != d["so_tin"] or abs(x.get("trung_binh", 0) - d["trung_binh"]) > 1:
            sai.append(f"tính ra {x.get('trung_binh')} trên {x.get('so_tin')} tin")
    elif cau["kieu"] == "dau":
        co = [b["ma_bds"] for b in r["phieu"].get("bds") or []][:1]
        if co != [d["dau"]]:
            sai.append(f"đứng đầu {co}")
    elif r["trang_thai"] != d["trang_thai"]:
        sai.append(r["trang_thai"])
    return {"dung": not sai, "khop_dung": not sai, "sai": "; ".join(sai)}
