#!/usr/bin/env python3
"""Forward new info@moorisa.cv mail to the owner's Telegram via @info_moorisa_bot.

Runs on a schedule (GitHub Actions). Secrets come from environment:
  TELEGRAM_BOT_TOKEN, MAIL_PASSWORD
State (last seen UID) is kept in state.json, committed back by the workflow.
"""
import email
import imaplib
import json
import os
import re
import sys
import urllib.request
from email.header import decode_header
from email.utils import parseaddr

IMAP_HOST = "mail.havitomail.com"
IMAP_PORT = 993
MAIL_USER = "info@moorisa.cv"
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")


REFRESH_BUTTON = {
    "inline_keyboard": [[{
        "text": "🔄 رفرش ایمیل",
        "callback_data": "refresh",
    }]]
}


def tg(method, payload):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def owner_chat_id():
    """Owner chat id from CHAT_ID secret; getUpdates conflicts with webhook."""
    if os.environ.get("CHAT_ID"):
        return int(os.environ["CHAT_ID"])
    try:
        data = tg("getUpdates", {"limit": 100})
    except Exception:
        return None
    chat_id = None
    for upd in data.get("result", []):
        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        if chat.get("type") == "private":
            chat_id = chat["id"]
    return chat_id


def decode(value):
    if not value:
        return ""
    parts = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(charset or "utf-8", "replace"))
        else:
            parts.append(chunk)
    return "".join(parts).strip()


def body_text(msg):
    text = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and not part.get_filename():
                payload = part.get_payload(decode=True) or b""
                text = payload.decode(part.get_content_charset() or "utf-8", "replace")
                break
        if not text:
            for part in msg.walk():
                if part.get_content_type() == "text/html":
                    payload = part.get_payload(decode=True) or b""
                    html = payload.decode(part.get_content_charset() or "utf-8", "replace")
                    text = re.sub(r"<[^>]+>", " ", html)
                    break
    else:
        payload = msg.get_payload(decode=True) or b""
        text = payload.decode(msg.get_content_charset() or "utf-8", "replace")
        if msg.get_content_type() == "text/html":
            text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text[:3500]


def main():
    chat_id = owner_chat_id()
    if not chat_id:
        print("No private chat yet: owner must open the bot and press /start")
        return 0

    state = {"last_uid": -1}
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            state = json.load(f)

    box = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
    box.login(MAIL_USER, os.environ["MAIL_PASSWORD"])
    box.select("INBOX", readonly=True)
    _, data = box.uid("search", None, "ALL")
    uids = [int(u) for u in data[0].split()] if data and data[0] else []

    if state["last_uid"] < 0:
        # First run: don't dump old mail, just mark current position.
        state["last_uid"] = max(uids) if uids else 0
        tg("sendMessage", {"chat_id": chat_id, "reply_markup": REFRESH_BUTTON,
                           "text": "✅ بات ایمیل وصل شد.\nاز این به بعد هر ایمیل جدیدی به info@moorisa.cv بیاد، همین‌جا برات می‌فرستم.\nبرای چک فوری، دکمهٔ رفرش رو بزن."})
        print("Initialized at UID", state["last_uid"])
    else:
        for uid in sorted(u for u in uids if u > state["last_uid"]):
            _, fetched = box.uid("fetch", str(uid), "(RFC822)")
            raw = fetched[0][1]
            msg = email.message_from_bytes(raw)
            sender_name, sender_addr = parseaddr(decode(msg.get("From", "")))
            subject = decode(msg.get("Subject", "")) or "(بدون موضوع)"
            text = body_text(msg)
            out = f"📩 ایمیل جدید\nاز: {sender_name} <{sender_addr}>\nموضوع: {subject}\n\n{text}"
            tg("sendMessage", {"chat_id": chat_id, "text": out[:4096],
                               "reply_markup": REFRESH_BUTTON})
            state["last_uid"] = uid
            print("Forwarded UID", uid)

    box.logout()
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
