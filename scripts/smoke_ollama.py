"""Opt-in, single-model evaluation. Never execute model output or pull weights."""

import argparse
import ast
import json
import time
from http.client import HTTPException

from verify_environment import api, local_models


def is_add_function(text):
    # Compare syntax trees, never import or run generated Python.
    code = text.removeprefix("```python").removesuffix("```").strip()
    try:
        return ast.dump(ast.parse(code)) == ast.dump(
            ast.parse("def add(a, b): return a + b")
        )
    except SyntaxError:
        return False


def mock_add(a, b):
    return a + b


def run(model):
    if api("status")["cloud"]["disabled"] is not True:
        raise ValueError("Enable local-only mode first")
    if model not in local_models():
        raise ValueError("Specify an installed local model including its tag")
    if api("ps")["models"]:
        raise ValueError("Start with no models loaded for a cold first request")
    capabilities = api("show", {"model": model})["capabilities"]
    results = {}

    def chat(name, prompt, **extra):
        request = {
            "model": model,
            "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"num_ctx": 4096, "temperature": 0.1, "num_predict": 80},
            "keep_alive": "1m",
            **extra,
        }
        if "thinking" in capabilities:
            request["think"] = False
        start = time.perf_counter()
        reply = api("chat", request, timeout=120)
        if not reply["done"] or reply["message"]["role"] != "assistant":
            raise ValueError("Incomplete chat response")
        results[name] = {
            "wall_ms": round((time.perf_counter() - start) * 1000, 2),
            "load_ms": round(reply["load_duration"] / 1e6, 2),
            "total_ms": round(reply["total_duration"] / 1e6, 2),
            "prompt_ms": round(reply["prompt_eval_duration"] / 1e6, 2),
            "tokens": reply["eval_count"],
            "tokens_per_second": round(
                reply["eval_count"] * 1e9 / reply["eval_duration"], 2
            ),
        }
        return reply["message"]

    answer = chat(
        "instruction", "Respond with exactly the word READY and nothing else."
    )
    results["instruction"]["pass"] = answer["content"].strip() == "READY"
    answer = chat(
        "python",
        "Write only the Python function add(a, b) returning the sum of a and b. "
        "No annotations, comments, docstring, examples or Markdown.",
    )
    results["python"]["pass"] = is_add_function(answer["content"].strip())
    schema = {
        "type": "object",
        "properties": {"answer": {"type": "integer"}},
        "required": ["answer"],
        "additionalProperties": False,
    }
    answer = chat("json", "Return 6 times 7 as JSON with key answer.", format=schema)
    try:
        results["json"]["pass"] = json.loads(answer["content"]) == {"answer": 42}
    except json.JSONDecodeError:
        results["json"]["pass"] = False

    if "tools" in capabilities:
        tool = {
            "name": "mock_add",
            "description": "Add two integers.",
            "parameters": {
                "type": "object",
                "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                "required": ["a", "b"],
            },
        }
        answer = chat(
            "tool",
            "Call mock_add exactly once with a=2 and b=3. Do not answer in text.",
            tools=[{"type": "function", "function": tool}],
        )
        calls = answer.get("tool_calls", [])
        call = calls[0]["function"] if len(calls) == 1 else {}
        args = call.get("arguments")
        valid = call.get("name") == "mock_add" and args == {"a": 2, "b": 3}
        results["tool"]["native_calls"] = len(calls)
        results["tool"]["mock_result"] = mock_add(**args) if valid else None
        results["tool"]["pass"] = results["tool"]["mock_result"] == 5

    loaded = next(m for m in api("ps")["models"] if m["name"] == model)
    return {
        "model": model,
        "capabilities": capabilities,
        "loaded_bytes": loaded["size"],
        "vram_bytes": loaded["size_vram"],
        "context": loaded.get("context_length"),
        "checks": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", help="Exact name:tag from ollama list")
    try:
        report = run(parser.parse_args().model)
    except (
        OSError,
        HTTPException,
        ValueError,
        KeyError,
        TypeError,
        StopIteration,
    ) as exc:
        raise SystemExit(
            f"FAIL: {type(exc).__name__} — check local Ollama and model"
        ) from None
    print(json.dumps(report, indent=2))
    raise SystemExit(int(not all(test["pass"] for test in report["checks"].values())))
