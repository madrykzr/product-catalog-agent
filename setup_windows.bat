@echo off
setlocal
cd /d "%~dp0"
echo === Looking for Python 3.10 to 3.13 ===
set "PY="
for %%V in (3.12 3.13 3.11 3.10) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo Python 3.10 to 3.13 not found. Install Python 3.12 from python.org, then run this again.
  pause
  exit /b 1
)
%PY% --version
echo === Creating virtual environment .venv ===
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
if errorlevel 1 goto fail
echo === Installing packages. First time can take several minutes ===
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 goto fail
if not exist .env copy .env.example .env >nul
echo.
echo Setup finished. Next: put your Gemini key in the .env file, then run run_all.bat
pause
exit /b 0
:fail
echo.
echo Setup FAILED. Take a photo of the error above.
pause
exit /b 1
