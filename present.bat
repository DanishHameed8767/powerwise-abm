@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -m streamlit run demo.py --server.address 127.0.0.1 --server.port 8507 --server.headless true --browser.gatherUsageStats false
) else (
  python -m streamlit run demo.py --server.address 127.0.0.1 --server.port 8507 --server.headless true --browser.gatherUsageStats false
)
pause
