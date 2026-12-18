"""Noor PC browser automation (Playwright).
Zafar ke PC par asal browser kholta hai: site open, form bharna, signup/login.
Details Zafar ki apni file browser_profile.json se aati hain (chat se kabhi nahi).
CAPTCHA aaye to ruk jata hai — Zafar khud solve karega, bypass nahi hota.
"""
from pathlib import Path
import json
import os
import time

PROFILE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser_profile.json")


def load_profile() -> dict:
    if os.path.exists(PROFILE_FILE):
        with open(PROFILE_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _fill_form(page, profile: dict, extra: dict) -> list[str]:
    """Page ke form fields ko profile se match karke bharo."""
    filled = []
    values = {**profile, **(extra or {})}
    # field name/type -> profile key mapping
    hints = {
        "email": "email", "username": "username", "user": "username",
        "password": "password", "pass": "password", "name": "full_name",
        "full_name": "full_name", "firstname": "first_name", "first_name": "first_name",
        "lastname": "last_name", "last_name": "last_name", "phone": "phone",
        "mobile": "phone", "city": "city", "country": "country",
    }
    inputs = page.query_selector_all("input:not([type=hidden]):not([type=submit]):not([type=button])")
    for inp in inputs:
        try:
            name = (inp.get_attribute("name") or "").lower()
            typ = (inp.get_attribute("type") or "text").lower()
            placeholder = (inp.get_attribute("placeholder") or "").lower()
            key = None
            for hint, pkey in hints.items():
                if hint in name or hint in placeholder:
                    key = pkey
                    break
            if typ == "email":
                key = "email"
            elif typ == "password":
                key = "password"
            elif typ == "tel":
                key = "phone"
            if key and values.get(key):
                inp.fill(str(values[key]))
                filled.append(key)
            elif typ == "checkbox":
                inp.check()
        except Exception:
            continue
    return filled


def browser_task(url: str, task: str = "open", extra_fields: dict | None = None,
                 headless: bool = False) -> str:
    """Browser kholo, site par jao, task karo.
    task: 'open' | 'signup' | 'login' | 'fill' (form bharo, submit Zafar karega)
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ("Playwright install nahi hai. PC par ye command chalao: "
                "pip install playwright && playwright install chromium")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    profile = load_profile()
    if task in ("signup", "login") and not profile:
        return ("Pehle browser_profile.json banao (browser_profile.example.json copy karke "
                "apni details bharo). Password chat me kabhi mat bhejna.")
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(Path(__file__).parent / 'noor_browser_profile'), headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(url, timeout=45000)
            page.wait_for_timeout(2000)
            title = page.title()
            content = page.content().lower()
            if any(x in content for x in ("recaptcha", "hcaptcha", "turnstile", "captcha")):
                if task in ("signup", "login", "fill"):
                    filled = _fill_form(page, profile, extra_fields or {})
                    return (f"Site khul gayi: {title}. Form bhar diya ({', '.join(filled) or 'koi field match nahi hua'}), "
                            "lekin CAPTCHA hai — browser khula chhor diya hai, CAPTCHA khud solve karke submit dabao. "
                            "Main CAPTCHA bypass nahi karti.")
            if task == "open":
                return f"Site khul gayi: {title} ({page.url})"
            filled = _fill_form(page, profile, extra_fields or {})
            if task == "fill":
                return (f"Form bhar diya: {', '.join(filled) or 'koi field match nahi hua'}. "
                        "Check karke submit khud dabao.")
            # signup/login: submit button dabao
            btn = page.query_selector(
                "button[type=submit], input[type=submit], "
                "button:has-text('Sign up'), button:has-text('Signup'), "
                "button:has-text('Register'), button:has-text('Log in'), "
                "button:has-text('Login'), button:has-text('Submit')")
            if not btn:
                return (f"Form bhar diya ({', '.join(filled)}) lekin submit button nahi mila — "
                        "browser khula hai, khud dabao.")
            btn.click()
            page.wait_for_timeout(4000)
            return (f"{task} submit ho gaya. Ab page: {page.title()} ({page.url}). "
                    "Agar email verification aaya ho to inbox check karo.")
        except Exception as e:
            return f"Browser task me masla: {e}"
        finally:
            if headless:
                ctx.close()
            # headless=False par browser khula rehta hai taake Zafar dekh sake
