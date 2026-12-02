@echo off
chcp 65001 >nul
title KustBooster - сборка
cd /d "%~dp0app"

echo [1/3] Проверяю Python...
python --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo Python не найден. Установи его с python.org и поставь галочку "Add Python to PATH",
  echo потом запусти этот файл снова.
  pause
  exit /b 1
)

echo [2/3] Ставлю библиотеки (один раз, нужен интернет)...
python -m pip install --upgrade pip >nul 2>&1
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Не удалось поставить библиотеки. Проверь интернет и запусти снова.
  pause
  exit /b 1
)
python make_icon.py

echo [3/3] Собираю KustBooster.exe (займёт 1-3 минуты)...
python -m PyInstaller --noconfirm --onefile --noconsole --name KustBooster --icon icon.ico ^
  --add-data "logo.png;." --add-data "icon.ico;." ^
  --collect-all customtkinter --collect-all pycaw --hidden-import win32timezone kustbooster.py
if errorlevel 1 (
  echo.
  echo Сборка не удалась. Скопируй текст ошибки выше и пришли мне.
  pause
  exit /b 1
)

copy /y dist\KustBooster.exe "%~dp0KustBooster.exe" >nul
echo.
echo ГОТОВО! Файл KustBooster.exe лежит рядом с этим файлом. Его можно кинуть куда угодно и запускать.
pause
