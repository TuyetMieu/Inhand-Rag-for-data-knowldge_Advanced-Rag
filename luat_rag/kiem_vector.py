import json
import random
import sys
import time

import numpy as np

from luat_rag.kho import NGUON, MaHoa

if __name__ == "__main__":
    t = time.time()
    m = MaHoa(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"nạp {time.time() - t:.1f}s trên {m.tb}")
    meta = [json.loads(x) for x in open(NGUON / "embeddings_metadata.jsonl", encoding="utf-8")]
    goc = np.load(NGUON / "embeddings.npy")
    i = random.Random(0).sample(range(len(meta)), 64)
    t = time.time()
    moi = m.tai_lieu([meta[j]["text"][meta[j]["embedding_char_start"]:meta[j]["embedding_char_end"]] for j in i])
    c = (moi * goc[i]).sum(1)
    print(f"64 đoạn {time.time() - t:.1f}s; cosine với vector của repo: thấp nhất {c.min():.6f}, trung bình {c.mean():.6f}")
    m.cau(["khởi động"])
    t = time.time()
    for _ in range(5):
        m.cau(["đặt cọc mua nhà mà bên bán không bán nữa thì xử lý thế nào"])
    print(f"một câu hỏi {(time.time() - t) / 5 * 1000:.0f} ms")
    raise SystemExit(0 if c.min() > .999 else 1)
