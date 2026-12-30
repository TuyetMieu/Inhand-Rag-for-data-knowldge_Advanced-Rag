import argparse
import os
import shutil
import tempfile
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from du_lieu_dat import nap_du_lieu
from du_lieu_dat.nap_du_lieu import GOC

SHEET_ID = os.getenv("BDS_SHEET_ID", "1ozxFo5_OiY0rz6aZ4QWY2efNo3lmv7R5siR6GeQiOY8")
TABS = (("gid0.csv", 0), ("gid1001.csv", 1001))
TRUONG_SO = ("tieu_de", "dia_chi", "gia_goc", "dt_goc", "phap_ly_goc", "san_sang")


def tai_tab(sheet_id, gid, timeout=20):
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            du_lieu = resp.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Không tải được tab gid={gid}: HTTP {e.code} ({e.reason}).") from e
    except Exception as e:
        raise SystemExit(f"Không tải được tab gid={gid}: {e}") from e
    dau = du_lieu.lstrip()[:200].lower()
    if "html" in ctype or dau.startswith((b"<!doctype", b"<html")):
        raise SystemExit(
            f"Tab gid={gid} trả về HTML thay vì CSV (sheet có thể đang khóa quyền xem hoặc sai gid)."
        )
    return du_lieu


def tai_ve(thu_muc, sheet_id=SHEET_ID):
    dich = Path(thu_muc)
    dich.mkdir(parents=True, exist_ok=True)
    for ten_file, gid in TABS:
        (dich / ten_file).write_bytes(tai_tab(sheet_id, gid))
    return dich


def so_sanh(cu, moi):
    map_cu = {b["ma_bds"]: b for b in cu}
    map_moi = {b["ma_bds"]: b for b in moi}
    khac = []
    for ma in sorted(map_moi):
        if ma not in map_cu:
            khac.append(f"+ {ma}: {map_moi[ma]['tieu_de']}")
    for ma in sorted(map_cu):
        if ma not in map_moi:
            khac.append(f"- {ma}: {map_cu[ma]['tieu_de']}")
    for ma in sorted(map_cu.keys() & map_moi.keys()):
        a, b = map_cu[ma], map_moi[ma]
        da_in = set()
        goc_a, goc_b = a.get("chu_goc") or {}, b.get("chu_goc") or {}
        for cot in dict.fromkeys((*goc_a.keys(), *goc_b.keys())):
            va, vb = goc_a.get(cot), goc_b.get(cot)
            if va != vb:
                khac.append(f"~ {ma} [{cot}]: {va!r} -> {vb!r}")
                da_in.add(cot)
        if not da_in:
            for k in TRUONG_SO:
                if a.get(k) != b.get(k):
                    khac.append(f"~ {ma} [{k}]: {a.get(k)!r} -> {b.get(k)!r}")
    return khac


def main(argv=None):
    ap = argparse.ArgumentParser(description="Tải lại Google Sheet nhà đất và so sánh với bản đang lưu.")
    ap.add_argument("--thay", action="store_true", help="Ghi đè goc/*.csv và dựng lại bds.sqlite")
    ap.add_argument("--sheet-id", default=SHEET_ID, help="ID Google Sheet cần tải")
    ap.add_argument("--ngay", default=date.today().isoformat(), help="Ngày tải lưu vào bảng thong_tin (YYYY-MM-DD)")
    args = ap.parse_args(argv)

    with tempfile.TemporaryDirectory() as td:
        tam = tai_ve(td, args.sheet_id)
        moi, tong = nap_du_lieu.doc_csv(tam)

        co_ban_cu = all((GOC / ten).exists() for ten, _ in TABS)
        if co_ban_cu:
            cu, _ = nap_du_lieu.doc_csv(GOC)
            khac = so_sanh(cu, moi)
            if khac:
                print(f"Phát hiện {len(khac)} khác biệt:")
                print("\n".join(khac))
            else:
                print("Không có khác biệt so với bản đang lưu.")
        else:
            print(f"Chưa có bản cũ trong goc/; bản tải về có {len(moi)} tin.")

        print("\n".join(nap_du_lieu.bao_cao(moi, tong)))

        if not args.thay:
            print("Chưa ghi đè dữ liệu. Thêm --thay để cập nhật goc/ và bds.sqlite.")
            return 0

        GOC.mkdir(parents=True, exist_ok=True)
        for ten, _ in TABS:
            dich = GOC / ten
            tep_tam = GOC / f"{ten}.moi"
            shutil.copyfile(tam / ten, tep_tam)
            os.replace(tep_tam, dich)
        nap_du_lieu.ghi(moi, ngay=args.ngay)
        print(f"Đã cập nhật goc/ và bds.sqlite ({len(moi)} tin, ngày tải {args.ngay}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
