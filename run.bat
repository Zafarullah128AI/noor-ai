@echo off
title Noor AI Character
cd /d %~dp0
echo Noor jag rahi hai...
pip install -r requirements.txt -q
pip install playwright pyautogui pyperclip -q
playwright install chromium
python app.py
pause
