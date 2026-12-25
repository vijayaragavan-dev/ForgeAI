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

import ollama

from .config import DEFAULT_MODEL, HOST, Blocked, Failure, Settings


class Unavailable(Failure):
    def __init__(self, message="Start local Ollama and check forgeai doctor."):
        super().__init__(message, 3)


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


def download_default(approve):
    """Setup-only action; never exposed to the agent as a tool."""
    if DEFAULT_MODEL in LocalModel.models():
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
        f"Ask local Ollama to download {DEFAULT_MODEL} from its registry? "
        "About 1.36 GB, tested variant Apache-2.0. "
        "https://ollama.com/library/qwen3:1.7b\n"
        f"Confirm the server uses this model directory: {location}"
    ):
        raise Blocked("Download declined.")
    if DEFAULT_MODEL not in LocalModel.models():
        result = metadata(
            "pull", {"model": DEFAULT_MODEL, "stream": False}, timeout=600
        )
        if result.get("status") != "success":
            raise Unavailable(
                "Download incomplete. Check forgeai models before retrying."
            )


@dataclass
class Reply:
    text: str = ""
    calls: list[dict] = field(default_factory=list)
    usage: dict = field(default_factory=dict)


class LocalModel:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.capabilities = set()

    @staticmethod
    def models():
        cloud = metadata("status").get("cloud")
        if not isinstance(cloud, dict) or cloud.get("disabled") is not True:
            raise Unavailable("Set OLLAMA_NO_CLOUD=1 and restart Ollama.")
        names = []
        models = metadata("tags").get("models")
        if not isinstance(models, list):
            raise Unavailable("Invalid Ollama model list.")
        for m in models:
            if not isinstance(m, dict) or m.get("remote_model") or m.get("remote_host"):
                continue
            name = m.get("name")
            if (
                isinstance(name, str)
                and type(m.get("size")) is int
                and m["size"] > 0
                and not name.lower().endswith(("-cloud", ":cloud"))
            ):
                names.append(name)
        return names

    def check(self):
        name = self.settings.model
        if name not in self.models():
            raise Unavailable(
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
        cfg = self.settings
        # A command or a long approval pause may have changed the local service.
        self.check()
        if tools and "tools" not in self.capabilities:
            raise Unavailable("Selected model lacks native tools. Use Ask.")
        start = time.monotonic()
        result = Reply()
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
                    think=False if "thinking" in self.capabilities else None,
                    options={
                        "num_ctx": cfg.context,
                        "temperature": cfg.temperature,
                        "num_predict": 512,
                    },
                )
                for part in stream:
                    if cancelled():
                        raise KeyboardInterrupt
                    if time.monotonic() - start > cfg.model_timeout:
                        raise Failure("Model deadline exceeded.")
                    piece = part.message.content or ""
                    result.text += piece
                    for call in part.message.tool_calls or []:
                        result.calls.append(
                            {
                                "id": getattr(call, "id", None) or uuid4().hex,
                                "name": call.function.name,
                                "args": call.function.arguments,
                            }
                        )
                    if len(result.calls) > 4 or len(result.text) > 65536:
                        raise Failure("Excessive model response.")
                    if piece:
                        emit(piece)
                    if part.done:
                        if part.done_reason not in ("stop", None, ""):
                            raise Failure(
                                "Incomplete model output; no pending calls used."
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
