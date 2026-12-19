@echo off
REM Untuk menjalankan tanpa .exe (butuh Python 3.11+ terpasang)
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
)
.venv\Scripts\python app\main.py
