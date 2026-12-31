"""ace-v1.5 probe: does the installed bot program write its key to its log?

Test branch only; never merged. Standard library only.

    python scripts/bot_key_probe.py <path to claude-telegram-bot> hides|leaks

Runs the installed program three ways, each from a launcher that appends to
bot.log as a member's run-bot.bat does, in a folder with a space in its name:
  normal   accepted by a pretend Telegram, polls, answers one message, stops
  refused  Telegram refuses the key
  missing  only the key is set, the other required settings are not
"hides" is what ace-v1.5 must pass. "leaks" is what ace-v1.4 must show in all
three, which proves each of them can catch a leak. The key is made up.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECRET = "FAKE-key_0" * 3 + "FAKE-"
KEY = "1234567890:" + SECRET
TAIL = SECRET[-10:]
# All the bot is given of this computer's environment. A real API key in it would
# be read as a setting, and ace-v1.4's settings error quotes the end of the last
# setting: a real one reached a log that way while this probe was being written.
PLAIN = set(
    "PATH HOME LANG TMPDIR TEMP TMP SYSTEMROOT SYSTEMDRIVE WINDIR COMSPEC PATHEXT"
    " USERPROFILE HOMEDRIVE HOMEPATH USERNAME APPDATA LOCALAPPDATA PROGRAMDATA"
    " PROGRAMFILES NUMBER_OF_PROCESSORS OS".split()
)
problems = []


def check(ok, what):
    print(f"  {'ok  ' if ok else 'FAIL'} {what}")
    if not ok:
        problems.append(what)


def run(program, name):
    work = Path(tempfile.mkdtemp()) / "telegram bot"
    vault = work / "my vault"
    vault.mkdir(parents=True)
    lines = [f"TELEGRAM_BOT_TOKEN={KEY}"]
    if name != "missing":
        lines += [
            "TELEGRAM_BOT_USERNAME=probe_bot",
            f"APPROVED_DIRECTORY={vault}",
            "ALLOWED_USERS=1001",
            "AGENTIC_MODE=true",
            "PIN_WORKING_DIRECTORY=true",
            f"DATABASE_URL=sqlite:///{(work / 'data' / 'bot.db').as_posix()}",
        ]
    (work / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")
    calls = work / "calls.txt"
    env = {k: v for k, v in os.environ.items() if k.upper() in PLAIN}
    env["PYTHONPATH"] = str(HERE / "fake_telegram")
    env["FAKE_TELEGRAM"] = "refuse" if name == "refused" else "accept"
    env["FAKE_TELEGRAM_CALLS"] = str(calls)
    if os.name == "nt":
        launcher = work / "run-bot.bat"
        launcher.write_text(
            f'@echo off\ncd /d "%~dp0"\n"{program}" >> bot.log 2>&1\n',
            encoding="utf-8",
        )
        command = ["cmd", "/c", str(launcher)]
    else:
        command = ["sh", "-c", f'"{program}" >> bot.log 2>&1']
    code = subprocess.run(command, cwd=work, env=env, timeout=120).returncode
    log = (work / "bot.log").read_text(encoding="utf-8", errors="replace")
    made = calls.read_text(encoding="utf-8").split("\n") if calls.exists() else []
    return code, log, [c.split(" ")[-1] for c in made if c]


def main():
    program, expect = sys.argv[1:3]
    assert expect in ("hides", "leaks")
    for name in ("normal", "refused", "missing"):
        code, log, calls = run(program, name)
        print(f"{name}: exit {code}, {len(log)} characters of log, calls {calls}")
        # The run got where it should, or a clean log proves nothing.
        if name == "normal":
            check(calls.count("getUpdates") >= 6, "the bot polled at least 6 times")
            check("sendMessage" in calls, "the bot answered the message")
            check("Application started" in log, "the log says it started")
            check("Application shutdown complete" in log, "the bot stopped cleanly")
            check(code == 0, "exit code 0")
        elif name == "refused":
            check(calls[:1] == ["getMe"], "the bot showed its key to Telegram")
            check("rejected by the server" in log, "the log says the key was refused")
        else:
            check("telegram_bot_username" in log.lower(), "the log names what is missing")
            check(calls == [], "nothing was sent")
        if expect == "leaks":
            check(TAIL in log, "the old version writes the key (or part of it)")
            continue
        check(SECRET not in log and TAIL not in log, "no part of the key in the log")
        check("HTTP Request:" not in log, "no request lines in the log")
        check("Logging error" not in log, "every line could be written")
        if name == "normal":
            check("1.6.0+ace.1.5" in log, "the start line says 1.6.0+ace.1.5")
        if problems:
            print(log.replace(SECRET, "[secret]").replace(TAIL, "[tail]")[-6000:])
    if problems:
        sys.exit(f"RESULT {expect}: {len(problems)} problem(s): {problems}")
    print(f"RESULT {expect}: all three runs as expected")


if __name__ == "__main__":
    main()
