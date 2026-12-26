"""Offline tests for installer GUI text helpers.

The dialogs need a desktop session, so these tests only exercise the pure
formatting helpers and are skipped where tkinter is unavailable.
"""

from __future__ import annotations

import importlib.util

import pytest

if importlib.util.find_spec("tkinter") is None:
    pytest.skip("tkinter is unavailable", allow_module_level=True)

from forgeai import installer as core
from forgeai import installer_gui


def test_progress_text_reports_only_observed_progress():
    assert (
        installer_gui.progress_text("Installing", "Copying files", 5, 10)
        == "[Installing] Copying files - 5 B of 10 B (50%)"
    )
    assert (
        installer_gui.progress_text("Downloading", "Model", 1024, 2048)
        == "[Downloading] Model - 1.0 KiB of 2.0 KiB (50%)"
    )
    assert (
        installer_gui.progress_text("Checking", "Verifying", 12, 10)
        == "[Checking] Verifying - 12 B of 10 B (100%)"
    )
    assert (
        installer_gui.progress_text("Starting", "Waiting for the window", None, None)
        == "[Starting] Waiting for the window"
    )
    assert (
        installer_gui.progress_text("Installing", "Copying", 0, None)
        == "[Installing] Copying"
    )
    for status in (
        "Checking",
        "Ready",
        "Installing",
        "Waiting for approval",
        "Failed",
        "Cancelled",
    ):
        text = installer_gui.progress_text(status, "detail", None, None)
        assert text == f"[{status}] detail"
        assert "ETA" not in text and "remaining" not in text.lower()


def test_action_and_disk_summary_are_honest(tmp_path):
    paths = core.paths_from_env(
        {
            "USERPROFILE": str(tmp_path / "home"),
            "LOCALAPPDATA": str(tmp_path / "home" / "AppData" / "Local"),
            "APPDATA": str(tmp_path / "home" / "AppData" / "Roaming"),
        }
    )
    payload = core.PayloadInfo(
        path=tmp_path / "payload.zip",
        sha256="0" * 64,
        files=(("forgeai.exe", 10), ("ForgeAI-Uninstall.exe", 20)),
        uncompressed_bytes=30,
    )
    for action, existing, expected in (
        ("install", "", "Install ForgeAI"),
        ("upgrade", "0.1.0", "Upgrade ForgeAI 0.1.0"),
        ("repair", core.VERSION, f"Repair ForgeAI {core.VERSION}"),
    ):
        plan = core.InstallPlan(
            action=action,
            existing_version=existing,
            existing_data=True,
            conflicts=(),
            payload=payload,
            required_bytes=100,
            free_bytes=200,
            paths=paths,
            options=core.InstallOptions(),
        )
        summary = installer_gui.action_summary(plan)
        assert expected in summary
        if action in ("upgrade", "repair"):
            assert "preserved" in summary
        else:
            assert "No administrator access is required." in summary
        disk = installer_gui.disk_summary(plan)
        assert "100 B" in disk and "200 B" in disk
        assert "32.0 MiB" in disk
