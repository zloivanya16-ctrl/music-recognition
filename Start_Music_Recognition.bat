@echo off
if exist "%~dp0dist\MusicRecognition.exe" (
    start "" "%~dp0dist\MusicRecognition.exe"
    exit /b
)
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0desktop.py"
    exit /b
)
start "" pythonw.exe "%~dp0desktop.py"
