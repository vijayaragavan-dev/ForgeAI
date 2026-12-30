# Third-party software

This is a dependency inventory for the v0.2.0 development lock, with the
CyberForge additions checked on 2026-12-30. It is not a license grant for
third-party packages or models. ForgeAI's own original code is licensed under
the MIT License (see [LICENSE](LICENSE)); the wheel does not vendor these
third-party packages. Each separately installed distribution carries its own
license and, where applicable, copyright and attribution notices. Preserve
those notices when redistributing dependencies. Check the actual artifacts
again after any dependency or version change.

| Component | License indicated by installed metadata or license file |
|---|---|
| ollama (Python client), platformdirs, pydantic, rich, typer | MIT |
| textual 8.2.8, linkify-it-py 2.2.3, mdit-py-plugins 0.8.0 | MIT; retain all notices, including both attributions in linkify-it-py |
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
| packaging (also imported in the frozen application) | Apache-2.0 OR BSD-2-Clause |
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
The installer and uninstaller are built from the ForgeAI installer entry
point, the Python standard library, Tcl/Tk and the PyInstaller bootloader.

### Windows native components

Retain `licenses/` and this notice with the application. The additional
texts in `licenses/windows/` come from the `python/licenses` directory in
the [Windows x64 CPython 3.12.16 full distribution, build 20261124](https://github.com/astral-sh/python-build-standalone/releases/tag/20261124).
They cover dependencies of the runtime and its extensions, including:

- OpenSSL 3 (`libcrypto`, `libssl`): Copyright (c) 1998–2026 The OpenSSL
  Project Authors. Apache License 2.0, `LICENSE.openssl-3.txt`.
- Expat, libffi, libuuid, libmpdec, bzip2, liblzma, SQLite and zlib:
  see the corresponding notices (`mpdecimal` for libmpdec). SQLite is
  dedicated to the public domain.
- Tcl/Tk: the Tcl and Tix notices supplied with the Python distribution
  and Tk's `license.terms`. An included notice does not imply every optional
  extension or toolkit is installed.
- Microsoft Visual C++ runtime (`VCRUNTIME140.dll`, `VCRUNTIME140_1.dll`)
  and linked Microsoft Distributable Code: Copyright Microsoft Corporation.
  The additional Windows conditions in `licenses/python/LICENSE.txt` apply
  to that code. By using or redistributing the Windows package you agree
  to preserve Microsoft notices, avoid implying Microsoft endorsement,
  distribute that code only for Microsoft platforms and never include it
  in malicious, deceptive or unlawful software. Redistributors must pass
  these protections on to distributors and end users. See Microsoft's
  [redistribution list](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution).

Those conditions apply to Microsoft components, not ForgeAI's MIT source.
The bundled runtime is for this application on Windows. Do not extract
third-party components for separate distribution under the ForgeAI license.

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
