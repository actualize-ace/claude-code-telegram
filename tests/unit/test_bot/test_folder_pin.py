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
