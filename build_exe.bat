@echo off
rem Builds Mico.exe: one file, no console, lightweight (~50 MB, without heavy ML/voice packages).
cd /d "%~dp0"
where py >nul 2>nul && (set "PY=py -3" & goto python_ready)
set "PY=python"
:python_ready
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)"
if errorlevel 1 (echo Mico requires Python 3.11 or newer. & pause & exit /b 1)
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (echo Could not install requirements. & pause & exit /b 1)
set "DATA="
set "ICON="
if exist "assets\mico.ico" set "ICON=--icon assets\mico.ico"
if exist "assets" set "DATA=%DATA% --add-data assets;assets"
if exist "knowledge" set "DATA=%DATA% --add-data knowledge;knowledge"
if exist "data" set "DATA=%DATA% --add-data data;data"
%PY% -m PyInstaller --noconsole --onefile --clean --name Mico %DATA% %ICON% --manifest Mico.manifest ^
  --hidden-import win32crypt --hidden-import win32com.client --hidden-import pythoncom --hidden-import pywintypes ^
  --exclude-module tkinter --exclude-module torch --exclude-module torchaudio --exclude-module torchcodec ^
  --exclude-module TTS --exclude-module faster_whisper --exclude-module ctranslate2 --exclude-module onnxruntime ^
  --exclude-module scipy --exclude-module numpy --exclude-module transformers --exclude-module sounddevice ^
  --exclude-module soundfile --exclude-module ko_speech_tools --exclude-module matplotlib --exclude-module librosa ^
  --exclude-module numba --exclude-module piper --exclude-module edge_tts mico.py
if errorlevel 1 (echo Build failed. See the messages above. & pause & exit /b 1)
echo.
echo Done: dist\Mico.exe
pause
