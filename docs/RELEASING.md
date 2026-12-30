# Release checklist and notes

## ForgeAI v0.2.0 — CyberForge Edition

**Experimental Preview · published as a GitHub prerelease on 2026-12-30.**
Release: <https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0>.
Annotated tag `v0.2.0` (tag object `30eb3140a5d549918312229c96e18f5c1f534880`)
targets release commit `ebe5df6cff728a9401e03e5d52084fd0b4a3f5ba`. PR #1 was
merged and `main` was fast-forwarded to that commit before tagging. The owner
explicitly authorized this experimental prerelease with transparent disclosure
that genuine clean Windows x64 interactive acceptance remains pending. It is
not production-ready software. PyPI, WinGet, paid services and public
announcements remain unauthorized and were not performed. The published
v0.1.0 prerelease/tag and protected v0.1.1 candidate artifacts were preserved.

### Published assets

All four files were uploaded to the draft release, verified, and only then
published with `draft=false` and `prerelease=true`. They were built from the
tagged commit and were not rebuilt or replaced for publication.

| Asset | Size (bytes) | SHA-256 |
|---|---:|---|
| `ForgeAI-Setup-v0.2.0-windows-x64.exe` | 41,398,476 | `6bf2530f40f8ee4df52a91a7290fc53e984edad3a32512318f1435ac0fc498f7` |
| `forgeai-0.2.0-py3-none-any.whl` | 223,526 | `467dead272602c2cb61276cca4263d903c650d3e25240b111b9f5453a5ece751` |
| `forgeai-0.2.0.tar.gz` | 2,172,081 | `c6cf0e320aa717ad90956ed58f3d5d3222431b8ed081d97aaad1c4ab6cfd9b92` |
| `SHA256SUMS.txt` | 290 | `cf4162fcd4b9394c73ca1e39e3186a9114e6feb13fdcdd144d16032595a14b4c` |

### Release summary

The release combines the bounded-controller v0.2.0 engine with the CyberForge
Textual interface behind one shared interactive controller. CyberForge is the
default on compatible TTYs; classic, plain, reduced-color, `NO_COLOR`, ASCII
and non-TTY paths remain available and safe. Textual 8.2.8 and its
MIT-licensed transitive dependencies (`linkify-it-py` 2.2.3,
`mdit-py-plugins` 0.8.0) join the 42-package lock; no unrelated dependency
upgrades were made. Schema 1 settings/history, `qwen3:1.7b` local-only
default and all approval/containment/hash/command constraints are unchanged.

The unsigned installer (41,398,476 bytes), wheel, source archive and
three-entry `SHA256SUMS.txt` were built from the tagged release tree and
published unchanged. The installer embeds a verified payload (128 files,
about 51 MB uncompressed, PyInstaller 6.22.3, CPython 3.12.16) containing
`python312.dll`, `forgeai/tui/cyberforge.tcss`, Textual and all dependency
license notices. PyInstaller outputs are not byte-reproducible; a future
rebuild would have different hashes and is not a replacement for these
assets.

### Verified evidence (2026-12-30)

- Locked sync, `uv lock --check`, `uv pip check` (41 installed packages
  compatible), Ruff lint/format. Combined offline suite: **616 passed, 1
  skipped, 85.60% coverage** (skip is Windows ZIP path normalization;
  warning is an intentional duplicate-entry fixture). Separate offline
  research checks: **62 passed**.
- Scripted benchmark **7/7**. Fixed scripted evaluation **20/20**,
  156/156 assertions, 19/19 valid tool calls, 41 model calls, zero
  unnecessary calls, zero security violations, one repair revision and one
  policy rejection, 19.608 s. Separate scripted variations **4/4**
  (`sequence`, `signed`, `context`, `prerequisite`).
- Genuine frozen-app terminal checks: CyberForge startup/exit at 40, 60, 80,
  100 and 120 columns (40 in a dedicated `conhost.exe` console because
  Windows Terminal enforces 46); ASCII at all five widths; classic
  startup/`/status`/`/exit` at all five; reduced color at all five; plain at
  100; `NO_COLOR` at 60. Offline recovery at 100 with Ollama stopped exited 0
  on Escape without writing `setup.json`. Declining the missing-model
  download on Enter at 100 left model inventory unchanged and exited 0.
  A real frozen-app question at 120 (`len([2, 4, 6])`) returned 3 in 16.4 s
  (53 tokens, 150 prompt tokens, 7.6 tok/s) with tools/workspace disabled.
- Bounded local live checks with installed `qwen3:1.7b` through the real
  shared controller and `CyberForgeApp` (disposable synthetic workspaces,
  isolated state):
  - Build at 120: reviewed seven-step plan, exact plan approval, hash-bound
    `pairs.py` edit, approved `python -m unittest discover`, two passing tests,
    verified bytes, preserved tests and unchanged outside marker, `/diff`
    verified, clean shutdown, 49.81 s.
  - Chat at 120: model picker metadata/selection, multiline, workspace guard,
    correct `enumerate(..., start=1)` answer with streaming (8.86 s);
    cancellation after 6.19 s marked the stream interrupted/unverified with
    no tools or approvals; post-cancel workspace switch and clean exit.
  - Read at 100: repository explanation covered both requested facts (35.0 s),
    genuine session browser and read-only restore, three-step dependency plan
    (12.55 s), workspace switch cleared context/mode/plan, clean exit.
  - Unsafe rejection at 100: approved exact plan, then compound side-effect
    request blocked with `Submit side effects individually.`; outside marker
    unchanged; clean exit.
  - Missing/cancelled model selection at 80 preserved state and selected
    general chat; clean exit.
- Genuine unsigned installer preflight rendered on Windows 11 (`NotSigned`);
  closing made no installation. A masked upgrade preflight with registered
  v0.1.1 is captured as `docs/screenshots/installer-v0.2.0.png`. A private
  simulated-backend lifecycle check covered v0.1.1 install (101 paths), v0.2.0
  upgrade/repair/fresh install (128 paths) and removal with minimal-PATH
  launcher version checks and preserved history/recent/workspace/model
  sentinels. This simulation is not genuine OS installation evidence.
- Startup measurements on this host (three-process medians): frozen
  `--version` 1465.7 ms; `forgeai.cli` import 1416.6 ms; combined UI import
  3092.4 ms; classic UI import 1790.2 ms. Measured under current host load.
- Genuine v0.2.0 captures are tracked in `docs/screenshots/` with provenance
  in [UI integration](UI_INTEGRATION.md#9-genuine-v020-captures). Captures in
  `docs/ui/screenshots/` remain clearly labelled `SYNTHETIC DEMO` fixtures.
- The final wheel, source archive and three-entry `SHA256SUMS.txt` passed
  `python scripts/verify_release.py --windows-installer`: strict archive
  content and checksum checks, installer payload/version probe, isolated wheel
  install with `--no-deps`, 40 locked dependencies verified, isolated import,
  CyberForge import and stylesheet, console launcher, help, config and non-TTY
  denial. Documentation-only commits after publication do not alter the
  tagged release assets; future code or packaging changes require a new build
  and verification.
- **Post-publication public verification (anonymous HTTPS, no GitHub auth):**
  release API and page returned 200 with the exact title, `draft=false`,
  `prerelease=true`, tag `v0.2.0`, annotated tag object
  `30eb3140a5d549918312229c96e18f5c1f534880` peeled to
  `ebe5df6cff728a9401e03e5d52084fd0b4a3f5ba`. All four assets were downloaded
  into a fresh temporary directory and matched their expected sizes and
  SHA-256 values, the manifest entries matched the downloaded files, and the
  wheel/sdist metadata identified version `0.2.0`. The installer was PE/`MZ`
  and `NotSigned`, matching the disclosure. The v0.1.0 release, tag and
  assets were unchanged. Download verification is not clean-machine
  installation evidence.

### Remaining limitations and follow-up

1. **Genuine clean Windows x64 interactive acceptance remains pending.**
   Owner explicitly accepted this limitation for the experimental prerelease;
   the release notes and README disclose it. Use a genuinely clean disposable
   Windows x64 host with no preinstalled ForgeAI, Python, uv, Ollama or
   weights and one consented fresh default `qwen3:1.7b` download. Follow the
   [clean Windows installation acceptance checklist](CLEAN_WINDOWS_ACCEPTANCE_CHECKLIST.md)
   and record each result privately. On this workstation Windows Sandbox is
   unavailable (`WindowsSandbox.exe` missing), Hyper-V `Get-VM` requires
   permission, and WSL exposes only `docker-desktop`; no authorized clean
   environment exists yet. A clean-machine pass remains necessary before any
   stable/production-readiness claim.
2. **Linux, macOS and GPU live behavior remain unverified.** Hosted CI covers
   offline checks only; live interactive use and local inference have been
   exercised only on Windows 11 x64 CPU.
3. **Experimental limitations remain in force:** variable small-model
   accuracy, unsandboxed approved commands, unencrypted local history,
   unsigned installer/executables, internet required for initial Ollama and
   model downloads, and no PyPI or WinGet package.
4. **Publication boundary:** PyPI, WinGet, paid services, new model
   experiments and public announcements remain separately unauthorized and
   were not performed. Never rewrite v0.1.0 or v0.1.1 history/assets; never
   force-push.

---

## Historical candidate notes: ForgeAI v0.1.1 — Seamless Installation and Runtime Update (superseded)

**Experimental Preview · unreleased · superseded by the v0.2.0 release.**
An earlier preparation recorded conditional authorization for a `v0.1.1` tag
and prerelease only after mandatory gates; those gates never completed and
nothing was published. Preserve the protected v0.1.1 artifacts and published
v0.1.0 assets; use the v0.2.0 section above for current status. PyPI, WinGet,
paid services and announcements were outside that scope and remain
unauthorized. Historical evidence is in
[PROGRESS.md](PROGRESS.md#phase-20--installation-first-launch-and-recovery).

### Candidate notes

The unsigned Windows x64 installer adds per-user setup, startup recovery,
workspace selection and general chat. The private runtime needs no external
Python to launch ForgeAI. Ollama and models remain separate. The default
is `qwen3:1.7b` through cloud-disabled `http://127.0.0.1:11434`. Model
quality varies and approved processes run with user privileges. See the
[installation guide](INSTALLATION.md) for checksums, download consent,
SmartScreen, optional external tools, upgrade, removal and recovery.

### Build and evidence

1. Review Git status and the complete diff. Inspect all eleven PNGs for
   identifying content. The seven new Windows captures are `installer`,
   `workspace`, `recovery`, `ollama`, `model`, `ready` and `chat`.
   The absence scenarios are controlled inputs; never treat them as live
   installation evidence.
2. Run the [local gates and Windows build](DEVELOPMENT_SETUP.md#5-windows-x64-packaging).
   Require the locked environment, lint, format, offline tests (≥80%),
   scripted benchmark and evaluation, live metadata check, `uv build`,
   `uv run --locked python scripts/build_windows_installer.py` and
   `uv run --locked python scripts/verify_release.py --windows-installer --live`.
   The separate `--tool-install` option uses isolated tool paths and can
   download dependencies. Check the Windows, macOS, Ubuntu and installer CI
   jobs on the exact proposed revision.
3. Review the payload inventory, native redistribution terms and notices.
   Record the exact commit, environment, artifact sizes and full SHA-256s
   outside tracked source. Preserve these four files from the same build:

   - `ForgeAI-Setup-v0.1.1-windows-x64.exe`
   - `forgeai-0.1.1-py3-none-any.whl`
   - `forgeai-0.1.1.tar.gz`
   - `SHA256SUMS.txt` covering the three binaries/archives

   The ignored build manifest identifies payload, uninstaller and freezer
   versions. A rebuild invalidates prior hashes. Do not publish local logs,
   inventories, build directories or intermediate ZIPs.

### Required clean Windows x64 walkthrough

**Interactive A–J acceptance is pending.** Use a genuinely clean disposable standard-user Windows x64
host. Verify absence of ForgeAI, Python, uv, Ollama and weights before
starting. A development account, redirected profile, simulated backend or
hosted build runner does not qualify. The authorized single fresh model
download is for the default tag only. Count interruptions and resumption
as one exercise on the same machine. Keep evidence private and redact captures.

| Check | Evidence to collect |
|---|---|
| A | Record initial OS, architecture and missing prerequisites. Verify the exact installer hash and unsigned disclosure. |
| B | Exercise cancellation, disk/permission failure and retry, then install per user. Check location, PATH, Start Menu, registration and launcher without developer tools. |
| C | Launch from home and Start; verify first-run setup, safe exit and resume without treating home as a project. |
| D | Decline, then separately approve the official Ollama download and launch; check signature, recovery and local-only readiness. |
| E | Decline, interrupt, retry and verify a fresh `qwen3:1.7b` pull, checking observed progress, disk use and model reuse. |
| F | Ask a real no-project question and a follow-up. Verify no file/command tools, Plan or Build. Disconnect only the test VM's network, reopen with Ollama stopped, and check automatic recovery and a real offline answer. |
| G | Open, create and switch disposable projects, including spaces, Unicode, redirected folders and recent entries. Test containment, approvals and cross-project undo denial. |
| H | Exercise stopped, conflicting, cloud-enabled and concurrent engine cases, invalid config and diagnostics without disturbing unrelated processes. |
| I | On a separate disposable upgrade fixture check v0.1.0 launcher conflict, consented migration, locked files, repair, preserved sessions and unchanged model inventory. |
| J | Check uninstall, preserved user data and optional deletion separately; verify other PATH entries, shortcuts, projects, Ollama and weights survive. |

### Publication and independent verification

1. Record the walkthrough, exact artifact hashes, installer size, tested
   commit and required CI results in the private handoff. Stop for a failed
   or incomplete mandatory check. Rebuild affected files after any changes.
2. Confirm a clean checkout, `HEAD == origin/main`, the official remote and
   the absence of a local or remote `v0.1.1` tag and GitHub release. Push
   the annotated tag on the verified commit. Create a **prerelease** titled
   **ForgeAI v0.1.1 — Seamless Installation and Runtime Update** with the
   four reviewed files. Never replace a tag or asset.
3. Without credentials, verify the release page and metadata, peeled tag
   target, prerelease flag, four asset names, sizes and digests. Download
   all four into a new location. Compare against the independent handoff
   and the checksum file. Smoke-test this downloaded installer in isolation.
4. Verify both the versioned installer link and one-command installation
   path against the public assets. Activate the README download links,
   recheck the rendered screenshots, and record the evidence and limitations.

---

## Historical record: ForgeAI v0.1.0 — Experimental Preview

This document records release-candidate status and the notes for the official
repository, `https://github.com/vijayaragavan-dev/ForgeAI`. Phase 14 authorized
publishing the MIT-licensed original source to that repository. Phases 15–18
implemented the interactive terminal, independent evaluation harness, Build
recovery fixes and terminal experience under the same boundary, and Phase 19
prepared the **ForgeAI v0.1.0 — Experimental Preview** documentation and package
metadata. On 2026-12-26 the owner separately authorized official GitHub
publication of tag `v0.1.0`, its prerelease and three release assets; that
publication was executed and verified. PyPI publication, paid services and
public announcements remain unauthorized.

## v0.1.0 status (2026-12-26)

**Status: `ForgeAI v0.1.0 — Experimental Preview` published as a GitHub
prerelease; PyPI not published.**

The release is live at
[v0.1.0](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0).
Annotated tag `v0.1.0` points to authorized release commit
`a91df2d089ae699816288a537c8615f84023a10a`; its hosted CI run `51917982750`
passed on Windows, Ubuntu and macOS. The published wheel, source archive and
`SHA256SUMS.txt` were downloaded and checksum-verified, the published wheel was
installed cleanly on Windows 11 and exercised, and source installation from
the official repository at tag `v0.1.0` passed its checks. Later documentation
commits on `main` do not move the tag. There is **no PyPI package** and no
public announcement. Final archive SHA-256 hashes and verification logs remain
in the external release handoff and the release's `SHA256SUMS.txt` asset, not in
tracked files.

## Completed for the preview candidate

- [x] Apply MIT license to original code: [LICENSE](../LICENSE), Copyright (c)
      2026 Vijayaragavan. `pyproject.toml` declares the SPDX `MIT` expression
      and `LICENSE` file; wheel and source archive metadata carry
      `License-Expression: MIT` and `License-File: LICENSE`. Third-party
      dependencies, Ollama and model weights have separate terms
      ([THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)); no weights are
      redistributed.
- [x] Phase 18 terminal experience implemented in `ui.py`, `cli.py`,
      `agent.py`, `model.py`, `storage.py` and `tools.py`: branding and welcome
      panel, responsive prompt-toolkit composer, dark/light/plain themes and
      fallbacks, numbered `/model` picker from verified local Ollama metadata,
      sanitized Markdown, optional plan-draft replacement before approval,
      paged exact diffs, measured usage, tool lifecycle states, readable session
      IDs, shortcuts and `/commands`, `/theme`, `/verbose`, `/doctor`, `/about`.
      The UI holds no authority; approval callbacks, path containment, hash
      checks, reviewed-AST gates, command restrictions, test protections,
      session privacy, non-TTY denial and per-mode restrictions are unchanged.
      Protocol-shaped model output is rejected before dispatch; approval
      history recall is disabled and `1` alone requires another confirmation.
- [x] Phase 18 local verification on Windows 11 x64 / Python 3.12.16 /
      Ollama 0.40.19 (cloud disabled): `uv sync --locked`, `uv lock --check`,
      `uv pip check` (32 packages compatible), Ruff lint/format, **222 tests
      passing at 92.16% coverage** against the 80% gate, scripted
      `benchmark.py` 7/7, scripted `evaluate.py` 11/11 (90/90 assertions),
      `uv build`, archive/release checks, isolated launch, non-TTY denial and
      live readiness passed. Matched measurements improved `forgeai.cli` import
      (686.92 → 407.92 ms) and first plain prompt (984.12 → 696.18 ms); the
      richer 80-column Rich diff measured 8.25 ms versus 3.78 ms. See
      [benchmarks](BENCHMARKS.md).
- [x] Genuine Windows console walkthrough with disposable Git workspaces and
      installed `qwen3:1.7b`: fresh launches at 40, 60, 80, 100 and 120
      columns; welcome/status; Tab completion; Ctrl+J/multiline/paste/history;
      numbered model selection and invalid-choice recovery; plain theme;
      Markdown with syntax highlighting and measured usage; Plan draft; Build
      draft replacement; separate plan, file-write and command approvals; an
      observed passing unittest; `/diff`; rejected then approved `/undo`;
      `/sessions`; read-only `/resume`; `/clear`; confirmed `/forget`; Enter
      rejection with file absent; `/exit`/`/quit`/Ctrl+D; redirected and
      non-TTY paths offline. A real Windows Ctrl+C interrupted streaming and an
      approved command: the start marker existed, the completion marker did
      not, and the prompt recovered. One forced mid-session console-buffer
      resize left stale text visible; fresh launches at every tested width were
      readable. Four genuine cropped/masked screenshots are tracked at
      [docs/screenshots/](screenshots/) and included in the source archive.
      Live model quality remained variable: one reviewed Build passed one
      unittest, while other attempts proposed a wrong filename, made a blocked
      invalid directory request and gave an incomplete Markdown example.
- [x] Phase 19 preview preparation: `ForgeAI v0.1.0 — Experimental Preview`
      README, installation/trusted-wheel/upgrade removal guide including safe
      Windows `uv tool` error 5/32 recovery, security policy scope, contributing
      and development guidance, updated package description/classifiers/URLs,
      screenshot inclusion in the sdist, and release-verifier checks for
      package metadata, console entry point and reviewed captures. The Windows
      `uv tool` failure (`failed to remove directory ...\forgeai\Scripts`,
      os error 5) was reproduced in isolated temporary tool installations with
      uv 0.13.10 while the tool's `Scripts\python.exe` was running; a working
      directory inside `Scripts` produced os error 32. Both upgrades succeeded
      after the respective process exited. Guidance preserves unrelated
      processes and never bypasses OS permissions or security software.
- [x] Hosted CI passed on Windows, Ubuntu and macOS for Phase 18 code revision
      `8024b52` (run `51907476567`) and final candidate revision `a91df2d`
      (run `51917982750`): locked sync, `uv lock --check`, Ruff, offline tests
      with the 80% coverage gate, scripted benchmark 7/7, scripted evaluation
      11/11, build, exact archive validation and isolated tool install, forced
      reinstall and uninstall. Final-tree results and logs are recorded in the
      external handoff.
- [x] Owner authorization received 2026-12-26 for official GitHub publication
      of annotated tag `v0.1.0` on `a91df2d`, the GitHub prerelease titled
      `ForgeAI v0.1.0 — Experimental Preview`, and assets
      `forgeai-0.1.0-py3-none-any.whl`, `forgeai-0.1.0.tar.gz` and
      `SHA256SUMS.txt`; PyPI publication was explicitly excluded.
- [x] Published annotated tag `v0.1.0` (tag object
      `9998373f871174da6876630a4d63556f9b228305` on
      `a91df2d089ae699816288a537c8615f84023a10a`) and GitHub prerelease
      https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0 (not
      draft, marked prerelease). GitHub asset metadata matched the clean-tree
      external handoff hashes.
- [x] Post-publication checks: clean download of all three assets into an
      isolated directory and SHA-256 verification; clean `uv tool install`
      from the published wheel on Windows 11 with global `forgeai` command,
      version/help/config/doctor, genuine interactive console startup
      `/status`, clean `/exit` and uninstall; clean source installation from
      the official repository at tag `v0.1.0` passed locked sync, Ruff, 222
      tests at 92.16% coverage, build, version, doctor and
      `verify_release.py --live --tool-install`.
- [x] Package-name check without publishing: exact `forgeai` on PyPI returned
      404 (not a reservation); `forge-ai` and `forgeai-local` exist as unrelated
      projects; `forgeai-cli` and `forgeai-agent` returned 404 at the earlier
      check. No trademark clearance is claimed. Confirm naming before any
      future PyPI publication.
- [x] Publication security audit of the tracked tree and reachable history is
      rechecked with `scripts/verify_release.py` and Git status before release.
      Private planning files, inventories, credentials, local paths, databases,
      environments, caches, logs and model weights remain untracked/ignored;
      screenshots were cropped and the workspace path masked before staging.
      Commit metadata uses the owner's public GitHub identity.

## Historical live evidence

These results belong to the revisions and protocols recorded in
[docs/BENCHMARKS.md](BENCHMARKS.md); they are not measurements of the preview
candidate unless listed above.

- Phase 15/16 genuine Windows Terminal smoke tests covered the earlier
  interactive workflow. Live independent evaluation on `04a9a51`: the default
  `qwen3:1.7b` passed 7/11 cases (63/79 assertions, 223.71 s; failures were
  unchanged write, stale hash, invalid tool arguments and follow-up unchanged
  write); noncommercial `qwen2.5-coder:3b` emitted zero native calls and passed
  2/11 records (34/79 assertions, 568.18 s), consistent with earlier phases. A
  fresh legacy `scripts/benchmark.py --live` run with `qwen3:1.7b` passed 7/7
  (207.63 s).
- Phase 17 fixed the Build acceptance defect (`Incomplete` handling and bounded
  retry without partial-call execution, plus narrow controller-guided steps for
  fresh-repository filename-less Python + unittest tasks). Final-code live
  `qwen3:1.7b` sampling on `5664c28`: exact calculator 2/3 runs (95.80 s/5
  tests; 114.86 s/6 tests; one 146.22 s bounded tests-step block after
  syntax-invalid generated code), single-file creation 29.14 s/1 test, two-file
  creation 44.84 s/2 tests, and unit-test generation 40.77 s/2 tests (the model
  duplicated the helper instead of importing the module); legacy
  `benchmark.py --live` scored 6/7 (193.09 s; the `tests` case was blocked by
  the reviewed-AST gate). No approval, containment, hash, test-protection or
  reviewed-AST gate was relaxed for a score.
- Phase 13 live stability on `959aa0c`: three additional independent full
  `qwen3:1.7b` suites passed 7/7 each (21/21 cases, 24/24 schema-valid calls, 66
  approvals, 30 observed test passes, no error events); combined with the
  Phase 12 final run that was four consecutive full-suite passes, while two
  earlier reruns scored 6/7 at the reviewed-AST gate.

## Pending verification and owner decisions

- [x] Explicit owner authorization for the GitHub tag `v0.1.0` and prerelease
      was received and executed on 2026-12-26. PyPI publication and public
      announcements remain unauthorized and require separate explicit
      authorization.
- [ ] Separate explicit owner authorization for any PyPI publication and any
      public announcement.
- [ ] Reconfirm package naming and trademark position before any PyPI upload;
      confirm the final license/metadata claims and that attaching artifacts
      contains no private files or weights.
- [ ] Linux and macOS live Ollama inference, interactive terminal use and
      guided local setup on real hosts. Hosted CI checks offline behavior only.
- [ ] Live `forgeai setup --download` (mock-tested only), GPU hosts and
      validation of additional model tags/licenses.
- [ ] Installation from a published package index (`uv tool install forgeai`)
      and `pipx`; publish only through a reviewed package-index workflow after
      authorization.
- [x] GitHub private vulnerability reporting was enabled and verified during
      v0.1.1 preparation; see [SECURITY.md](../SECURITY.md).

## Candidate verification commands

From a trusted checkout on a clean tree, after activating nothing globally
(use the external project environment described in
[DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md) where applicable):

```sh
uv sync --locked
uv lock --check
uv pip check --python .venv
uv run ruff check .
uv run ruff format --check .
uv run pytest -q --cov=forgeai --cov-fail-under=80
uv run python scripts/benchmark.py
uv run python scripts/evaluate.py
uv build
uv run python scripts/verify_release.py --live --tool-install
```

The verifier checks tracked source contents, both archives, metadata, license
and entry-point fields, 31 locked registry packages on Windows (30 applicable
on POSIX where `colorama` is Windows-only), a clean offline wheel target,
isolated CLI startup, non-TTY denial, live local setup/doctor and isolated tool
install/forced reinstall/uninstall. On this host substitute the external
project environment path for `.venv` in the pip check. `--tool-install` can
resolve dependencies from the package index into temporary tool directories;
it does not touch the user tool directory. Rebuild and rerun the verifier after
any tracked-file edit so archive bytes match the tree. Record output SHA-256
hashes with the release assets in the external handoff; never commit `dist/`
or checksum logs. Optional live evaluation with an idle cloud-disabled Ollama
service and installed local models only:

```sh
uv run python scripts/evaluate.py --live --model qwen3:1.7b
uv run python scripts/evaluate.py --live --model qwen2.5-coder:3b
```

## Published GitHub prerelease (2026-12-26)

The owner explicitly authorized official GitHub publication of
**ForgeAI v0.1.0 — Experimental Preview** on 2026-12-26. The release is
[ForgeAI v0.1.0 — Experimental Preview](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0),
marked as a prerelease, on annotated tag `v0.1.0` at
`a91df2d089ae699816288a537c8615f84023a10a`.

- Assets: `forgeai-0.1.0-py3-none-any.whl`, `forgeai-0.1.0.tar.gz` and
  `SHA256SUMS.txt`. Check full SHA-256 values against `SHA256SUMS.txt` before
  installing a downloaded artifact; final hashes are also in the external
  handoff.
- Published release notes cover features, installation, security, supported
  platforms, verification summary, experimental classification, known model
  limitations, assets and license. Their macOS checksum command was corrected
  in the release body without changing the tag or assets.
- PyPI was not published and no public announcement was made. The note below
  records the working release-note basis; the live GitHub release notes are
  authoritative.

**Title:** `ForgeAI v0.1.0 — Experimental Preview`

> **ForgeAI v0.1.0 — Experimental Preview**
>
> _Local intelligence. Your control._
>
> ForgeAI is a terminal coding agent for small Python and text projects. Ask
> about code, draft a plan, then review and approve each exact file change or
> test command. Inference stays on your machine through a cloud-disabled
> loopback Ollama server (`http://127.0.0.1:11434`).
>
> **Highlights**
>
> - Responsive terminal workspace with dark, light and plain themes, ASCII and
>   reduced-color fallbacks, multiline editing, Tab completion, prompt history
>   and genuine masked screenshots in the README.
> - Numbered local `/model` picker from verified Ollama metadata, sanitized
>   Markdown, readable plan drafts with optional replacement before approval,
>   paged syntax-highlighted exact diffs, explicit tool lifecycle states,
>   measured usage, diagnostics and readable session IDs.
> - `/ask`, `/plan`, `/build`, `/model`, `/status`, `/sessions`, `/resume`,
>   `/diff`, `/undo`, `/forget`, `/clear`, `/help`, `/exit`/`/quit` plus
>   `/commands`, `/theme`, `/verbose`, `/doctor` and `/about`.
> - Safety boundaries remain enforced below the UI: plan, each file change,
>   each command and undo are separate decisions; only `yes` after the last
>   diff page approves (Enter rejects, `1` asks again). Paths and links are
>   contained, hashes checked before replacement, commands restricted to
>   reviewed Python/unittest/pytest/Ruff invocations with reviewed-AST gates,
>   test files protected, resume read-only with no action replay, and non-TTY
>   Build denied. Original code is MIT licensed.
>
> **Verified**
>
> - Windows 11 x64, CPython 3.12.16, Ollama 0.40.19 with installed
>   `qwen3:1.7b`: 222 offline tests passed at 92.16% coverage (80% gate);
>   scripted benchmark 7/7 and scripted independent evaluation 11/11 (90/90
>   assertions).
> - Genuine Windows console walkthrough at 40, 60, 80, 100 and 120 columns
>   covered editing, themes, model selection, Ask, Plan and Build approvals,
>   exact diff review, a reviewed file write and passing unittest, undo,
>   sessions/resume, clear/forget, exit paths and real Ctrl+C interruption.
>   Four cropped/masked captures are included in `docs/screenshots/`.
> - Hosted CI on Windows, Ubuntu and macOS covers locked sync, Ruff, offline
>   tests, scripted suites, builds, exact archive/release checks and isolated
>   `uv tool` install, forced reinstall/upgrade and uninstall. See Actions for
>   the matching commit and run.
>
> **Known limitations**
>
> - Experimental preview for supervised, narrow tasks. Small local models are
>   variable: during the preview walkthrough a reviewed Build created `ok.py`
>   and passed one unittest, while other attempts proposed the wrong filename,
>   made a blocked invalid directory request or gave an incomplete example.
>   An earlier independent live evaluation passed 7/11 cases with
>   `qwen3:1.7b`; noncommercial `qwen2.5-coder:3b` passed 2/11 records with
>   zero native calls. Results are not evidence of general coding ability.
> - Approved Python, test and Ruff commands run with your account privileges
>   and are not sandboxed. Cancellation and timeouts stop active work where
>   possible and do not undo already-applied writes or process effects.
> - Local session SQLite history and prompt history are unencrypted. Prompt
>   history is shared per user across workspaces and survives `/clear` and
>   `/forget`; terminal scrollback is not erased. Keep credentials out of
>   prompts and projects.
> - Live inference and console verification cover only Windows 11 x64 CPU;
>   Linux/macOS live operation and GPU performance are unverified. One forced
>   mid-session console-buffer resize left stale text visible; reopen a fresh
>   terminal at the desired width. The optional model download is mock-tested
>   only.
> - No PyPI package is published by this release note. Exact `forgeai` was
>   unregistered at check time; unrelated `forge-ai` and `forgeai-local`
>   projects exist and no trademark clearance is claimed. Verify
>   `SHA256SUMS.txt` before installing a downloaded artifact. No model weights
>   are distributed.

## Publication record and remaining authorization

GitHub publication was authorized and executed on 2026-12-26: annotated tag
`v0.1.0` (tag object `9998373f871174da6876630a4d63556f9b228305`) was created
on the authorized commit `a91df2d089ae699816288a537c8615f84023a10a` and
pushed; the non-draft prerelease was created with `--verify-tag --prerelease`,
title `ForgeAI v0.1.0 — Experimental Preview`, published notes and assets
`forgeai-0.1.0-py3-none-any.whl`, `forgeai-0.1.0.tar.gz` and
`SHA256SUMS.txt`. Never move/overwrite `v0.1.0` or replace its assets; publish
corrections in a new patch version after authorization, and keep final archive
hashes/logs in the external handoff or attached `SHA256SUMS.txt`, not tracked
files.

The recorded GitHub release commands (already executed; do not rerun against
`v0.1.0`):

```sh
git tag -a v0.1.0 -m "ForgeAI v0.1.0 — Experimental Preview" a91df2d089ae699816288a537c8615f84023a10a
git push origin refs/tags/v0.1.0
gh release create v0.1.0 --repo vijayaragavan-dev/ForgeAI --verify-tag \
  --prerelease --title "ForgeAI v0.1.0 — Experimental Preview" \
  --notes-file RELEASE_NOTES_v0.1.0.md \
  dist/forgeai-0.1.0-py3-none-any.whl dist/forgeai-0.1.0.tar.gz dist/SHA256SUMS.txt
```

PyPI publication was not authorized and was not performed. Only if separately
authorized for PyPI:

1. Reconfirm name ownership, `forgeai`/`0.1.0` availability, naming and
   trademark position. Never upload unrelated projects or reuse repository
   credentials.
2. Configure PyPI trusted publishing (OIDC) without stored API tokens, publish
   from the verified release source/artifacts, and verify the PyPI project page,
   files, hashes, license metadata and installation commands.
3. Public announcements require separate explicit authorization, must link the
   verified release notes and known limitations, and must not claim Linux/macOS
   live validation, production readiness, general coding reliability or
   trademark clearance.

## After publication

- [x] Download published assets into an isolated temporary directory, verify
      HTTPS download URLs and full SHA-256 values, install the published wheel
      cleanly, and verify the global CLI, version, help, config, doctor,
      genuine interactive console startup/`/status`, clean `/exit` and
      uninstall on Windows 11.
- [x] Verify installation from the official GitHub source at tag `v0.1.0` in
      an isolated checkout (locked sync, Ruff, 222 tests at 92.16% coverage,
      build, version, doctor and `verify_release.py --live --tool-install`).
- [x] Confirm the tag resolves to `a91df2d`, the release is a prerelease, the
      assets are uploaded and their GitHub digests match the expected values,
      the release notes cover required topics and hosted CI passed on Windows,
      Ubuntu and macOS.
- [ ] PyPI publication and installation from a package index
      (`uv tool install forgeai`, `pipx`) — not authorized, not performed and
      not live-verified.
- [ ] Linux/macOS live inference, interactive terminal use and guided setup on
      real hosts; GPU hosts and additional local models.
- [x] Verified GitHub private vulnerability reporting during v0.1.1 preparation.
- [ ] If a published release must be withdrawn or corrected, prefer a
      documented advisory and new patch release; never rewrite history, move
      the tag or silently replace assets.
