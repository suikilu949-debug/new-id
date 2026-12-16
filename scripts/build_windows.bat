@echo off
rem Builds standalone desktop Identity Theft executables with the branded startup screen.
rem Needs: pip install -r requirements-desktop.txt pyinstaller
cd /d "%~dp0.."
set ROOT=%CD%
python -m PyInstaller "%ROOT%\engine\desktop.py" --name IdentityTheft --onedir --noconfirm --clean ^
  --icon "%ROOT%\assets\icon.ico" ^
  --distpath "%ROOT%\build_out\dist" --workpath "%ROOT%\build_out\work" --specpath "%ROOT%\build_out" ^
  --paths "%ROOT%\engine" ^
  --add-data "%ROOT%\vendor;vendor" --add-data "%ROOT%\ui;ui" --add-data "%ROOT%\assets;assets" --add-data "%ROOT%\engine\workers;engine\workers" ^
  --add-data "%ROOT%\engine\xbox_cloud\windows;xbox_cloud/windows" --add-data "%ROOT%\NOTICE;." --add-data "%ROOT%\LICENSE;." --add-data "%ROOT%\CREDITS.md;." --add-data "%ROOT%\README.md;." ^
  --hidden-import app --hidden-import money --hidden-import garlic --hidden-import savedit --hidden-import statnames ^
  --hidden-import PySide6.QtWebEngineCore --hidden-import PySide6.QtWebEngineWidgets --collect-all PySide6 ^
  --hidden-import charlooks --hidden-import charlookshash --hidden-import charlooksnpc ^
  --hidden-import sqlite3 --hidden-import ipaddress --hidden-import select --hidden-import uuid --hidden-import hashlib ^
  --hidden-import tempfile --hidden-import argparse --hidden-import contextlib --hidden-import stat --hidden-import zipfile ^
  --hidden-import runpy --hidden-import urllib.parse ^
  --hidden-import xbox_cloud.controller --hidden-import xbox_cloud.native_bridge --hidden-import xbox_cloud.storage --hidden-import xbox_cloud.transport ^
  --collect-all cryptography --collect-all psutil

rem Also build a standalone executable. The onedir build above remains useful for debugging and updates.
python -m PyInstaller "%ROOT%\engine\desktop.py" --name IdentityTheft --onefile --noconfirm --clean ^
  --icon "%ROOT%\assets\icon.ico" ^
  --distpath "%ROOT%\build_out\dist-onefile" --workpath "%ROOT%\build_out\work-onefile" --specpath "%ROOT%\build_out" ^
  --paths "%ROOT%\engine" ^
  --add-data "%ROOT%\vendor;vendor" --add-data "%ROOT%\ui;ui" --add-data "%ROOT%\assets;assets" --add-data "%ROOT%\engine\workers;engine\workers" ^
  --add-data "%ROOT%\engine\xbox_cloud\windows;xbox_cloud/windows" --add-data "%ROOT%\NOTICE;." --add-data "%ROOT%\LICENSE;." --add-data "%ROOT%\CREDITS.md;." --add-data "%ROOT%\README.md;." ^
  --hidden-import app --hidden-import money --hidden-import garlic --hidden-import savedit --hidden-import statnames ^
  --hidden-import PySide6.QtWebEngineCore --hidden-import PySide6.QtWebEngineWidgets --collect-all PySide6 ^
  --hidden-import charlooks --hidden-import charlookshash --hidden-import charlooksnpc ^
  --hidden-import sqlite3 --hidden-import ipaddress --hidden-import select --hidden-import uuid --hidden-import hashlib ^
  --hidden-import tempfile --hidden-import argparse --hidden-import contextlib --hidden-import stat --hidden-import zipfile ^
  --hidden-import runpy --hidden-import urllib.parse ^
  --hidden-import xbox_cloud.controller --hidden-import xbox_cloud.native_bridge --hidden-import xbox_cloud.storage --hidden-import xbox_cloud.transport ^
  --collect-all cryptography --collect-all psutil

echo.
echo Built:
echo   %ROOT%\build_out\dist\IdentityTheft\IdentityTheft.exe
echo   %ROOT%\build_out\dist-onefile\IdentityTheft.exe
