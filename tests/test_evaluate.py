"""Offline self-test for the independent evaluation harness."""

import copy
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_evaluate():
    spec = importlib.util.spec_from_file_location(
        "forgeai_evaluate", ROOT / "scripts" / "evaluate.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_scripted_evaluation_suite():
    module = load_evaluate()
    records = [module.evaluate(name, live=False) for name in module.CASES]
    assert len(records) == 11
    assert {record["case"] for record in records} == set(module.CASES)
    for record in records:
        assert record["ok"], (record["case"], record["failures"])
        assert record["model"] == "scripted"
        assert record["failures"] == []
        assert record["intervention"] == 0
        assert record["assertions"]["total"] > 0
        assert record["assertions"]["passed"] == record["assertions"]["total"]


def test_evaluation_detects_incorrect_change(monkeypatch):
    module = load_evaluate()
    case = copy.deepcopy(module.CASES["non_python"])
    case[4][1].calls[0]["args"]["new"] = module.SETTINGS
    monkeypatch.setitem(module.CASES, "non_python", case)
    record = module.evaluate("non_python", live=False)
    assert record["ok"] is False
    assert record["intervention"] == 1
    assert any("settings.json changed" in item for item in record["failures"])
    assert record["assertions"]["passed"] < record["assertions"]["total"]


def test_resource_measurements_and_usage_totals():
    module = load_evaluate()
    assert module.process_mb() is None or module.process_mb() > 0
    assert module.available_mb() is None or module.available_mb() > 0

    from types import SimpleNamespace

    totals = module.usage_totals(
        SimpleNamespace(
            usage=[
                {
                    "prompt_eval_count": 10,
                    "eval_count": 20,
                    "eval_duration": 2_000_000_000,
                }
            ]
        )
    )
    assert totals["prompt_tokens"] == 10
    assert totals["generated_tokens"] == 20
    assert totals["max_prompt_tokens"] == 10
    assert totals["tokens_per_s"] == 10.0


def test_interrupted_evaluation_handles_missing_checkpoint(monkeypatch):
    module = load_evaluate()
    case = copy.deepcopy(module.CASES["interrupted_recovery"])
    case[4][1] = module.Reply("No edit was performed.")
    monkeypatch.setitem(module.CASES, "interrupted_recovery", case)
    record = module.evaluate("interrupted_recovery", live=False)
    assert record["ok"] is False
    assert record["intervention"] == 1
    assert any(
        "prepare preserves applied checkpoint" in item for item in record["failures"]
    )


def test_interrupted_evaluation_resolves_workspace_path(tmp_path):
    module = load_evaluate()
    nested = tmp_path / "nested"
    nested.mkdir()
    alias = nested / ".."
    record = module.evaluate("interrupted_recovery", live=False, folder=alias)
    assert record["ok"] is True, record["failures"]
    assert record["failures"] == []
