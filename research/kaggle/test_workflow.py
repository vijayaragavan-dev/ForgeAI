"""Offline negative controls. No CLI, GPU, Kaggle account or real result is used."""

import json
import subprocess
from pathlib import Path

import pytest

from research.kaggle import workflow as w

RUN = "a123456789bc"


@pytest.mark.parametrize(
    "change",
    [
        {"is_private": False},
        {"enable_internet": True},
        {"dataset_sources": ["unrelated/data"]},
        {"code_file": "../private.py"},
        {"id_no": 123},
    ],
)
def test_unsafe_metadata_never_reaches_cli(tmp_path, monkeypatch, change):
    cfg = w.settings()
    w.save(tmp_path / w.METADATA, w.read_json(w.HERE / w.METADATA) | change)
    monkeypatch.setattr(w, "HERE", tmp_path)
    monkeypatch.setattr(w, "cli", lambda *a: pytest.fail("unexpected CLI call"))
    with pytest.raises(w.Stopped, match="metadata"):
        w.submit(tmp_path / RUN, "gpu", cfg)


def test_changed_probe_requires_review():
    with pytest.raises(w.Stopped, match="digest"):
        w.payload(RUN, "ollama", w.settings() | {"probe_sha256": "0" * 64})


@pytest.mark.parametrize(
    "mode,seconds", [("gpu", 180), ("ollama", 420), ("live", 3600)]
)
def test_only_two_files_staged_no_resubmit_on_timeout(
    tmp_path, monkeypatch, mode, seconds
):
    calls = []

    def cli(*args, **kwargs):
        calls.append(args[:2])
        folder = Path(args[3])
        assert {p.name for p in folder.iterdir()} == {w.METADATA, w.PROBE}
        meta = w.read_json(folder / w.METADATA)
        assert meta["is_private"] and meta["enable_internet"] is (mode != "gpu")
        text = (folder / w.PROBE).read_text("utf-8")
        assert RUN in text and f'MODE = "{mode}"' in text
        assert ('SNAPSHOT_B64 = ""' in text) is (mode != "live")
        assert ("from forgeai.agent import Agent" in text) is (mode == "live")
        assert len(text.encode()) <= w.PROBE_MAX_BYTES
        assert "synthetic-only" not in text
        assert args[4:] == ("--accelerator", "NvidiaTeslaT4", "--timeout", str(seconds))
        raise w.Stopped("timed out")

    monkeypatch.setenv("KAGGLE_API_TOKEN", "synthetic-only")
    monkeypatch.setattr(w, "check", lambda *_: 1.0)
    monkeypatch.setattr(w, "cli", cli)
    with pytest.raises(w.Stopped, match="timed out"):
        w.submit(tmp_path / RUN, mode, w.settings())
    assert calls == [("kernels", "push")]
    assert w.read_json(tmp_path / RUN / "run.json")["ref"].endswith(f"-{RUN}/1")


@pytest.mark.parametrize("owner,quota", [("other", "10.00h"), ("example", "0.01h")])
def test_wrong_owner_or_exhausted_quota(monkeypatch, owner, quota):
    def cli(*args):
        if args[0] == "quota":
            return json.dumps([{"resource": "GPU", "remaining": quota}])
        assert args[:2] == ("kernels", "init")
        w.save(Path(args[3]) / w.METADATA, {"id": owner + "/template"})

    monkeypatch.setattr(w, "cli", cli)
    with pytest.raises(w.Stopped):
        w.check("example", 180)


def test_deadline_ends_monitor_without_another_request(monkeypatch, tmp_path):
    clock = [0]
    monkeypatch.setattr(w.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        w.time, "sleep", lambda seconds: clock.append(clock.pop() + seconds)
    )
    requests = []

    def cli(*args, timeout):
        requests.append((clock[0], timeout))
        return 'kernel has status "KernelWorkerStatus.QUEUED"'

    monkeypatch.setattr(w, "cli", cli)
    with pytest.raises(w.Stopped, match="wait limit"):
        w.monitor(
            tmp_path, "example/fixture/1", {"monitor_seconds": 91, "poll_seconds": 30}
        )
    assert requests == [(0, 45), (30, 45), (90, 1)]


def test_interrupted_status_has_only_one_retry(tmp_path, monkeypatch):
    calls = []
    delays = []

    def cli(*args, **kwargs):
        calls.append(args)
        raise w.InterruptedRequest("transient")

    monkeypatch.setattr(w, "cli", cli)
    monkeypatch.setattr(w.time, "sleep", delays.append)
    with pytest.raises(w.InterruptedRequest):
        w.monitor(tmp_path, "example/fixture/1", w.settings())
    assert calls == [("kernels", "status", "example/fixture/1")] * 2
    assert delays == [30]


def test_cli_error_does_not_log_secrets(monkeypatch, capsys):
    monkeypatch.setattr(w.shutil, "which", lambda name: name)
    monkeypatch.setattr(
        w.subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess([], 1, "", "401 synthetic-only"),
    )
    with pytest.raises(w.Stopped, match="authenticated") as error:
        w.cli("quota")
    assert "synthetic-only" not in str(error.value) + str(capsys.readouterr())


@pytest.mark.parametrize("fault", ["public", "source", "stale", "mode", "network"])
def test_fetch_rejects_wrong_provenance(tmp_path, monkeypatch, fault):
    meta, source = w.payload(RUN, "gpu", w.settings())
    ref = meta["id"] + "/1"

    def cli(*args):
        assert args[2] == ref
        folder = Path(args[args.index("-p") + 1])
        if args[1] == "pull":
            w.save(
                folder / w.METADATA,
                meta
                | {
                    "is_private": fault != "public",
                    "enable_internet": fault == "network",
                },
            )
            (folder / "script.py").write_text(
                source if fault != "source" else "other", "utf-8"
            )
        else:
            assert fault in ("stale", "mode")
            w.save(
                folder / "result.json",
                {
                    "schema": 1,
                    "run_id": "old" if fault == "stale" else RUN,
                    "mode": "live",
                },
            )

    folder = tmp_path / RUN
    folder.mkdir()
    monkeypatch.setattr(w, "cli", cli)
    with pytest.raises(w.Stopped):
        w.fetch(
            folder,
            {
                "ref": ref,
                "mode": "gpu",
                "metadata": meta,
                "source_sha256": w.digest(source),
            },
        )
    assert not (folder / "result.json").exists()


def test_cuda_flag_without_correct_product_is_not_a_pass(tmp_path):
    folder = tmp_path / RUN
    folder.mkdir()
    w.save(
        folder / "result.json",
        {
            "schema": 1,
            "run_id": RUN,
            "torch": "fixture",
            "cuda": "fixture",
            "cuda_available": True,
            "gpu_count": 1,
            "devices": [
                {
                    "device": "cuda:0",
                    "name": "synthetic",
                    "free_bytes": 1,
                    "total_bytes": 2,
                    "sum": 0,
                    "sha256": "bad",
                }
            ],
        },
    )
    with pytest.raises(w.Stopped, match="matrix"):
        w.analyze(folder, {})
