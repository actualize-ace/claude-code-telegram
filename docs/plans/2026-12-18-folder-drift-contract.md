# Contract: ace-v1.4, the bot stops drifting out of the vault root

## Outcome
With ace-v1.4 installed and `PIN_WORKING_DIRECTORY=true` in its `.env`, every Telegram thread on an install with project threads off (as ACE installs run) runs Claude from the approved vault root: no ACE reply, no stored state from an older version, and no `/repo` or folder button can move it, and a folder already stuck from ace-v1.3 is back at the root, with every thread starting fresh, on the next message.

## Why now
On 2026-12-18 a member's threads (Marc Cooper, office desktop, ace-v1.3, agentic mode) ran from `Domains/hll/collaborators/maher/_build` for about ten hours: a 9:57 AM ACE reply ending in a command that began `cd Domains/hll/collaborators/maher/_build` moved the bot's shared working folder, and every thread after it was told by the bot's own system prompt to keep all file operations inside that folder, so /start, /close and his morning share could not land. He reported it costs 10 to 20 minutes each time and happens two or three times a week (his email, 2026-12-18). Nikhil replied the same evening (Gmail `1a28c396792da175`) committing to a bot version that stops taking its folder from ACE's replies and resets a stuck folder, tested on Windows before it reaches him. Leaving it a month means roughly eight to twelve more lost sessions for him, and the same defect in any other ACE member who runs the bot.

## Scope
### In
- `src/bot/orchestrator.py`: remove the three calls to `_update_working_directory_from_claude_response` (agentic text, document, photo and voice paths); in the handler wrapper's non-project-thread branch, after the thread session loads, pin `current_directory` to the approved directory when the new setting is on, and when the stored folder was elsewhere, clear `claude_session_id` and set `force_new_session` in every thread bucket and in the flat keys; when the setting is on, `/repo <name>` (`agentic_repo` with arguments) and the `cd:` folder buttons (`_agentic_callback`) reply that the bot keeps every chat at the vault root and change nothing.
- `src/bot/handlers/message.py`: remove the three classic-mode calls to the scan. The scan function itself stays defined.
- `src/config/settings.py`: one new setting, `pin_working_directory: bool`, default `False`, read from `PIN_WORKING_DIRECTORY`.
- `.env.example`: one documented line for `PIN_WORKING_DIRECTORY`.
- `CHANGELOG.md`: one entry for ace-v1.4 that names the `PIN_WORKING_DIRECTORY=true` line a member adds to the bot's `.env`; the member update prompt, written after the build and sent only on Nikhil's yes, adds that line.
- New unit tests under `tests/unit/test_bot/` for the behaviour above (names are the builder's choice).
- A tag `ace-v1.4` cut from `ace-v1.3` plus these changes only, and a Windows runner test branch like `test/ace-v1.3-windows`.

### Out
- The body of `_update_working_directory_from_claude_response` (`src/bot/handlers/message.py`): kept, because `tests/unit/test_bot/test_stop_button.py` patches it by name.
- The system prompt sentence in `src/claude/sdk_integration.py` ("All file operations must stay within ..."): unchanged; with the folder pinned it names the vault root.
- `src/security/validators.py`, `src/claude/monitor.py`, the sandbox settings, `src/claude/session.py`, `src/claude/facade.py`: no change to the security checks or to session lookup.
- Project-thread mode (`ENABLE_PROJECT_THREADS=true`, `_apply_thread_routing_context`, `_persist_thread_state`) and its tests in `tests/unit/test_orchestrator.py`: untouched; the pin applies only in the other branch.
- Classic-mode `/cd` (`src/bot/handlers/command.py`) and its callback (`src/bot/handlers/callback.py`): unchanged (see open questions).
- `/new`, `agentic_status`, the stop button, and every existing test file, including the one already failing on ace-v1.3 (`test_agentic_bot_commands`).
- Anything upstream of ace-v1.3 (no merge of upstream v1.7.0 or v1.8.0), the vault's CLAUDE.md opening check, and ACE Desktop.

## Criteria

1. An ACE reply that shows a folder change no longer moves the bot (agentic text path).
   - False if: after an agentic reply whose text contains the line `cd sub` (with `sub` an existing folder in the approved directory), `current_directory` is the `sub` folder.
   - Check: `(awk '/^<!-- check:common -->$/{f=1;next}/^<!-- \/check:common -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md; awk '/^<!-- check:1 -->$/{f=1;next}/^<!-- \/check:1 -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md) | .venv-test/bin/python -`
   - Now: fails
2. No code under `src/` calls, imports or otherwise refers to the reply scan apart from its own definition, so the document, photo, voice and classic-mode paths cannot move the folder either.
   - False if: any call, import, alias or other reference to `_update_working_directory_from_claude_response` remains anywhere under `src/` outside its `def`.
   - Check: `awk '/^<!-- check:2 -->$/{f=1;next}/^<!-- \/check:2 -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md | .venv-test/bin/python -`
   - Now: fails
3. With the pin on, a folder already stuck from an older version is back at the vault root before the next handler runs.
   - False if: with `pin_working_directory=True` and a stored `current_directory` of a subfolder, the handler wrapped by `_inject_deps` sees the subfolder.
   - Check: `(awk '/^<!-- check:common -->$/{f=1;next}/^<!-- \/check:common -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md; awk '/^<!-- check:3 -->$/{f=1;next}/^<!-- \/check:3 -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md) | .venv-test/bin/python -`
   - Now: fails
4. Resetting a stuck folder starts every thread fresh, so no thread resumes a session made in the wrong folder.
   - False if: after the reset, the active thread's handler still sees its old `claude_session_id` or `force_new_session` false, or another thread's bucket still holds its old session.
   - Check: `(awk '/^<!-- check:common -->$/{f=1;next}/^<!-- \/check:common -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md; awk '/^<!-- check:4 -->$/{f=1;next}/^<!-- \/check:4 -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md) | .venv-test/bin/python -`
   - Now: fails
5. With the pin on, `/repo <name>` and the folder buttons leave the chat at the vault root.
   - False if: with `pin_working_directory=True`, `agentic_repo` given `/repo sub` or `_agentic_callback` given `cd:sub` sets `current_directory` to the `sub` folder, or either one sends the member no reply.
   - Check: `(awk '/^<!-- check:common -->$/{f=1;next}/^<!-- \/check:common -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md; awk '/^<!-- check:5 -->$/{f=1;next}/^<!-- \/check:5 -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md) | .venv-test/bin/python -`
   - Now: fails
6. With the pin off (the default), `/repo <name>` and the folder buttons still switch folders as they do today.
   - False if: the builder makes the refusal or the pin unconditional, so `/repo sub` or `cd:sub` leaves `current_directory` at the root without the setting, or the wrapper moves a stored `sub` folder back to the root or drops its session without the setting.
   - Check: `(awk '/^<!-- check:common -->$/{f=1;next}/^<!-- \/check:common -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md; awk '/^<!-- check:6 -->$/{f=1;next}/^<!-- \/check:6 -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md) | .venv-test/bin/python -`
   - Now: passes (guard)
7. With the pin on and the folder already at the root, a thread keeps its session.
   - False if: the builder clears sessions on every message rather than only when the stored folder was elsewhere, or compares spellings rather than folders, so a thread whose stored folder is the root (spelled `root/sub/..`, or lowercased on a case-insensitive disk) loses `claude_session_id`.
   - Check: `(awk '/^<!-- check:common -->$/{f=1;next}/^<!-- \/check:common -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md; awk '/^<!-- check:7 -->$/{f=1;next}/^<!-- \/check:7 -->$/{f=0}f{sub(/^    /,"");print}' docs/plans/2026-12-18-folder-drift-contract.md) | .venv-test/bin/python -`
   - Now: passes (guard)
8. On Windows, ace-v1.4 holds the root across threads and a restart, against a vault path with a space in it.
   - False if: on the Windows runner, after thread A's reply contains `cd Domains/hll/collaborators/maher/_build` as plain text, thread B's next run gets an SDK `cwd` other than the vault root, or a restart brings back a subfolder.
   - Check: human: the Windows runner job (modelled on `test/ace-v1.3-windows`), with `PIN_WORKING_DIRECTORY=true` in its `.env` and `enable_project_threads=False` printed from its settings, prints the SDK `cwd` for thread A, thread B and thread B after a restart, against a disposable vault named with a space; all three are the vault root, and a harmless read of the vault's `00-System/state.md` from that run succeeds. A second run seeds the stored folder as ace-v1.3 wrote it, the vault path lowercased, and shows a thread's `claude_session_id` surviving; a third seeds a real subfolder and shows the reset.
   - Now: fails

Check code (the Check lines above extract and run these blocks):

<!-- check:common -->
    import asyncio, sys, tempfile
    from pathlib import Path
    from unittest.mock import AsyncMock, MagicMock, patch
    from src.bot.orchestrator import MessageOrchestrator
    from src.config.settings import Settings
    def mk(root, **kw):
        return MessageOrchestrator(Settings(telegram_bot_token="t:t", telegram_bot_username="b", approved_directory=root, agentic_mode=True, **kw), {})
    def upd(text="hi", chat_id=7, thread=5):
        u = MagicMock(); u.effective_user.id = 1; u.effective_chat.id = chat_id
        u.message = AsyncMock(); u.message.message_id = 1; u.message.text = text; u.message.message_thread_id = thread
        u.message.chat = AsyncMock(); u.message.reply_text = AsyncMock(return_value=AsyncMock()); u.effective_message = u.message
        return u
    async def wrapped_view(root, stored, buckets, pin=True):
        o = mk(root, pin_working_directory=True) if pin else mk(root)
        seen = {}
        async def agentic_text(update, context):
            seen.update(dir=str(context.user_data.get("current_directory")), sid=context.user_data.get("claude_session_id"), fn=context.user_data.get("force_new_session"))
        c = MagicMock(); c.bot_data = {}
        c.user_data = {"current_directory": stored, "thread_sessions": buckets}
        await o._inject_deps(agentic_text)(upd(), c)
        return seen, c.user_data
    def u_repo_replies(c):
        return c.u1.message.reply_text.await_count
    async def navigate(root, pin):
        o = mk(root, pin_working_directory=True) if pin else mk(root)
        c = MagicMock(); c.bot_data = {"claude_integration": None}; c.user_data = {"current_directory": root}
        u1 = upd("/repo sub"); c.u1 = u1
        await o.agentic_repo(u1, c)
        q = AsyncMock(); q.data = "cd:sub"; q.from_user.id = 1
        u2 = MagicMock(); u2.callback_query = q
        c2 = MagicMock(); c2.bot_data = {"claude_integration": None}; c2.user_data = {"current_directory": root}
        await o._agentic_callback(u2, c2)
        return str(c.user_data["current_directory"]), str(c2.user_data["current_directory"]), u_repo_replies(c), q.edit_message_text.await_count
<!-- /check:common -->

<!-- check:1 -->
    from src.claude.sdk_integration import ClaudeResponse
    async def main():
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); (root / "sub").mkdir()
            o = mk(root); u = upd()
            c = MagicMock(); c.user_data = {"current_directory": root}
            ci = AsyncMock(); ci.run_command = AsyncMock(return_value=ClaudeResponse(content="Run this:\ncd sub && ls", session_id="s1", cost=0.0, duration_ms=1, num_turns=1))
            c.bot_data = {"claude_integration": ci, "rate_limiter": None, "audit_logger": None, "storage": None}
            with patch("src.bot.orchestrator.MessageOrchestrator._start_typing_heartbeat") as hb:
                t = AsyncMock(); t.cancel = MagicMock(); hb.return_value = t
                with patch("src.bot.utils.formatting.ResponseFormatter") as F:
                    F.return_value.format_claude_response.return_value = []
                    await o.agentic_text(u, c)
            assert ci.run_command.await_count == 1, "reply never ran"
            cur = str(c.user_data["current_directory"])
            assert cur == str(root), "folder moved to " + cur
    asyncio.run(main())
<!-- /check:1 -->

<!-- check:2 -->
    import ast, pathlib, sys
    hits = []
    for p in pathlib.Path("src").rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            name = None
            if isinstance(n, ast.Name):
                name = n.id
            elif isinstance(n, ast.Attribute):
                name = n.attr
            elif isinstance(n, ast.alias):
                name = n.name
            if name == "_update_working_directory_from_claude_response":
                hits.append(f"{p}:{getattr(n, 'lineno', '?')}")
    print("\n".join(hits)); sys.exit(1 if hits else 0)
<!-- /check:2 -->

<!-- check:3 -->
    async def main():
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); (root / "sub").mkdir()
            seen, _ = await wrapped_view(root, root / "sub", {"7:5": {"claude_session_id": "old", "force_new_session": False}})
            assert seen["dir"] == str(root), "handler ran in " + seen["dir"]
    asyncio.run(main())
<!-- /check:3 -->

<!-- check:4 -->
    async def main():
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); (root / "sub").mkdir()
            buckets = {"7:5": {"claude_session_id": "old", "force_new_session": False}, "7:9": {"claude_session_id": "other", "force_new_session": False}}
            seen, ud = await wrapped_view(root, root / "sub", buckets)
            assert seen["sid"] is None and seen["fn"] is True, f"active thread kept session {seen}"
            other = ud["thread_sessions"]["7:9"]
            assert other.get("claude_session_id") is None and other.get("force_new_session") is True, f"other thread kept session {other}"
    asyncio.run(main())
<!-- /check:4 -->

<!-- check:5 -->
    async def main():
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); (root / "sub").mkdir()
            repo, button, replies, edits = await navigate(root, pin=True)
            assert repo == str(root) and button == str(root), f"repo={repo} button={button}"
            assert replies >= 1 and edits >= 1, f"no reply to the member: repo replies={replies}, button edits={edits}"
    asyncio.run(main())
<!-- /check:5 -->

<!-- check:6 -->
    async def main():
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); (root / "sub").mkdir()
            repo, button, _, _ = await navigate(root, pin=False)
            want = str(root / "sub")
            assert repo == want and button == want, f"repo={repo} button={button}"
            seen, _ = await wrapped_view(root, root / "sub", {"7:5": {"claude_session_id": "keep", "force_new_session": False}}, pin=False)
            assert seen["dir"] == want and seen["sid"] == "keep", f"wrapper changed state without the setting: {seen}"
    asyncio.run(main())
<!-- /check:6 -->

<!-- check:7 -->
    async def main():
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); (root / "sub").mkdir()
            spellings = [root, root / "sub" / ".."]
            lower = Path(str(root).lower())
            if lower.exists() and str(lower) != str(root):
                spellings.append(lower)
            for stored in spellings:
                seen, _ = await wrapped_view(root, stored, {"7:5": {"claude_session_id": "keep", "force_new_session": False}})
                assert seen["sid"] == "keep", f"session dropped for stored {stored}: {seen}"
    asyncio.run(main())
<!-- /check:7 -->

## Risks and open questions

**Risks**
- None of the profile's sensitive paths is in scope (`src/security/`, `src/claude/sdk_integration.py`, `src/claude/session.py`, `src/bot/core.py` stay untouched). The most sensitive change is the handler wrapper in `src/bot/orchestrator.py`, because it runs before every update, the stop button included: a reset that misfires there touches every message.
- The most likely break outside scope is the folder comparison on Windows. ace-v1.3's scan stored lowercased paths, Marc's vault path contains a space (`marc OS-ace`) and lives in Dropbox, so a stored folder equal to the root but spelled differently could read as "elsewhere" and clear every thread's session on each message. Criterion 7 covers a respelled root on the build machine, and criterion 8 covers the lowercased Windows path ace-v1.3 actually stored.
- A builder could make the pin unconditional (no setting), which silently removes `/repo` for every user; criterion 6 guards it.

**Open questions**
- Default of `PIN_WORKING_DIRECTORY`: default `False`, and the member update prompt adds `PIN_WORKING_DIRECTORY=true` to the bot's `.env`. If wrong (an install without the line), the folder can still move by `/repo` or stay stuck from ace-v1.3, though replies can no longer move it.
- On a reset, clear every thread's session or only the threads whose session was made elsewhere: default clear every thread, because the bot does not record which folder a thread's session was made in. If wrong, a member loses thread continuity once, on the first message after the upgrade, and only if the folder was stuck.
- Classic-mode `/cd` under the pin: default unchanged, because ACE installs run agentic mode. If wrong, a classic-mode user can move the folder and is put back at the root on the next message without being told.
- Should the pin also refuse an absent or invalid approved directory at start-up: default no change, the existing start-up validation stands. If wrong, nothing new breaks; the pin simply uses whatever the bot already accepted.

## Known
- fact: The reply scan is defined in the classic handlers module. Pointer: `src/bot/handlers/message.py:1231`
- fact: The scan matches four patterns, including `cd` and "working directory". Pointer: `src/bot/handlers/message.py:1240-1245`
- fact: The agentic text path calls the scan after a reply. Pointer: `src/bot/orchestrator.py:1138`
- fact: The agentic document path calls the scan. Pointer: `src/bot/orchestrator.py:1386`
- fact: The agentic photo and voice path calls the scan. Pointer: `src/bot/orchestrator.py:1598`
- fact: Classic mode calls the scan at line 406. Pointer: `src/bot/handlers/message.py:406`
- fact: Classic mode calls the scan at line 827. Pointer: `src/bot/handlers/message.py:827`
- fact: Classic mode calls the scan at line 1080. Pointer: `src/bot/handlers/message.py:1080`
- fact: Only the session pointer and the /new flag are per thread; the folder is shared. Pointer: `src/bot/orchestrator.py:192`
- fact: The wrapper loads the thread session in the non-project-thread branch, which is where the pin goes. Pointer: `src/bot/orchestrator.py:165-166`
- fact: `/new` resets the session flags and not the folder. Pointer: `src/bot/orchestrator.py:655-662`
- fact: `/repo <name>` writes the chosen folder into `current_directory`. Pointer: `src/bot/orchestrator.py:1710`
- fact: The `cd:` folder button writes the chosen folder into `current_directory`. Pointer: `src/bot/orchestrator.py:1834`
- fact: The `cd:` button handler runs through the same wrapper. Pointer: `src/bot/orchestrator.py:469-470`
- fact: Every chat is told to keep file operations inside the working directory. Pointer: `src/claude/sdk_integration.py:319-321`
- fact: Unknown settings are ignored, so a check that passes `pin_working_directory` runs on today's code and fails on behaviour, not on an error. Pointer: `src/config/settings.py:359`
- fact: The sandbox is on by default and stays out of scope. Pointer: `src/config/settings.py:165-166`
- fact: ace-v1.4 starts from ace-v1.3. Pointer: commit `996b24c`
- fact: On ace-v1.3, the suite passes apart from the one test already failing. Pointer: `.venv-test/bin/python -m pytest -q -p no:cacheprovider --no-cov --deselect tests/unit/test_orchestrator.py::test_agentic_bot_commands` → `533 passed, 1 deselected`
- fact: A Windows runner job already proved ace-v1.3 and is the model for criterion 8. Pointer: `gh run list --repo actualize-ace/claude-code-telegram --limit 3` → `ace-v1.3 on Windows`
- fact: The stop-button tests patch the scan by name, which is why its body stays. Pointer: `tests/unit/test_bot/test_stop_button.py:219-220`
- assumption: Marc's bot runs in agentic mode with project threads off (his setup runsheet in the vault shows `AGENTIC_MODE=true`; project threads default to off). If wrong: the pin, which lives only in the non-project-thread branch, would not apply to his install.
- assumption: A minimal change meets criteria 1 to 7 without touching any existing test. Checked 2026-12-18 by applying the smallest version in a throwaway copy: all seven command checks passed and the suite stayed at 533 passed, 1 failed (the same pre-existing failure). If wrong: the builder would need to edit tests, which scope puts out.
- constraint: The member release is the smallest change from what he runs today, tested on Windows before he installs it. Source: Nikhil's lesson after ace-v1.2 (memory `feedback_delegate_debug_to_client_ace`) and the reply sent to Marc on 2026-12-18.
- constraint: Nothing reaches Marc without Nikhil's yes to release. Source: the vault's CLAUDE.md, "Nothing ships without Nikhil's yes to release".

## Attack
Reviewer: a fresh general-purpose subagent on Claude Sonnet (the profile names no second-model reviewer; this contract was written on Opus).
1. Issue: "With the pin off (the default), `/repo <name>` and the folder buttons still switch folders as they do today.": check 6 called `agentic_repo` and `_agentic_callback` directly and never went through `_inject_deps`, where the pin lives, so an unconditional pin in the wrapper passed every check.
   Fix: give `wrapped_view` a `pin` parameter and have check 6 also run the wrapper with the pin off, asserting a stored `sub` folder and its session are left alone.
   Folded in: yes. Now reads: "False if: the builder makes the refusal or the pin unconditional, so `/repo sub` or `cd:sub` leaves `current_directory` at the root without the setting, or the wrapper moves a stored `sub` folder back to the root or drops its session without the setting."
2. Issue: "No code path calls the reply scan, so the document, photo, voice and classic-mode paths cannot move the folder either.": check 2 matched only calls by the exact name, so an aliased import would pass while the other paths kept scanning.
   Fix: fail on any name, attribute or import alias referring to the scan outside its definition, and say the imports go too.
   Folded in: yes. Now reads: "No code under `src/` calls, imports or otherwise refers to the reply scan apart from its own definition, so the document, photo, voice and classic-mode paths cannot move the folder either."
3. Issue: "Criterion 8 is where this shows; criterion 7 only covers macOS spelling.": the named Windows risk is a stored root spelled differently (ace-v1.3 stored lowercased paths), yet neither check seeded a respelled root, so a spelling comparison passed and would clear every session on each message.
   Fix: check 7 also stores the root as `root/sub/..` and, on a case-insensitive disk, lowercased; criterion 8 seeds the lowercased Windows path and a real subfolder.
   Folded in: yes. Now reads: "Criterion 7 covers a respelled root on the build machine, and criterion 8 covers the lowercased Windows path ace-v1.3 actually stored."
4. Issue: "`src/bot/orchestrator.py`: remove the three calls to `_update_working_directory_from_claude_response` (agentic text, document, photo and voice paths); in the handler wrapper's non-project-thread branch, after the thread session loads, pin `current_directory` to the approved directory when the new setting is on, and when the stored folder was elsewhere, clear `claude_session_id` and set `force_new_session` in every thread bucket and in the flat keys; when the setting is on, `/repo <name>` (`agentic_repo` with arguments) and the `cd:` folder buttons (`_agentic_callback`) reply that the bot keeps every chat at the vault root and change nothing.": check 5 asserted only that the folder did not change, so a silent return that leaves the member with no answer passed.
   Fix: check 5 also asserts that `/repo sub` sent a reply and the folder button edited its message.
   Folded in: yes. Now reads: "False if: with `pin_working_directory=True`, `agentic_repo` given `/repo sub` or `_agentic_callback` given `cd:sub` sets `current_directory` to the `sub` folder, or either one sends the member no reply."
5. Issue: "With ace-v1.4 installed and `PIN_WORKING_DIRECTORY=true` in its `.env`, every Telegram thread runs Claude from the approved vault root: no ACE reply, no stored state from an older version, and no `/repo` or folder button can move it, and a folder already stuck from ace-v1.3 is back at the root, with every thread starting fresh, on the next message.": the reset only works with the setting on, the default is off, and nothing in scope or the criteria put the line in the member's `.env`, so a release could meet every check and leave his stuck folder in place.
   Fix: name the `.env` line in the CHANGELOG entry and the member update prompt, and run criterion 8 with it set.
   Folded in: yes. Now reads: "`CHANGELOG.md`: one entry for ace-v1.4 that names the `PIN_WORKING_DIRECTORY=true` line a member adds to the bot's `.env`; the member update prompt, written after the build and sent only on Nikhil's yes, adds that line."
6. Issue: "Project-thread mode (`ENABLE_PROJECT_THREADS=true`, `_apply_thread_routing_context`, `_persist_thread_state`) and its tests in `tests/unit/test_orchestrator.py`: untouched; the pin applies only in the other branch.": the Outcome promised every thread, while the pin lives only in the branch used when project threads are off, so the Outcome overclaimed.
   Fix: narrow the Outcome to installs with project threads off, and have criterion 8 print that setting.
   Folded in: yes. Now reads: "With ace-v1.4 installed and `PIN_WORKING_DIRECTORY=true` in its `.env`, every Telegram thread on an install with project threads off (as ACE installs run) runs Claude from the approved vault root: no ACE reply, no stored state from an older version, and no `/repo` or folder button can move it, and a folder already stuck from ace-v1.3 is back at the root, with every thread starting fresh, on the next message."

After folding: every command check was run again on today's code (criteria 1 to 5 fail, guards 6 and 7 pass) and on a throwaway copy with the smallest change applied (all seven pass, suite 533 passed and the same 1 pre-existing failure). Each guard was also run against the wrong change it names (unconditional pin breaks check 6; clearing sessions on every message, or comparing spellings instead of folders, breaks check 7). No pointer line changed.

## Next
- Step-by-step breakdown: `superpowers:writing-plans`, from this contract.
- Checks the build runs (profile): `.venv-test/bin/python -m pytest -q -p no:cacheprovider --no-cov tests/unit/test_bot`, then `.venv-test/bin/python -m pytest -q -p no:cacheprovider --no-cov`, then the Windows runner job for criterion 8; plus every `Check:` line above.

## Lessons applied
- `feedback_delegate_debug_to_client_ace`: a member release is the smallest change from what he runs today, built from his tag and proved on a Windows runner before he installs it; so ace-v1.4 starts from ace-v1.3, merges nothing from upstream, and criterion 8 is the Windows replay.
- `feedback-read-member-setup-before-diagnosing`: the plan is shaped by Marc's actual install (agentic mode, project threads off, office desktop, Dropbox path with a space), which is where the pin lives and why criterion 8 seeds a lowercased Windows path.
- A passing check is not a working system (Universal Rule): each guard was run against the wrong change it names, and each check of the change was proved able to pass on a minimal correct change.
