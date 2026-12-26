import pytest

from forgeai import config
from forgeai.config import Settings
from forgeai.storage import Store
from forgeai.tools import Registry
from forgeai.workspace import Workspace


@pytest.fixture(autouse=True)
def isolated_config(tmp_path_factory, monkeypatch):
    base = tmp_path_factory.mktemp("forgeai-config")
    monkeypatch.setattr(config, "APP_DIR", base)
    monkeypatch.setattr(config, "USER_CONFIG", base / "user.toml")
    monkeypatch.setattr(config, "DATA", base / "state")
    monkeypatch.setattr(config, "LOGS", base / "logs")
    monkeypatch.setattr(config, "RUNTIME", base / "runtime")
    monkeypatch.setattr(config, "SETUP_FILE", base / "setup.json")
    monkeypatch.setattr(config, "WORKSPACES_FILE", base / "workspaces.json")


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    return Workspace(root)


@pytest.fixture
def store(tmp_path, repo):
    s = Store(repo.root, tmp_path / "state")
    s.start("mock", "build")
    yield s
    s.close()


@pytest.fixture
def reg(repo, store):
    registry = Registry(repo, Settings(), store, "build", lambda action: True)
    registry.authorize_plan(["fixture"])
    return registry


def request(name, id="1", **args):
    return {"name": name, "id": id, "args": args}
