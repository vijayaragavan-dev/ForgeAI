"""Translate the existing synchronous UI callbacks into ordered app messages.

The controller is the only producer. It may wait on a reply; the UI thread never
waits for the controller. Closing the UI invalidates even a queued affirmative.
"""

from __future__ import annotations

import re
import threading
import time
from concurrent.futures import Future

from textual.message import Message

from ..ui import TerminalUI, clean, format_metrics
from . import events
from .dialogs import (
    AboutDialog,
    ApprovalDialog,
    ChooseDialog,
    CommandsDialog,
    DiagnosticsDialog,
    DiffViewer,
    DoctorDialog,
    HelpDialog,
    ModelSelector,
    PathInputDialog,
    PlanDraftDialog,
    SessionBrowser,
    StatusDialog,
)
from .state import workspace_facts
from .themes.tokens import (
    ALIASES,
    STREAM_FLUSH_SECONDS,
    THEME_USAGE_KEYS,
    theme_display_name,
)
from .widgets import (
    ActivityNote,
    EvidenceCard,
    NoticeCard,
    PlanCard,
    SessionSummaryCard,
    StreamingMessage,
    ToolActivity,
    UserMessage,
    WelcomePanel,
    error_card,
)


class ControllerRequest(Message):
    def __init__(self, callback, args, reply=None):
        super().__init__()
        self.callback = callback
        self.args = args
        self.reply = reply


class CyberUI:
    plain = False

    def __init__(self, app):
        self.app = app
        self.theme = app.state.theme
        self.verbose = False
        self.last_error = (
            "ForgeAI could not continue.",
            "Check local setup and retry.",
        )
        self._last_metrics = ""
        self._status_provider = None
        self._cancel = threading.Event()
        self._queued = None
        self._tool = None
        self._objective = ""
        self._stream = None
        self._chunks = []
        self._lock = threading.Lock()
        self._flush_timer = None

    def _wait(self, future):
        while not self.app.closed.is_set():
            try:
                return future.result(timeout=0.1)
            except TimeoutError:
                if future.done():
                    return future.result()
        raise EOFError

    def _call(self, callback, *args):
        reply = Future()
        if self.app.closed.is_set() or not self.app.post_message(
            ControllerRequest(callback, args, reply)
        ):
            raise EOFError
        return self._wait(reply)

    def _dialog(self, dialog, *args, **kwargs):
        if self.cancelled():
            return None
        try:
            result = self._wait(self._call(self.app.open_dialog, dialog, args, kwargs))
        except EOFError:
            return None
        return None if self.cancelled() else result

    def _append(self, widget, *args, **kwargs):
        self.app.main.timeline.append(widget(*args, **kwargs))

    def cancel(self):
        self._cancel.set()

    def cancelled(self):
        return self._cancel.is_set() or self.app.closed.is_set()

    def reset_cancel(self):
        self._cancel.clear()

    def set_status_provider(self, provider):
        self._status_provider = provider

    @property
    def last_metrics(self):
        return self._last_metrics

    def read(self, prompt, *, multiline=False, use_history=True):
        if self.app.closed.is_set():
            raise EOFError
        if not multiline:
            return self.ask_path(prompt)
        self.reset_cancel()
        if self._queued:
            command, self._queued = self._queued, None
            return command
        info = self._status_provider() if self._status_provider else None
        return self._wait(self._call(self.app.request_input, info))

    def set_theme(self, name):
        key = ALIASES.get(str(name).strip().lower().replace("_", "-"))
        if not key:
            return False, self.theme_usage()
        self._call(self.app.apply_theme, key)
        self.theme = key
        return True, f"Theme: {theme_display_name(key)} (this session)."

    def theme_usage(self):
        return f"Theme: {self.theme}. Usage: /theme {THEME_USAGE_KEYS}."

    def set_verbose(self, enabled):
        self.verbose = bool(enabled)
        return self.verbose

    def set_workspace(self, path_or_none):
        self._queued = None
        self._call(self._workspace, workspace_facts(path_or_none))

    def _workspace(self, facts):
        state = self.app.state
        if state.info is not None:
            self.app.main.editor.prompts.clear()
            self.app.main.editor.clear_draft()
            self.app.main.timeline.remove_children()
            state.has_conversation = False
            state.follow = True
        state.workspace_root = facts.root
        state.workspace_display = facts.root or ""
        state.workspace_name = clean(facts.name)
        state.branch, state.git_summary = facts.branch, facts.summary
        state.session = state.active_session = state.restored_session = ""
        state.prior = state.waiting_approval = False
        state.mode = "ask"
        state.task_state = "IDLE"
        state.task_reason = ""
        state.task_started = state.task_finished = None
        state.plan_steps.clear()
        state.tool_events.clear()
        self._tool = None
        self._objective = ""
        self._last_metrics = ""
        self.app.main.refresh_chrome()

    def apply_info(self, info):
        state = self.app.state
        state.apply_info(info)
        state.theme = self.theme
        if not info.session:
            state.active_session = ""
            if not info.prior:
                state.plan_steps.clear()
                state.tool_events.clear()
        if not info.prior:
            state.restored_session = ""
        for panel in self.app.main.query(WelcomePanel):
            panel.refresh_all()
        self.app.main.refresh_chrome()

    def welcome(self, info):
        self._call(self.apply_info, info)
        self._call(self.app.main.show_welcome)

    def status(self, info):
        self._call(self.apply_info, info)
        self._dialog(StatusDialog, info, self.theme)

    def doctor(self, info, checks=None):
        self._call(self.apply_info, info)
        self._dialog(DoctorDialog, info, self.theme, checks=checks)

    def about(self, info=None):
        self._dialog(AboutDialog, info)

    def help(self):
        self._dialog(HelpDialog)

    def commands(self):
        self._dialog(CommandsDialog)

    def onboarding(self, version, title, detail=""):
        def show():
            self.app.main.show_setup_card().update_onboarding(
                clean(version), clean(title), clean(detail)
            )

        self._call(show)

    def status_line(self, label, detail=""):
        def show():
            self.app.main.show_setup_card().add_status(clean(label), clean(detail))
            self.app.on_timeline_layout_changed()

        self._call(show)

    def diagnostics(self, lines):
        self._dialog(DiagnosticsDialog, lines)

    def choose(self, title, options, *, intro="", allow_cancel=True):
        if not options:
            return None
        value = self._dialog(
            ChooseDialog, title, options, intro=intro, allow_cancel=allow_cancel
        )
        if (
            title == "Choose an installed model for this session"
            and not self.can_select_model(value)
        ):
            return None
        return value

    def confirm(self, question):
        # Setup may request installation or downloads. Use the same exact gate.
        return self.approve(question)

    def ask_path(self, prompt):
        return self._dialog(PathInputDialog, prompt) or ""

    def can_select_model(self, name):
        if events.research_only(name):
            self.error("GPT-OSS is research-only. Select a different installed model.")
            return False
        return True

    def pick_model(self, infos, current, *, show_list=True):
        info = self._status_provider() if self._status_provider else None
        runtime = info.runtime if info else self.app.state.runtime
        models = []
        for item in infos:
            name, size, quant, family, caps = events.model_fields(item)
            models.append(
                {
                    "name": name,
                    "size": size,
                    "quant": quant,
                    "family": family,
                    "caps": caps,
                    "research": events.research_only(name, family),
                    "details": events.model_details(item, current, runtime),
                }
            )
        return self._dialog(ModelSelector, models, clean(current), runtime=runtime)

    def sessions(self, rows, workspace=None):
        choice = self._dialog(SessionBrowser, rows, workspace)
        if choice:
            action, sid = choice
            if action in ("forget", "resume") and re.fullmatch(
                r"[A-Za-z0-9_-]+", sid or ""
            ):
                self._queued = f"/{action} {sid}"
            elif action in ("workspace", "clear"):
                self._queued = "/" + action
            elif action == "new":
                self._queued = "/clear"

    def session_summary(
        self, sid, summary, *, mode="", model="", status="", workspace=""
    ):
        def show():
            state = self.app.state
            state.active_session = ""
            state.restored_session = state.session = clean(sid)
            state.prior = True
            state.mode = "ask"
            self._append(
                SessionSummaryCard,
                clean(sid),
                clean(summary),
                mode=clean(mode),
                model=clean(model),
                status=clean(status),
                workspace=clean(workspace),
            )
            self.app.main.refresh_chrome()

        self._call(show)

    def diff(self, status, output):
        self._dialog(DiffViewer, clean(status), clean(output))

    def _notice(self, text, tone):
        self._append(NoticeCard, clean(text), tone=tone)

    def info(self, text):
        self._call(self._notice, text, "info")

    def success(self, text):
        self._call(self._notice, text, "success")

    def error(self, text, hint=None):
        self.last_error = (
            clean(text),
            clean(hint) if hint else events.actionable_hint(text),
        )
        self._call(self._append, error_card, *self.last_error)

    def mode_banner(self, mode):
        def show():
            self.app.state.mode = mode
            self.app.main.refresh_chrome()
            self._notice(events.mode_description(mode), "copper")

        self._call(show)

    def session_header(self, sid, mode, model):
        def show():
            state = self.app.state
            state.active_session = state.session = clean(sid)
            state.restored_session = ""
            state.mode, state.model = mode, clean(model)
            self.app.main.refresh_chrome()

        self._call(show)

    def begin_task(self):
        self.end_stream()
        self._last_metrics = ""
        self._call(self._begin)

    def _begin(self):
        state = self.app.state
        state.busy = state.task_active = True
        state.task_started = time.monotonic()
        state.task_finished = None
        state.task_state = "IDLE"
        state.plan_steps.clear()
        state.tool_events.clear()
        self._tool = None
        self.app.main.refresh_chrome()

    def user(self, task, mode=""):
        def show():
            for panel in self.app.main.query(WelcomePanel):
                panel.remove()
            self.app.state.has_conversation = True
            self._objective = clean(task)
            self._append(UserMessage, self._objective, mode)

        self._call(show)

    def stream(self, chunk):
        text = clean(chunk)
        if not text or self.app.closed.is_set():
            return
        with self._lock:
            first = not self._chunks
            self._chunks.append(text)
        if first:
            self.app.post_message(ControllerRequest(self._schedule_flush, ()))

    def _schedule_flush(self):
        if not self._flush_timer:
            self._flush_timer = self.app.set_timer(STREAM_FLUSH_SECONDS, self._flush)

    async def _flush(self):
        self._flush_timer = None
        with self._lock:
            chunks, self._chunks = self._chunks, []
        if not chunks:
            return
        if self._stream is None:
            self._stream = StreamingMessage()
            await self.app.main.timeline.append_async(self._stream)
        await self._stream.write("".join(chunks))
        self.app.state.stream_active = True
        self.app.on_timeline_layout_changed()

    async def finish_stream(self, cancelled):
        if self._flush_timer:
            self._flush_timer.stop()
        await self._flush()
        if self._stream is not None:
            await self._stream.finish(cancelled=cancelled)
            self._stream = None
            self.app.state.stream_active = False
            self.app.on_timeline_layout_changed()

    def end_stream(self, cancelled=False):
        if not self.app.closed.is_set():
            self._call(self.finish_stream, cancelled or self.cancelled())

    def state(self, state, reason=""):
        self._call(self._transition, state, clean(reason))

    def _transition(self, name, reason):
        state = self.app.state
        if state.task_state != name and name in ("PLANNING", "VERIFYING"):
            self._append(
                ActivityNote, events.state_label(name), tone=events.state_tone(name)
            )
        state.task_state, state.task_reason = name, reason
        state.task_active = name in events.ACTIVE_STATES
        if name in events.TERMINAL_STATES and state.task_finished is None:
            state.task_finished = time.monotonic()
        self.app.main.refresh_chrome()

    def _plan(self, steps):
        self.app.state.plan_steps = list(steps)
        self._append(
            PlanCard,
            steps,
            files=TerminalUI._plan_files(steps),
            objective=self._objective,
        )

    def edit_plan(self, steps):
        self.end_stream()
        if any(clean(step) != step for step in steps):
            self.error("Plan denied: a step cannot be displayed safely.")
            self.cancel()
            return list(steps)
        return self._dialog(PlanDraftDialog, list(steps)) or list(steps)

    def approve(self, action):
        try:
            if self.cancelled():
                return False
            self.end_stream()
            # Never allow consent to content that cannot be shown safely.
            review = action.replace("\r\n", "\n")
            if not review.strip() or clean(review) != review:
                self.error(
                    "Action denied: the complete request cannot be displayed safely."
                )
                return False
            proposal = TerminalUI._parse_proposal(review)
            if review.startswith("Plan:\n") and (
                proposal.kind != "plan"
                or not proposal.steps
                or any(
                    not step.strip() or clean(step) != step for step in proposal.steps
                )
            ):
                self.error("Plan denied: the steps are missing or unsafe to display.")
                return False
            if review.startswith("Runs with your privileges"):
                payload = proposal.command or {}
                if (
                    proposal.kind != "command"
                    or not payload.get("argv")
                    or not payload.get("cwd")
                    or not payload.get("timeout")
                ):
                    self.error(
                        "Command denied: incomplete command, directory or timeout."
                    )
                    return False
            if proposal.kind == "plan":
                self._call(self._plan, proposal.steps)
            accepted = self._dialog(ApprovalDialog, proposal) is True
            if not self.app.closed.is_set():
                self._call(
                    self._notice,
                    f"{proposal.title}: {'approved' if accepted else 'rejected'}",
                    "info" if accepted else "warning",
                )
            return accepted and not self.cancelled()
        except Exception as exc:  # noqa: BLE001 - approval must fail closed on every transport or rendering error
            self.last_error = (
                f"Approval failed ({type(exc).__name__}). Action denied.",
                "Check the request and retry.",
            )
            self.cancel()
            return False

    def notify(self, message):
        text = clean(message).rstrip("\n")
        self.end_stream()
        if not text.strip():
            return
        if phase := events.parse_phase_notice(text):
            self._call(self._activity, *phase, None)
        elif notice := events.parse_tool_notice(text):
            self._call(self._activity, "done", notice.name, notice)
        elif steps := events.plan_steps_from_text(text):
            self._call(self._plan, steps)
        else:
            self._call(self._notice, text, events.notice_tone(text))

    def tool_event(self, phase, name, result=None):
        self.end_stream()
        self._call(self._activity, phase, clean(name), result)

    def _activity(self, phase, name, result):
        items = self.app.state.tool_events
        if phase == "done" and result is None:
            return
        if (
            isinstance(result, events.ToolNotice)
            and self._tool
            and (
                self._tool.tool_name,
                self._tool.raw_status,
                self._tool.output.rstrip("\n"),
            )
            == (name, result.status, result.output)
        ):
            return
        if (
            not self._tool
            or self._tool.tool_name != name
            or self._tool.raw_status not in ("requested", "pending", "running")
        ):
            self._tool = ToolActivity(name)
            self.app.main.timeline.append(self._tool)
            items.append((phase, name, "pending"))
        if result is not None:
            self._tool.expanded = self.verbose
            self._tool.complete(result)
        else:
            self._tool.set_phase("pending" if phase == "requested" else phase)
        items[-1] = (phase, name, self._tool.raw_status)
        self.app.main.query_one("#side-task").refresh()
        self.app.on_timeline_layout_changed()

    def evidence(self, report, *, general=False):
        self.end_stream()
        self._last_metrics = format_metrics(report)

        def show():
            self._transition(report.state, clean(report.reason))
            self._append(EvidenceCard, report, general=general)

        self._call(show)
