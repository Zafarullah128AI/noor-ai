@echo off
title Noor AI Character
cd /d %~dp0
if not exist .env (
  echo Noor ki pehli dafa setup: apni Gemini API key paste karo
  echo Key yahan se milegi free: https://aistudio.google.com/apikey
  set /p NOORKEY=Key paste karke Enter dabao: 
  echo GEMINI_API_KEY=%NOORKEY%> .env
  echo GEMINI_MODEL=gemini-3.5-flash-lite>> .env
  echo Key save ho gayi, ab dobara nahi mangegi.
)
echo Noor jag rahi hai...
pip install -r requirements.txt -q
pip install playwright pyautogui pyperclip -q
playwright install chromium
python app.py
pause
