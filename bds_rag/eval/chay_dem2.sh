#!/usr/bin/env bash
cd /d/group_project_v2/bds_rag
export TQDM_DISABLE=1
PY=".venv/Scripts/python -X utf8"
buoc() { echo "== $(date +%H:%M:%S) BẮT ĐẦU $*"; $PY "$@"; echo "== $(date +%H:%M:%S) XONG $* (mã $?)"; }
buoc -m eval.run_eval A
buoc -m eval.run_eval F; buoc -m eval.metrics F
buoc -m eval.metrics A
buoc -m eval.metrics B
echo "== $(date +%H:%M:%S) HẾT CHUỖI"
