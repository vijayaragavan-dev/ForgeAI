import json
import os
from datetime import datetime

import pytest
from pydantic import ValidationError

from forgeai import __version__, config, setup_state
from forgeai.config import Blocked, Failure, Settings


def test_settings_schema_and_v010_compatibility():
    assert Settings().schema_version == config.SCHEMA_VERSION == 1
    for value in (0, 2, -1):
        with pytest.raises(ValidationError):
            Settings(schema_version=value)

    # A v0.1.0 user file has no schema_version and still validates safely.
    config.USER_CONFIG.write_text(
        'model = "legacy:1"\ncontext = 8192\n', encoding="utf-8"
    )
    assert config.inspect_user_config() == ("ok", "")
    loaded = config.load(None)
    assert loaded.schema_version == 1
    assert loaded.model == "legacy:1"
    assert loaded.context == 8192
    assert config.load(None, skip_user=True).model == config.DEFAULT_MODEL

    # User configuration can still be overridden per call for setup/run.
    assert config.load(None, model="other:2").model == "other:2"


def test_inspect_user_config_classifies_invalid_and_unsafe(tmp_path):
    assert config.inspect_user_config() == ("missing", "")

    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    cases = [
        ('model = "bad:name:extra"\n', "Unknown or invalid option: model"),
        ("bogus = 1\n", "Unknown or invalid option: check configuration keys"),
        ("model = [unterminated\n", "Check TOML encoding"),
        ("context = 999999\n", "Unknown or invalid option: context"),
    ]
    for raw, expected in cases:
        config.USER_CONFIG.write_text(raw, encoding="utf-8")
        status, detail = config.inspect_user_config()
        assert status == "invalid"
        assert expected in detail

    config.USER_CONFIG.write_bytes(b"\xff\xfe\x00bad")
    status, detail = config.inspect_user_config()
    assert status == "invalid" and "Check TOML encoding" in detail

    config.USER_CONFIG.write_text("x" * 9000, encoding="utf-8")
    assert config.inspect_user_config()[0] == "invalid"

    config.USER_CONFIG.unlink()
    config.USER_CONFIG.mkdir()
    status, detail = config.inspect_user_config()
    assert status == "unsafe" and "Unsafe configuration file" in detail
    config.USER_CONFIG.rmdir()

    config.USER_CONFIG.write_text('model = "ok:1"\n', encoding="utf-8")
    monkeypatch_linked = pytest.MonkeyPatch()
    monkeypatch_linked.setattr(config, "linked", lambda path: True)
    try:
        status, detail = config.inspect_user_config()
        assert status == "unsafe"
    finally:
        monkeypatch_linked.undo()


def test_backup_corrupt_user_config_preserves_original(monkeypatch):
    with pytest.raises(Blocked, match="No user configuration"):
        config.backup_corrupt_user_config(lambda action: True)

    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text("bogus = 1\n", encoding="utf-8")

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 2, 3, 4, 5, tzinfo=tz)

    monkeypatch.setattr(config, "datetime", FixedDatetime)
    existing = config.USER_CONFIG.with_name("user.toml.corrupt-20260102-030405")
    existing.write_text("older", encoding="utf-8")

    seen = []
    backup = config.backup_corrupt_user_config(
        lambda action: seen.append(action) or True
    )
    assert backup == config.USER_CONFIG.with_name("user.toml.corrupt-20260102-030405-2")
    assert backup.read_text(encoding="utf-8") == "bogus = 1\n"
    assert not config.USER_CONFIG.exists()
    assert "original contents are kept" in seen[0]

    config.USER_CONFIG.write_text("bogus = 1\n", encoding="utf-8")
    with pytest.raises(Blocked, match="declined"):
        config.backup_corrupt_user_config(lambda action: False)
    assert config.USER_CONFIG.exists()

    config.USER_CONFIG.unlink()
    config.USER_CONFIG.mkdir()
    with pytest.raises(Blocked, match="Unsafe user configuration"):
        config.backup_corrupt_user_config(lambda action: True)
    config.USER_CONFIG.rmdir()


def test_update_user_model_creates_and_migrates_v010(monkeypatch):
    with pytest.raises(Blocked, match="declined"):
        config.update_user_model("demo:1", lambda action: False)
    assert not config.USER_CONFIG.exists()

    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    assert config.update_user_model("demo:1", lambda action: True) == "created"
    text = config.USER_CONFIG.read_text(encoding="utf-8")
    assert "schema_version = 1" in text and 'model = "demo:1"' in text
    assert config.load(None).model == "demo:1"

    # Recreate a v0.1.0 user file without schema_version.
    config.USER_CONFIG.write_text(
        'model = "legacy:1"\ncontext = 8192\ncolor = false\n', encoding="utf-8"
    )
    prompts = []
    assert (
        config.update_user_model("new:2", lambda action: prompts.append(action) or True)
        == "updated"
    )
    assert "new:2" in prompts[0] and "preserved" in prompts[0]
    updated = config.USER_CONFIG.read_text(encoding="utf-8")
    assert updated.splitlines() == [
        "schema_version = 1",
        'model = "new:2"',
        "context = 8192",
        "color = false",
    ]
    loaded = config.load(None)
    assert loaded.model == "new:2" and loaded.context == 8192 and not loaded.color

    # A valid file without a model key gets the model while keeping keys.
    config.USER_CONFIG.write_text(
        "context = 6144\ntemperature = 0.2\n", encoding="utf-8"
    )
    assert config.update_user_model("third:3", lambda action: True) == "updated"
    lines = config.USER_CONFIG.read_text(encoding="utf-8").splitlines()
    assert lines[:3] == [
        "schema_version = 1",
        'model = "third:3"',
        "context = 6144",
    ]
    assert "temperature = 0.2" in lines

    # Declining leaves the file untouched.
    before = config.USER_CONFIG.read_bytes()
    with pytest.raises(Blocked, match="Configuration update declined"):
        config.update_user_model("fourth:4", lambda action: False)
    assert config.USER_CONFIG.read_bytes() == before


def test_update_user_model_rejects_invalid_and_unsafe(monkeypatch):
    with pytest.raises(Failure) as info:
        config.update_user_model("bad:name:extra", lambda action: True)
    assert info.value.code == 2 and "model" in str(info.value)

    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text("not = [valid\n", encoding="utf-8")
    with pytest.raises(Failure) as info:
        config.update_user_model("demo:1", lambda action: True)
    assert info.value.code == 2 and "config.toml" in str(info.value)

    config.USER_CONFIG.write_text('model = "old:1"\nunknown = 1\n', encoding="utf-8")
    with pytest.raises(Failure) as info:
        config.update_user_model("demo:1", lambda action: True)
    assert info.value.code == 2 and "check configuration keys" in str(info.value)

    config.USER_CONFIG.write_text('model = "old:1"\n', encoding="utf-8")
    with monkeypatch.context() as patch:
        patch.setattr(
            config,
            "_read_toml",
            lambda path: (_ for _ in ()).throw(Blocked("Unsafe configuration file")),
        )
        with pytest.raises(Blocked, match="Unsafe configuration file"):
            config.update_user_model("demo:1", lambda action: True)
    monkeypatch.setattr(config, "_regular_single_link", lambda p: False)
    with pytest.raises(Blocked, match="Unsafe configuration file"):
        config.update_user_model("demo:1", lambda action: True)


def test_atomic_write_cleans_temporary_file_on_failure(monkeypatch):
    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text('model = "old:1"\n', encoding="utf-8")

    def broken_replace(source, target):
        raise OSError("disk full")

    monkeypatch.setattr(config.os, "replace", broken_replace)
    with pytest.raises(OSError, match="disk full"):
        config.update_user_model("new:1", lambda action: True)
    assert config.USER_CONFIG.read_text(encoding="utf-8") == 'model = "old:1"\n'
    leftovers = [p for p in config.USER_CONFIG.parent.iterdir() if p.suffix == ".tmp"]
    assert leftovers == []


def test_atomic_write_rejects_link_and_directory_targets(monkeypatch):
    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    with monkeypatch.context() as patch:
        patch.setattr(
            config,
            "linked",
            lambda path: path in (config.USER_CONFIG, config.USER_CONFIG.parent),
        )
        with pytest.raises(Blocked, match="Unsafe configuration file"):
            config._atomic_write(config.USER_CONFIG, b"x")

    config.USER_CONFIG.mkdir()
    with pytest.raises(Blocked, match="Unsafe configuration file"):
        config._atomic_write(config.USER_CONFIG, b"x")
    config.USER_CONFIG.rmdir()

    # Writing a private JSON file creates a normal parent directory if needed.
    fresh = config.APP_DIR / "fresh" / "state.json"
    config.write_private_json(fresh, {"ok": True})
    assert config.read_private_json(fresh) == {"ok": True}


def test_private_json_read_write_and_limits():
    path = config.APP_DIR / "nested" / "state.json"
    assert config.read_private_json(path) is None
    payload = {
        "schema_version": 1,
        "name": "caf\u00e9 \u2014 \u65e5\u672c",
        "items": [1, 2],
    }
    config.write_private_json(path, payload)
    assert config.read_private_json(path) == payload
    assert path.read_text(encoding="utf-8").endswith("\n")
    if os.name != "nt":
        assert path.stat().st_mode & 0o777 == 0o600

    with pytest.raises(ValueError, match="too large"):
        config.write_private_json(path, {"blob": "x" * 70000})

    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError):
        config.read_private_json(path)

    path.write_text(json.dumps({"a": "x" * 100}), encoding="utf-8")
    with pytest.raises(Blocked, match="Unsafe local"):
        config.read_private_json(path, limit=10)

    folder = config.APP_DIR / "as-directory.json"
    folder.mkdir(parents=True, exist_ok=True)
    with pytest.raises(Blocked, match="Unsafe local"):
        config.read_private_json(folder)


def test_setup_complete_requires_valid_completion_record():
    assert setup_state.setup_complete() is False

    record = setup_state.mark_setup_complete(Settings(model="demo:1"))
    assert record["schema_version"] == 1
    assert record["completed"] is True
    assert record["model"] == "demo:1"
    assert record["app_version"] == __version__
    assert "T" in record["completed_at"]
    assert setup_state.setup_complete() is True

    invalid_payloads = [
        {},
        {"schema_version": 2, "completed": True, "model": "demo:1"},
        {"schema_version": 1, "completed": False, "model": "demo:1"},
        {"schema_version": 1, "completed": True, "model": ""},
        {"schema_version": 1, "completed": True, "model": "x" * 121},
        {"schema_version": 1, "completed": True, "model": 7},
        [],
        "complete",
    ]
    for payload in invalid_payloads:
        config.write_private_json(config.SETUP_FILE, payload)
        assert setup_state.setup_complete() is False

    config.SETUP_FILE.write_text("{not json", encoding="utf-8")
    assert setup_state.setup_complete() is False

    config.SETUP_FILE.unlink()
    config.SETUP_FILE.mkdir()
    assert setup_state.setup_complete() is False
    config.SETUP_FILE.rmdir()


def test_recent_workspaces_filter_deduplicate_and_bound(tmp_path):
    assert setup_state.load_recent_workspaces() == []

    entries = [
        str(tmp_path / "One Project"),
        "",
        7,
        str(tmp_path / "One Project"),
        str(tmp_path / "caf\u00e9 \u65e5\u672c"),
        "x" * 4097,
        "bad\x01path",
        *[str(tmp_path / f"p{i}") for i in range(15)],
    ]
    config.write_private_json(
        config.WORKSPACES_FILE, {"schema_version": 1, "workspaces": entries}
    )
    loaded = setup_state.load_recent_workspaces()
    assert len(loaded) == setup_state.RECENTS_LIMIT
    assert loaded[0] == str(tmp_path / "One Project")
    assert loaded[1] == str(tmp_path / "caf\u00e9 \u65e5\u672c")
    assert loaded[2:] == [str(tmp_path / f"p{i}") for i in range(8)]
    assert len(set(loaded)) == len(loaded)

    for payload in (
        {"schema_version": 2, "workspaces": [str(tmp_path)]},
        {"schema_version": 1, "workspaces": "nope"},
        ["not", "dict"],
    ):
        config.write_private_json(config.WORKSPACES_FILE, payload)
        assert setup_state.load_recent_workspaces() == []

    config.WORKSPACES_FILE.write_text("{broken", encoding="utf-8")
    assert setup_state.load_recent_workspaces() == []

    config.WORKSPACES_FILE.unlink()
    config.WORKSPACES_FILE.mkdir()
    assert setup_state.load_recent_workspaces() == []
    config.WORKSPACES_FILE.rmdir()


def test_remember_workspace_resolves_deduplicates_and_handles_failure(
    tmp_path, monkeypatch
):
    target = tmp_path / "Unicode \u00e9 space" / "project"
    target.mkdir(parents=True)
    alias = target / ".." / "project"
    assert setup_state.remember_workspace(alias) is True
    assert setup_state.remember_workspace(target) is True
    second = tmp_path / "second"
    second.mkdir()
    assert setup_state.remember_workspace(second) is True
    entries = setup_state.load_recent_workspaces()
    assert entries[0] == str(second.resolve())
    assert entries[1] == str(target.resolve())
    assert len(entries) == 2

    for index in range(12):
        folder = tmp_path / f"r{index}"
        folder.mkdir()
        setup_state.remember_workspace(folder)
    assert len(setup_state.load_recent_workspaces()) == setup_state.RECENTS_LIMIT

    monkeypatch.setattr(
        setup_state,
        "write_private_json",
        lambda *a, **k: (_ for _ in ()).throw(OSError("read-only")),
    )
    assert setup_state.remember_workspace(target) is False
    assert isinstance(setup_state.now(), str)
