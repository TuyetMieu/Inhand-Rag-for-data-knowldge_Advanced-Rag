import struct

import docx
import olefile


def doc_text(path):
    with olefile.OleFileIO(path) as o:
        wd = o.openstream("WordDocument").read()
        flags0 = struct.unpack_from("<H", wd, 0x0A)[0]
        table = o.openstream("1Table" if flags0 & 0x0200 else "0Table").read()
    flags = struct.unpack_from("<H", wd, 0x0A)[0]
    if flags & 0x0100:
        raise ValueError("file .doc được mã hóa")
    fc_clx, lcb_clx = struct.unpack_from("<II", wd, 0x01A2)
    clx = table[fc_clx:fc_clx + lcb_clx]
    i = 0
    while clx[i] == 0x01:
        i += 3 + struct.unpack_from("<h", clx, i + 1)[0]
    if clx[i] != 0x02:
        raise ValueError("không tìm thấy Pcdt")
    lcb = struct.unpack_from("<I", clx, i + 1)[0]
    plc = clx[i + 5:i + 5 + lcb]
    n = (lcb - 4) // 12
    cps = struct.unpack_from(f"<{n + 1}I", plc, 0)
    out = []
    for k in range(n):
        pcd = plc[4 * (n + 1) + 8 * k: 4 * (n + 1) + 8 * (k + 1)]
        fc = struct.unpack_from("<I", pcd, 2)[0]
        cnt = cps[k + 1] - cps[k]
        if fc & 0x40000000:
            off = (fc & 0x3FFFFFFF) // 2
            out.append(wd[off:off + cnt].decode("cp1252", "replace"))
        else:
            out.append(wd[fc:fc + 2 * cnt].decode("utf-16-le", "replace"))
    text = "".join(out)
    res, depth, skip = [], 0, []
    for ch in text:
        if ch == "\x13":
            depth += 1
            skip.append(True)
        elif ch == "\x14" and skip:
            skip[-1] = False
        elif ch == "\x15" and skip:
            skip.pop()
            depth -= 1
        elif not (skip and skip[-1]):
            res.append(ch)
    return "".join(res)


def doc_to_docx(src, out):
    text = doc_text(src)
    d = docx.Document()
    for para in text.replace("\x0b", "\n").replace("\x0c", "\r").split("\r"):
        para = para.replace("\x07\x07", "\x07").strip("\x07")
        line = " | ".join(x.strip() for x in para.split("\x07"))
        line = "".join(c for c in line if c in "\t\n" or ord(c) >= 32)
        d.add_paragraph(line)
    d.save(out)
    return len(text)
