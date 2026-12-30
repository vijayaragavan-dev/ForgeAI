# Clean Windows installation acceptance checklist

Use this checklist on a **clean Windows x64 computer or disposable VM** to
validate the published unsigned v0.2.0 CyberForge Edition Experimental Preview.
Genuine clean Windows interactive acceptance remains pending despite the
prerelease publication; a successful run would close that gap. Use a standard
user account, keep security protections enabled, and do not publish or share
private captures or logs.

## Before starting

- [ ] Record the Windows edition/build, architecture, tester, date and network
      state. Windows 11 x64 is the primary tested platform; Windows 10 22H2 or
      newer is required for current Ollama.
- [ ] Confirm the host has **no** preinstalled ForgeAI, Python, uv, Ollama or
      model weights. In a fresh PowerShell window, expect no results from:
      `Get-Command forgeai,python,uv,ollama -ErrorAction SilentlyContinue`
      and no files under `%USERPROFILE%\.ollama\models`.
- [ ] Obtain `ForgeAI-Setup-v0.2.0-windows-x64.exe` and `SHA256SUMS.txt` from
      the official [v0.2.0 release](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0)
      and compare all 64 hex digits with its published SHA-256
      (`6bf2530f40f8ee4df52a91a7290fc53e984edad3a32512318f1435ac0fc498f7`):

      ```powershell
      Get-FileHash -Algorithm SHA256 -LiteralPath .\ForgeAI-Setup-v0.2.0-windows-x64.exe
      ```

      Stop if the hash differs. Expect an unsigned installer and review any
      SmartScreen or organization warning without disabling protections.

## 1. Fresh installation and launcher

- [ ] Run the installer as a standard user. Keep the default per-user folder
      or choose a dedicated local folder; note whether a Start Menu shortcut is
      selected. Finish installation without errors.
- [ ] Open a **new** PowerShell window and run:

      ```powershell
      forgeai --version
      Get-Command forgeai -All
      ```

      Expect `0.2.0` and only the expected per-user launcher. Confirm the app is
      under `%LOCALAPPDATA%\Programs\ForgeAI` and no global Python, uv or Git was
      installed.
- [ ] Launch `forgeai` from Start or the terminal and confirm CyberForge opens.

## 2. Guided setup and Ollama consent

- [ ] From home, choose **Continue without a project**. Confirm the welcome
      screen, composer, status bar and `F1` help are usable.
- [ ] Exit cleanly (`Ctrl+Q` or `/exit`) and relaunch. Confirm setup state is
      preserved and can be resumed.
- [ ] With Ollama missing, decline its download once and confirm nothing is
      installed. Then explicitly approve the **official** Ollama download and
      installation when prompted. Confirm signature/size/hash checks succeed,
      finish the Ollama installer, return to ForgeAI and complete the local
      connection so status is ready with cloud disabled.
- [ ] If `%USERPROFILE%\.ollama\server.json` was absent, confirm it now sets
      `disable_ollama_cloud` to `true`; confirm existing Ollama settings were
      not overwritten.

## 3. Model download and reuse

- [ ] When `qwen3:1.7b` is missing, decline the download once. Confirm model
      inventory is unchanged and setup does not report completion.
- [ ] Approve the displayed `qwen3:1.7b` download. Check progress, free space on
      the model drive and the displayed tag; wait until ForgeAI reports ready.
- [ ] Exit and relaunch. Confirm the installed model is reused without a second
      download and general chat opens normally.

## 4. Terminal launch and basic use

- [ ] In CyberForge at 100-120 columns, ask **Write a Java program to add two
      numbers.** Confirm a streamed answer, multiline input (`Ctrl+J`), `/status`,
      `/doctor` and `/model`. Switch to `--ui classic` in a fresh terminal and
      verify its status and clean `/exit`.
- [ ] Repeat startup/exit at 80 columns; if available, check 40 columns in a
      classic console. Confirm no clipped or unreadable critical controls.
- [ ] Confirm the visible theme, ASCII fallback (`FORGEAI_ASCII=1`) and classic
      fallback are usable; report terminal-specific glyph or resizing issues.

## 5. Offline recovery

- [ ] Disconnect the test computer from the network. Stop the local Ollama
      process you started (do not stop unrelated services) so port `11434` is
      free.
- [ ] Launch `forgeai` again. Confirm the local Ollama recovery choice appears;
      do not accept a cloud fallback. Choose **Start local Ollama** or **Retry
      check** as appropriate, then ask a question using the installed model.
      Confirm the answer works offline and inference stays local.
- [ ] Restore networking after the check.

## 6. Project Ask, Plan and Build

- [ ] Create a disposable local project with a small Python file and test.
      Open it with `/workspace`, then use `/ask` to explain it. Confirm the
      answer uses the project without modifying files.
- [ ] Use `/plan` for a small change and its test. Reject the plan once with
      Enter/default reject and confirm no file changed. Repeat, review the
      steps, then approve the exact plan by typing `yes`.
- [ ] Use `/build` for the same small change. Review the exact file path and
      full diff; type `yes` to approve. Confirm only the intended file changed
      and `/diff` shows the change.
- [ ] Review the proposed test command and working directory and approve it.
      Confirm the test runs and passes. Optionally request an unsafe or
      out-of-workspace change and confirm it is rejected without side effects.

## 7. Repair

- [ ] Close ForgeAI. Run the same verified v0.2.0 installer over the existing
      installation and complete the repair. In a new terminal confirm
      `forgeai --version` still reports `0.2.0` and the installed launcher works.
- [ ] Confirm settings, saved sessions, projects and the installed model were
      preserved. Reopen a short general chat to verify readiness.

## 8. Uninstall and data preservation

- [ ] Close ForgeAI, then uninstall from **Settings → Apps → Installed apps →
      ForgeAI → Uninstall** (or the registered uninstaller). Confirm the app
      folder, owned shortcut and installer PATH entry are removed and a fresh
      terminal no longer resolves `forgeai`.
- [ ] Confirm `%LOCALAPPDATA%\ForgeAI` settings/history, projects, Ollama and
      model weights remain by default. If available, separately exercise the
      optional delete-data confirmation and confirm it is clearly distinct.

## Report privately

Record pass/fail for each section, the exact installer SHA-256, Windows build,
terminal used, and redacted captures/logs for any failure. Stop on checksum,
signature, containment, approval or offline-isolation failures. Do not paste
tokens, prompts, private projects or personal paths into a public issue.
