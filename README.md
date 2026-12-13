# Noor — Zafar ki Apni AI Character ✨

Stonic AI se advanced: character + cinema + **asal kaam**.
Awaz me baat, personality, emotion (mood auto decide hota hai — kab pyar, kab halka gussa,
kab samjhana), yaad (memory), aur PC control.

## Chalane ka tareeqa (Windows)

1. Python install karo (python.org) — "Add to PATH" tick karna.
2. `.env.example` ko copy karke `.env` naam do, us me apni Gemini API key daalo
   (free key: https://aistudio.google.com/apikey).
   **Key sirf .env me rahegi — code ya zip me kabhi share mat karna.**
3. `run.bat` double-click karo.
4. Browser khulega: http://localhost:8000 — Chrome use karo (voice input ke liye).
5. Mic dabao aur bolo, ya likh kar bhejo.

## Kya kya kar sakti hai (Phase 1+2)

- Roman Urdu / English me natural baat, **female + male dono awazein** (upar toggle).
- **Emotion engine:** mood khud decide karti hai — pyar, khushi, samjhana, halka dost wala
  gussa, mazaaq, fikar. Mood ke hisaab se awaz ka andaz aur orb ka rang badalta hai.
- **Yaad:** tumhari baatein yaad rakhti hai (noor_memory.db, sirf tumhare PC par).
- **PC control:** "Notepad kholo", "Chrome kholo", "YouTube par Atif Aslam lagao",
  "Google par ye search karo", "Desktop par note banao", "Screenshot lo", "PC lock karo".
- Shutdown/restart jese critical kaam pehle permission mangti hai.

## Files

- `app.py` — server (FastAPI)
- `brain.py` — dimaag: Gemini + personality + emotion engine
- `memory.py` — yaad (SQLite)
- `skills.py` — haath: PC control
- `static/index.html` — chehra: particle orb UI

## Aage ke phases

- Phase 3: push-to-talk har app se, floating bar
- Phase 4: asal worker — documents, code help, research, study/viva mode, subah briefing
- Phase 5: wake word ("Noor!"), phone remote, screen awareness, Gemini Live real-time voice
