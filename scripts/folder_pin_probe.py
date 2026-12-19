"""ace-v1.4 folder pin probe: drive the installed bot's real orchestrator.

Test branch only; never merged. Run with the installed tool's Python. In
script mode `sys.path[0]` is this `scripts` folder, and the uv tool environment
has no editable install, so `src` is the installed copy, not this checkout:

    python scripts/folder_pin_probe.py fresh|lowercased|subfolder

It writes a `.env` with PIN_WORKING_DIRECTORY=true into a work folder, builds a
disposable vault whose folder name contains a space, and runs agentic messages
through the real handler wrapper with Claude stubbed. A restart is the bot's
own PicklePersistence written, flushed and loaded again by a new orchestrator.
Exits non-zero on any failure.
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

USER, CHAT, THREAD_A, THREAD_B = 1001, 1001, 11, 22
BUILD = Path("Domains/hll/collaborators/maher/_build")
DRIFT_REPLY = (
    "Here is how to check it:\n"
    f"cd {BUILD.as_posix()} && npm run build"
)


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def make_vault(base: Path) -> Path:
    vault = base / "marc OS-ace"
    (vault / "00-System").mkdir(parents=True)
    (vault / "00-System" / "state.md").write_text(
        "# State\n\n## Recovery Flag\nfalse\n", encoding="utf-8"
    )
    (vault / BUILD).mkdir(parents=True)
    return vault


def load_settings(work: Path, vault: Path):
    (work / ".env").write_text(
        "\n".join(
            [
                "TELEGRAM_BOT_TOKEN=123456:probe",
                "TELEGRAM_BOT_USERNAME=probe_bot",
                f"APPROVED_DIRECTORY={vault}",
                "AGENTIC_MODE=true",
                "PIN_WORKING_DIRECTORY=true",
                f"DATABASE_URL=sqlite:///{(work / 'data' / 'bot.db').as_posix()}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    os.chdir(work)
    from src.config.settings import Settings

    return Settings()


class StubClaude:
    """Stands in for ClaudeIntegration; records what each run was given."""

    def __init__(self) -> None:
        self.calls = []
        self.reply = "Done."

    async def run_command(
        self, prompt, working_directory, user_id, session_id=None, **kw
    ):
        from src.claude.sdk_integration import ClaudeResponse

        self.calls.append(
            {
                "cwd": str(working_directory),
                "session_id": session_id,
                "force_new": kw.get("force_new", False),
            }
        )
        return ClaudeResponse(
            content=self.reply,
            session_id=f"made-{len(self.calls)}",
            cost=0.0,
            duration_ms=1,
            num_turns=1,
        )


def make_update(thread: int, text: str = "hello"):
    update = MagicMock()
    update.effective_user.id = USER
    update.effective_chat.id = CHAT
    update.message = AsyncMock()
    update.message.message_id = 1
    update.message.text = text
    update.message.message_thread_id = thread
    update.message.chat = AsyncMock()
    update.message.reply_text = AsyncMock(return_value=AsyncMock())
    update.effective_message = update.message
    return update


async def send(orchestrator, user_data: dict, thread: int, reply: str):
    claude = orchestrator.deps["claude_integration"]
    claude.reply = reply
    context = MagicMock()
    context.bot_data = {}
    context.user_data = user_data
    before = len(claude.calls)
    await orchestrator._inject_deps(orchestrator.agentic_text)(
        make_update(thread), context
    )
    if len(claude.calls) != before + 1:
        fail(f"thread {thread}: Claude was not run")
    return claude.calls[-1]


def new_orchestrator(settings):
    from src.bot.orchestrator import MessageOrchestrator

    deps = {
        "claude_integration": StubClaude(),
        "rate_limiter": None,
        "audit_logger": None,
        "storage": None,
    }
    return MessageOrchestrator(settings, deps)


async def restart(settings, user_data: dict) -> dict:
    """Write user_data through the bot's own persistence, then load it anew."""
    from src.bot.core import build_user_data_persistence

    persistence = build_user_data_persistence(settings)
    await persistence.update_user_data(USER, user_data)
    await persistence.flush()
    reloaded = build_user_data_persistence(settings)
    return dict((await reloaded.get_user_data())[USER])


def harmless_read(settings, user_data: dict) -> None:
    from src.security.validators import SecurityValidator

    validator = SecurityValidator(
        settings.approved_directory,
        approved_directories=settings.approved_directories,
    )
    ok, path, error = validator.validate_path(
        "00-System/state.md", user_data.get("current_directory")
    )
    if not ok:
        fail(f"path check refused 00-System/state.md: {error}")
    print(f"harmless read via path check: {path} -> {path.read_text().splitlines()[0]!r}")


def bucket(user_data, thread):
    return user_data["thread_sessions"][f"{CHAT}:{thread}"]


async def run_fresh(settings, root: str) -> None:
    orchestrator = new_orchestrator(settings)
    user_data: dict = {}
    a = await send(orchestrator, user_data, THREAD_A, DRIFT_REPLY)
    print(f"thread A cwd: {a['cwd']}")
    print(f"  stored folder after A's reply: {user_data['current_directory']}")
    if str(user_data["current_directory"]) != root:
        fail("thread A's reply moved the stored folder")
    b = await send(orchestrator, user_data, THREAD_B, "Done.")
    print(f"thread B cwd: {b['cwd']}")
    print(f"  thread A session after B ran: {bucket(user_data, THREAD_A)}")
    if bucket(user_data, THREAD_A)["claude_session_id"] != "made-1":
        fail("thread B's message wiped thread A's session")
    user_data = await restart(settings, user_data)
    print(f"  stored folder after restart: {user_data['current_directory']}")
    orchestrator = new_orchestrator(settings)
    b2 = await send(orchestrator, user_data, THREAD_B, "Done.")
    print(f"thread B cwd after restart: {b2['cwd']}")
    print(f"  thread B resumed session after restart: {b2['session_id']}")
    for label, call in (("A", a), ("B", b), ("B after restart", b2)):
        if call["cwd"] != root:
            fail(f"thread {label} ran in {call['cwd']}, not the vault root")
    if str(user_data["current_directory"]) != root:
        fail("restart brought back a folder other than the root")
    if b2["session_id"] != "made-2":
        fail(f"thread B lost its session across the restart: {b2['session_id']}")
    harmless_read(settings, user_data)
    return "RESULT fresh: all three runs at the vault root"


async def run_lowercased(settings, root: str) -> None:
    stored = Path(root.lower())
    print(f"seeded stored folder (the root lowercased): {stored}")
    if str(stored) == root or not stored.exists():
        fail("setup: the lowercased root must be a different spelling that exists")
    print(f"  same folder as root: {os.path.samefile(stored, root)}")
    user_data = {
        "current_directory": stored,
        "thread_sessions": {
            f"{CHAT}:{THREAD_A}": {"claude_session_id": "seeded-A", "force_new_session": False},
            f"{CHAT}:{THREAD_B}": {"claude_session_id": "seeded-B", "force_new_session": False},
        },
    }
    user_data = await restart(settings, user_data)
    orchestrator = new_orchestrator(settings)
    a = await send(orchestrator, user_data, THREAD_A, "Done.")
    print(f"thread A cwd: {a['cwd']}")
    print(f"thread A claude_session_id passed to Claude: {a['session_id']} "
          f"(force_new={a['force_new']})")
    print(f"thread B bucket after: {bucket(user_data, THREAD_B)}")
    if a["cwd"] != root:
        fail(f"thread A ran in {a['cwd']}")
    if a["session_id"] != "seeded-A" or a["force_new"]:
        fail("the lowercased root was treated as elsewhere and the session dropped")
    if bucket(user_data, THREAD_B)["claude_session_id"] != "seeded-B":
        fail("thread B's session was dropped")
    return "RESULT lowercased: session survived"


async def run_subfolder(settings, root: str) -> None:
    stored = Path(root) / BUILD
    print(f"seeded stored folder: {stored}")
    user_data = {
        "current_directory": stored,
        "thread_sessions": {
            f"{CHAT}:{THREAD_A}": {"claude_session_id": "seeded-A", "force_new_session": False},
            f"{CHAT}:{THREAD_B}": {"claude_session_id": "seeded-B", "force_new_session": False},
        },
    }
    user_data = await restart(settings, user_data)
    orchestrator = new_orchestrator(settings)
    a = await send(orchestrator, user_data, THREAD_A, "Done.")
    print(f"thread A cwd: {a['cwd']}")
    print(f"thread A claude_session_id passed to Claude: {a['session_id']} "
          f"(force_new={a['force_new']})")
    print(f"thread B bucket after: {bucket(user_data, THREAD_B)}")
    if a["cwd"] != root:
        fail(f"thread A ran in {a['cwd']}")
    if a["session_id"] is not None or not a["force_new"]:
        fail("thread A resumed a session made in the subfolder")
    b = bucket(user_data, THREAD_B)
    if b["claude_session_id"] is not None or b["force_new_session"] is not True:
        fail("thread B kept a session made in the subfolder")
    return "RESULT subfolder: folder reset, every thread starts fresh"


async def main(mode: str) -> None:
    base = Path(tempfile.mkdtemp(prefix="ace v1.4 probe "))
    vault = make_vault(base)
    work = base / "bot work"
    work.mkdir()
    settings = load_settings(work, vault)
    import src

    print(f"installed package: {Path(src.__file__).parent}")
    print(f"enable_project_threads={settings.enable_project_threads}")
    pin = getattr(settings, "pin_working_directory", "absent (not ace-v1.4)")
    print(f"pin_working_directory={pin}")
    print(f"agentic_mode={settings.agentic_mode}")
    root = str(settings.approved_directory)
    print(f"vault root: {root}")
    # The behaviour runs first, so against ace-v1.3 the probe fails on the drift
    # itself; the settings check then fails any run where the pin was not on.
    result = await {
        "fresh": run_fresh, "lowercased": run_lowercased, "subfolder": run_subfolder
    }[mode](settings, root)
    if settings.enable_project_threads or pin is not True:
        fail("settings are not the ACE install's (pin on, project threads off)")
    print(result)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"fresh", "lowercased", "subfolder"}:
        fail("usage: folder_pin_probe.py fresh|lowercased|subfolder")
    asyncio.run(main(sys.argv[1]))
