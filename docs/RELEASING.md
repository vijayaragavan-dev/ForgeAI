# Release checklist and notes: ForgeAI 0.1.0

This document records release-candidate and source-publication status. Phase 14
authorized publishing the verified ForgeAI source to the official repository,
`https://github.com/vijayaragavan-dev/ForgeAI.git`, and authorizing local MIT
licensing. Phases 15–16 implemented and validated the interactive terminal and
independent evaluation harness, and Phase 17 fixed the Build acceptance defect,
under that same boundary. It did **not** authorize release tags, a GitHub
release, PyPI publication, paid services or public announcements.

## Current status (2026-12-26, Phase 17 acceptance-defect fix)

**Status: experimental source preview; Phase 17 fix and local validation
passed; public package release pending.** The verified `main` branch is
published to the official public repository. Hosted CI passed on Windows,
Ubuntu and macOS for current source revision `5664c28` (run `51888395580`; the
first macOS job was cancelled before acquiring a runner due to hosted capacity
constraints and passed on rerun); see Actions and
[docs/PROGRESS.md](PROGRESS.md) for the latest recorded run. There is no tag,
GitHub release or PyPI package.

Completed:

- [x] Apply MIT license to original code: [LICENSE](../LICENSE),
      Copyright (c) 2026 Vijayaragavan. `pyproject.toml` declares the SPDX
      `MIT` expression and `LICENSE` file; wheel and source archive metadata
      carry `License-Expression: MIT` and `License-File: LICENSE`.
- [x] Review third-party dependency and model distinctions:
      [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) and `uv.lock` (31
      registry packages) were rechecked against installed metadata. Model
      weights, Ollama and the development toolchain are separate and are not
      redistributed.
- [x] Pre-push local gates: `uv sync --locked`, `uv lock --check`,
      `uv pip check` (32 packages compatible), 168 offline tests with 92.14%
      coverage against the 80% gate, Ruff lint and format checks, scripted
      benchmark 7/7 (10 test passes, 8/8 valid calls, 22 approvals) and
      scripted independent evaluation 11/11 (90/90 assertions, 15/15 valid
      calls, 28 approvals), `uv build`, and `verify_release.py --live
      --tool-install`.
- [x] Phase 17 acceptance-defect fix: the exact filename-less calculator Build
      task had failed after plan approval on the broad prompt with
      `Incomplete model output; no pending calls used.` Added actionable
      `Incomplete` handling and bounded retry without partial-call execution,
      compact controller-guided implementation/unittest/implementation-only
      repair steps for fresh-repo Python+unittest tasks, invalid-argument
      required-field retries and actionable errors without weakening approvals,
      containment, schemas, test protections or reviewed-AST gates. Final-code
      live `qwen3:1.7b` evidence: exact calculator 2/3 (95.80 s/5 tests;
      114.86 s/6 tests; one 146.22 s bounded tests-step block after
      syntax-invalid generated code), single-file creation 29.14 s/1 test,
      two-file creation 44.84 s/2 tests and unit-test generation 40.77 s/2
      tests (duplicated helper instead of importing the module); legacy
      `benchmark.py --live` 6/7 (193.09 s; `tests` blocked by reviewed-AST
      gate).
- [x] Phase 15/16 validation: genuine Windows Terminal smoke test of bare
      `forgeai` exercised welcome/status, `/help`, Tab completion, model
      catalog/errors/chat-only warning, `/sessions`, `/diff`, multiline Ask and
      Ctrl+C, `/plan`, read-only `/resume` without replay, `/clear`, confirmed
      `/forget`, Build approvals/denials, previews, approved edit/test
      execution, `/undo` and clean exit. Independent disposable-repository live
      evaluation on the current source: `qwen3:1.7b` passed 7/11 cases (63/79
      assertions; 223.71 s; 24 model requests; 16 native calls, 15 valid; 21
      approvals; failures were unchanged write, stale hash, invalid arguments
      and follow-up unchanged write); noncommercial `qwen2.5-coder:3b` passed
      2/11 records (34/79 assertions; 568.18 s; zero native tool calls). On the
      current source, a fresh legacy `scripts/benchmark.py --live` run with
      `qwen3:1.7b` passed 7/7 (207.63 s; 10 test passes; 8/8 valid calls; 22
      approvals; 7.24–9.56 tokens/s). The first qwen2.5 run exposed a harness
      `None`-checkpoint bug that was fixed with a regression test before the
      full rerun.
- [x] Live stability evidence: three additional independent full `qwen3:1.7b`
      suites on revision `959aa0c` passed 7/7 each (21/21 cases, 24/24 valid
      calls, 66 approvals, 30 test passes, no error events). With the Phase 12
      final run that is four consecutive full-suite passes; two earlier Phase
      12 reruns scored 6/7 at the reviewed-AST gate. Phase 14 did not change
      application source and did not repeat expensive live benchmarks.
- [x] `scripts/verify_release.py --live` verified artifact contents and hashes,
      31 locked dependency versions on Windows (30 applicable packages on
      POSIX where `colorama` is Windows-only), clean offline wheel target,
      isolated CLI, non-TTY denial and live local setup/doctor.
- [x] Hosted GitHub Actions CI passed on Windows, Ubuntu and macOS for current
      source revision `5664c28` (run `51888395580`): locked sync and dependency
      checks, Ruff lint/format, 168 tests with 92.14% coverage on Windows and
      167 passed plus 1 Windows-only ignore test skipped with 92.22% coverage
      on each of Ubuntu and macOS, scripted benchmark 7/7, scripted independent
      evaluation 11/11, wheel/sdist build, exact archive/release checks and
      isolated clean `uv tool install`, `--force` reinstall/upgrade and
      uninstall. Windows verified 31 locked dependencies and POSIX verified the
      30 applicable ones. The first macOS job was cancelled after not acquiring
      a hosted runner under capacity constraints and passed on rerun. Earlier
      CI run `51865744964` on `04a9a51` passed with 135 Windows tests at 91.89%
      coverage and 134 passed plus 1 skipped on POSIX; run `51865382831` on
      `48b271f` had failed because `evaluate_interrupted` passed an unresolved
      temp path to the store workspace check, fixed by `04a9a51`. Earlier
      Phase 14 CI on `46ac677` passed after making locked-dependency
      verification platform-aware without weakening checks. The workflow job
      timeout remains 30 minutes to tolerate hosted macOS runner queue delays.
- [x] Isolated clean `uv tool install` of the locally built wheel in temporary
      tool/bin/cache directories verified dependency resolution, CLI help,
      version, config, non-TTY Build denial, the documented `--force`
      reinstall/upgrade command and `uv tool uninstall`; the default user tool
      directory was untouched. `verify_release.py --live --tool-install` on
      Windows also passed exact archive content/hash checks, isolated CLI
      startup, live local setup/doctor and isolated tool install; artifact
      SHA-256 checksums are recorded in the external release handoff rather
      than tracked files.
- [x] Publication security audit: the earlier pre-publication scan of 44 tracked
      files with 14 reachable commits and the final Phase 14 scan of the
      45-file published tree with all reachable commits, plus the Phase 15/16
      scan and Phase 17 `verify_release.py` tracked-tree/archive checks, found
      no credentials, API tokens, private keys, machine paths, private
      inventory, private planning documents, databases, environments or model
      weights. Only expected synthetic test markers, scanner/ignore patterns
      and documentation references were present. Locked `.gitignore`
      protections remain; private local files remain ignored and untracked.
      Commit metadata uses the owner's public GitHub identity
      (`vijayaragavan-dev` and public profile email).
- [x] Package-name check without publishing to PyPI: exact `forgeai` returned
      404 on PyPI (not a reservation); `forge-ai` exists as another AI coding
      agent project; `forgeai-local` exists as an unrelated ML package;
      `forgeai-cli` and `forgeai-agent` returned 404. No trademark clearance is
      claimed; confirm naming before any future PyPI publication.
- [x] Public documentation updated for the MIT license, verified local
      installation, official repository, architecture, modes, safety limits,
      actual benchmark evidence and limitations.

Pending:

- [ ] Linux and macOS live Ollama inference, interactive terminal use and
      guided local setup on real hosts. Hosted CI passed offline tests, builds,
      release checks and isolated tool installation, not live model inference.
- [ ] Installation from a published package index (`uv tool install forgeai`)
      and `pipx`. The local wheel was verified offline and with an isolated
      `uv tool install`; nothing has been published to PyPI.
- [ ] Live `forgeai setup --download` (mock-tested only) and validation of
      other model tags/licenses.
- [ ] A verified private vulnerability reporting channel. Until documented,
      use the private channel established with the project owner.
- [ ] Release tag, GitHub release and PyPI trusted publishing require separate
      explicit owner authorization. None exist.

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
uv run python scripts/evaluate.py
uv build
uv run python scripts/verify_release.py --live
```

Add `--tool-install` to `verify_release.py` to test an isolated online
`uv tool install` in temporary directories; CI uses that option. Optional live
evaluation commands with an idle local Ollama service and installed models:

```sh
uv run python scripts/evaluate.py --live --model qwen3:1.7b
uv run python scripts/evaluate.py --live --model qwen2.5-coder:3b
```

The verifier checks the 31 locked registry packages on Windows and the 30
applicable to POSIX, where `colorama` is locked only for
`sys_platform == 'win32'`. On this
host, set `UV_PROJECT_ENVIRONMENT` to the existing per-checkout environment as
described in [DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md), and replace `.venv`
in the `uv pip check` command with that path. Rebuild and rerun the verifier
after any documentation or packaging edit so archive bytes match the final
tree. Record SHA-256 hashes printed by `verify_release.py` with release assets;
do not commit `dist/` (ignored).

## Draft GitHub release notes

Use this summary with the full [CHANGELOG](../CHANGELOG.md) only after a
release tag and GitHub release are separately authorized:

> **ForgeAI 0.1.0 — experimental local terminal coding agent (pre-release).**
> Ask, plan and build small Python changes with a local Ollama model and
> explicit per-action approvals. Original code is MIT licensed. Verified
> locally on Windows 11 x64 / Python 3.12.16 with `qwen3:1.7b`: 168 offline
> tests passed at 92.14% coverage; scripted benchmark 7/7; scripted independent
> evaluation 11/11; live independent disposable-repository evaluation 7/11
> (63/79 assertions, failures were unchanged-write, stale-hash and invalid
> tool-argument blocks); three earlier independent full benchmark suites passed
> 7/7 each. The filename-less calculator live scenario passed 2/3 final runs
> (one bounded tests-step block after syntax-invalid generated code), and live
> unit-test generation duplicated the implementation helper instead of
> importing the existing module. Noncommercial `qwen2.5-coder:3b` emitted zero
> native calls and passed 2/11 records. Hosted CI passed offline checks,
> scripted evaluation, builds, exact archive checks and isolated clean
> install/forced reinstall/uninstall on Windows, Linux and macOS for source
> revision `5664c28` (run `51888395580`); live inference on Linux/macOS remains
> unverified. Build is interactive and unsandboxed. No package-index
> publication exists yet. No model weights or paid service required. Read the
> documented limitations before installing.

## Tag, release and package-publication steps (not authorized yet)

Source publication and hosted CI verification are complete. Do not create a tag,
GitHub release or PyPI publication without new explicit owner authorization.
Confirm package naming (see the `forge-ai`/`forgeai-local` conflicts above),
final model/tag license claims and private reporting channel first. Do not place
tokens or credentials in the repository or shell history.

After authorization and a clean passing tree:

```sh
git status -sb
git remote -v
git tag -a v0.1.0 -m "ForgeAI 0.1.0 experimental local release"
git push origin v0.1.0
```

Then create the GitHub **pre-release** `v0.1.0`, attach the wheel, source
archive and SHA-256 sums, and mark it pre-release. Configure PyPI trusted
publishing (OIDC) rather than storing API tokens if package publication is
authorized; publish only after rechecking `pyproject.toml` name/version,
`LICENSE`, `THIRD_PARTY_NOTICES.md`, CI results, naming conflicts and artifact
hashes from the tagged tree. Confirm no private planning file, inventory,
history, environment or model weight is attached. Never push private planning
files, ignored local state or credentials to a public remote.

## After publication (pending)

- [ ] Verify install instructions on supported platforms from a published
      tag, release asset or package index; record actual outcomes.
- [ ] Confirm tag, release notes, changelog links and a private security
      reporting channel resolve.
- [ ] If a release must be withdrawn, prefer a documented yank/advisory and a
      new patch release over rewriting history; notify users through the
      release notes and security policy.
