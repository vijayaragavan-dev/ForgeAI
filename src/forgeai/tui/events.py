"""Pure helpers that translate real engine events into honest UI labels."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass

from ..ui import (
    COMMAND_HELP,
    MODE_DESCRIPTIONS,
    MODE_LABELS,
    TerminalUI,
    _actionable_hint,
    _format_elapsed,
    _outcome_hint,
    clean,
)

STATE_LABELS = {
    "IDLE": "Ready",
    "PLANNING": "Planning locally",
    "EXECUTING": "Working locally",
    "AWAITING_APPROVAL": "Waiting for approval",
    "VERIFYING": "Verifying local evidence",
    "COMPLETED": "Completed",
    "FAILED": "Failed",
    "BLOCKED": "Blocked",
    "CANCELLED": "Cancelled",
}
ACTIVE_STATES = {"PLANNING", "EXECUTING", "AWAITING_APPROVAL", "VERIFYING"}
TERMINAL_STATES = {"COMPLETED", "FAILED", "BLOCKED", "CANCELLED"}
STATE_TONES = {
    "PLANNING": "warning",
    "EXECUTING": "copper",
    "AWAITING_APPROVAL": "warning",
    "VERIFYING": "info",
    "COMPLETED": "success",
    "FAILED": "error",
    "BLOCKED": "warning",
    "CANCELLED": "warning",
    "IDLE": "muted",
}
PHASE_LABELS = {
    "requested": "Pending",
    "pending": "Pending",
    "running": "Running",
    "cancelled": "Cancelled",
}
TOOL_ACTIONS = {
    "list_files": "Listing workspace files",
    "read_file": "Reading file",
    "search_code": "Searching code",
    "git_status": "Reviewing git status",
    "git_diff": "Reviewing git diff",
    "write_file": "Applying file change",
    "edit_file": "Applying file change",
    "restore_checkpoint": "Restoring checkpoint",
    "run_command": "Local command",
    "run_tests": "Running tests",
    "update_plan": "Updating plan",
}
REQUIRED_ARG_COMMANDS = {"/resume", "/forget", "/undo"}
INSERT_COMMANDS = {
    "/ask",
    "/plan",
    "/build",
    "/resume",
    "/forget",
    "/undo",
    "/theme",
    "/verbose",
}
EXTRA_COMMAND_DESCRIPTIONS = {
    "/theme": (
        "change session color theme "
        "(copper, cyan, violet, mono, contrast, light; aliases: dark, plain)"
    ),
}


@dataclass(frozen=True)
class ToolNotice:
    name: str
    status: str
    output: str


@dataclass(frozen=True)
class CommandEntry:
    name: str
    usage: str
    args: str
    description: str
    insert_only: bool


def _build_command_catalog() -> tuple[CommandEntry, ...]:
    entries: list[CommandEntry] = []
    for usage, description in COMMAND_HELP:
        names = [part.strip() for part in usage.split(",") if part.strip()]
        for index, raw in enumerate(names):
            name, _, args = raw.partition(" ")
            name = name.strip().lower()
            if not name.startswith("/"):
                continue
            if not name:
                continue
            text = EXTRA_COMMAND_DESCRIPTIONS.get(name, description)
            if name == "/theme":
                raw, args = "/theme NAME", "NAME"
            if index > 0:
                text = "alias for " + names[0].split(" ")[0].strip()
            entries.append(
                CommandEntry(
                    name=name,
                    usage=raw.strip()
                    + (
                        f" | {', '.join(names)}"
                        if index == 0 and len(names) > 1
                        else ""
                    ),
                    args=args.strip(),
                    description=text,
                    insert_only=name in INSERT_COMMANDS,
                )
            )
    return tuple(entries)


COMMAND_CATALOG = _build_command_catalog()


def filter_commands(query: str) -> list[CommandEntry]:
    """Filter the real command registry; name prefix matches rank first."""
    needle = str(query or "").strip().lower().removeprefix("/")
    if not needle:
        return list(COMMAND_CATALOG)
    prefix: list[CommandEntry] = []
    other: list[CommandEntry] = []
    for entry in COMMAND_CATALOG:
        haystack = f"{entry.name} {entry.args} {entry.description}".lower()
        if entry.name[1:].startswith(needle):
            prefix.append(entry)
        elif needle in haystack:
            other.append(entry)
    return prefix + other


def command_query(entry: CommandEntry) -> str:
    """Command text queued/inserted when a palette entry is chosen."""
    if entry.insert_only:
        return entry.name + " "
    return entry.name


def mode_label(mode: str) -> str:
    return MODE_LABELS.get(str(mode or "ask").lower(), "mode")


def mode_description(mode: str) -> str:
    return MODE_DESCRIPTIONS.get(str(mode or "ask").lower(), "")


def state_label(state: str) -> str:
    return STATE_LABELS.get(str(state or "").upper(), clean(str(state or "Working")))


def state_tone(state: str) -> str:
    return STATE_TONES.get(str(state or "").upper(), "muted")


def tool_action_label(name: str) -> str:
    value = clean(str(name or "tool"))
    return TOOL_ACTIONS.get(value, f"Running {value}")


def parse_phase_notice(text: str) -> tuple[str, str] | None:
    match = re.match(r"^(Requested|Pending|Running|Cancelled):\s*([a-z_]+)$", text)
    if not match:
        return None
    return match.group(1).lower(), match.group(2)


def parse_tool_notice(text: str) -> ToolNotice | None:
    match = re.match(
        r"^([a-z_]+): (ok|error|denied|timeout|invalid|pending|running|cancelled|"
        r"blocked|completed|failed|rejected)\n?(.*)$",
        text,
        re.DOTALL,
    )
    if not match:
        return None
    return ToolNotice(match.group(1), match.group(2), match.group(3))


def plan_steps_from_text(text: str) -> list[str]:
    if not TerminalUI._is_plan(text):
        return []
    steps: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^\s*\d+\.\s+(.*)$", line)
        if match:
            steps.append(clean(match.group(1)))
    return steps


def notice_tone(text: str) -> str:
    if text.startswith(("Empty model", "Controller:")):
        return "warning"
    return "info"


def ui_tool_status(raw: str, output: str = "") -> str:
    status = TerminalUI._ui_tool_status(raw)
    if str(raw or "").strip().lower() == "denied":
        lowered = clean(output).lower()
        status = "Rejected" if "declin" in lowered else "Blocked"
    return status


def tool_status_tone(status: str) -> str:
    return {
        "Completed": "success",
        "Failed": "error",
        "Rejected": "warning",
        "Blocked": "error",
        "Cancelled": "muted",
        "Pending": "warning",
        "Running": "copper",
    }.get(status, "copper")


def tool_detail_parts(result) -> str:
    parts: list[str] = []
    exit_code = getattr(result, "exit_code", None)
    if exit_code is not None:
        parts.append(f"exit {exit_code}")
    tests_passed = int(getattr(result, "tests_passed", 0) or 0)
    if tests_passed:
        parts.append(f"tests passed: {tests_passed}")
    raw_status = str(getattr(result, "status", "") or "")
    if raw_status == "timeout":
        parts.append("timed out")
    return "  ".join(parts)


def tool_diagnostics(result) -> str:
    parts: list[str] = []
    duration = getattr(result, "duration", 0)
    if duration:
        parts.append(f"duration={float(duration):.3f}s")
    path = getattr(result, "path", None)
    if path:
        parts.append(f"path={clean(str(path))}")
    checkpoint = getattr(result, "checkpoint", None)
    if checkpoint:
        parts.append(f"checkpoint={clean(str(checkpoint))}")
    return "  ".join(parts)


def tool_preview_lines(
    name: str, raw_status: str, output: str
) -> tuple[list[str], int, str]:
    return TerminalUI._tool_preview(name, raw_status, clean(output))


def outcome_hint(state: str, reason: str) -> str:
    return _outcome_hint(state, reason)


def actionable_hint(message: str) -> str:
    return _actionable_hint(clean(message))


def changes_line(report) -> str:
    return TerminalUI._changes_line(report)


def elapsed_text(seconds: float) -> str:
    return _format_elapsed(seconds)


def research_only(name: str, family: str = "") -> bool:
    """UI policy label for GPT-OSS research-only models; no capability claims."""
    lowered = clean(str(name or "")).casefold().rsplit("/", 1)[-1]
    family_text = clean(str(family or "")).casefold().replace("-", "").replace("_", "")
    return lowered.startswith("gpt-oss") or "gptoss" in family_text


def model_fields(model) -> tuple[str, str, str, str, str]:
    return TerminalUI._model_fields(model)


def model_compat(model) -> str:
    return TerminalUI._model_compat(model)


def model_details(model, current: str, runtime: str = "ready") -> list[tuple[str, str]]:
    """Details taken only from ModelInfo plus explicit policy labels."""
    name, size, quant, family, caps = model_fields(model)
    caps_tuple = tuple(str(c) for c in getattr(model, "capabilities", ()) or ())
    if not caps_tuple:
        tool_text = "not reported; verify before Build"
        thinking = "not reported"
    elif "tools" in caps_tuple:
        tool_text = "native tools advertised by the model"
        thinking = "reported" if "thinking" in caps_tuple else "not reported"
    else:
        tool_text = "chat-only: Build needs a model advertising tools"
        thinking = "reported" if "thinking" in caps_tuple else "not reported"
    modified = clean(str(getattr(model, "modified", "") or "")) or "not reported"
    digest = clean(str(getattr(model, "digest", "") or "")) or "not reported"
    runtime_text = {
        "ready": "ready (local Ollama checked at startup or last refresh)",
        "unavailable": "unavailable at last check",
    }.get(str(runtime or "").lower(), clean(str(runtime or "unknown")))
    current_text = (
        "yes (current session model)" if name == clean(str(current)) else "no"
    )
    research = research_only(name, getattr(model, "family", ""))
    rows = [
        ("Model", name or "not reported"),
        ("Current", current_text),
        ("Installed", "yes (listed by the local Ollama catalog)"),
        ("Runtime", runtime_text),
        ("Size", size),
        ("Quantization", quant),
        ("Family / params", family),
        ("Capabilities", caps or "not reported"),
        ("Tool calls", tool_text),
        ("Thinking", thinking),
        ("Modified", modified),
        ("Digest", digest),
        (
            "Research-only",
            "yes - unavailable for selection" if research else "no",
        ),
    ]
    return rows


def doctor_checks(
    info, *, plain=False, theme="copper", verbose=False
) -> list[tuple[str, str, str]]:
    runtime = clean(info.runtime)
    if info.detail:
        runtime += f" - {clean(info.detail)}"
    caps = ", ".join(clean(c) for c in info.capabilities) or "none"
    checks: list[tuple[str, str, str]] = []
    runtime_state = "ok" if info.runtime == "ready" else "fail"
    checks.append(("Local Ollama + model", runtime_state, runtime))
    checks.append(
        (
            "Model capabilities",
            "ok"
            if "tools" in info.capabilities
            else ("warn" if info.runtime == "ready" else "fail"),
            caps
            + (
                ""
                if "tools" in info.capabilities
                else " | Build needs tools; Ask and Plan remain available"
            ),
        )
    )
    checks.append(
        (
            "Cloud-disabled local endpoint",
            "ok" if info.runtime == "ready" else "warn",
            "http://127.0.0.1:11434 | "
            + (
                "cloud-disabled metadata verified"
                if info.runtime == "ready"
                else "not verified while runtime unavailable"
            ),
        )
    )
    checks.append(("Workspace", "ok", clean(str(info.workspace))))
    checks.append(
        (
            "Terminal",
            "ok" if not plain else "warn",
            (
                f"theme {clean(str(theme))} | "
                f"{'plain/no-color' if plain else 'local color'} | "
                f"verbose {'on' if verbose else 'off'}"
            ),
        )
    )
    checks.append(
        (
            "Python",
            "ok",
            f"{sys.version_info.major}.{sys.version_info.minor} | ForgeAI {clean(info.version)}",
        )
    )
    return checks


def session_summary_lines(summary: str) -> list[str]:
    """Readable transcript preview from a stored local session summary."""
    return TerminalUI._format_session_summary(summary)


def help_reference_text() -> str:
    """Terminal-native help shared by /help cards and the F1 overlay."""
    return "\n".join(
        [
            "CyberForge keys",
            "  Enter        send prompt or command",
            "  Ctrl+J       insert a new line in the composer",
            "  Tab          accept slash completion / move focus",
            "  Up/Down      prompt history at composer edges; list navigation",
            "  /            open command palette when the composer is empty",
            "  Ctrl+P       open command palette",
            "  Ctrl+C       cancel the running task (draft is preserved)",
            "  Ctrl+Q       clean exit (pending approval is rejected)",
            "  Ctrl+Y       copy the latest assistant response",
            "  Ctrl+End     follow the newest timeline output",
            "  PageUp/Dn    scroll timeline or focused dialog details",
            "  F1           this help",
            "  F2           toggle sidebar (overlay below 90 columns)",
            "  F3           open installed model selector",
            "  F4           cycle mode ASK -> PLAN -> BUILD via the controller",
            "  F5           open local session browser",
            "  Esc          dismiss overlay; rejects approval",
            "",
            "Modes",
            "  ASK     read-only questions and workspace reads",
            "  PLAN    read-only numbered planning",
            "  BUILD   each plan, file change and command requires exact approval",
            "",
            "Commands (all real slash commands)",
        ]
        + [f"  {entry.usage:<30} {entry.description}" for entry in COMMAND_CATALOG]
    )
