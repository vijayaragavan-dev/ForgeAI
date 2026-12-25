"""Configuration is data, never a source of execution authority."""

import os
import re
import tomllib
from pathlib import Path

from platformdirs import user_config_path, user_data_path
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

HOST = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3:1.7b"
DATA = user_data_path("ForgeAI", appauthor=False) / "state"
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
    model: str = Field(
        default=DEFAULT_MODEL,
        pattern=r"^[\w.-]+(?:/[\w.-]+)?(?::[\w.-]+)?$",
        max_length=120,
    )
    context: int = Field(default=4096, ge=2048, le=32768)
    temperature: float = Field(default=0.1, ge=0, le=1)
    steps: int = Field(default=10, ge=1, le=30)
    retries: int = Field(default=2, ge=0, le=2)
    command_timeout: int = Field(default=60, ge=1, le=300)
    model_timeout: int = Field(default=120, ge=1, le=600)
    retention_days: int = Field(default=30, ge=1, le=365)
    color: bool = True

    @field_validator("model")
    @classmethod
    def local(cls, name):
        if name.casefold().endswith(("-cloud", ":cloud")) or ".." in name:
            raise ValueError("Local model required")
        return name


def linked(path: Path):
    return (
        path.is_symlink()
        or path.is_junction()
        or bool(getattr(path.lstat(), "st_file_attributes", 0) & 0x400)
    )


def save_model(settings: Settings, approve):
    """Initialize a user file only. Never copy project settings or overwrite."""
    path = USER_CONFIG
    if os.path.lexists(path):
        raise Blocked(
            "User configuration already exists. Edit its model field manually."
        )
    line = f'model = "{settings.model}"\n'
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


def load(root: Path, **flags) -> Settings:
    settings = Settings()
    for path in (USER_CONFIG, root / ".forgeai.toml", None):
        try:
            if path is None:
                values = {k: v for k, v in flags.items() if v is not None}
            else:
                if not os.path.lexists(path):
                    continue
                if linked(path) or not path.is_file() or path.stat().st_nlink != 1:
                    raise Blocked("Unsafe configuration file")
                with path.open("rb") as f:
                    raw = f.read(8193)
                if len(raw) > 8192:
                    raise ValueError
                values = tomllib.loads(raw.decode("utf-8-sig"))
            new = Settings.model_validate(settings.model_dump() | values)
            if path == root / ".forgeai.toml":
                if new.retention_days != settings.retention_days:
                    raise Blocked("History retention is a user-only setting.")
                for key in (
                    "context",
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
            raise Failure(
                f"Check TOML encoding, permissions and size of {path.name}", 2
            ) from None
    return settings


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
