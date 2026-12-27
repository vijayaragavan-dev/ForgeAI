"""Configuration is data, never a source of execution authority."""

import json
import os
import re
import tempfile
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from platformdirs import user_config_path, user_data_path
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    ValidationInfo,
    field_validator,
)

HOST = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3:1.7b"
DEFAULT_GENERATION_LIMIT = 512
SCHEMA_VERSION = 1
APP_DIR = user_data_path("ForgeAI", appauthor=False)
DATA = APP_DIR / "state"
LOGS = APP_DIR / "logs"
RUNTIME = APP_DIR / "runtime"
SETUP_FILE = APP_DIR / "setup.json"
WORKSPACES_FILE = APP_DIR / "workspaces.json"
USER_CONFIG = user_config_path("ForgeAI", appauthor=False) / "config.toml"


class Failure(Exception):
    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


class Blocked(Failure):
    def __init__(self, message: str):
        super().__init__(message, 4)


class Settings(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    schema_version: int = Field(default=SCHEMA_VERSION, ge=1, le=SCHEMA_VERSION)
    model: str = Field(
        default=DEFAULT_MODEL,
        pattern=r"^[\w.-]+(?:/[\w.-]+)?(?::[\w.-]+)?$",
        max_length=120,
    )
    context: int = Field(default=4096, ge=2048, le=32768)
    generation_limit: int = Field(default=DEFAULT_GENERATION_LIMIT, ge=128, le=4096)
    reasoning_effort: Literal["auto", "off", "on", "low", "medium", "high"] = "auto"
    temperature: float = Field(default=0.1, ge=0, le=1)
    steps: int = Field(default=10, ge=1, le=30)
    retries: int = Field(default=2, ge=0, le=2)
    command_timeout: int = Field(default=60, ge=1, le=300)
    model_timeout: int = Field(default=120, ge=1, le=600)
    retention_days: int = Field(default=30, ge=1, le=365)
    color: bool = True

    @field_validator("generation_limit")
    @classmethod
    def reserve_input(cls, limit: int, info: ValidationInfo):
        if limit + 1024 > info.data.get("context", 32768):
            raise ValueError("Leave at least 1024 tokens for input and framing.")
        return limit

    @property
    def input_budget(self):
        return self.context - self.generation_limit - 128

    @field_validator("model")
    @classmethod
    def local(cls, name):
        if name.casefold().endswith(("-cloud", ":cloud")) or ".." in name:
            raise ValueError("Local model required")
        return name


def linked(path: Path):
    try:
        stat = path.lstat()
        return (
            path.is_symlink()
            or path.is_junction()
            or bool(getattr(stat, "st_file_attributes", 0) & 0x400)
        )
    except OSError:
        return False


def _regular_single_link(path: Path):
    return (
        os.path.lexists(path)
        and not linked(path)
        and path.is_file()
        and path.stat().st_nlink == 1
    )


def _read_toml(path: Path):
    if not os.path.lexists(path):
        return None
    if not _regular_single_link(path):
        raise Blocked("Unsafe configuration file")
    with path.open("rb") as f:
        raw = f.read(8193)
    if len(raw) > 8192:
        raise ValueError
    values = tomllib.loads(raw.decode("utf-8-sig"))
    if not isinstance(values, dict):
        raise ValueError("Configuration must be a TOML table")  # noqa: TRY004
    return values


def save_model(settings: Settings, approve):
    """Initialize a user file only. Never copy project settings or overwrite."""
    path = USER_CONFIG
    if os.path.lexists(path):
        raise Blocked(
            "User configuration already exists. Edit its model field manually."
        )
    line = f'schema_version = {SCHEMA_VERSION}\nmodel = "{settings.model}"\n'
    if not approve(f"Create {path} with:\n{line}"):
        raise Blocked("Configuration creation declined.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if linked(path.parent):
        raise Blocked("Choose an ordinary user configuration directory.")
    try:
        with path.open("x", encoding="utf8") as stream:
            stream.write(line)
    except FileExistsError:
        raise Blocked("Configuration changed; nothing overwritten.") from None


def inspect_user_config():
    """Classify the user configuration without writing or printing private paths.

    Returns ``(status, detail)`` where status is ``missing``, ``ok``, ``invalid``
    or ``unsafe``. Missing files and v0.1.0 files without ``schema_version`` are
    valid: the latter read as schema 1 with safe defaults.
    """
    path = USER_CONFIG
    if not os.path.lexists(path):
        return "missing", ""
    try:
        values = _read_toml(path)
        Settings.model_validate(values or {})
    except Blocked as exc:
        return "unsafe", str(exc)
    except ValidationError as exc:
        key = str(exc.errors()[0]["loc"][0])
        name = key if key in Settings.model_fields else "check configuration keys"
        return "invalid", f"Unknown or invalid option: {name}"
    except (ValueError, OSError):
        return "invalid", "Check TOML encoding, permissions and size of config.toml"
    return "ok", ""


def backup_corrupt_user_config(approve):
    """Preserve an invalid user file under a new name; never delete or overwrite."""
    path = USER_CONFIG
    if not os.path.lexists(path):
        raise Blocked("No user configuration file to recover.")
    if not _regular_single_link(path):
        raise Blocked("Unsafe user configuration file; fix it outside ForgeAI.")
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.corrupt-{stamp}")
    suffix = 1
    while os.path.lexists(backup):
        suffix += 1
        backup = path.with_name(f"{path.name}.corrupt-{stamp}-{suffix}")
    if linked(path.parent):
        raise Blocked("Choose an ordinary user configuration directory.")
    if not approve(
        "Move the invalid user configuration aside to "
        f"{backup.name} and continue with defaults? The original contents are kept."
    ):
        raise Blocked("Configuration recovery declined.")
    os.rename(path, backup)
    return backup


def load(root: Path | None = None, *, skip_user: bool = False, **flags) -> Settings:
    settings = Settings()
    sources: list[Path | None] = []
    if not skip_user:
        sources.append(USER_CONFIG)
    if root is not None:
        sources.append(root / ".forgeai.toml")
    sources.append(None)
    for path in sources:
        try:
            if path is None:
                values = {k: v for k, v in flags.items() if v is not None}
            else:
                values = _read_toml(path)
                if values is None:
                    continue
            new = Settings.model_validate(settings.model_dump() | values)
            if root is not None and path == root / ".forgeai.toml":
                if new.retention_days != settings.retention_days:
                    raise Blocked("History retention is a user-only setting.")
                if new.schema_version != settings.schema_version:
                    raise Blocked("Configuration schema is a user-only setting.")
                if new.reasoning_effort != settings.reasoning_effort:
                    raise Blocked("Reasoning effort is a user-only setting.")
                for key in (
                    "context",
                    "generation_limit",
                    "steps",
                    "retries",
                    "command_timeout",
                    "model_timeout",
                ):
                    if getattr(new, key) > getattr(settings, key):
                        raise Blocked(f"Project cannot increase {key}")
            settings = new
        except ValidationError as exc:
            key = str(exc.errors()[0]["loc"][0])
            raise Failure(
                f"Unknown or invalid option: {key if key in Settings.model_fields else 'check configuration keys'}",
                2,
            ) from None
        except (ValueError, OSError):
            name = path.name if path is not None else "configuration"
            raise Failure(
                f"Check TOML encoding, permissions and size of {name}", 2
            ) from None
    return settings


def _toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    raise ValueError("Unsupported TOML value")


def update_user_model(model_name: str, approve):
    """Atomically change only the model in a validated user configuration.

    Existing keys (including v0.1.0 files without ``schema_version``) are
    preserved; ``schema_version = 1`` is added when missing. Explicit consent
    is required and no unrecognized keys are written.
    """
    try:
        candidate = Settings.model_validate(
            {"model": model_name, "schema_version": SCHEMA_VERSION}
        )
    except ValidationError:
        raise Failure("Unknown or invalid option: model", 2) from None
    path = USER_CONFIG
    if not os.path.lexists(path):
        save_model(candidate, approve)
        return "created"
    try:
        values = _read_toml(path)
    except Blocked:
        raise
    except (ValueError, OSError):
        raise Failure(
            "Check TOML encoding, permissions and size of config.toml", 2
        ) from None
    if not isinstance(values, dict):
        raise Failure("Check TOML encoding, permissions and size of config.toml", 2)
    merged = dict(values)
    merged["model"] = candidate.model
    merged.setdefault("schema_version", SCHEMA_VERSION)
    try:
        validated = Settings.model_validate(merged)
    except ValidationError as exc:
        key = str(exc.errors()[0]["loc"][0])
        raise Failure(
            f"Unknown or invalid option: {key if key in Settings.model_fields else 'check configuration keys'}",
            2,
        ) from None
    original_order = list(values.keys())
    # Preserve the user's existing keys and add only schema_version for the
    # benign v0.1.0 -> schema 1 migration; never inject unrelated defaults.
    ordered_keys = ["schema_version"]
    if "model" not in original_order:
        ordered_keys.append("model")
    for key in original_order:
        if key in ("schema_version", "model"):
            if key not in ordered_keys:
                ordered_keys.append(key)
            continue
        ordered_keys.append(key)
    lines = []
    for key in ordered_keys:
        if key not in Settings.model_fields:
            continue
        lines.append(f"{key} = {_toml_value(getattr(validated, key))}")
    content = ("\n".join(lines) + "\n").encode("utf-8")
    if not approve(
        f'Update {path} to set model = "{candidate.model}"? '
        "Write schema_version = 1. Other validated values are preserved. "
        "Formatting and comments will be replaced."
    ):
        raise Blocked("Configuration update declined.")
    if _read_toml(path) != values:
        raise Blocked("Configuration changed; nothing overwritten.")
    _atomic_write(path, content)
    return "updated"


def _atomic_write(path: Path, content: bytes, mode: int = 0o600):
    if linked(path):
        raise Blocked("Unsafe configuration file")
    _safe_parent(path)
    if os.path.lexists(path) and not _regular_single_link(path):
        raise Blocked("Unsafe configuration file")
    descriptor, name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if os.name != "nt":
            temporary.chmod(mode)
        if linked(path.parent):
            raise Blocked("Choose an ordinary local ForgeAI data directory.")
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _safe_parent(path: Path):
    parent = path.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if linked(parent) or not parent.is_dir():
        raise Blocked("Choose an ordinary local ForgeAI data directory.")


def read_private_json(path: Path, *, limit=65536):
    """Read bounded local JSON. Missing returns None; corrupt raises ValueError."""
    if not os.path.lexists(path):
        return None
    if not _regular_single_link(path) or path.stat().st_size > limit:
        raise Blocked("Unsafe local ForgeAI state file.")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("State file too large")
    return json.loads(data.decode("utf-8"))


def write_private_json(path: Path, payload):
    """Atomically replace a private per-user JSON file with owner-only mode."""
    encoded = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(encoded) > 65536:
        raise ValueError("State payload too large")
    _atomic_write(path, encoded, mode=0o600)


SECRET = re.compile(
    r"(?i)-----BEGIN [\w ]*PRIVATE KEY-----|(?:gh[pousr]_|sk-|github_pat_|AKIA)[\w-]{12,}"
    r"|(?:password|passwd|token|api[_-]?key|secret|authorization)[\"']?\s*[:=]\s*\S+"
    r"|bearer\s+\S+|://[^/\s:@]+:[^/\s@]+@"
)


def clean(text: str) -> str:
    """Remove terminal controls and redact probable credential-bearing lines."""
    text = "".join(c for c in text if c.isprintable() or c in "\n\t")
    if "PRIVATE KEY-----" in text.upper():
        return "[redacted]"
    return "\n".join(
        "[redacted]" if SECRET.search(line) else line for line in text.split("\n")
    )


class SafeStream:
    """Screen whole lines so tokens split across model chunks stay private."""

    def __init__(self, emit):
        self.emit = emit
        self.pending = ""
        self.private = False

    def write(self, chunk):
        self.pending += chunk
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            self.line(line, "\n")

    def line(self, value, end):
        if "PRIVATE KEY-----" in value.upper():
            self.private = True
        self.emit(("[redacted]" if self.private else clean(value)) + end)

    def finish(self):
        if self.pending:
            self.line(self.pending, "")
        self.pending = ""
        self.private = False
