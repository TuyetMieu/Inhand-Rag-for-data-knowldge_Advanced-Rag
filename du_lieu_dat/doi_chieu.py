import csv
from du_lieu_dat.nap_du_lieu import DAY, TY, doc_csv


def bang_tay():
    s = lambda x: float(x) if x else None
    with open(DAY / "dap_an_tay.psv", encoding="utf-8", newline="") as f:
        return [{**{k: s(v) for k, v in r.items() if k not in ("muc", "quan", "loai", "phap_ly")}, "muc": r["muc"], "quan": r["quan"], "loai": r["loai"],
                 "phap_ly": r["phap_ly"], "ma": f"HN-{int(r['stt']):03d}"} for r in csv.DictReader(f, delimiter="|")]


def lech(ds=None):
    ds = {b["ma_bds"]: b for b in ds or doc_csv()[0]}
    r = []
    for t in bang_tay():
        b = ds[t["ma"]]
        co = {"gia_tu": b["gia_tu"] and b["gia_tu"] / TY, "gia_den": b["gia_den"] and b["gia_den"] / TY, "muc": b["muc_gia"], "dt_tu": b["dt_tu"], "dt_den": b["dt_den"],
              "quan": b["quan"] or "?" + (b["quan_suy_luan"] or ""), "loai": b["loai"], "tang": b["so_tang"], "ngu_tu": b["ngu_tu"], "ngu_den": b["ngu_den"],
              "phap_ly": b["phap_ly"], "thang_may": b["thang_may"]}
        r += [f"{t['ma']} {k}: nạp {v!r}, đọc tay {t[k]!r}" for k, v in co.items() if v != t[k]]
    return r


if __name__ == "__main__":
    x = lech()
    print("\n".join(x) or "Khớp 66 tin x 12 cột")
