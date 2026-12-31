"""A pretend Telegram, inside the bot's own process. Test branch only.

Python imports a module of this name at start when its folder is on PYTHONPATH,
so the installed claude-telegram-bot program runs unchanged while every web
request it makes is answered here. Nothing leaves the machine.

FAKE_TELEGRAM=refuse answers as Telegram does to a wrong key. Otherwise the bot
is accepted, gets one /status message, and is told to stop after a few polls.
"""

import asyncio
import json
import os
import signal

if os.environ.get("FAKE_TELEGRAM"):
    import httpx

    REFUSE = os.environ["FAKE_TELEGRAM"] == "refuse"
    CALLS = os.environ["FAKE_TELEGRAM_CALLS"]
    POLLS_BEFORE_STOP = 6
    USER = {"id": 1001, "is_bot": False, "first_name": "Probe"}
    CHAT = {"id": 1001, "type": "private", "first_name": "Probe"}
    BOT = {"id": 1234567890, "is_bot": True, "first_name": "B", "username": "probe_bot"}
    polls = 0

    def message(text, sender):
        return {
            "message_id": 1,
            "date": 1798700000,
            "chat": CHAT,
            "from": sender,
            "text": text,
        }

    async def answer(self, request):
        global polls
        method = request.url.path.rsplit("/", 1)[-1]
        # Only the method's name: never the address, which holds the key.
        with open(CALLS, "a", encoding="utf-8") as f:
            f.write(f"{request.url.host} {method}\n")
        if REFUSE:
            body = {"ok": False, "error_code": 401, "description": "Unauthorized"}
            return httpx.Response(401, json=body, request=request)
        result = True
        if method == "getMe":
            result = BOT
        elif method == "getUpdates":
            polls += 1
            await asyncio.sleep(0.3)
            result = []
            if polls == 2:
                status = message("/status", USER)
                status["entities"] = [{"type": "bot_command", "offset": 0, "length": 7}]
                result = [{"update_id": 1, "message": status}]
            if polls == POLLS_BEFORE_STOP:
                signal.raise_signal(signal.SIGINT)
        elif method == "sendMessage":
            result = message("reply", BOT)
        body = json.dumps({"ok": True, "result": result}).encode()
        return httpx.Response(200, content=body, request=request)

    httpx.AsyncHTTPTransport.handle_async_request = answer
