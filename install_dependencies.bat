@echo off
setlocal
cd /d "%~dp0"
echo ==============================================
echo Khaled AI Creative Studio - Developer setup
echo ==============================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.10-3.12 was not found. Install 64-bit Python and enable "Add Python to PATH".
  pause
  exit /b 1
)
py -3 -m venv .venv
if errorlevel 1 goto fail
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto fail
python -m pip install -r requirements.txt
if errorlevel 1 goto fail
python -c "import PySide6, cv2, numpy; print('Core dependencies OK')"
if errorlevel 1 goto fail
python -c "import mediapipe; print('Hand tracking dependency OK')"
if errorlevel 1 echo WARNING: MediaPipe install/import failed; camera preview may work but hand tracking will not.
echo Setup finished. Run run_app.bat or: .venv\Scripts\python.exe main.py
pause
exit /b 0
:fail
echo Dependency setup failed. Read the error above; check Python version and internet access.
pause
exit /b 1
