# Release checklist and notes: ForgeAI 0.1.0

This document prepares a **local release candidate**. It is not evidence of
publication. No remote, tag, GitHub release or package-index upload exists.

## Local candidate status (2026-12-25, Phase 12 stabilization)

Verified on Windows 11 x64, Python 3.12.16, with the existing environment:

- [x] Package metadata and lock consistent (`uv lock --check`, `uv sync --locked`,
      `uv pip check`: 32 packages compatible).
- [x] Offline tests and lint: 91 passed, 87.78% coverage (80% gate); Ruff lint
      and format checks passed.
- [x] Scripted benchmark: 7/7 tasks (10 tests, 8/8 valid calls, 22 approvals).
      Live `qwen3:1.7b` benchmark on the final revision: 7/7, suite exited 0.
      Two earlier full reruns of the same revision scored 6/7 with `feature`
      blocked by the reviewed-AST gate; local sampling variance and limitations
      are recorded in [BENCHMARKS.md](BENCHMARKS.md).
- [x] `uv build` produced `dist/forgeai-0.1.0-py3-none-any.whl` and
      `dist/forgeai-0.1.0.tar.gz`.
- [x] `uv run python scripts/verify_release.py --live` passed: source archive
      and wheel contents match tracked files; 31 locked dependencies match the
      environment; wheel installed offline with `--no-deps` into a clean
      external target; isolated imports, console launcher, help, config and
      non-TTY denial passed; live local setup/doctor passed.
- [x] Archive and staged-content checks reject private planning files,
      inventories, environments, secrets and common credential patterns.
      Private files remain ignored and untracked.
- [x] README, installation, security, contributing, changelog, notices,
      threat review, benchmarks and release checklist present.

Not verified or not authorized locally:

- [ ] Hosted CI matrix green on Windows, Linux and macOS. Workflow is defined
      with pinned actions and read-only permissions but has never run.
- [ ] Linux and macOS installation/CLI launch on real hosts.
- [ ] Online dependency resolution through `uv tool install` or `pipx install`.
      The offline smoke test installs the wheel itself with `--no-deps` and
      supplies locked dependencies from the existing environment.
- [ ] Live `forgeai setup --download` (only mock-tested) and retesting other
      model tags/licenses.
- [ ] Final original-code license: MIT is proposed, awaiting owner
      confirmation. No `LICENSE` file is present; add it and verify package
      metadata/notices before publication.
- [ ] Final package and repository name: `forgeai` returned 404 on PyPI and
      `ForgeAI` already exists on GitHub under the signed-in account. Do not
      overwrite it or assume trademark clearance; confirm the owner's choice.
- [ ] Public remote, push, tag, GitHub release, PyPI trusted publishing and
      announcement require explicit owner authorization.

## Candidate verification commands

From a trusted checkout on a clean tree:

```sh
uv sync --locked
uv lock --check
uv pip check --python .venv
uv run pytest -q --cov=forgeai --cov-fail-under=80
uv run ruff check .
uv run ruff format --check .
uv run python scripts/benchmark.py
uv build
uv run python scripts/verify_release.py --live
```

On this host, set `UV_PROJECT_ENVIRONMENT` to the existing per-checkout
environment as described in [DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md), and
replace `.venv` in the `uv pip check` command with that path. The build and
verifier are run again after any documentation edit so archive bytes match the
final tree. Record SHA-256 hashes printed by `verify_release.py` with the
release assets; do not commit `dist/` (ignored).

## Draft GitHub release notes

Use this summary with the full [CHANGELOG](../CHANGELOG.md) for the first
pre-release, after all pending gates are resolved:

> **ForgeAI 0.1.0 — experimental local terminal coding agent (pre-release).**
> Ask, plan and build small Python changes with a local Ollama model and
> explicit per-action approvals. Verified locally on Windows 11 x64 / Python
> 3.12.16 with `qwen3:1.7b`: 91 offline tests passed; scripted benchmark 7/7;
> final recorded live benchmark 7/7, though earlier reruns of the same
> revision scored 6/7 due to local sampling variance at the reviewed-AST gate.
> Build is interactive and unsandboxed. Linux/macOS support and online package
> installation remain unverified until CI runs. No model weights or paid
> service required. Read the documented limitations before installing.
> License status: pending owner confirmation (MIT proposed).

## Tag and publication steps (do not run until authorized)

Complete the unchecked items above first. Confirm the verified repository URL,
license decision and package name with the owner. Do not place tokens or
credentials in the repository or shell history.

```sh
# Only after authorization, a clean passing tree and a verified remote URL:
git status -sb
git remote add origin <verified-repository-url>
git push -u origin main
git tag -a v0.1.0 -m "ForgeAI 0.1.0 experimental local release"
git push origin v0.1.0
```

Then create the GitHub **pre-release** `v0.1.0`, attach the wheel, source
archive and SHA-256 sums, and mark it pre-release. Configure PyPI trusted
publishing (OIDC) rather than storing API tokens if package publication is
authorized; publish only after rechecking `pyproject.toml` name/version,
`LICENSE`, `THIRD_PARTY_NOTICES.md`, CI results and the artifact hashes from
the tagged tree. Confirm no private planning file, inventory, history,
environment or model weight is attached. Never push the private planning files
or ignored `.forgeai-local` content to a public remote.

## After publication (pending)

- [ ] Verify install instructions on supported platforms using the published
      artifact or verified package index; record actual outcomes.
- [ ] Confirm tag, release notes, changelog link and issue/security reporting
      channels resolve.
- [ ] If a release must be withdrawn, prefer a documented yank/advisory and a
      new patch release over rewriting history; notify users through the
      release notes and security policy.
