@echo off
rem Mở app InHand RAG. Chạy hoàn toàn trên máy: không Ollama, không máy chủ Qdrant, không mở cổng mạng.
cd /d "%~dp0"
set PYTHONPATH=%~dp0src
set HF_HOME=%~dp0.cache\huggingface
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
set LLM_BACKEND=llamacpp
set OLLAMA_MODELS=%~dp0models
start "" ".venv\Scripts\pythonw.exe" -m inhand_rag.app
