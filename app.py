"""Noor — Zafar ki apni AI character. Chalao: python app.py  phir browser me http://localhost:8000"""
import asyncio
import io
import os
import webbrowser
from pathlib import Path

# .env parho (API key yahin rehti hai, code me kabhi nahi)
_env = Path(__file__).parent / ".env"
if _env.exists():
    for line in _env.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

import edge_tts
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

import brain
import memory
import skills

app = FastAPI(title="Noor AI Character")
memory.seed()
state = {"mood": "normal", "pending_critical": None}
NOOR_PIN = os.getenv("NOOR_PIN", "")  # Live version par PIN lazmi, taake key koi aur use na kare


def check_pin(pin: str | None):
    if NOOR_PIN and pin != NOOR_PIN:
        raise HTTPException(status_code=401, detail="PIN ghalat hai")

# Dono awazein: female + male (Urdu Pakistani + English)
VOICES = {
    "female": "ur-PK-UzmaNeural",
    "male": "ur-PK-AsadNeural",
}


class ChatIn(BaseModel):
    text: str
    voice: str = "female"


class TTSIn(BaseModel):
    text: str
    voice: str = "female"
    mood: str = "normal"
    voice_name: str | None = None  # test ke liye specific Gemini voice
    tts_model: str | None = None   # test ke liye specific TTS model


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/chat")
def chat(inp: ChatIn, x_noor_pin: str | None = Header(default=None)):
    check_pin(x_noor_pin)
    text = inp.text.strip()
    if not text:
        return JSONResponse({"reply": "", "mood": state["mood"]})

    # Critical action ki confirmation
    if state["pending_critical"]:
        action = state["pending_critical"]
        state["pending_critical"] = None
        if any(w in text.lower() for w in ["haan", "yes", "kar do", "ok", "theek"]):
            result = skills.run_action(action)
            reply = result
            memory.save_chat("Zafar", text)
            memory.save_chat("Noor", reply)
            return {"reply": reply, "mood": "normal", "color": brain.MOODS["normal"]["color"]}
        reply = "Theek hai Zafar, cancel kar diya. Fikar mat karo."
        memory.save_chat("Zafar", text)
        memory.save_chat("Noor", reply)
        return {"reply": reply, "mood": "pyar", "color": brain.MOODS["pyar"]["color"]}

    result = brain.think(text, memory.history(), memory.memories(), state["mood"])
    state["mood"] = result["mood"]
    reply = result["reply"]

    if result.get("remember"):
        memory.remember(result["remember"])

    action = result.get("action")
    if action:
        if action.get("type") in skills.CRITICAL:
            state["pending_critical"] = action
            reply += " Pakka kar dun? 'Haan' bolo to kar dungi."
        else:
            reply += " " + skills.run_action(action)

    memory.save_chat("Zafar", text)
    memory.save_chat("Noor", reply)
    return {"reply": reply, "mood": state["mood"],
            "color": brain.MOODS[state["mood"]]["color"]}


# Stonic se zyada calm + lovely awaz: Gemini native TTS (wahi key, free tier)
GEMINI_VOICES = {"female": "Vindemiatrix", "male": "Puck"}  # Vindemiatrix=gentle, Puck=friendly
TTS_MODELS = ["gemini-2.5-flash-preview-tts", "gemini-3.1-flash-tts-preview"]
MOOD_STYLE = {
    "normal": "very soft, calm and sweet, full of warmth and affection",
    "pyar": "extremely soft, loving and tender, like whispering to someone you adore",
    "khush": "soft and sweet with a happy smile in the voice, gentle excitement",
    "samjhana": "calm, patient and sweet, explaining gently with love",
    "naraz": "softly annoyed but still sweet and caring, a cute gentle scolding",
    "mazahiya": "soft, sweet and playful, teasing lovingly with a gentle giggle",
    "fikarmand": "very tender and concerned, soft and caring, full of love",
}


def gemini_tts(text: str, voice: str, mood: str, model: str | None = None) -> bytes | None:
    """Gemini TTS se WAV audio. Fail ho to None (edge-tts fallback chalega)."""
    import base64
    import wave

    import requests as rq

    key = os.getenv("GEMINI_API_KEY", "")
    if not key:
        return None
    style = MOOD_STYLE.get(mood, MOOD_STYLE["normal"])
    prompt = (
        f"Speak {style}, slowly and calmly, close to the microphone, "
        f"like a loving girlfriend talking gently to the person she cares about most. "
        f"Natural Pakistani Urdu accent. The text is Roman Urdu mixed with English — "
        f"pronounce it exactly like a Pakistani girl speaking Roman Urdu naturally, "
        f"with deep real emotion in every word:\n\n{text}"
    )
    for model in ([model] if model else TTS_MODELS):
        try:
            r = rq.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                    },
                },
                timeout=40,
            )
            if not r.ok:
                continue
            part = r.json()["candidates"][0]["content"]["parts"][0]
            pcm = base64.b64decode(part["inlineData"]["data"])
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(pcm)
            return buf.getvalue()
        except Exception:
            continue
    return None


@app.post("/tts")
async def tts(inp: TTSIn, x_noor_pin: str | None = Header(default=None)):
    check_pin(x_noor_pin)
    # Pehle Gemini emotional voice, fail ho to edge-tts
    audio = await asyncio.to_thread(
        gemini_tts, inp.text,
        inp.voice_name or GEMINI_VOICES.get(inp.voice, "Vindemiatrix"), inp.mood,
        inp.tts_model)
    if audio:
        return StreamingResponse(io.BytesIO(audio), media_type="audio/wav")

    voice = VOICES.get(inp.voice, VOICES["female"])
    style = brain.MOODS.get(inp.mood, brain.MOODS["normal"])

    async def gen():
        comm = edge_tts.Communicate(inp.text, voice,
                                    rate=style["rate"], pitch=style["pitch"])
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                yield chunk["data"]

    return StreamingResponse(gen(), media_type="audio/mpeg")


@app.get("/memory")
def show_memory():
    return {"memories": memory.memories(100)}


if __name__ == "__main__":
    import uvicorn
    print("Noor jag rahi hai... http://localhost:8000")
    webbrowser.open("http://localhost:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
