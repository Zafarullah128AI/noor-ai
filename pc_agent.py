"""Noor PC vision loop: screenshot dekho -> decide karo -> click/type -> phir dekho.
Sirf PC version. Password/OTP kabhi type nahi karti; wahan ruk kar Zafar ko kehti hai.
"""
import base64, json, os, re, time
import requests
import pc_control

MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"]

PROMPT = """Tum Noor ho, Zafar ke PC ko control kar rahi ho. Screenshot dekh kar agla EK step decide karo.
Kaam: {task}
Ab tak ke steps: {history}
Screen size: {w}x{h}. Coordinates asal pixels me do.
Sirf JSON do: {{"action":"click|double_click|right_click|type|key|scroll|wait|done|stop","x":0,"y":0,"text":"","key":"","amount":0,"reason":"chhoti wajah"}}
Rules: password/OTP field dikhe to action stop. Kaam mukammal nazar aaye to done. Galat jagah click se bacho, pehle sahi button pehchano."""


def _decide(task, history, img_b64, w, h):
    keys = [k for k in (os.getenv("GEMINI_API_KEY", ""), os.getenv("GEMINI_API_KEY_2", "")) if k]
    body = {"contents": [{"parts": [
        {"text": PROMPT.format(task=task, history=history or "koi nahi", w=w, h=h)},
        {"inlineData": {"mimeType": "image/jpeg", "data": img_b64}}]}],
        "generationConfig": {"responseMimeType": "application/json"}}
    for model in MODELS:
        for key in keys:
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": key}, json=body, timeout=40)
                if r.ok:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
            except Exception:
                continue
    return None


def run_task(task, max_steps=10):
    if not pc_control.AVAILABLE:
        return "PC control available nahi — run.bat dobara chalao (pyautogui install hoga)."
    size = pc_control.screen_size()
    w, h = (size.width, size.height) if size else (1920, 1080)
    history = []
    for step in range(1, max_steps + 1):
        img = pc_control.screenshot_bytes()
        if not img:
            return "Screenshot nahi le saki, ruk gayi."
        d = _decide(task, "; ".join(history), base64.b64encode(img).decode(), w, h)
        if not d:
            return f"{step} step par decide nahi kar saki (Gemini jawab nahi aaya). Steps: " + "; ".join(history)
        act = str(d.get("action", "stop"))
        history.append(f"{step}:{act} {d.get('reason','')}")
        if act == "done":
            return f"Kaam ho gaya Zafar ✅ ({step} steps) " + "; ".join(history)
        if act == "stop":
            return f"Yahan ruk gayi Zafar — {d.get('reason','password/OTP ya risk hai, tum khud karo')}. Steps: " + "; ".join(history)
        if act == "click":
            pc_control.click(d.get("x", 0), d.get("y", 0))
        elif act == "double_click":
            pc_control.double_click(d.get("x", 0), d.get("y", 0))
        elif act == "right_click":
            pc_control.right_click(d.get("x", 0), d.get("y", 0))
        elif act == "type":
            t = str(d.get("text", ""))
            if re.search(r"password|otp|pin", t, re.I):
                return "Password/OTP khud type nahi karungi Zafar, ye tum likho."
            pc_control.type_text(t)
        elif act == "key":
            pc_control.press_key(str(d.get("key", "enter")))
        elif act == "scroll":
            pc_control.scroll(int(d.get("amount", -500)))
        time.sleep(1.2)
    return f"{max_steps} steps ho gaye, kaam pura confirm nahi hua. Steps: " + "; ".join(history)
