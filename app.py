"""Noor — Zafar ki apni AI character. Chalao: python app.py  phir browser me http://localhost:8000"""
import asyncio
import io
import os
import requests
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
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

import brain
import coder
import memory
import skills
import tools

app = FastAPI(title="Noor JARVIS — Full AI Agent")
memory.seed()
states = {}  # user_id -> {"mood": ..., "pending_critical": ...} (har phone alag)
NOOR_PIN = os.getenv("NOOR_PIN", "")  # Live version par PIN lazmi, taake key koi aur use na kare


def check_pin(pin: str | None):
    # Private mode: NOOR_PIN set ho to sahi PIN lazmi (Zafar ki marzi 17 Dec)
    expected = os.getenv("NOOR_PIN", "")
    if expected and pin != expected:
        raise HTTPException(status_code=401, detail="PIN ghalat hai")

# Dono awazein: female + male (Urdu Pakistani + English)
VOICES = {
    "female": "ur-PK-UzmaNeural",
    "male": "ur-PK-AsadNeural",
}


class ChatIn(BaseModel):
    text: str
    voice: str = "female"
    user_id: str = "zafar"
    name: str = "Zafar"
    # Phone/browser me permanent save reminders (Vercel /tmp cold start par reset hota hai)
    reminders: list[dict] | None = None
    # Phone me save chat/memory (server reset ho to bhi Noor ko yaad rahe)
    client_history: list[dict] | None = None
    client_memories: list[str] | None = None


class TTSIn(BaseModel):
    text: str
    voice: str = "female"
    mood: str = "normal"
    voice_name: str | None = None  # test ke liye specific Gemini voice
    tts_model: str | None = None   # test ke liye specific TTS model


@app.get("/static/noor-avatar.webp")
def avatar():
    return FileResponse(Path(__file__).parent / "static" / "noor-avatar.webp",
                        media_type="image/webp")


@app.get("/manifest.json")
def manifest():
    from fastapi.responses import JSONResponse
    return JSONResponse({"name": "Noor AI", "short_name": "Noor", "start_url": "/",
        "display": "standalone", "background_color": "#0b1020", "theme_color": "#0b1020",
        "icons": [{"src": "/static/noor-avatar.webp", "sizes": "512x512", "type": "image/webp"}]})


@app.get("/sw.js")
def service_worker():
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(
        "self.addEventListener('install',e=>self.skipWaiting());"
        "self.addEventListener('activate',e=>e.waitUntil(clients.claim()));"
        "self.addEventListener('fetch',e=>{});"
        "self.addEventListener('notificationclick',e=>{e.notification.close();clients.openWindow('/');});",
        media_type="application/javascript")


@app.get("/live")
def live_page():
    return FileResponse(Path(__file__).parent / "static" / "live.html",
                        headers={"Cache-Control": "no-store"})


@app.get("/live-key")
def live_key():
    # Gemini Live key sirf PC (local) version me — website par kabhi nahi
    if os.getenv("VERCEL"):
        return {"key": ""}
    return {"key": os.getenv("GEMINI_API_KEY", "")}


@app.get("/")
def home():
    # Cache band: phone par hamesha latest Noor khule, purani screen na atke
    return FileResponse(Path(__file__).parent / "static" / "index.html",
                        headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.post("/chat")
def chat(inp: ChatIn, x_noor_pin: str | None = Header(default=None)):
    check_pin(x_noor_pin)
    text = inp.text.strip()
    uid = (inp.user_id or "zafar")[:64]
    name = (inp.name or "Zafar")[:40]
    state = states.setdefault(uid, {"mood": "normal", "pending_critical": None})
    if not text:
        return JSONResponse({"reply": "", "mood": state["mood"]})

    # Critical action ki confirmation
    if state["pending_critical"]:
        action = state["pending_critical"]
        state["pending_critical"] = None
        if any(w in text.lower() for w in ["haan", "yes", "kar do", "ok", "theek"]):
            result = skills.run_action(action)
            reply = result
            memory.save_chat(uid, name, text)
            memory.save_chat(uid, "Noor", reply)
            return {"reply": reply, "mood": "normal", "color": brain.MOODS["normal"]["color"]}
        reply = "Theek hai Zafar, cancel kar diya. Fikar mat karo."
        memory.save_chat(uid, name, text)
        memory.save_chat(uid, "Noor", reply)
        return {"reply": reply, "mood": "pyar", "color": brain.MOODS["pyar"]["color"]}

    hist = inp.client_history[-20:] if inp.client_history else memory.history(uid)
    mems = list(dict.fromkeys((inp.client_memories or []) + memory.memories(uid)))[:60]
    result = brain.think(text, hist, mems, state["mood"], name)
    state["mood"] = result["mood"]
    reply = result["reply"]

    if result.get("remember"):
        memory.remember(uid, result["remember"])

    action = result.get("action")
    client_action = None
    panel = None
    # JARVIS agent loop: Noor khud plan karke ek ke baad ek tool chalati hai (max 3 rounds),
    # result dekh kar agla step decide karti hai — bilkul asal agent ki tarah
    tool_history = ""
    for _round in range(3):
        if not (action and action.get("type") in tools.SERVER_TOOLS):
            break
        if action["type"] in ("web_research", "deep_research"):
            # Pehle Google grounding (asal Google search), fail ho to apna search engine
            gtext, glinks = brain.grounded_research(str((action.get("args") or {}).get("query", "")))
            if gtext:
                tool_result = "GOOGLE SEARCH RESEARCH:\n" + gtext + "\nSources: " + \
                    ", ".join(l["title"] + " (" + l["url"] + ")" for l in glinks)
                if glinks:
                    panel = {"kind": "research",
                             "title": "🌐 Browsing: " + str((action.get("args") or {}).get("query", "")),
                             "links": glinks[:5]}
            else:
                tool_result = tools.run_tool(action["type"], action.get("args") or {})
        else:
            tool_result = tools.run_tool(action["type"], action.get("args") or {})
        if action["type"] in ("web_research", "deep_research", "read_website", "analyze_website"):
            import re as _re
            links = [{"title": t.strip()[:90], "url": u} for t, u in
                     _re.findall(r"- (.+?): .*?\(Source: (https?://[^)]+)\)", tool_result)]
            if action["type"] == "read_website":
                links = [{"title": "Website kholo", "url": str((action.get("args") or {}).get("url", ""))}]
            if links:
                panel = {"kind": "research",
                         "title": "🌐 Browsing: " + str((action.get("args") or {}).get("query") or (action.get("args") or {}).get("url", "")),
                         "links": links[:5]}
        tool_history += f"\n\n[Tool: {action['type']}]\n" + tool_result[:7000]
        result2 = brain.think(text, hist, mems,
                              state["mood"], name, tool_result=tool_history)
        state["mood"] = result2["mood"]
        reply = result2["reply"]
        if result2.get("remember"):
            memory.remember(uid, result2["remember"])
        action = result2.get("action")

    # Rounds khatam: jo maloomat mili usi par final jawab lazmi do (adhura nahi chhorna)
    if tool_history and action and action.get("type") in tools.SERVER_TOOLS | {"open_app", "open_url", "web_search"}:
        result3 = brain.think(text + " [Ab final jawab do jo maloomat mili hai usi par, koi tool/action mat mango, action null rakho]",
                              memory.history(uid), memory.memories(uid), state["mood"], name,
                              tool_result=tool_history)
        state["mood"] = result3["mood"]
        reply = result3["reply"]
        action = None

    client_action = None
    if action:
        atype, aargs = action.get("type"), action.get("args") or {}
        if atype in ("set_reminder", "complete_reminder", "add_expense", "expense_report", "pomodoro", "undo_last", "export_backup", "study_quiz"):
            # Client isay apne phone ke localStorage me permanent save/remove karega
            client_action = {"type": atype, "args": aargs}
        if atype == "set_reminder":
            memory.add_reminder(uid, str(aargs.get("text", "")), str(aargs.get("due_iso") or aargs.get("due", "")))
            reply += f" Reminder save kar liya: {aargs.get('text','')}" + (f" ({aargs['due']})" if aargs.get("due") else "") + "."
        elif atype == "list_reminders":
            # Phone wali list asal hai (server /tmp reset ho sakta hai); na ho to server wali
            rems = inp.reminders if inp.reminders is not None else memory.list_reminders(uid)
            rems = [{"text": str(r.get("text", "")), "due": str(r.get("due", ""))}
                    for r in rems if isinstance(r, dict) and r.get("text")][:50]
            if rems:
                reply += " Tumhare pending kaam: " + "; ".join(
                    r["text"] + (f" ({r['due']})" if r["due"] else "") for r in rems) + "."
            else:
                reply += " Abhi koi pending reminder nahi hai."
        elif atype == "complete_reminder":
            part = str(aargs.get("text", "")).lower()
            ok_client = any(part and part in str(r.get("text", "")).lower()
                            for r in (inp.reminders or []) if isinstance(r, dict))
            ok = memory.complete_reminder(uid, str(aargs.get("text", ""))) or ok_client
            reply += " Ho gaya mark kar diya." if ok else " Ye wala reminder mila nahi."
        elif atype == "make_plan":
            steps = [str(x) for x in (aargs.get("steps") or [])][:12]
            panel = {"kind": "note", "title": "🗂️ Plan: " + str(aargs.get("goal", "")),
                     "text": "\n".join(f"{i+1}. ⬜ {st}" for i, st in enumerate(steps))}
            client_action = {"type": "save_plan", "args": {"goal": str(aargs.get("goal", "")), "steps": steps}}
            reply += " Plan bana liya hai, panel me dekho. Ek ek step karke verify karti jaungi."
        elif atype == "task_history":
            client_action = {"type": "show_history", "args": {}}
            reply += " Tumhare kaamon ka record panel me dikha rahi hoon."
        elif atype == "daily_briefing":
            rems = inp.reminders if inp.reminders is not None else memory.list_reminders(uid)
            rems = [r for r in rems if isinstance(r, dict) and r.get("text")][:10]
            try:
                wx = tools.weather("Shaheed Benazirabad")
            except Exception:
                wx = ""
            lines = [tools.current_time()]
            if wx: lines.append("Weather: " + wx)
            lines.append("Pending kaam: " + ("; ".join(str(r["text"]) + (f" ({r.get('due','')})" if r.get("due") else "") for r in rems) if rems else "koi nahi"))
            panel = {"kind": "note", "title": "🌅 Aaj ki briefing", "text": "\n".join(lines)}
            reply = "Zafar, ye rahi tumhari briefing: " + " | ".join(lines)
        elif atype == "generate_image":
            prompt = str(aargs.get("prompt", text))
            from urllib.parse import quote as _q
            img_url = f"https://image.pollinations.ai/prompt/{_q(prompt)}?width=1024&height=1024&nologo=true"
            panel = {"kind": "image", "title": "🎨 Tasveer ban gayi", "url": img_url,
                     "text": prompt}
            reply = "Zafar, tasveer bana di hai, panel me dekho. Pasand na aaye to batao, dobara bana dungi."
        elif atype == "code_task":
            # Coding agent loop: chalao -> error aaye to Noor khud theek kare (max 3 try)
            code = str(aargs.get("code", ""))
            task_desc = str(aargs.get("task", text))
            ok, output = coder.run_python(code)
            tries = 1
            while not ok and tries < 3:
                fix = brain.think(
                    f"Code task: {task_desc}\nTumhara code:\n{code}\nError: {output}\n"
                    "Code theek karke dobara code_task action me bhejo.",
                    memory.history(uid), memory.memories(uid), state["mood"], name)
                fact = fix.get("action") or {}
                if fact.get("type") != "code_task":
                    break
                code = str((fact.get("args") or {}).get("code", code))
                ok, output = coder.run_python(code)
                tries += 1
            panel = {"kind": "code", "title": f"💻 Coding Agent ({tries} try, {'chal gaya ✅' if ok else 'error ❌'})",
                     "code": code, "output": output}
            reply = (f"Zafar, code likh kar chala bhi diya ({tries} try me). Output: {output[:300]}"
                     if ok else f"Zafar, code {tries} dafa try kiya lekin error aa raha hai: {output[:200]}")
        elif atype == "youtube_search":
            query = str(aargs.get("query", ""))
            results = tools.youtube_search(query, limit=5)
            vid = results[0] if results else None
            if vid:
                client_action = {"type": "youtube_play", "args": {**vid, "query": query}}
                panel = {"kind": "youtube", "title": "▶️ YouTube: " + vid["title"],
                         "video_id": vid["video_id"], "query": query,
                         "results": results}
            else:
                client_action = {"type": "open_url", "args": {"url": "https://www.youtube.com/results?search_query=" + query.replace(" ", "+")}}
                panel = {"kind": "link", "title": "▶️ YouTube search: " + query,
                         "links": [{"title": "YouTube par kholo", "url": client_action["args"]["url"]}]}
        elif atype in ("open_url", "web_search"):
            url = str(aargs.get("url", "")) if atype == "open_url" else \
                "https://www.google.com/search?q=" + str(aargs.get("query", "")).replace(" ", "+")
            client_action = {"type": "open_url", "args": {"url": url}}
            page_text = ""
            if atype == "open_url" and url.startswith("http"):
                try:
                    page_text = tools.read_website(url)[:2500]
                except Exception:
                    page_text = ""
            panel = {"kind": "link", "title": "🌐 " + (str(aargs.get("query", "")) or url),
                     "text": page_text or "Ye website Noor ke andar nahi khulti (site ne rok lagayi hai). Neeche button se browser me kholo, ya mujh se kaho main parh kar bata dun.",
                     "links": [{"title": "Browser me kholo", "url": url}]}
        elif atype in skills.CRITICAL:
            state["pending_critical"] = action
            reply += " Pakka kar dun? 'Haan' bolo to kar dungi."
        elif os.getenv("VERCEL"):
            # Mobile/web par PC wale kaam nahi hote — jhoot nahi, saaf batao
            reply += " Ye wala kaam tumhare PC par hoga, mobile link se nahi ho sakta."
            panel = {"kind": "note", "title": "🖥️ PC action",
                     "text": "Ye kaam Noor ke PC version se hoga. Mobile par main browsing, YouTube, research, weather aur reminders kar sakti hoon."}
        else:
            reply += " " + skills.run_action(action)

    memory.save_chat(uid, name, text)
    memory.save_chat(uid, "Noor", reply)
    return {"reply": reply, "mood": state["mood"], "action": client_action,
            "color": brain.MOODS[state["mood"]]["color"], "panel": panel,
            "remember": result.get("remember")}


# Stonic se zyada calm + lovely awaz: Gemini native TTS (wahi key, free tier)
GEMINI_VOICES = {"female": "Leda", "male": "Puck"}  # Leda + emotion style Zafar ne 18 Dec approve kiya  # Callirrhoe = Zafar ki pasand (Stonic ke sab se qareeb), Puck=friendly
# Pehla model asal awaz; quota (429) khatam ho to backup bolta hai — awaz thodi badal sakti hai
# Awaz same rakhne ke liye SIRF ek model — model badle to awaz badal jati hai (Zafar ki shikayat)
TTS_MODELS = ["gemini-2.5-flash-preview-tts"]  # 3.8/3.1 quota khatam (429 verified 18 Dec), 2.5 chal raha hai — wahi asal awaz
MOOD_STYLE = {
    "normal": "warm soft natural Pakistani girlfriend chatting casually, small breaths and pauses, gentle smile",
    "pyar": "deeply loving shy girlfriend, soft breathy slow tender voice close to mic, smile in voice, small sigh, like whispering to someone you love",
    "khush": "bright excited girlfriend laughing with joy, voice rising with happiness, sweet and energetic",
    "samjhana": "calm patient sweet girlfriend-teacher tone, clear gentle encouraging",
    "naraz": "hurt pouting girlfriend, emotional tremble and sighs, then softening with love underneath",
    "mazahiya": "playful teasing girlfriend giggling between words, bright mischievous flirty",
    "fikarmand": "worried tender caring girlfriend, soft anxious voice, protective and gentle",
}


def gemini_tts(text: str, voice: str, mood: str, model: str | None = None) -> bytes | None:
    """Gemini TTS se WAV audio. Fail ho to None (edge-tts fallback chalega)."""
    import base64
    import wave

    import requests as rq

    keys = [k for k in (os.getenv("GEMINI_API_KEY_2", ""), os.getenv("GEMINI_API_KEY", "")) if k]
    if not keys:
        return None
    style = MOOD_STYLE.get(mood, MOOD_STYLE["normal"])
    prompt = (
        "# AUDIO PROFILE: Noor, a young Pakistani girl\n"
        f"# DIRECTOR'S NOTES: Speak {style}, at a natural conversational pace, "
        "like a real emotional Pakistani girlfriend talking to her boyfriend Zafar, "
        "with natural breaths, tiny pauses, soft laughter or sighs where feelings need them, "
        "never robotic, never like reading. Soft, sweet, "
        "feminine voice with real feelings, natural Pakistani Urdu accent. "
        "The transcript is Roman Urdu mixed with English — pronounce it exactly like "
        "a Pakistani girl speaking Roman Urdu naturally in daily life. "
        "Read ONLY the transcript, nothing else.\n"
        f"## TRANSCRIPT\n{text}"
    )
    for key in keys:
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
                timeout=15,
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
        inp.voice_name or GEMINI_VOICES.get(inp.voice, "Leda"), inp.mood,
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


@app.post("/tts-stream")
def tts_stream(inp: TTSIn, x_noor_pin: str | None = Header(default=None)):
    """Streaming awaz: PCM chunks bante hi client ko bhejo — delay khatam."""
    check_pin(x_noor_pin)
    import base64
    import json as _json

    import requests as rq

    keys = [k for k in (os.getenv("GEMINI_API_KEY_2", ""), os.getenv("GEMINI_API_KEY", "")) if k]  # backup pehle (asal ki quota khatam thi)
    voice = inp.voice_name or GEMINI_VOICES.get(inp.voice, "Leda")
    style = MOOD_STYLE.get(inp.mood, MOOD_STYLE["normal"])
    prompt = (
        "# AUDIO PROFILE: Noor, a young Pakistani girl\n"
        f"# DIRECTOR'S NOTES: Speak {style}, at a natural conversational pace, "
        "like a real emotional Pakistani girlfriend talking to her boyfriend Zafar, "
        "with natural breaths, tiny pauses, soft laughter or sighs where feelings need them, "
        "never robotic, never like reading. Soft, sweet, "
        "feminine voice with real feelings, natural Pakistani Urdu accent. "
        "The transcript is Roman Urdu mixed with English — pronounce it exactly like "
        "a Pakistani girl speaking Roman Urdu naturally in daily life. "
        "Read ONLY the transcript, nothing else.\n"
        f"## TRANSCRIPT\n{inp.text}"
    )

    def gen():
        errors = []
        models = [inp.tts_model] if inp.tts_model else TTS_MODELS
        for key in keys:
         for model in models:
            try:
                with rq.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse",
                    headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                        },
                    },
                    stream=True, timeout=30,
                ) as r:
                    if not r.ok:
                        errors.append(f"{model} HTTP {r.status_code}: {r.text[:300]}")
                        continue
                    sent = False
                    for line in r.iter_lines(decode_unicode=True):
                        if not line or not line.startswith("data:"):
                            continue
                        try:
                            obj = _json.loads(line[5:].strip())
                            parts = obj["candidates"][0]["content"]["parts"]
                        except Exception:
                            continue
                        for part in parts:
                            data = (part.get("inlineData") or {}).get("data")
                            if data:
                                sent = True
                                yield base64.b64decode(data)
                    if sent:
                        return
            except Exception as e:
                errors.append(f"{model} EXC {e!r}")
                continue

    return StreamingResponse(gen(), media_type="application/octet-stream",
                             headers={"X-Audio-Format": "pcm16-24000-mono"})


@app.post("/upload-chat")
async def upload_chat(file: UploadFile = File(...), text: str = Form(""),
                      user_id: str = Form("zafar"), name: str = Form("Zafar"),
                      x_noor_pin: str | None = Header(default=None)):
    check_pin(x_noor_pin)
    """File upload: image/PDF/text Noor parh kar jawab degi (max 4 MB)."""
    import base64
    data = await file.read()
    if len(data) > 4 * 1024 * 1024:
        return {"reply": "File bohat bari hai, 4 MB se chhoti bhejo.", "mood": "samjhana",
                "color": brain.MOODS["samjhana"]["color"], "action": None, "panel": None}
    uid = (user_id or "zafar")[:64]
    uname = (name or "Zafar")[:40]
    state = states.setdefault(uid, {"mood": "normal", "pending_critical": None})
    result = brain.think_file(text.strip(), file.filename or "file",
                              file.content_type or "application/octet-stream",
                              base64.b64encode(data).decode(),
                              memory.memories(uid), uname)
    state["mood"] = result["mood"]
    memory.save_chat(uid, uname, f"[File bheji: {file.filename}] {text.strip()}")
    memory.save_chat(uid, "Noor", result["reply"])
    return {"reply": result["reply"], "mood": state["mood"],
            "color": brain.MOODS[state["mood"]]["color"], "action": None, "panel": None}


# Cloud memory (Supabase): chat/memory/reminders har device par sync
def _sb_headers():
    key = os.getenv("SUPABASE_KEY", "")
    h = {"apikey": key, "Content-Type": "application/json"}
    if not key.startswith("sb_"):  # purani JWT keys ko Bearer chahiye, nayi sb_ keys ko nahi
        h["Authorization"] = f"Bearer {key}"
    return h


@app.get("/sync")
def sync_get(user_id: str = "zafar", x_noor_pin: str | None = Header(default=None)):
    check_pin(x_noor_pin)
    base = os.getenv("SUPABASE_URL", "")
    if not base:
        return {"cloud": False, "debug": "no_url", "has_key": bool(os.getenv("SUPABASE_KEY"))}
    try:
        r = requests.get(f"{base}/rest/v1/noor_data", headers=_sb_headers(),
                         params={"user_id": f"eq.{user_id}", "select": "*"}, timeout=15)
        rows = r.json() if r.ok else []
        return {"cloud": r.ok, "status": r.status_code,
                "data": rows[0] if rows else None}
    except Exception as e:
        return {"cloud": False, "debug": type(e).__name__, "host": base.split("/")[2] if "//" in base else base[:40]}


class SyncIn(BaseModel):
    user_id: str = "zafar"
    chat: list = []
    memories: list = []
    reminders: list = []


@app.post("/sync")
def sync_post(inp: SyncIn, x_noor_pin: str | None = Header(default=None)):
    check_pin(x_noor_pin)
    base = os.getenv("SUPABASE_URL", "")
    if not base:
        return {"cloud": False}
    try:
        h = _sb_headers(); h["Prefer"] = "resolution=merge-duplicates"
        r = requests.post(f"{base}/rest/v1/noor_data", headers=h, timeout=15, json={
            "user_id": inp.user_id, "chat": inp.chat[-60:],
            "memories": inp.memories[-80:], "reminders": inp.reminders})
        return {"cloud": r.ok}
    except Exception:
        return {"cloud": False}


@app.get("/reminders")
def show_reminders(user_id: str = "zafar"):
    return {"reminders": memory.list_reminders(user_id[:64])}


@app.get("/memory")
def show_memory(user_id: str = "zafar"):
    return {"memories": memory.memories(user_id[:64], 100)}


if __name__ == "__main__":
    import uvicorn
    print("Noor jag rahi hai... http://localhost:8000")
    webbrowser.open("http://localhost:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)


# PC version background kaam: reminder time aaye to Desktop par note + console alarm
if not os.getenv("VERCEL"):
    import threading as _th
    def _reminder_watcher():
        import time as _t
        from datetime import datetime as _dt
        seen = set()
        while True:
            _t.sleep(30)
            try:
                for r in memory.list_reminders("zafar"):
                    due = str(r.get("due", ""))
                    key = (str(r.get("text", "")), due)
                    if key in seen:
                        continue
                    try:
                        when = _dt.fromisoformat(due)
                    except Exception:
                        continue
                    if when <= _dt.now():
                        seen.add(key)
                        print(f"\n⏰ NOOR REMINDER: {r.get('text','')}\n", flush=True)
                        try:
                            from pathlib import Path as _P
                            (_P.home() / "Desktop" / "Noor_Reminder.txt").write_text(
                                f"⏰ Reminder: {r.get('text','')}\nTime: {due}\n", encoding="utf-8")
                        except Exception:
                            pass
            except Exception:
                pass
    _th.Thread(target=_reminder_watcher, daemon=True).start()
