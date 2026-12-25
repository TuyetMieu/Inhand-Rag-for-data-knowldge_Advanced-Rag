@echo off
cd /d "%~dp0.."
start "" "bds_rag\.venv\Scripts\pythonw.exe" -X utf8 -m so_sanh_model.ung_dung
