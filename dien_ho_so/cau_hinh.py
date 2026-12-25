import os
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parent
BDS_RAG = GOC.parent / "bds_rag"
DU_LIEU = GOC / "du_lieu"
DANH_MUC = DU_LIEU / "danh_muc_mau.json"
KHO_TAI_LIEU = Path(os.getenv("DIEN_HO_SO_KHO") or GOC / "kho_tai_lieu")

if str(BDS_RAG) not in sys.path:
    sys.path.insert(0, str(BDS_RAG))


def hom_nay():
    import datetime
    return datetime.date.today()
