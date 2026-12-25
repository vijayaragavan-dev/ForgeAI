# Third-party software

This is a dependency inventory for the 2026-12-25 development lock, rechecked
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

The table groups the 31 packages in the verified lockfile by the license
reported by their installed metadata or license files. `colorama` is required
only on Windows (`sys_platform == 'win32'`), so POSIX environments install the
other 30. Refer to `uv.lock` for exact releases and distribution hashes. The
development toolchain (Python, uv, Hatchling and Git), Ollama server, and model
weights are installed separately.
ForgeAI does not ship a runtime, model weights or a model license. See the
[model evaluation](docs/PHASE_0_REPORT.md) for the tested identifiers.

The tested [`qwen3:1.7b`](https://ollama.com/library/qwen3:1.7b) variant was
reported as Apache-2.0. Inspect the license for the precise variant you use.
Do not assume that other tags or the Qwen Research License for the tested Coder
3B have the same terms. No model is pulled automatically, and no ownership of
third-party model weights is claimed.
