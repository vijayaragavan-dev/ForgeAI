# Third-party software

This is a dependency inventory for the v0.1.1 development lock, checked
against installed metadata on 2026-12-26. It is not a license grant for
third-party packages or models. ForgeAI's own original code is licensed under
the MIT License (see [LICENSE](LICENSE)); the wheel does not vendor these
third-party packages. Each separately installed distribution carries its own
license and, where applicable, copyright and attribution notices. Preserve
those notices when redistributing dependencies. Check the actual artifacts
again after any dependency or version change.

| Component | License indicated by installed metadata or license file |
|---|---|
| ollama (Python client), platformdirs, pydantic, rich, typer | MIT |
| pathspec | MPL-2.0 |
| prompt-toolkit | BSD-3-Clause |
| annotated-doc, annotated-types, anyio, h11, markdown-it-py, mdurl, pydantic-core, typing-inspection, wcwidth | MIT |
| certifi | MPL-2.0 |
| colorama, httpcore, httpx, idna | BSD-3-Clause |
| Pygments | BSD-2-Clause |
| shellingham | ISC |
| typing-extensions | PSF-2.0 |
| iniconfig, pluggy, pytest, pytest-cov, ruff (development) | MIT |
| coverage (development) | Apache-2.0 |
| packaging | Apache-2.0 OR BSD-2-Clause |
| altgraph, pefile, setuptools (build) | MIT |
| pywin32-ctypes (build) | BSD-3-Clause |
| PyInstaller (freezer and bootloader) | GPL-2.0-or-later with PyInstaller's distribution exception; see `COPYING.txt` |
| pyinstaller-hooks-contrib | GPL-2.0-or-later for standard hooks; Apache-2.0 for runtime hooks |

See `uv.lock` for versions, distribution hashes and platform conditions.
The macOS-only build dependency `macholib` is not in the Windows payload.

## Standalone Windows build

The unsigned Windows installer, uninstaller and application are frozen with
PyInstaller. The private CPython 3.12 runtime (PSF license and included
notices), standard library, necessary DLLs, Tcl/Tk GUI support and imported
Python dependencies are redistributed with the application. No system
interpreter, Python command, uv, Git, pytest or Ruff is installed by setup.
The payload includes `LICENSE`, this notice, and a `licenses/` directory
with Python, Tk, Python distribution and PyInstaller notices collected at
build time. The bootloader exception does not relicense bundled dependencies.
Review native library and runtime redistribution terms for the exact build
before release, including OpenSSL and the Microsoft runtime.

For MPL-covered components, corresponding upstream source is available from
[pathspec](https://pypi.org/project/pathspec/1.1.1/#files) and
[certifi](https://pypi.org/project/certifi/2026.11.20/#files).
Use the versions recorded in the lock and the bundled notices.

## Ollama and model terms

The Ollama server, model weights and model licenses are separate. See the
[model evaluation](docs/PHASE_0_REPORT.md) for the tested identifiers.

The tested [`qwen3:1.7b`](https://ollama.com/library/qwen3:1.7b) variant was
reported as Apache-2.0. Inspect the license for the precise variant you use.
Do not assume that other tags or the Qwen Research License for the tested Coder
3B have the same terms. No model is pulled automatically, and no ownership of
third-party model weights is claimed.
