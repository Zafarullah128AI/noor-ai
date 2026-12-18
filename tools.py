"""Noor JARVIS tools: internet research, weather, calculator, time.
Ye tools web (Vercel) aur PC dono par chalte hain — koi API key nahi chahiye.
"""
import ast
import html as _html
import operator
import re
from datetime import datetime
from urllib.parse import quote_plus, urlparse

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NoorAI/2.0"}
# Tools jo server par chalte hain (result Noor ko wapas milta hai, phir wo jawab banati hai)
SERVER_TOOLS = {"web_research", "deep_research", "read_website", "weather", "calculate", "current_time", "analyze_website", "news_digest", "job_search", "price_compare", "scam_check"}
_CACHE = {}
import time as _time
def _cached(key, fn, ttl=3600):
    now=_time.time()
    if key in _CACHE and now-_CACHE[key][0] < ttl:
        return _CACHE[key][1]
    val=fn(); _CACHE[key]=(now,val); return val


def _clean(text: str) -> str:
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", _html.unescape(text)).strip()


def tavily_search(query: str) -> list[dict]:
    """Tavily API search (free 1000/month) — Vercel se bhi sahi results."""
    import os
    key = os.getenv("TAVILY_API_KEY", "")
    if not key:
        return []
    try:
        r = requests.post("https://api.tavily.com/search", timeout=25, json={
            "api_key": key, "query": query, "max_results": 6,
            "search_depth": "basic", "include_answer": True})
        if not r.ok:
            return []
        data = r.json()
        out = []
        if data.get("answer"):
            out.append({"title": "Short answer", "url": "", "snippet": data["answer"]})
        for item in data.get("results", []):
            out.append({"title": item.get("title", ""), "url": item.get("url", ""),
                        "snippet": (item.get("content") or "")[:400]})
        return out
    except Exception:
        return []


def web_research(query: str, max_results: int = 5) -> str:
    """Pehle Tavily API, phir DuckDuckGo fallback."""
    tav = tavily_search(query)
    if tav:
        lines = [f"SEARCH RESULTS for: {query}"]
        for i, item in enumerate(tav[:max_results + 1], 1):
            src = f" (Source: {item['url']})" if item["url"] else ""
            lines.append(f"{i}. {item['title']}{src}\n   {item['snippet']}")
        return "\n".join(lines)
    try:
        r = requests.get("https://html.duckduckgo.com/html/",
                         params={"q": query}, headers=HEADERS, timeout=15)
        if not r.ok:
            return f"Search fail ho gayi (HTTP {r.status_code})."
        results = []
        blocks = re.findall(
            r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
            r'class="result__snippet"[^>]*>(.*?)</a>',
            r.text, flags=re.S)
        for url, title, snippet in blocks[:max_results]:
            url = _html.unescape(url)
            m = re.search(r"uddg=([^&]+)", url)
            if m:
                from urllib.parse import unquote
                url = unquote(m.group(1))
            results.append(f"- {_clean(title)}: {_clean(snippet)[:280]} (Source: {url})")
        if not results:
            return _lite_search(query, max_results)
        return "SEARCH RESULTS for '" + query + "':\n" + "\n".join(results)
    except Exception:
        return _lite_search(query, max_results)


def _lite_search(query: str, max_results: int = 5) -> str:
    """DuckDuckGo Lite (html wala bot-check de to ye chalta hai)."""
    try:
        r = requests.get("https://lite.duckduckgo.com/lite/", params={"q": query},
                         headers=HEADERS, timeout=15)
        results = []
        for url, title in re.findall(r'href="([^"]+)"[^>]*class=[\'"]result-link[\'"][^>]*>(.*?)</a>', r.text, flags=re.S):
            url = _html.unescape(url)
            m = re.search(r"uddg=([^&]+)", url)
            if m:
                from urllib.parse import unquote
                url = unquote(m.group(1))
            results.append(f"- {_clean(title)}: (Source: {url})")
            if len(results) >= max_results:
                break
        if results:
            return "SEARCH RESULTS for '" + query + "':\n" + "\n".join(results)
    except Exception:
        pass
    return _brave_search(query, max_results)


def _brave_search(query: str, max_results: int = 5) -> str:
    """Brave Search (Pakistan results ache aate hain)."""
    try:
        r = requests.get("https://search.brave.com/search",
                         params={"q": query, "country": "pk"},
                         headers={**HEADERS, "Accept-Language": "en-PK"}, timeout=15)
        seen, results = set(), []
        for chunk in r.text.split("data-type=\"web\"")[1:]:
            urls = [u for u in re.findall(r'href="(https?://[^"]+)"', chunk[:15000])
                    if "brave.com" not in u and "youtube.com" not in u]
            if not urls:
                continue
            url = _html.unescape(urls[0]).split("?")[0]
            if url in seen:
                continue
            seen.add(url)
            tm = re.search(r'class="[^"]*title[^"]*"[^>]*>(.*?)</', chunk[:15000], flags=re.S)
            title = _clean(tm.group(1)) if tm else url
            results.append(f"- {title}: (Source: {url})")
            if len(results) >= max_results:
                break
        if results:
            return "SEARCH RESULTS for '" + query + "':\n" + "\n".join(results)
    except Exception:
        pass
    return _bing_search(query, max_results)


def _bing_search(query: str, max_results: int = 5) -> str:
    """DuckDuckGo busy ho to Bing se search (backup engine)."""
    import base64
    try:
        r = requests.get("https://www.bing.com/search", params={"q": query},
                         headers=HEADERS, timeout=15)
        results = []
        for url, title in re.findall(r'<h2[^>]*><a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', r.text):
            url = _html.unescape(url)
            m = re.search(r"[?&]u=a1([A-Za-z0-9_-]+)", url)
            if m:
                try:
                    url = base64.urlsafe_b64decode(m.group(1) + "==").decode()
                except Exception:
                    continue
            if "bing.com" in url or "microsoft.com" in url:
                continue
            results.append(f"- {_clean(title)}: (Source: {url})")
            if len(results) >= max_results:
                break
        if results:
            return "SEARCH RESULTS for '" + query + "':\n" + "\n".join(results)
        return "Search me kuch nahi mila."
    except Exception as e:
        return f"Search nahi ho saki: {e}"


def read_website(url: str) -> str:
    """Kisi website ka text parho (pehle ~4000 characters)."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    host = urlparse(url).hostname or ""
    if host in ("localhost",) or host.startswith(("127.", "192.168.", "10.")):
        return "Ye private/local address hai, main nahi parh sakti."
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if not r.ok:
            return f"Website nahi khuli (HTTP {r.status_code})."
        text = _clean(r.text)
        return f"WEBSITE CONTENT ({url}):\n{text[:4000]}"
    except Exception as e:
        return f"Website nahi parh saki: {e}"


def weather(city: str) -> str:
    try:
        r = requests.get(f"https://wttr.in/{quote_plus(city)}",
                         params={"format": "%l: %C, %t (feels like %f), humidity %h, wind %w"},
                         headers={"User-Agent": "curl/8.0"}, timeout=12)
        if r.ok and r.text.strip():
            return "WEATHER: " + r.text.strip()
        return "Weather nahi mil saka."
    except Exception as e:
        return f"Weather nahi mil saka: {e}"


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("sirf numbers aur + - * / % ** allowed hain")


def calculate(expression: str) -> str:
    try:
        expr = expression.replace("^", "**").replace(",", "")
        value = _eval(ast.parse(expr, mode="eval").body)
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return f"CALCULATION: {expression} = {value}"
    except Exception as e:
        return f"Calculation nahi ho saki: {e}"


def current_time() -> str:
    now = datetime.now()
    return "CURRENT TIME: " + now.strftime("%A, %d %B %Y, %I:%M %p") + " (server time)"


def news_digest(topic="Pakistan technology") -> str:
    return _cached("news:"+topic, lambda: web_research(f"latest news today {topic}"))

def job_search(role="AI internship Pakistan") -> str:
    return _cached("jobs:"+role, lambda: web_research(f"{role} apply online latest openings"))

def price_compare(item="") -> str:
    return _cached("price:"+item, lambda: web_research(f"{item} price in Pakistan Daraz OLX compare"))

def scam_check(url="") -> str:
    import re as _re
    flags=[]
    if _re.search(r"(free|prize|winner|lottery|claim|verify.*account|login.*secure)", url, _re.I): flags.append("lalach wala lafz")
    if _re.search(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", url): flags.append("IP address wala link")
    if url.count("-")>3: flags.append("bohat zyada dashes")
    if not url.startswith("https://"): flags.append("https nahi")
    return ("SCAM CHECK: " + (", ".join(flags) + " — ehtiyat karo, password/OTP mat do." if flags else "koi wazeh nishani nahi, phir bhi OTP/password kabhi mat do."))


def run_tool(name: str, args: dict) -> str:
    args = args or {}
    if name == "web_research":
        return web_research(str(args.get("query", "")))
    if name == "deep_research":
        return deep_research(str(args.get("query", "")))
    if name == "read_website":
        return read_website(str(args.get("url", "")))
    if name == "weather":
        return weather(str(args.get("city", "Shaheed Benazirabad")))
    if name == "calculate":
        return calculate(str(args.get("expression", "")))
    if name == "analyze_website":
        return analyze_website(str(args.get("url", "")))
    if name == "news_digest":
        return news_digest(str(args.get("topic", "Pakistan technology")))
    if name == "job_search":
        return job_search(str(args.get("role", "AI internship Pakistan")))
    if name == "price_compare":
        return price_compare(str(args.get("item", "")))
    if name == "scam_check":
        return scam_check(str(args.get("url", "")))
    if name == "current_time":
        return current_time()
    return f"Unknown tool: {name}"


def youtube_search(query: str, limit: int = 5) -> list[dict]:
    """YouTube search ke top videos (id + title) — panel me list + pehla play hoga.

    Sirf pehla video kaafi nahi: kuch videos embed band hoti hain ya ghalat
    version nikal aata hai, is liye baaki results bhi panel me tappable hain.
    """
    try:
        r = requests.get("https://www.youtube.com/results",
                         params={"search_query": query},
                         headers={**HEADERS, "Accept-Language": "en-US"}, timeout=15)
        if not r.ok:
            return []
        found, seen = [], set()
        for m in re.finditer(
                r'"videoId":"([\w-]{11})".{0,600}?"title":(?:\{"runs":\[\{"text":"([^"]+)"'
                r'|\{"simpleText":"([^"]+)")',
                r.text, flags=re.S):
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            title = _html.unescape(m.group(2) or m.group(3) or "YouTube video")
            # Sirf \uXXXX JSON escapes saaf karo (poori string decode karne se
            # Urdu/’ jaisay UTF-8 characters kharab ho jate hain)
            title = re.sub(r"\\u([0-9a-fA-F]{4})",
                           lambda mm: chr(int(mm.group(1), 16)), title)
            found.append({"video_id": vid, "title": title[:110]})
            if len(found) >= limit:
                break
        return found
    except Exception:
        return []


def youtube_first(query: str) -> dict | None:
    results = youtube_search(query, limit=1)
    return results[0] if results else None


def deep_research(query: str) -> str:
    """Muse-style browsing: search karo, top websites khol kar parho, sab mila kar do.
    Noor phir is par mabni jawab degi sources ke saath."""
    search = web_research(query, max_results=6)
    urls = re.findall(r"\(Source: (https?://[^)]+)\)", search)
    pages = []
    for url in urls[:3]:
        content = read_website(url)
        if content.startswith("WEBSITE CONTENT"):
            pages.append(content[:3500])
    if not pages:
        return search
    return search + "\n\n--- WEBSITES KHOL KAR PARHI GAYI ---\n\n" + "\n\n".join(pages)


def analyze_website(url: str) -> str:
    """Website ka technical analysis: status, server, forms, inputs, links, scripts.
    Scripting/automation ki tayyari ke liye — site ka structure samajhna."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    host = urlparse(url).hostname or ""
    if host in ("localhost",) or host.startswith(("127.", "192.168.", "10.")):
        return "Ye private/local address hai, main analyze nahi kar sakti."
    try:
        r = requests.get(url, headers=HEADERS, timeout=20, allow_redirects=True)
    except Exception as e:
        return f"Website open nahi ho saki: {e}"
    html_text = r.text or ""
    forms = []
    for fm in re.finditer(r"<form([^>]*)>(.*?)</form>", html_text, flags=re.S | re.I):
        attrs, body = fm.group(1), fm.group(2)
        action = re.search(r'action=["\']([^"\']*)', attrs)
        method = re.search(r'method=["\']([^"\']*)', attrs)
        inputs = []
        for im in re.finditer(r"<input([^>]*)>", body, flags=re.I):
            ia = im.group(1)
            name = re.search(r'name=["\']([^"\']*)', ia)
            typ = re.search(r'type=["\']([^"\']*)', ia)
            inputs.append(f"{name.group(1) if name else '?'}({typ.group(1) if typ else 'text'})")
        forms.append(f"Form: method={(method.group(1) if method else 'GET').upper()} "
                     f"action={action.group(1) if action else '(same page)'} inputs=[{', '.join(inputs[:12])}]")
    title = re.search(r"<title[^>]*>(.*?)</title>", html_text, flags=re.S | re.I)
    links = len(re.findall(r"<a\s[^>]*href=", html_text, flags=re.I))
    scripts = len(re.findall(r"<script", html_text, flags=re.I))
    tech = []
    for name, pat in [("WordPress", "wp-content"), ("React", "react"), ("Vue", "vue"),
                      ("Angular", "angular"), ("jQuery", "jquery"), ("Bootstrap", "bootstrap"),
                      ("Cloudflare", "cloudflare"), ("reCAPTCHA", "recaptcha"),
                      ("hCaptcha", "hcaptcha"), ("Turnstile", "turnstile")]:
        if pat in html_text.lower() or pat in str(r.headers).lower():
            tech.append(name)
    lines = [
        f"WEBSITE ANALYSIS: {url}",
        f"Status: {r.status_code} | Final URL: {r.url}",
        f"Title: {_clean(title.group(1)) if title else '(no title)'}",
        f"Server: {r.headers.get('Server', '?')} | Content-Type: {r.headers.get('Content-Type', '?')}",
        f"Page size: {len(html_text)//1024} KB | Links: {links} | Scripts: {scripts}",
        f"Tech detected: {', '.join(tech) if tech else 'pata nahi chala'}",
        f"Forms ({len(forms)}):",
    ] + (["  " + f for f in forms[:6]] or ["  (koi form nahi mila — shayad JavaScript se banta hai)"])
    if any(t in tech for t in ("reCAPTCHA", "hCaptcha", "Turnstile")):
        lines.append("Note: CAPTCHA hai — automation me insaan ko khud solve karna padega.")
    return "\n".join(lines)
