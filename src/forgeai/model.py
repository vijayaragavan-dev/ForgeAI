"""Only this module talks to the inference runtime."""

import json
import os
import shutil
import time
from contextlib import closing
from dataclasses import dataclass, field
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from uuid import uuid4

from .config import (
    DEFAULT_GENERATION_LIMIT,
    DEFAULT_MODEL,
    HOST,
    Blocked,
    Failure,
    Settings,
)


class Unavailable(Failure):
    def __init__(self, message="Start local Ollama and check forgeai doctor."):
        super().__init__(message, 3)


class ModelMissing(Unavailable):
    """The local server is reachable but the selected model is not installed."""


GENERATION_LIMIT = DEFAULT_GENERATION_LIMIT


class Incomplete(Failure):
    """The runtime stopped early; discard any partial calls and retry safely."""

    def __init__(self, reason="", limit=GENERATION_LIMIT):
        self.reason = reason
        if reason == "length":
            message = (
                f"Model output reached the {limit}-token generation limit "
                "before a complete action; no partial tool calls were used. Retry "
                "with a smaller, single-step request."
            )
        else:
            message = (
                "Model output ended before completion; no partial tool calls were "
                "used. Retry with a smaller, single-step request."
            )
        super().__init__(message)


def metadata(route, body=None, *, timeout=5):
    try:
        with closing(HTTPConnection("127.0.0.1", 11434, timeout=timeout)) as conn:
            conn.request(
                "POST" if body else "GET",
                "/api/" + route,
                json.dumps(body) if body else None,
                {"Content-Type": "application/json"},
            )
            response = conn.getresponse()
            if response.status != 200:
                raise Unavailable(f"Ollama {route} failed (HTTP {response.status}).")
            result = json.loads(response.read(4_000_000))
            if not isinstance(result, dict):
                raise TypeError
            return result
    except (TypeError, ValueError, OSError, HTTPException):
        raise Unavailable() from None


def pull_model(
    model=DEFAULT_MODEL,
    *,
    progress=lambda update: None,
    cancelled=lambda: False,
    timeout=600.0,
):
    """Stream progress from Ollama's supported pull API with cancellation."""

    start = time.monotonic()
    connection = HTTPConnection("127.0.0.1", 11434, timeout=30)
    succeeded = False
    try:
        body = json.dumps({"model": model, "stream": True})
        connection.request(
            "POST",
            "/api/pull",
            body,
            {"Content-Type": "application/json", "Accept": "application/x-ndjson"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise Unavailable(
                f"Ollama pull failed (HTTP {response.status}). Check the local server."
            )
        while True:
            if cancelled():
                raise KeyboardInterrupt
            if time.monotonic() - start > timeout:
                raise Unavailable(
                    "Model download timed out. Check forgeai models and retry."
                )
            raw = response.readline(65537)
            if not raw:
                break
            if len(raw) > 65536:
                raise Unavailable("Invalid Ollama pull response.")
            try:
                update = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeError):
                raise Unavailable("Invalid Ollama pull response.") from None
            if not isinstance(update, dict):
                raise Unavailable("Invalid Ollama pull response.")
            if update.get("error"):
                raise Unavailable("Ollama rejected the model download. Check Ollama.")
            safe = {}
            status = update.get("status")
            if isinstance(status, str):
                safe["status"] = status[:120]
            for key in ("digest",):
                if isinstance(update.get(key), str):
                    safe[key] = update[key][:100]
            for key in ("total", "completed"):
                value = update.get(key)
                if type(value) is int and value >= 0:
                    safe[key] = value
            progress(safe)
            if safe.get("status") == "success":
                succeeded = True
        if not succeeded:
            raise Unavailable(
                "Download incomplete. Check forgeai models before retrying."
            )
    except (KeyboardInterrupt, Failure):
        raise
    except TimeoutError:
        raise Unavailable(
            "Model download interrupted or timed out. Check forgeai models and retry."
        ) from None
    except (OSError, HTTPException, ValueError):
        raise Unavailable(
            "Model download interrupted. Check the local Ollama service and retry; "
            "no other model was downloaded."
        ) from None
    finally:
        connection.close()


def download_model(
    model_name,
    approve,
    *,
    progress=lambda update: None,
    cancelled=lambda: False,
):
    """Setup-only guided install through local Ollama; never a model tool.

    Only the configured local model is requested. ForgeAI never downloads
    alternatives, deletes other models, or starts a download without explicit
    approval.
    """
    name = str(model_name)
    if name == DEFAULT_MODEL:
        description = (
            "About 1.36 GB, tested variant Apache-2.0. "
            "https://ollama.com/library/qwen3:1.7b"
        )
    else:
        description = (
            "Size depends on the model variant; verify free disk space and "
            "internet access first."
        )
    if name in LocalModel.models():
        return
    location = Path(
        os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models"
    )
    if not location.is_absolute() or str(location).startswith(("\\\\", "//")):
        raise Blocked("Check the local Ollama model directory.")
    volume = next((d for d in (location, *location.parents) if d.is_dir()), None)
    if not volume or shutil.disk_usage(volume).free < 2 * 1024**3:
        raise Blocked("Model download requires at least 2 GiB free.")
    if not approve(
        f"Ask local Ollama to download {name} from its registry? {description}\n"
        f"Confirm the server uses this model directory: {location}"
    ):
        raise Blocked("Download declined.")
    if name not in LocalModel.models():
        pull_model(name, progress=progress, cancelled=cancelled)
        if name not in LocalModel.models():
            raise Unavailable(
                "Download incomplete. Check forgeai models before retrying."
            )


def download_default(
    approve,
    *,
    progress=lambda update: None,
    cancelled=lambda: False,
):
    """Setup-only action; never exposed to the agent as a tool."""
    download_model(DEFAULT_MODEL, approve, progress=progress, cancelled=cancelled)


@dataclass
class Reply:
    text: str = ""
    calls: list[dict] = field(default_factory=list)
    usage: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ModelInfo:
    name: str
    size: int
    quantization: str = ""
    family: str = ""
    parameters: str = ""
    modified: str = ""
    digest: str = ""
    capabilities: tuple[str, ...] = ()


def _detail(details, key):
    value = details.get(key) if isinstance(details, dict) else None
    return value[:120] if isinstance(value, str) else ""


def thinking_controls(info, capabilities):
    """Resolve local /show controls, never infer features from a user-chosen tag."""
    thinking = info.get("thinking")
    if thinking is not None:
        values = thinking.get("values") if isinstance(thinking, dict) else None
        if (
            not isinstance(values, list)
            or not 1 <= len(values) <= 16
            or not all(
                type(value) is bool
                or (
                    isinstance(value, str)
                    and 0 < len(value) <= 32
                    and value.isascii()
                    and value.isalnum()
                )
                for value in values
            )
        ):
            raise Unavailable("Invalid local thinking controls.")
        return () if values == [False] else tuple(values)
    if "thinking" not in capabilities:
        return ()
    # Older servers report only the capability. Harmony models require a
    # level, not a boolean. Prefer explicit server controls whenever present.
    family = _detail(info.get("details"), "family")
    architecture = _detail(info.get("model_info"), "general.architecture")
    if {family, architecture} & {"gptoss", "gpt-oss"}:
        return ("low", "medium", "high")
    return (False, True)


def resolve_think(effort, controls):
    if effort == "auto":
        if False in controls:
            return False
        return "low" if "low" in controls else None
    if effort == "off" and not controls:
        return None
    value = {"off": False, "on": True}.get(effort, effort)
    if value not in controls:
        raise Unavailable(
            "Selected model does not support this reasoning effort. "
            "Use auto or a supported setting."
        )
    return value


class LocalModel:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.capabilities = set()
        self.thinking_values = ()
        self.think = None

    @staticmethod
    def catalog():
        """List verified local models and bounded metadata from Ollama."""
        cloud = metadata("status").get("cloud")
        if not isinstance(cloud, dict) or cloud.get("disabled") is not True:
            raise Unavailable(
                "Local-only mode required (OLLAMA_NO_CLOUD=1). Quit your own "
                "Ollama tray app and choose Start local Ollama, or restart "
                "your server with cloud disabled."
            )
        models = metadata("tags").get("models")
        if not isinstance(models, list):
            raise Unavailable("Invalid Ollama model list.")
        result = []
        seen = set()
        for m in models[:500]:
            if not isinstance(m, dict) or m.get("remote_model") or m.get("remote_host"):
                continue
            name = m.get("name")
            if (
                not isinstance(name, str)
                or name in seen
                or type(m.get("size")) is not int
                or m["size"] <= 0
                or name.lower().endswith(("-cloud", ":cloud"))
            ):
                continue
            caps = m.get("capabilities")
            if not (isinstance(caps, list) and all(isinstance(c, str) for c in caps)):
                caps = []
            details = m.get("details")
            if not isinstance(details, dict):
                details = {}

            seen.add(name)
            result.append(
                ModelInfo(
                    name=name,
                    size=m["size"],
                    quantization=_detail(details, "quantization_level"),
                    family=_detail(details, "family"),
                    parameters=_detail(details, "parameter_size"),
                    modified=(
                        m["modified_at"][:80]
                        if isinstance(m.get("modified_at"), str)
                        else ""
                    ),
                    digest=(
                        m["digest"][:80] if isinstance(m.get("digest"), str) else ""
                    ),
                    capabilities=tuple(c[:40] for c in caps[:16]),
                )
            )
        return result

    @staticmethod
    def models():
        return [model.name for model in LocalModel.catalog()]

    def check(self):
        name = self.settings.model
        if name not in self.models():
            raise ModelMissing(
                "Model missing. Use forgeai models and specify an installed name:tag."
            )
        info = metadata("show", {"model": name})
        if info.get("remote_host") or info.get("remote_model"):
            raise Unavailable("Remote model refused.")
        capabilities = info.get("capabilities")
        if (
            not isinstance(capabilities, list)
            or not all(isinstance(c, str) for c in capabilities)
            or "completion" not in capabilities
        ):
            raise Unavailable("Selected model lacks chat completion.")
        controls = thinking_controls(info, capabilities)
        self.think = resolve_think(self.settings.reasoning_effort, controls)
        self.thinking_values = controls
        self.capabilities = set(capabilities)
        return self.capabilities

    def chat(
        self,
        messages,
        tools=(),
        emit=lambda text: None,
        cancelled=lambda: False,
        schema=None,
    ):
        # Metadata checks and the welcome screen need only the local HTTP adapter.
        import ollama

        cfg = self.settings
        # A command or a long approval pause may have changed the local service.
        self.check()
        if tools and "tools" not in self.capabilities:
            raise Unavailable("Selected model lacks native tools. Use Ask.")
        start = time.monotonic()
        result = Reply()
        reasoning_chars = 0
        try:
            # The SDK otherwise copies OLLAMA_API_KEY from the environment.
            with closing(
                ollama.Client(
                    host=HOST,
                    trust_env=False,
                    follow_redirects=False,
                    timeout=cfg.model_timeout,
                    headers={"authorization": "Local"},
                )
            ) as client:
                stream = client.chat(
                    model=cfg.model,
                    messages=messages,
                    tools=tools or None,
                    format=schema,
                    stream=True,
                    think=self.think,
                    options={
                        "num_ctx": cfg.context,
                        "temperature": cfg.temperature,
                        "num_predict": cfg.generation_limit,
                    },
                )
                for part in stream:
                    if cancelled():
                        raise KeyboardInterrupt
                    if time.monotonic() - start > cfg.model_timeout:
                        raise Failure("Model deadline exceeded.")
                    if getattr(part.message, "role", "assistant") != "assistant":
                        raise Failure("Unexpected message role in model stream.")
                    # Ollama parses Harmony. Keep only an aggregate counter:
                    # reasoning never becomes an answer, plan, call or history.
                    thinking = getattr(part.message, "thinking", None)
                    if thinking is not None:
                        if not isinstance(thinking, str):
                            raise Failure("Invalid reasoning stream.")
                        reasoning_chars += len(thinking)
                        if reasoning_chars > 65536:
                            raise Failure("Excessive reasoning stream.")
                    piece = part.message.content or ""
                    result.text += piece
                    for call in part.message.tool_calls or []:
                        if not isinstance(call.function.arguments, dict):
                            raise Failure("Invalid native tool arguments.")
                        result.calls.append(
                            {
                                "id": getattr(call, "id", None) or uuid4().hex,
                                "name": call.function.name,
                                "args": call.function.arguments,
                            }
                        )
                    if len(result.calls) > 4 or len(result.text) > 65536:
                        raise Failure(
                            "Excessive model response. Request one compact action at a time."
                        )
                    if piece:
                        emit(piece)
                    if part.done is True:
                        if part.done_reason not in ("stop", None, ""):
                            raise Incomplete(part.done_reason, cfg.generation_limit)
                        if result.calls and (not tools or schema is not None):
                            raise Failure(
                                "Unexpected tool calls in a tool-free response."
                            )
                        result.usage = {
                            k: getattr(part, k, None)
                            for k in (
                                "prompt_eval_count",
                                "eval_count",
                                "eval_duration",
                                "total_duration",
                                "load_duration",
                            )
                        }
                        result.usage["reasoning_chars"] = reasoning_chars
                        return result
        except (ollama.ResponseError, ollama.RequestError, ConnectionError):
            raise Unavailable("Ollama rejected the request or disconnected.") from None
        except Failure:
            raise
        except Exception as exc:  # noqa: BLE001 - redact transport-specific exceptions
            # Transport-specific messages can contain request data.
            if "timeout" in type(exc).__name__.lower():
                raise Failure("Local model timed out.") from None
            raise Failure("Invalid or interrupted Ollama stream.") from None
        raise Failure("Stream ended without completion.")
