"""Noor ka asli PC control: mouse + keyboard (pyautogui, sirf PC version).

Safety:
- Mouse screen ke corner me le jao to pyautogui failsafe ruk jata hai.
- Password/OTP khud type nahi karti — woh Zafar khud likhega.
- Har action se pehle screenshot le kar vision se confirm karna brain ka kaam hai.
"""
import time

try:
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.15
    AVAILABLE = True
except Exception:
    pyautogui = None
    AVAILABLE = False


def _need():
    if not AVAILABLE:
        return "PC control ke liye pyautogui chahiye — run.bat dobara chalao, khud install ho jayega."
    return None


def screen_size():
    if not AVAILABLE:
        return None
    return pyautogui.size()


def click(x, y, button="left", clicks=1):
    err = _need()
    if err:
        return err
    pyautogui.click(int(x), int(y), button=button, clicks=int(clicks))
    return f"({int(x)}, {int(y)}) par {button} click kar diya."


def double_click(x, y):
    return click(x, y, clicks=2)


def right_click(x, y):
    return click(x, y, button="right")


def move_mouse(x, y):
    err = _need()
    if err:
        return err
    pyautogui.moveTo(int(x), int(y), duration=0.3)
    return f"Mouse ({int(x)}, {int(y)}) par le gayi."


def type_text(text):
    err = _need()
    if err:
        return err
    # Urdu/Roman text clipboard se paste zyada reliable hai
    try:
        import pyperclip
        pyperclip.copy(str(text))
        pyautogui.hotkey("ctrl", "v")
    except Exception:
        pyautogui.typewrite(str(text), interval=0.02)
    return "Likh diya."


def press_key(key):
    err = _need()
    if err:
        return err
    keys = [k.strip().lower() for k in str(key).split("+") if k.strip()]
    if len(keys) > 1:
        pyautogui.hotkey(*keys)
    else:
        pyautogui.press(keys[0])
    return f"'{key}' daba diya."


def scroll(amount, x=None, y=None):
    err = _need()
    if err:
        return err
    if x is not None and y is not None:
        pyautogui.moveTo(int(x), int(y))
    pyautogui.scroll(int(amount))
    return "Scroll kar diya."


def drag(x1, y1, x2, y2):
    err = _need()
    if err:
        return err
    pyautogui.moveTo(int(x1), int(y1), duration=0.3)
    pyautogui.dragTo(int(x2), int(y2), duration=0.5, button="left")
    return "Drag kar diya."


def screenshot_bytes():
    """Screen ki tasveer bytes me — Noor vision se dekh kar faisla karegi."""
    if not AVAILABLE:
        return None
    import io
    img = pyautogui.screenshot()
    # Chhota karo taake vision fast ho
    img.thumbnail((1280, 1280))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=80)
    return buf.getvalue()
