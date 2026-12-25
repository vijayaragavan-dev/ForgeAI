"""Deterministic package smoke tests. No model server or network needed."""

import importlib
import sqlite3
from contextlib import closing
from importlib.metadata import version

import forgeai


def test_package_installed():
    assert forgeai.__file__
    assert version("forgeai")


def test_runtime_imports():
    for name in (
        "ollama",
        "typer",
        "rich",
        "prompt_toolkit",
        "pydantic",
        "pathspec",
        "platformdirs",
    ):
        importlib.import_module(name)


def test_sqlite_in_memory():
    with closing(sqlite3.connect(":memory:")) as db:
        assert db.execute("SELECT ? + ?", (2, 3)).fetchone() == (5,)
