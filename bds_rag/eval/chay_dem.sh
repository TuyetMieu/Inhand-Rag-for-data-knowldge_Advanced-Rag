#!/usr/bin/env bash
cd /d/group_project_v2/bds_rag
export TQDM_DISABLE=1
PY=".venv/Scripts/python -X utf8"
buoc() { echo "== $(date +%H:%M:%S) BẮT ĐẦU $*"; $PY "$@"; echo "== $(date +%H:%M:%S) XONG $* (mã $?)"; }
buoc -m eval.run_eval G;        buoc -m eval.metrics G
buoc -m eval.run_eval D;        buoc -m eval.metrics D
buoc -m eval.run_eval A --naive; buoc -m eval.metrics A
buoc -m eval.metrics B
buoc -m eval.run_eval C;        buoc -m eval.metrics C
buoc -m eval.run_eval F;        buoc -m eval.metrics F
buoc -m eval.run_eval E;        buoc -m eval.metrics E
echo "== $(date +%H:%M:%S) HẾT CHUỖI"
