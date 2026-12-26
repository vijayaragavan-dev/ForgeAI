"""Tkinter dialogs for the standalone Windows installer and uninstaller.

The engine owns all changes and can be tested offline; this module only asks
for user intent, shows real status/progress and never invents an ETA or speed.
"""

from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from forgeai import installer as core

BG = "#0b1220"
PANEL = "#101b2d"
FIELD = "#152338"
BORDER = "#263a56"
TEXT = "#e8f1fb"
MUTED = "#9bb0c9"
ACCENT = "#34d3f5"
ACCENT_DARK = "#0e7490"
SUCCESS = "#4ade80"
WARNING = "#fbbf24"
ERROR = "#fb7185"


def progress_text(status: str, detail: str, done: int | None, total: int | None) -> str:
    """Format only observed status and byte counts; no speed or ETA estimates."""
    if done is not None and total:
        percent = min(100, max(0, int(done) * 100 // int(total)))
        return (
            f"[{status}] {detail} - {core.format_bytes(done)} of "
            f"{core.format_bytes(total)} ({percent}%)"
        )
    return f"[{status}] {detail}"


def action_summary(plan: core.InstallPlan) -> str:
    if plan.action == "upgrade":
        return (
            f"Upgrade ForgeAI {plan.existing_version} to {core.VERSION}. "
            "Existing settings, sessions and local models are preserved."
        )
    if plan.action == "repair":
        return (
            f"Repair ForgeAI {core.VERSION}. Existing settings, sessions and "
            "local models are preserved."
        )
    return (
        f"Install ForgeAI {core.VERSION} for this Windows account. "
        "No administrator access is required."
    )


def disk_summary(plan: core.InstallPlan) -> str:
    return (
        f"Needs {core.format_bytes(plan.required_bytes)} "
        f"(app files plus {core.format_bytes(core.WORKING_SPACE_BYTES)} working space) - "
        f"{core.format_bytes(plan.free_bytes)} free at the target volume."
    )


def _font(size: int, weight: str = "normal") -> tuple[str, int, str]:
    family = "Segoe UI"
    try:
        if family not in tkfont.families():
            family = "Helvetica"
    except tk.TclError:
        family = "Helvetica"
    return (family, size, weight)


def _style(root: tk.Misc) -> ttk.Style:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("App.TFrame", background=BG)
    style.configure("Panel.TFrame", background=PANEL)
    style.configure("App.TLabel", background=BG, foreground=TEXT)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED)
    style.configure("Panel.TLabel", background=PANEL, foreground=TEXT)
    style.configure("PanelMuted.TLabel", background=PANEL, foreground=MUTED)
    style.configure("Title.TLabel", background=BG, foreground=TEXT)
    style.configure("Tagline.TLabel", background=BG, foreground=ACCENT)
    style.configure("Badge.TLabel", background="#3b2a08", foreground=WARNING)
    style.configure("Success.TLabel", background=PANEL, foreground=SUCCESS)
    style.configure("Warning.TLabel", background=PANEL, foreground=WARNING)
    style.configure(
        "App.TEntry",
        fieldbackground=FIELD,
        foreground=TEXT,
        insertcolor=TEXT,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
    )
    style.configure(
        "App.TCheckbutton",
        background=BG,
        foreground=TEXT,
        indicatorcolor=FIELD,
        focuscolor=BG,
    )
    style.map(
        "App.TCheckbutton",
        background=[("active", BG)],
        foreground=[("disabled", MUTED)],
    )
    style.configure(
        "App.TButton",
        background=PANEL,
        foreground=TEXT,
        bordercolor=BORDER,
        focusthickness=0,
        padding=(14, 8),
    )
    style.map(
        "App.TButton",
        background=[("active", FIELD), ("disabled", PANEL)],
        foreground=[("disabled", MUTED)],
    )
    style.configure(
        "Accent.TButton",
        background=ACCENT_DARK,
        foreground=TEXT,
        bordercolor=ACCENT,
        focusthickness=0,
        padding=(16, 9),
    )
    style.map(
        "Accent.TButton",
        background=[("active", "#0891b2"), ("disabled", "#1f3347")],
        foreground=[("disabled", MUTED)],
    )
    style.configure(
        "App.Horizontal.TProgressbar",
        troughcolor=FIELD,
        background=ACCENT,
        bordercolor=BORDER,
        lightcolor=ACCENT,
        darkcolor=ACCENT,
    )
    return style


def _center(window: tk.Tk, width: int, height: int) -> None:
    window.update_idletasks()
    screen_w = window.winfo_screenwidth()
    screen_h = window.winfo_screenheight()
    x = max(0, (screen_w - width) // 2)
    y = max(0, (screen_h - height) // 3)
    window.geometry(f"{width}x{height}+{x}+{y}")


def _header(parent: tk.Misc, subtitle: str, badge: str) -> tk.Frame:
    header = ttk.Frame(parent, style="App.TFrame")
    header.pack(fill="x")
    stripe = tk.Frame(header, bg=ACCENT, height=4)
    stripe.pack(fill="x")
    inner = ttk.Frame(header, style="App.TFrame")
    inner.pack(fill="x", padx=30, pady=(20, 10))
    ttk.Label(inner, text="ForgeAI", style="Title.TLabel", font=_font(28, "bold")).pack(
        anchor="w"
    )
    ttk.Label(
        inner,
        text="Local intelligence. Your control.",
        style="Tagline.TLabel",
        font=_font(11, "bold"),
    ).pack(anchor="w", pady=(0, 8))
    ttk.Label(inner, text=subtitle, style="Muted.TLabel", font=_font(10)).pack(
        anchor="w"
    )
    badge_label = tk.Label(
        inner,
        text=badge,
        bg="#3a2b08",
        fg=WARNING,
        padx=8,
        pady=3,
        font=_font(9, "bold"),
    )
    badge_label.pack(anchor="w", pady=(10, 0))
    return header


class InstallerWindow:
    def __init__(
        self,
        paths: core.InstallerPaths,
        payload_zip: Path,
        backend: core.Backend,
        env: Mapping[str, str],
    ):
        self.env = dict(env)
        self.backend = backend
        self.payload_zip = Path(payload_zip)
        self.root = tk.Tk()
        self.root.title(f"ForgeAI {core.VERSION} Setup")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        _style(self.root)
        self.events: queue.Queue[tuple] = queue.Queue()
        self.cancel_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.working = False
        self.finished = False
        self.close_when_done = False
        self.result: core.InstallResult | None = None
        self.paths = replace(paths)
        self.payload_info: core.PayloadInfo | None = None
        self.options = core.InstallOptions()
        self._build(paths)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(60, self._poll)
        _center(self.root, 800, 700)
        self._start_payload_check()

    def _build(self, paths: core.InstallerPaths) -> None:
        parent = ttk.Frame(self.root, style="App.TFrame")
        parent.pack(fill="both", expand=True)
        _header(
            parent,
            f"Windows x64 installer - version {core.VERSION} (Experimental Preview)",
            "UNSIGNED PREVIEW BUILD - Windows may show a SmartScreen warning",
        )
        body = ttk.Frame(parent, style="App.TFrame")
        body.pack(fill="both", expand=True, padx=30, pady=(0, 14))

        card = tk.Frame(
            body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1
        )
        card.pack(fill="x")
        inside = ttk.Frame(card, style="Panel.TFrame")
        inside.pack(fill="x", padx=18, pady=14)
        self.summary = ttk.Label(
            inside,
            text="Checking installer payload...",
            style="Panel.TLabel",
            font=_font(10, "bold"),
            wraplength=710,
            justify="left",
        )
        self.summary.pack(anchor="w")
        self.disk = ttk.Label(
            inside,
            text="",
            style="PanelMuted.TLabel",
            font=_font(9),
            wraplength=710,
            justify="left",
        )
        self.disk.pack(anchor="w", pady=(4, 0))
        self.data_note = ttk.Label(
            inside,
            text="",
            style="PanelMuted.TLabel",
            font=_font(9),
            wraplength=710,
            justify="left",
        )
        self.data_note.pack(anchor="w", pady=(4, 0))

        location = ttk.Frame(body, style="App.TFrame")
        location.pack(fill="x", pady=(14, 4))
        ttk.Label(
            location,
            text="Installation folder (this Windows account)",
            style="App.TLabel",
            font=_font(9, "bold"),
        ).pack(anchor="w")
        row = ttk.Frame(location, style="App.TFrame")
        row.pack(fill="x", pady=(4, 0))
        self.location_var = tk.StringVar(value=str(paths.install_dir))
        self.location_entry = ttk.Entry(
            row,
            textvariable=self.location_var,
            style="App.TEntry",
            font=_font(10),
        )
        self.location_entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.browse_button = ttk.Button(
            row,
            text="Browse...",
            style="App.TButton",
            command=self._browse,
        )
        self.browse_button.pack(side="left", padx=(8, 0))
        ttk.Label(
            location,
            text="The default keeps app files under Programs and ForgeAI data separately under LocalAppData\\ForgeAI. Never install into the home folder or a system directory.",
            style="Muted.TLabel",
            font=_font(8),
            wraplength=730,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))
        self.location_entry.bind("<FocusOut>", lambda event: self._refresh_summary())
        self.location_entry.bind("<Return>", lambda event: self._refresh_summary())

        options = ttk.Frame(body, style="App.TFrame")
        options.pack(fill="x", pady=(12, 4))
        self.shortcut_var = tk.BooleanVar(value=True)
        self.launch_var = tk.BooleanVar(value=True)
        self.shortcut_check = ttk.Checkbutton(
            options,
            text="Create a Start Menu shortcut for ForgeAI",
            variable=self.shortcut_var,
            style="App.TCheckbutton",
        )
        self.shortcut_check.pack(anchor="w")
        self.launch_check = ttk.Checkbutton(
            options,
            text=f"Launch ForgeAI {core.VERSION} after installation",
            variable=self.launch_var,
            style="App.TCheckbutton",
        )
        self.launch_check.pack(anchor="w", pady=(4, 0))

        ttk.Label(
            body,
            text=(
                "Adds this folder to the front of your per-user PATH and registers "
                "ForgeAI in Apps & features with a standalone uninstaller. Other "
                "PATH entries, existing uv/source installs, projects, settings, "
                "sessions and Ollama models are not removed."
            ),
            style="Muted.TLabel",
            font=_font(8),
            wraplength=730,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))

        status_card = tk.Frame(
            body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1
        )
        status_card.pack(fill="x", pady=(12, 0))
        status_inner = ttk.Frame(status_card, style="Panel.TFrame")
        status_inner.pack(fill="x", padx=14, pady=10)
        self.status_var = tk.StringVar(value="[Checking] Verifying installer payload")
        self.status_label = ttk.Label(
            status_inner,
            textvariable=self.status_var,
            style="Panel.TLabel",
            font=_font(9, "bold"),
            wraplength=710,
            justify="left",
        )
        self.status_label.pack(anchor="w")
        self.progress = ttk.Progressbar(
            status_inner,
            mode="determinate",
            maximum=100,
            value=0,
            style="App.Horizontal.TProgressbar",
        )
        self.progress.pack(fill="x", pady=(8, 0))

        footer = ttk.Frame(parent, style="App.TFrame")
        footer.pack(fill="x", padx=30, pady=(0, 20))
        ttk.Label(
            footer,
            text=(
                "ForgeAI: MIT. Installing accepts the Microsoft runtime conditions "
                "in Third-party notices on the official repository. Private Python "
                "included; Ollama and model weights are separate."
            ),
            style="Muted.TLabel",
            font=_font(8),
            wraplength=470,
            justify="left",
        ).pack(side="left", anchor="w")
        self.cancel_button = ttk.Button(
            footer,
            text="Cancel",
            style="App.TButton",
            command=self._cancel_clicked,
        )
        self.cancel_button.pack(side="right")
        self.install_button = ttk.Button(
            footer,
            text="Install ForgeAI",
            style="Accent.TButton",
            command=self._install_clicked,
            state="disabled",
        )
        self.install_button.pack(side="right", padx=(0, 8))

    def _start_payload_check(self) -> None:
        def work():
            try:
                info = core.inspect_payload(self.payload_zip)
                self.events.put(("payload", info, None))
            except core.InstallerError as exc:
                self.events.put(("payload", None, exc))
            except Exception:  # noqa: BLE001 - shown as a bounded message
                self.events.put(
                    (
                        "payload",
                        None,
                        core.InstallerError(
                            "The installer payload could not be checked; "
                            "rebuild or redownload the installer."
                        ),
                    )
                )

        threading.Thread(target=work, daemon=True).start()

    def _nearest_dir(self, value: str) -> str:
        try:
            current = Path(os.path.expandvars(os.path.expanduser(value.strip())))
            if not current.is_absolute():
                return str(self.paths.home)
            while not current.is_dir() and current.parent != current:
                current = current.parent
            return str(current if current.is_dir() else self.paths.home)
        except OSError:
            return str(self.paths.home)

    def _browse(self) -> None:
        if self.working:
            return
        chosen = filedialog.askdirectory(
            parent=self.root,
            title="Choose a ForgeAI installation folder",
            initialdir=self._nearest_dir(self.location_var.get()),
            mustexist=False,
        )
        if chosen:
            self.location_var.set(chosen)
            self._refresh_summary()

    def _current_paths(self) -> core.InstallerPaths:
        value = self.location_var.get().strip()
        return core.paths_from_env(self.env, install_dir=value or None)

    def _refresh_summary(self) -> bool:
        if self.working or self.finished:
            return False
        self.install_button.configure(state="disabled")
        try:
            paths = self._current_paths()
            plan = core.prepare_install(
                paths,
                self.payload_zip,
                self.backend,
                self.options,
                env=self.env,
                payload_info=self.payload_info,
            )
        except core.InstallerError as exc:
            self.summary.configure(text="Installation folder needs attention")
            self.disk.configure(text=str(exc), foreground=ERROR)
            self.data_note.configure(text="")
            self.status_var.set(f"[Failed] {exc}")
            return False
        self.paths = plan.paths
        self.summary.configure(text=action_summary(plan))
        self.disk.configure(text=disk_summary(plan), foreground=MUTED)
        notes = []
        if plan.existing_data:
            notes.append(
                "Existing ForgeAI settings, sessions, local state and Ollama "
                "models will be preserved."
            )
        if plan.conflicts:
            notes.append(
                "Another forgeai command is on PATH: "
                + "; ".join(plan.conflicts)
                + ". It will not be deleted or modified. You will be asked before continuing."
            )
        self.data_note.configure(
            text=" ".join(notes), foreground=WARNING if plan.conflicts else MUTED
        )
        self.status_var.set(
            f"[Checking] Ready to {plan.action} ForgeAI {core.VERSION}; review and choose Install"
        )
        self.install_button.configure(state="normal")
        return True

    def _set_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.location_entry.configure(state=state)
        self.browse_button.configure(state=state)
        self.shortcut_check.configure(state=state)
        self.launch_check.configure(state=state)
        self.install_button.configure(state=state)

    def _install_clicked(self) -> None:
        if self.working or self.finished:
            return
        if not self._refresh_summary():
            messagebox.showerror(
                "ForgeAI Setup",
                self.disk.cget("text"),
                parent=self.root,
            )
            return
        options = core.InstallOptions(
            create_shortcut=bool(self.shortcut_var.get()),
            launch=bool(self.launch_var.get()),
            register_path=True,
            accept_conflicts=False,
        )
        try:
            plan = core.prepare_install(
                self.paths,
                self.payload_zip,
                self.backend,
                options,
                env=self.env,
                payload_info=self.payload_info,
            )
        except core.InstallerError as exc:
            messagebox.showerror("ForgeAI Setup", str(exc), parent=self.root)
            return
        if plan.conflicts:
            confirmed = messagebox.askyesno(
                "Existing ForgeAI command found",
                "Another forgeai command was found on PATH:\n\n"
                + "\n".join(plan.conflicts)
                + "\n\nForgeAI will add this installation folder to the front of "
                "your per-user PATH. The existing launcher, its configuration, "
                "sessions and models will not be removed or modified.\n\n"
                "Continue with installation?",
                parent=self.root,
                icon="warning",
            )
            if not confirmed:
                self.status_var.set(
                    "[Cancelled] Installation was not started; nothing was changed"
                )
                return
            options = replace(options, accept_conflicts=True)
        self.working = True
        self.cancel_event.clear()
        self._set_controls(False)
        self.install_button.configure(state="disabled", text="Installing...")
        self.cancel_button.configure(state="normal", text="Cancel install")
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.status_var.set("[Checking] Starting installation")
        self._start_worker(self.paths, self.payload_zip, options)

    def _start_worker(
        self,
        paths: core.InstallerPaths,
        payload_zip: Path,
        options: core.InstallOptions,
    ) -> None:
        def progress(status: str, detail: str, done: int | None, total: int | None):
            self.events.put(("progress", status, detail, done, total))

        def work():
            try:
                result = core.install_forgeai(
                    paths,
                    payload_zip,
                    self.backend,
                    options,
                    env=self.env,
                    progress=progress,
                    approve_conflict=lambda detail: True,
                    cancelled=self.cancel_event.is_set,
                )
                self.events.put(("done", result, None))
            except core.InstallerCancelled as exc:
                self.events.put(("cancelled", exc, None))
            except core.InstallerError as exc:
                self.events.put(("failed", exc, None))
            except Exception:  # noqa: BLE001 - never show a raw stack trace
                self.events.put(
                    (
                        "failed",
                        core.InstallerError(
                            "Installation failed unexpectedly. Previous app files, "
                            "PATH entries and registration were preserved where "
                            "possible; check permissions and retry."
                        ),
                        None,
                    )
                )

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def _cancel_clicked(self) -> None:
        if self.working:
            self.cancel_event.set()
            self.cancel_button.configure(state="disabled")
            self.status_var.set("[Cancelled] Cancelling after the current copy step")
            return
        if self.finished:
            self.root.destroy()
            return
        self.root.destroy()

    def _on_close(self) -> None:
        if self.working:
            self.close_when_done = True
            self.cancel_event.set()
            return
        self.root.destroy()

    def _poll(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]
                if kind == "payload":
                    info, error = event[1], event[2]
                    if error is not None or info is None:
                        message = (
                            str(error)
                            if isinstance(error, core.InstallerError)
                            else "The installer payload is missing or unreadable; rebuild or redownload the installer."
                        )
                        self.summary.configure(text="Installer payload unavailable")
                        self.disk.configure(text=message, foreground=ERROR)
                        self.status_var.set(f"[Failed] {message}")
                        self.root.after(80, self._poll)
                        continue
                    self.payload_info = info
                    self._refresh_summary()
                elif kind == "progress":
                    _, status, detail, done, total = event
                    self.status_var.set(progress_text(status, detail, done, total))
                    if done is not None and total:
                        percent = min(100, max(0, int(done) * 100 // int(total)))
                        self.progress.stop()
                        self.progress.configure(mode="determinate", value=percent)
                    elif status == "Installing":
                        if self.progress.cget("mode") != "indeterminate":
                            self.progress.configure(mode="indeterminate")
                            self.progress.start(14)
                    else:
                        self.progress.stop()
                elif kind == "done":
                    self._finish_success(event[1])
                elif kind == "cancelled":
                    self._finish_cancel(event[1])
                elif kind == "failed":
                    self._finish_failure(event[1])
        except queue.Empty:
            pass
        try:
            if self.root.winfo_exists():
                self.root.after(60, self._poll)
        except tk.TclError:
            pass

    def _finish_success(self, result: core.InstallResult) -> None:
        self.working = False
        self.finished = True
        self.result = result
        self.progress.stop()
        self.progress.configure(mode="determinate", value=100)
        detail = f"ForgeAI {result.version} installed in {result.install_dir}"
        if result.existing_data_preserved:
            detail += " - existing settings and local models preserved"
        self.status_var.set(f"[Ready] {detail}")
        self.summary.configure(text=f"ForgeAI {result.version} is ready")
        self.disk.configure(
            text=(
                "Uninstall any time from Apps & features or ForgeAI-Uninstall.exe. "
                "Projects, settings, sessions and Ollama models are kept by default."
            ),
            foreground=MUTED,
        )
        if result.warnings:
            self.data_note.configure(text=" ".join(result.warnings), foreground=WARNING)
        else:
            self.data_note.configure(text="")
        self.install_button.configure(state="disabled", text="Installed")
        self.cancel_button.configure(state="normal", text="Finish")
        self.location_entry.configure(state="disabled")
        self.browse_button.configure(state="disabled")
        self.shortcut_check.configure(state="disabled")
        self.launch_check.configure(state="disabled")
        message = (
            f"ForgeAI {result.version} was installed in:\n\n{result.install_dir}\n\n"
        )
        if result.launch_error:
            message += result.launch_error + "\n\n"
        else:
            message += "Open a new terminal and run forgeai, or use the Start Menu shortcut.\n\n"
        if result.conflicts:
            message += (
                "Your previous forgeai launcher was left unchanged. This "
                "installation is first in your per-user PATH for new terminals.\n\n"
            )
        message += (
            "Your settings, sessions, projects and Ollama models were not removed."
        )
        messagebox.showinfo("ForgeAI installed", message, parent=self.root)

    def _finish_cancel(self, exc: core.InstallerError) -> None:
        self.working = False
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.status_var.set(f"[Cancelled] {exc}")
        self.install_button.configure(state="normal", text="Install ForgeAI")
        self.cancel_button.configure(state="normal", text="Cancel")
        self._set_controls(True)
        self._refresh_summary()
        if self.close_when_done:
            self.root.destroy()
            return
        messagebox.showinfo(
            "Installation cancelled",
            "ForgeAI was not installed. No app files, PATH entry, shortcut or "
            "uninstall registration were changed.",
            parent=self.root,
        )

    def _finish_failure(self, exc: core.InstallerError) -> None:
        self.working = False
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.status_var.set(f"[Failed] {exc}")
        self.install_button.configure(state="normal", text="Try install again")
        self.cancel_button.configure(state="normal", text="Close")
        self._set_controls(True)
        if self.close_when_done:
            self.root.destroy()
            return
        messagebox.showerror("ForgeAI installation failed", str(exc), parent=self.root)

    def run(self) -> None:
        self.root.mainloop()


class UninstallerWindow:
    def __init__(
        self,
        paths: core.InstallerPaths,
        backend: core.Backend,
        env: Mapping[str, str],
    ):
        self.env = dict(env)
        self.paths = paths
        self.backend = backend
        self.root = tk.Tk()
        self.root.title(f"ForgeAI {core.VERSION} Uninstall")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        _style(self.root)
        self.events: queue.Queue[tuple] = queue.Queue()
        self.working = False
        self.finished = False
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(60, self._poll)
        _center(self.root, 760, 560)

    def _build(self) -> None:
        parent = ttk.Frame(self.root, style="App.TFrame")
        parent.pack(fill="both", expand=True)
        _header(
            parent,
            f"Windows x64 uninstaller - ForgeAI {core.VERSION}",
            "PRESERVES PROJECTS, SETTINGS AND MODELS BY DEFAULT",
        )
        body = ttk.Frame(parent, style="App.TFrame")
        body.pack(fill="both", expand=True, padx=30, pady=(0, 14))
        card = tk.Frame(
            body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1
        )
        card.pack(fill="x")
        inside = ttk.Frame(card, style="Panel.TFrame")
        inside.pack(fill="x", padx=18, pady=16)
        ttk.Label(
            inside,
            text="Remove the ForgeAI application from this Windows account?",
            style="Panel.TLabel",
            font=_font(11, "bold"),
            wraplength=680,
            justify="left",
        ).pack(anchor="w")
        ttk.Label(
            inside,
            text=(
                "This removes the app files, this installation's PATH entry, "
                "the Start Menu shortcut and the Apps & features registration. "
                "Save your work and close every ForgeAI window from this "
                "installation before continuing; files still in use are restored."
            ),
            style="PanelMuted.TLabel",
            font=_font(9),
            wraplength=680,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            inside,
            text=f"Application folder: {self.paths.install_dir}\nUser data folder: {self.paths.data_dir}",
            style="PanelMuted.TLabel",
            font=_font(9),
            wraplength=680,
            justify="left",
        ).pack(anchor="w", pady=(10, 0))
        ttk.Label(
            inside,
            text=(
                "Your projects, ForgeAI settings, sessions, undo history, logs, "
                "prompt history and local Ollama models are preserved by default. "
                "Other launchers and PATH entries are not changed."
            ),
            style="Success.TLabel",
            font=_font(9),
            wraplength=680,
            justify="left",
        ).pack(anchor="w", pady=(10, 0))

        options = ttk.Frame(body, style="App.TFrame")
        options.pack(fill="x", pady=(14, 0))
        self.delete_data_var = tk.BooleanVar(value=False)
        self.delete_check = ttk.Checkbutton(
            options,
            text="Also delete ForgeAI settings, sessions, prompt history, logs and local state",
            variable=self.delete_data_var,
            style="App.TCheckbutton",
        )
        self.delete_check.pack(anchor="w")
        ttk.Label(
            options,
            text=(
                "Optional, off by default. Projects and Ollama models are never "
                "deleted. You will be asked once more before user data is removed."
            ),
            style="Muted.TLabel",
            font=_font(8),
            wraplength=720,
            justify="left",
        ).pack(anchor="w", padx=(24, 0), pady=(2, 0))

        status_card = tk.Frame(
            body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1
        )
        status_card.pack(fill="x", pady=(12, 0))
        status_inner = ttk.Frame(status_card, style="Panel.TFrame")
        status_inner.pack(fill="x", padx=14, pady=10)
        self.status_var = tk.StringVar(
            value="[Checking] Review what will be removed and what will be kept"
        )
        ttk.Label(
            status_inner,
            textvariable=self.status_var,
            style="Panel.TLabel",
            font=_font(9, "bold"),
            wraplength=680,
            justify="left",
        ).pack(anchor="w")
        self.progress = ttk.Progressbar(
            status_inner,
            mode="indeterminate",
            style="App.Horizontal.TProgressbar",
        )
        self.progress.pack(fill="x", pady=(8, 0))

        footer = ttk.Frame(parent, style="App.TFrame")
        footer.pack(fill="x", padx=30, pady=(0, 20))
        ttk.Label(
            footer,
            text="Original code is MIT licensed. Local models and projects are not bundled.",
            style="Muted.TLabel",
            font=_font(8),
        ).pack(side="left", anchor="w")
        self.cancel_button = ttk.Button(
            footer,
            text="Cancel",
            style="App.TButton",
            command=self._cancel_clicked,
        )
        self.cancel_button.pack(side="right")
        self.uninstall_button = ttk.Button(
            footer,
            text="Uninstall ForgeAI",
            style="Accent.TButton",
            command=self._uninstall_clicked,
        )
        self.uninstall_button.pack(side="right", padx=(0, 8))

    def _uninstall_clicked(self) -> None:
        if self.working or self.finished:
            return
        delete_data = bool(self.delete_data_var.get())
        if delete_data:
            confirmed = messagebox.askyesno(
                "Delete ForgeAI user data?",
                "Also permanently delete ForgeAI settings, sessions, prompt "
                "history, logs, cached downloads and local state in:\n\n"
                f"{self.paths.data_dir}\n\n"
                "Projects and Ollama models are never deleted. Continue with "
                "uninstall and user-data deletion?",
                parent=self.root,
                icon="warning",
            )
            if not confirmed:
                self.status_var.set(
                    "[Cancelled] User-data deletion declined; nothing was removed"
                )
                return
        self.working = True
        self.uninstall_button.configure(state="disabled", text="Uninstalling...")
        self.delete_check.configure(state="disabled")
        self.cancel_button.configure(state="disabled")
        self.status_var.set("[Installing] Removing ForgeAI app files and registration")
        self.progress.start(14)

        def progress(status: str, detail: str, done: int | None, total: int | None):
            self.events.put(("progress", status, detail))

        def work():
            try:
                result = core.uninstall_forgeai(
                    self.paths,
                    self.backend,
                    options=core.UninstallOptions(delete_user_data=delete_data),
                    env=self.env,
                    progress=progress,
                    approve_data_delete=lambda detail: True,
                )
                self.events.put(("done", result))
            except core.InstallerError as exc:
                self.events.put(("failed", exc))
            except Exception:  # noqa: BLE001 - never show a raw stack trace
                self.events.put(
                    (
                        "failed",
                        core.InstallerError(
                            "Uninstall failed unexpectedly. Close ForgeAI windows, "
                            "check permissions and try again."
                        ),
                    )
                )

        threading.Thread(target=work, daemon=True).start()

    def _cancel_clicked(self) -> None:
        if not self.working:
            self.root.destroy()

    def _on_close(self) -> None:
        if not self.working:
            self.root.destroy()

    def _poll(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]
                if kind == "progress":
                    self.status_var.set(f"[{event[1]}] {event[2]}")
                elif kind == "done":
                    self.working = False
                    self.finished = True
                    self.progress.stop()
                    result = event[1]
                    if result.warnings:
                        self.status_var.set(f"[Failed] {result.warnings[0]}")
                    else:
                        self.status_var.set(
                            "[Ready] ForgeAI was uninstalled; "
                            + (
                                "user data was removed"
                                if result.data_removed
                                else "settings, sessions and models were preserved"
                            )
                        )
                    self.uninstall_button.configure(
                        state="disabled", text="Uninstalled"
                    )
                    self.cancel_button.configure(state="normal", text="Close")
                    message = (
                        "ForgeAI was uninstalled from:\n\n"
                        f"{result.install_dir}\n\n"
                        + (
                            "ForgeAI user data was removed. Projects and Ollama models were not touched.\n\n"
                            if result.data_removed
                            else "Your settings, sessions, logs, prompt history, projects and Ollama models were preserved.\n\n"
                        )
                        + "Start Menu shortcut and this installation's PATH entry were removed."
                    )
                    if result.warnings:
                        message += "\n\n" + "\n".join(result.warnings)
                    messagebox.showinfo(
                        "ForgeAI uninstalled",
                        message,
                        parent=self.root,
                    )
                elif kind == "failed":
                    self.working = False
                    self.progress.stop()
                    self.status_var.set(f"[Failed] {event[1]}")
                    self.uninstall_button.configure(
                        state="normal", text="Try uninstall again"
                    )
                    self.cancel_button.configure(state="normal", text="Close")
                    self.delete_check.configure(state="normal")
                    messagebox.showerror(
                        "ForgeAI uninstall failed",
                        str(event[1]),
                        parent=self.root,
                    )
        except queue.Empty:
            pass
        try:
            if self.root.winfo_exists():
                self.root.after(60, self._poll)
        except tk.TclError:
            pass

    def run(self) -> None:
        self.root.mainloop()


def run_installer(
    paths: core.InstallerPaths,
    payload_zip: str | Path,
    backend: core.Backend,
    *,
    env: Mapping[str, str] | None = None,
) -> None:
    env = dict(os.environ if env is None else env)
    window = InstallerWindow(paths, Path(payload_zip), backend, env)
    window.run()


def run_uninstaller(
    paths: core.InstallerPaths,
    backend: core.Backend,
    *,
    env: Mapping[str, str] | None = None,
) -> None:
    env = dict(os.environ if env is None else env)
    window = UninstallerWindow(paths, backend, env)
    window.run()
