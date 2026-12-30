@echo off
cd /d "%~dp0"
py -3.11 -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install torch==2.10.0 --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
if not exist .env copy .env.example .env
echo Instalasi selesai. Isi .env atau masukkan API key di Pengaturan Admin.
echo Jalankan run_bloopai.bat.
pause
exit /b 0
:failed
echo Instalasi belum selesai. Periksa pesan error di atas dan README.md.
pause
exit /b 1
