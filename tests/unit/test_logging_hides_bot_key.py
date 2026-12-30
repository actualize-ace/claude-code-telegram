"""The Telegram bot key never reaches the log.

Telegram puts the bot's key in every request URL, so anything that logs a URL
logs the key. These tests run the real ``src.main.main`` in a fresh process,
once per mode, and read what it wrote: under pytest the root logger already
has handlers, so ``logging.basicConfig`` would do nothing in this one.

The key here is made up. Never paste a real one, or a line from a real log.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
# Capitals, small letters, digits, "_" and "-", as in a real key.
FAKE_SECRET = "FAKE-key_0" * 3 + "FAKE-"
FAKE_KEY = "1234567890:" + FAKE_SECRET

# Telegram answers from a mock transport, so nothing leaves this machine.
_BOT_RUN = f"""
import asyncio, logging
import httpx
from telegram import Bot
from telegram.request import HTTPXRequest
import src.config
from src import main as app
from src.config import create_test_config

KEY = {FAKE_KEY!r}

def make_bot(status, body):
    transport = httpx.MockTransport(lambda _: httpx.Response(status, json=body))
    request = HTTPXRequest(httpx_kwargs={{"transport": transport}})
    return Bot(KEY, request=request, get_updates_request=request)

async def poll_then_refuse(_config):
    await make_bot(200, {{"ok": True, "result": []}}).get_updates()
    log = logging.getLogger("any.library")
    log.info("UNRELATED LINE")
    log.warning("before %s after", f"/bot{{KEY}}/getMe")
    # File downloads use a percent-encoded address.
    log.warning("file %s end", f"/bot{{KEY.replace(':', '%3A')}}/photo.jpg")
    refusal = {{"ok": False, "error_code": 401, "description": "Unauthorized"}}
    await make_bot(401, refusal).initialize()

src.config.load_config = lambda **_: create_test_config()
app.create_application = poll_then_refuse
asyncio.run(app.main())
"""


def _run_bot(script: str, *flags: str, cwd: Path = REPO_ROOT, env=None) -> str:
    result = subprocess.run(
        [sys.executable, "-c", script, *flags],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    # Every script ends in an error main() reports, so 1 means it got there.
    assert result.returncode == 1, result.stderr
    return result.stdout + result.stderr


@pytest.fixture(scope="module", params=[[], ["--debug"]], ids=["normal", "debug"])
def output(request) -> str:
    return _run_bot(_BOT_RUN, *request.param)


def test_the_key_is_nowhere_in_the_output(output):
    # Mutation: use a plain logging.Formatter -> the key is back.
    # Checked by the secret alone, so an encoded colon cannot hide a leak.
    assert FAKE_SECRET not in output


def test_polling_writes_no_request_lines(output):
    # Mutation: drop the httpx setLevel line -> "HTTP Request:" is back.
    assert "HTTP Request:" not in output


def test_other_lines_are_still_written(output):
    # Mutation: raise the root level to WARNING -> the line is gone.
    assert "UNRELATED LINE" in output


def test_only_the_key_is_hidden_from_a_line(output):
    # Mutation: use a plain logging.Formatter -> the key is back.
    assert "before /bot[bot key hidden]/getMe after" in output


def test_a_percent_encoded_key_is_hidden(output):
    # Mutation: match only ":" and not "%3A" -> the key is back.
    assert "file /bot[bot key hidden]/photo.jpg end" in output


def test_a_refused_key_is_reported_without_the_key(output):
    # The library's own error text quotes the key, and main() logs that error.
    # Mutation: use a plain logging.Formatter -> the key is back.
    assert "The token `[bot key hidden]` was rejected by the server" in output


def test_debug_mode_keeps_telegrams_own_lines_without_the_key():
    # Mutation: raise the telegram logger to INFO -> the lines are gone.
    output = _run_bot(_BOT_RUN, "--debug")

    assert "Set Bot API URL: https://api.telegram.org/bot[bot key hidden]" in output
    assert FAKE_SECRET not in output


def test_a_settings_error_does_not_quote_the_key(tmp_path):
    # Settings missing on a first install: the error used to quote the start
    # and the last 22 characters of the key, too cut up for the formatter.
    # Mutation: drop hide_input_in_errors from the settings -> they are back.
    output = _run_bot(
        "import asyncio\nfrom src import main as app\nasyncio.run(app.main())\n",
        cwd=tmp_path,
        env={"TELEGRAM_BOT_TOKEN": FAKE_KEY, "PYTHONPATH": str(REPO_ROOT)},
    )

    assert "telegram_bot_username" in output.lower()
    assert FAKE_SECRET[-10:] not in output
