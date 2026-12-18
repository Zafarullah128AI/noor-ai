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
CRITICAL = {"shutdown_pc", "restart_pc", "delete_file", "run_command"}


def _desktop() -> Path:
    return Path.home() / "Desktop"


def _undo_log(entry: str):
    try:
        with open(Path.home() / "Desktop" / "noor_undo_log.txt", "a", encoding="utf-8") as f:
            f.write(entry + "\n")
    except Exception:
        pass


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
        if kind == "pc_task":
            import pc_agent
            return pc_agent.run_task(str(args.get("task", "")))
        if kind in ("pc_click", "pc_double_click", "pc_right_click", "pc_move",
                    "pc_type", "pc_key", "pc_scroll", "pc_drag"):
            import pc_control
            x, y = args.get("x", 0), args.get("y", 0)
            if kind == "pc_click":
                return pc_control.click(x, y)
            if kind == "pc_double_click":
                return pc_control.double_click(x, y)
            if kind == "pc_right_click":
                return pc_control.right_click(x, y)
            if kind == "pc_move":
                return pc_control.move_mouse(x, y)
            if kind == "pc_type":
                return pc_control.type_text(args.get("text", ""))
            if kind == "pc_key":
                return pc_control.press_key(args.get("key", "enter"))
            if kind == "pc_scroll":
                return pc_control.scroll(args.get("amount", -500), args.get("x"), args.get("y"))
            if kind == "pc_drag":
                return pc_control.drag(args.get("x1", 0), args.get("y1", 0),
                                       args.get("x2", 0), args.get("y2", 0))
        if kind == "find_files":
            q = str(args.get("query", "")).lower()
            roots = [Path.home() / d for d in ("Desktop", "Documents", "Downloads")]
            hits = []
            for root in roots:
                if root.exists():
                    for f in root.rglob("*"):
                        if q in f.name.lower():
                            hits.append(str(f))
                            if len(hits) >= 20: break
            return "Files mili:\n" + "\n".join(hits) if hits else f"'{q}' naam ki koi file nahi mili."
        if kind == "read_file":
            fp = Path(str(args.get("path", ""))).expanduser()
            if not fp.is_file(): return f"File nahi mili: {fp}"
            return fp.read_text(encoding="utf-8", errors="ignore")[:4000]
        if kind == "write_file":
            fp = Path(str(args.get("path", ""))).expanduser()
            if not str(fp).startswith(str(Path.home())):
                fp = _desktop() / fp.name
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(str(args.get("text", "")), encoding="utf-8")
            ok = fp.is_file() and fp.stat().st_size > 0
            return f"File likh di aur verify bhi kar li: {fp}" if ok else "File likhne me masla aaya."
        if kind == "move_file":
            import shutil
            src = Path(str(args.get("from", ""))).expanduser()
            dst = Path(str(args.get("to", ""))).expanduser()
            shutil.move(str(src), str(dst))
            return f"Move ho gayi, verify: {dst} mojood hai." if dst.exists() else "Move confirm nahi hua."
        if kind == "delete_file":
            fp = Path(str(args.get("path", ""))).expanduser()
            fp.unlink()
            return f"Delete ho gayi: {fp}" if not fp.exists() else "Delete confirm nahi hua."
        if kind == "run_command":
            cmd = str(args.get("command", ""))
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
            out = (r.stdout or r.stderr or "")[:3000]
            return f"Command chal gayi (exit {r.returncode}):\n{out}"
        if kind == "run_script":
            code = str(args.get("code", ""))
            tmp = _desktop() / "noor_script.py"
            tmp.write_text(code, encoding="utf-8")
            r = subprocess.run(["python", str(tmp)], capture_output=True, text=True, timeout=60)
            return f"Script chali (exit {r.returncode}):\n{(r.stdout or r.stderr)[:3000]}"
        if kind == "pc_health":
            import shutil as _sh
            total, used, free = _sh.disk_usage(Path.home().anchor or "/")
            return (f"PC Health: Disk free {free//(1024**3)} GB / {total//(1024**3)} GB. "
                    f"System: {platform.system()} {platform.release()}.")
        if kind == "find_duplicates":
            seen, dups = {}, []
            for root in [Path.home()/d for d in ("Desktop","Documents","Downloads")]:
                if root.exists():
                    for f in root.rglob("*"):
                        if f.is_file():
                            k=(f.name.lower(), f.stat().st_size)
                            if k in seen: dups.append(str(f))
                            else: seen[k]=str(f)
            return "Duplicate files:\n" + "\n".join(dups[:20]) if dups else "Koi duplicate file nahi mili."
        if kind == "clipboard_history":
            try:
                import pyperclip
                return "Clipboard par abhi: " + pyperclip.paste()[:500]
            except Exception:
                return "Clipboard parh nahi saki."
        if kind.startswith("plugin_"):
            # Plugin system: plugins/ folder me .py file daalo, Noor seekh jayegi
            import importlib.util
            name = kind[len("plugin_"):]
            pf = Path(__file__).parent / "plugins" / (name + ".py")
            if not pf.is_file():
                return f"Plugin '{name}' nahi mila. plugins folder me {name}.py rakho."
            spec = importlib.util.spec_from_file_location(name, pf)
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            return str(mod.run(args))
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
