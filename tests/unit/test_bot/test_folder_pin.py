"""ace-v1.4: the bot's working folder cannot drift out of the vault root.

Contract: docs/plans/2026-12-18-folder-drift-contract.md.

Each test names, beside it, the wrong change (mutation) that turns it red.
"""

import ast
import pathlib
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.bot.orchestrator import MessageOrchestrator
from src.claude.sdk_integration import ClaudeResponse
from src.config.settings import Settings

SCAN_NAME = "_update_working_directory_from_claude_response"
SRC = pathlib.Path(__file__).resolve().parents[3] / "src"


def _orchestrator(root: pathlib.Path, **kw) -> MessageOrchestrator:
    settings = Settings(
        telegram_bot_token="test:token",
        telegram_bot_username="testbot",
        approved_directory=root,
        agentic_mode=True,
        **kw,
    )
    return MessageOrchestrator(settings, {})


def _update(text: str = "hi", chat_id: int = 7, thread: int = 5) -> MagicMock:
    update = MagicMock()
    update.effective_user.id = 1
    update.effective_chat.id = chat_id
    update.message = AsyncMock()
    update.message.message_id = 1
    update.message.text = text
    update.message.message_thread_id = thread
    update.message.chat = AsyncMock()
    update.message.reply_text = AsyncMock(return_value=AsyncMock())
    update.effective_message = update.message
    return update


@pytest.fixture
def root(tmp_path) -> pathlib.Path:
    root = tmp_path.resolve()
    (root / "sub").mkdir()
    return root


# ---------------------------------------------------------------------------
# Part two: replies can no longer move the folder (criteria 1 and 2)
# ---------------------------------------------------------------------------


async def _agentic_reply(root: pathlib.Path, content: str) -> dict:
    orchestrator = _orchestrator(root)
    context = MagicMock()
    context.user_data = {"current_directory": root}
    claude = AsyncMock()
    claude.run_command = AsyncMock(
        return_value=ClaudeResponse(
            content=content, session_id="s1", cost=0.0, duration_ms=1, num_turns=1
        )
    )
    context.bot_data = {
        "claude_integration": claude,
        "rate_limiter": None,
        "audit_logger": None,
        "storage": None,
    }
    with patch(
        "src.bot.orchestrator.MessageOrchestrator._start_typing_heartbeat"
    ) as heartbeat:
        task = AsyncMock()
        task.cancel = MagicMock()
        heartbeat.return_value = task
        with patch("src.bot.utils.formatting.ResponseFormatter") as formatter:
            formatter.return_value.format_claude_response.return_value = []
            await orchestrator.agentic_text(_update(), context)
    assert claude.run_command.await_count == 1, "the reply never ran"
    # The session id is set just before where the scan used to run, so this
    # proves the handler got past that point rather than failing early.
    assert context.user_data["claude_session_id"] == "s1"
    return context.user_data


@pytest.mark.parametrize(
    "content",
    [
        "Run this:\ncd sub && ls",
        "Working directory: sub",
        "cd Domains/hll/collaborators/maher/_build",
    ],
)
async def test_agentic_reply_naming_a_folder_leaves_folder_at_root(root, content):
    # Mutation: restore the scan call after the reply in agentic_text -> red
    # for every case: the scan lowercases the reply, so the lowercased folder
    # is created too, which makes the third case bite on case-sensitive disks.
    for top in ("Domains", "domains"):
        (root / top / "hll" / "collaborators" / "maher" / "_build").mkdir(
            parents=True, exist_ok=True
        )
    user_data = await _agentic_reply(root, content)
    assert str(user_data["current_directory"]) == str(root)


def test_no_source_refers_to_the_reply_scan_outside_its_definition():
    # Mutation: leave any one of the six calls or three imports in place,
    # or import the scan under an alias -> red.
    hits = []
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Name):
                name = node.id
            elif isinstance(node, ast.Attribute):
                name = node.attr
            elif isinstance(node, ast.alias):
                name = node.name
            else:
                continue
            if name == SCAN_NAME:
                line = getattr(node, "lineno", "?")
                hits.append(f"{path.relative_to(SRC)}:{line}")
    assert hits == []


def test_no_source_names_the_reply_scan_in_text_outside_its_definition():
    # Catches string references (getattr, importlib) the AST walk cannot see.
    # Mutation: getattr(message, "<scan name>")(...) anywhere under src/ -> red.
    hits = []
    for path in SRC.rglob("*.py"):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            if SCAN_NAME in line and not line.startswith(f"def {SCAN_NAME}("):
                hits.append(f"{path.relative_to(SRC)}:{number + 1}")
    assert hits == []


def test_reply_scan_definition_is_kept_for_existing_patches():
    # The stop-button tests patch the scan by name; deleting the def breaks them.
    # Mutation: delete the def -> red.
    from src.bot.handlers import message

    assert callable(getattr(message, SCAN_NAME))


# ---------------------------------------------------------------------------
# Part three: PIN_WORKING_DIRECTORY (criteria 3 to 7)
# ---------------------------------------------------------------------------


async def _wrapped_view(root, stored, buckets, pin=True, extra=None):
    """Run a handler through _inject_deps; return what it saw and user_data."""
    orchestrator = _orchestrator(root, pin_working_directory=pin)
    seen = {}

    async def agentic_text(update, context):
        seen.update(
            dir=str(context.user_data.get("current_directory")),
            sid=context.user_data.get("claude_session_id"),
            fn=context.user_data.get("force_new_session"),
        )

    context = MagicMock()
    context.bot_data = {}
    context.user_data = {"thread_sessions": buckets}
    if stored is not None:
        context.user_data["current_directory"] = stored
    context.user_data.update(extra or {})
    await orchestrator._inject_deps(agentic_text)(_update(), context)
    return seen, context.user_data


def _keep(sid="keep"):
    return {"7:5": {"claude_session_id": sid, "force_new_session": False}}


def test_pin_setting_defaults_off_and_reads_env(root, monkeypatch):
    # Mutation: default the field to True -> red (first assert).
    monkeypatch.delenv("PIN_WORKING_DIRECTORY", raising=False)
    assert _orchestrator(root).settings.pin_working_directory is False
    monkeypatch.setenv("PIN_WORKING_DIRECTORY", "true")
    assert _orchestrator(root).settings.pin_working_directory is True


async def test_pin_puts_a_stuck_folder_back_at_root(root):
    # Criterion 3. Mutation: drop the pin call from _inject_deps -> red.
    seen, user_data = await _wrapped_view(root, root / "sub", _keep("old"))
    assert seen["dir"] == str(root)
    assert str(user_data["current_directory"]) == str(root)


async def test_reset_starts_every_thread_fresh(root):
    # Criterion 4. Mutations: clear only the active thread's bucket -> red on
    # "7:9"; skip the flat keys -> red on seen; skip force_new_session -> red.
    buckets = {
        "7:5": {"claude_session_id": "old", "force_new_session": False},
        "7:9": {"claude_session_id": "other", "force_new_session": False},
        "7:0": {"claude_session_id": "legacy", "force_new_session": False},
    }
    seen, user_data = await _wrapped_view(root, root / "sub", buckets)
    assert seen["sid"] is None and seen["fn"] is True
    for key in ("7:5", "7:9", "7:0"):
        bucket = user_data["thread_sessions"][key]
        assert bucket["claude_session_id"] is None, key
        assert bucket["force_new_session"] is True, key


async def test_stored_folder_that_no_longer_exists_counts_as_elsewhere(root):
    # Mutation: treat a samefile error as "same folder" -> red.
    seen, _ = await _wrapped_view(root, root / "gone", _keep("old"))
    assert seen["dir"] == str(root)
    assert seen["sid"] is None and seen["fn"] is True


def _root_spellings(root):
    spellings = [root, root / "sub" / "..", str(root)]
    lower = pathlib.Path(str(root).lower())
    if lower.exists() and str(lower) != str(root):
        spellings.append(lower)  # as ace-v1.3 stored it on a case-insensitive disk
    return spellings


async def test_pin_keeps_session_when_stored_folder_is_the_root(root):
    # Criterion 7. Mutations: clear sessions on every message -> red;
    # compare spellings (str or Path equality) instead of folders -> red on
    # root/sub/.. (and on the lowercased root where the disk allows it).
    for stored in _root_spellings(root):
        seen, user_data = await _wrapped_view(root, stored, _keep())
        assert seen["sid"] == "keep", f"session dropped for stored {stored!r}"
        assert seen["fn"] is False, f"forced new session for stored {stored!r}"
        assert user_data["thread_sessions"]["7:5"]["claude_session_id"] == "keep"
        assert str(user_data["current_directory"]) == str(root)


async def test_pin_keeps_session_on_a_first_message_with_no_stored_folder(root):
    # Mutation: treat a missing stored folder as "elsewhere" -> red.
    seen, _ = await _wrapped_view(root, None, _keep())
    assert seen["dir"] == str(root) and seen["sid"] == "keep"


async def test_without_the_setting_the_wrapper_leaves_folder_and_session(root):
    # Criterion 6. Mutation: make the pin unconditional -> red.
    seen, _ = await _wrapped_view(root, root / "sub", _keep(), pin=False)
    assert seen["dir"] == str(root / "sub") and seen["sid"] == "keep"


async def _navigate(root, pin):
    orchestrator = _orchestrator(root, pin_working_directory=pin)
    repo_context = MagicMock()
    repo_context.bot_data = {"claude_integration": None}
    repo_context.user_data = {"current_directory": root}
    repo_update = _update("/repo sub")
    await orchestrator.agentic_repo(repo_update, repo_context)

    query = AsyncMock()
    query.data = "cd:sub"
    query.from_user.id = 1
    button_update = MagicMock()
    button_update.callback_query = query
    button_context = MagicMock()
    button_context.bot_data = {"claude_integration": None}
    button_context.user_data = {"current_directory": root}
    await orchestrator._agentic_callback(button_update, button_context)
    return repo_context, repo_update, button_context, query


async def test_pin_refuses_repo_and_folder_buttons_with_a_reply(root):
    # Criterion 5. Mutations: drop the refusal from agentic_repo or from
    # _agentic_callback -> red (folder moves); return without replying -> red.
    repo_ctx, repo_update, button_ctx, query = await _navigate(root, pin=True)
    assert str(repo_ctx.user_data["current_directory"]) == str(root)
    assert str(button_ctx.user_data["current_directory"]) == str(root)
    assert "claude_session_id" not in repo_ctx.user_data
    assert "claude_session_id" not in button_ctx.user_data
    repo_text = repo_update.message.reply_text.await_args.args[0]
    button_text = query.edit_message_text.await_args.args[0]
    for text in (repo_text, button_text):
        assert "keeps every chat at your vault root" in text


async def test_without_the_setting_repo_and_folder_buttons_still_switch(root):
    # Criterion 6. Mutation: make the refusal unconditional -> red.
    repo_ctx, _, button_ctx, _ = await _navigate(root, pin=False)
    assert str(repo_ctx.user_data["current_directory"]) == str(root / "sub")
    assert str(button_ctx.user_data["current_directory"]) == str(root / "sub")


async def test_repo_listing_still_works_with_the_pin(root):
    # /repo with no name only lists folders; the pin leaves it alone.
    orchestrator = _orchestrator(root, pin_working_directory=True)
    context = MagicMock()
    context.bot_data = {}
    context.user_data = {"current_directory": root}
    update = _update("/repo")
    await orchestrator.agentic_repo(update, context)
    assert "sub/" in update.message.reply_text.await_args.args[0]


async def test_root_briefly_unreadable_does_not_wipe_sessions(root):
    # A dropped drive or permissions hiccup makes samefile raise even for the
    # root itself; an exact match must still count as the same folder.
    # Mutation: remove the exact-match shortcut before samefile -> red.
    with patch("src.bot.orchestrator.os.path.samefile", side_effect=OSError):
        for stored in (root, str(root)):
            seen, _ = await _wrapped_view(root, stored, _keep())
            assert seen["sid"] == "keep", f"session dropped for stored {stored!r}"
