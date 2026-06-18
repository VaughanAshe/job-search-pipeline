"""Send a message to the candidate via a Telegram bot. Uses only the standard library
(no `requests` dependency). Credentials live in telegram_config.json:

    { "bot_token": "123456:ABC-DEF...", "chat_id": "123456789" }
"""
import os
import sys
import json
import urllib.parse
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "telegram_config.json")
TELEGRAM_LIMIT = 4096


def _load_config():
    if not os.path.exists(CONFIG_PATH):
        raise FileNotFoundError(
            f"Missing {CONFIG_PATH}. Create it with your bot_token and chat_id."
        )
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = json.load(f)
    if not cfg.get("bot_token") or not cfg.get("chat_id"):
        raise ValueError("telegram_config.json must contain bot_token and chat_id.")
    return cfg


def _chunk(text, limit=TELEGRAM_LIMIT):
    """Split long text on line boundaries to respect Telegram's 4096 char limit."""
    chunks, current = [], ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > limit:
            chunks.append(current)
            current = ""
        current += line + "\n"
    if current.strip():
        chunks.append(current)
    return chunks


def send_message(text, parse_mode="HTML"):
    cfg = _load_config()
    url = f"https://api.telegram.org/bot{cfg['bot_token']}/sendMessage"
    results = []
    for chunk in _chunk(text):
        data = urllib.parse.urlencode({
            "chat_id": cfg["chat_id"],
            "text": chunk,
            "parse_mode": parse_mode,
            "disable_web_page_preview": "true",
        }).encode()
        req = urllib.request.Request(url, data=data)
        with urllib.request.urlopen(req, timeout=30) as resp:
            results.append(json.load(resp))
    print(f"[OK] Sent {len(results)} Telegram message(s).")
    return results


if __name__ == '__main__':
    # Quick connectivity test: python telegram_notify.py "hello"
    msg = sys.argv[1] if len(sys.argv) > 1 else "Test message from the job pipeline."
    send_message(msg)
