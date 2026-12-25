import hashlib
import json
import subprocess
import sys
from pathlib import Path

THU_MUC = Path(__file__).resolve().parent
CAN = {"google/embeddinggemma-2": "embeddinggemma-2", "jinaai/jina-reranker-v3.5": "jina-reranker-v3.5"}


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def lay(repo):
    ds = json.loads((THU_MUC / "nguon/artifacts_manifest.json").read_text(encoding="utf-8"))
    for t in ds["files"]:
        dau = next((k for k in CAN if "models--" + k.replace("/", "--") + "/" in t.get("destination", "")), None)
        if not dau:
            continue
        dich = THU_MUC / "mo_hinh" / CAN[dau] / t["destination"].split("/snapshots/")[1].split("/", 1)[1]
        if dich.exists() and dich.stat().st_size == t["bytes"] and sha(dich) == t["sha256"]:
            print("đã có ", dich.name)
            continue
        dich.parent.mkdir(parents=True, exist_ok=True)
        tam = dich.with_name(dich.name + ".tam")
        with open(tam, "wb") as ra:
            for p in t["parts"]:
                lfs = Path(repo, ".git/lfs/objects", p["sha256"][:2], p["sha256"][2:4], p["sha256"])
                ra.write(lfs.read_bytes() if lfs.exists() else subprocess.run(
                    ["git", "-C", str(repo), "show", "HEAD:" + p["path"]], capture_output=True, check=True).stdout)
        if tam.stat().st_size != t["bytes"] or sha(tam) != t["sha256"]:
            tam.unlink()
            raise SystemExit(f"Sai SHA-256: {dich}. Chạy lại git lfs fetch.")
        tam.replace(dich)
        print("đạt   ", dich.relative_to(THU_MUC), t["bytes"])


if __name__ == "__main__":
    lay(sys.argv[1])
