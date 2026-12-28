@echo off
rem Double-click to start. The first start needs internet access to install the requirements.
cd /d "%~dp0"
set "ENVDIR=%LOCALAPPDATA%\pancreas-morphometry"
if not exist "%ENVDIR%\Scripts\python.exe" py -3 -m venv "%ENVDIR%" || (echo Please install Python 3.10 or later from python.org & pause & exit /b 1)
echo Checking the requirements. The first time can take a few minutes...
"%ENVDIR%\Scripts\python.exe" -m pip install -r requirements.txt || (echo Installation failed. Please check the internet connection. & pause & exit /b 1)
"%ENVDIR%\Scripts\python.exe" -m streamlit run app.py
pause
