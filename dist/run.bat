@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo 正在创建虚拟环境...
    python -m venv .venv
    if errorlevel 1 (
        echo 未找到 python，请先安装 Python 3.10+
        pause
        exit /b 1
    )
    call .venv\Scripts\activate.bat
    python -m pip install -U pip
    pip install -r requirements.txt
) else (
    call .venv\Scripts\activate.bat
)

echo.
echo 启动题库检索：浏览器将自动打开 http://localhost:8501
echo 按 Ctrl+C 停止
echo.
streamlit run app.py --server.headless true
