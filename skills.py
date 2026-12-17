"""Noor ke haath: PC control skills (Windows). Critical kaam permission se."""
import os
import platform
import subprocess
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

APPS = {
    "notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe",
    "explorer": "explorer.exe", "cmd": "cmd.exe", "settings": "ms-settings:",
    "chrome": "chrome.exe", "vscode": "code", "word": "winword.exe",
    "excel": "excel.exe", "powerpoint": "powerpnt.exe",
    "spotify": "spotify.exe", "whatsapp": "whatsapp:",
}
CRITICAL = {"shutdown_pc", "restart_pc"}


def _desktop() -> Path:
    return Path.home() / "Desktop"


def run_action(action: dict) -> str:
    """Action chalao, result text wapas karo (Noor bol kar batayegi)."""
    kind, args = action.get("type"), action.get("args") or {}
    try:
        if kind == "open_app":
            app = str(args.get("app", "")).lower()
            target = APPS.get(app, app)
            if target.endswith(":"):
                os.startfile(target)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(target, shell=True)
            return f"{app} khol diya."
        if kind == "open_url":
            webbrowser.open(str(args["url"]))
            return "Website khol di."
        if kind == "web_search":
            webbrowser.open("https://www.google.com/search?q=" + quote_plus(str(args["query"])))
            return f"Google par '{args['query']}' search kar diya."
        if kind == "youtube_search":
            webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(str(args["query"])))
            return f"YouTube par '{args['query']}' laga diya."
        if kind == "create_note":
            title = "".join(c for c in str(args.get("title", "Note")) if c.isalnum() or c in " -_") or "Note"
            path = _desktop() / f"{title}.txt"
            path.write_text(str(args.get("text", "")), encoding="utf-8")
            return f"Desktop par '{title}.txt' note bana diya."
        if kind == "system_info":
            now = datetime.now().strftime("%A, %d %B %Y, %I:%M %p")
            return f"Abhi {now} hai. System: {platform.system()} {platform.release()}."
        if kind == "screenshot":
            from PIL import ImageGrab
            path = _desktop() / f"screenshot_{datetime.now():%Y%m%d_%H%M%S}.png"
            ImageGrab.grab().save(path)
            return "Screenshot Desktop par save kar diya."
        if kind == "close_app":
            app = str(args.get("app", "")).lower()
            exe = APPS.get(app, app)
            if not exe.endswith(".exe"):
                exe += ".exe"
            subprocess.run(f'taskkill /IM {exe} /F', shell=True, capture_output=True)
            return f"{app} band kar diya."
        if kind == "create_folder":
            name = "".join(c for c in str(args.get("name", "Noor Folder")) if c.isalnum() or c in " -_") or "Noor Folder"
            (_desktop() / name).mkdir(exist_ok=True)
            return f"Desktop par '{name}' folder bana diya."
        if kind == "list_desktop":
            items = sorted(p.name for p in _desktop().iterdir())[:30]
            return "Desktop par ye hai: " + ", ".join(items) if items else "Desktop khaali hai."
        if kind == "browser_task":
            # PC browser automation: site kholna, signup/login form bharna
            import browser_agent
            return browser_agent.browser_task(
                str(args.get("url", "")), str(args.get("task", "open")),
                args.get("fields") or {})
        if kind == "lock_pc":
            subprocess.run("rundll32.exe user32.dll,LockWorkStation", shell=True)
            return "PC lock kar diya."
        if kind == "shutdown_pc":
            subprocess.run("shutdown /s /t 30", shell=True)
            return "PC 30 second me band ho jayega. Rokna hai to bolo."
        if kind == "restart_pc":
            subprocess.run("shutdown /r /t 30", shell=True)
            return "PC 30 second me restart ho jayega."
        return f"Ye kaam mujhe abhi nahi aata: {kind}"
    except Exception as e:
        return f"Kaam nahi ho saka: {e}"
