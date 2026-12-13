@echo off
title Noor AI Character
cd /d %~dp0
echo Noor jag rahi hai...
pip install -r requirements.txt -q
python app.py
pause
