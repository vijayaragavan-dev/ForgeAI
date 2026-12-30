# Only for a fresh GitHub-hosted VM. This exercises real HKCU, not a mock.
$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:RUNNER_OS -ne 'Windows' -or
    $env:GITHUB_EVENT_NAME -ne 'workflow_dispatch' -or $env:GITHUB_RUN_ATTEMPT -ne '1' -or
    $env:ACCEPTANCE -notin 'package','runtime','model') { throw 'Disposable runner required' }
$root = Join-Path $env:LOCALAPPDATA 'Programs\ForgeAI'
$state = Join-Path $env:LOCALAPPDATA 'ForgeAI'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ForgeAI'
$link = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\ForgeAI.lnk'
$version = (Get-Content -Raw 'build\installer\artifact-manifest.json' | ConvertFrom-Json).version
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid installer version' }
$env:FORGEAI_ACCEPT_VERSION = $version
$setup = (Resolve-Path -LiteralPath "dist\ForgeAI-Setup-v$version-windows-x64.exe").Path
$cli = Join-Path $root 'forgeai.exe'
$remove = Join-Path $root 'ForgeAI-Uninstall.exe'
$oldPath = $env:PATH
$shell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$basePath = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"
function UserPath { [Environment]::GetEnvironmentVariable('Path', 'User') }
function Require($condition, $description) {
    if (!$condition) { throw "FAILED: $description" }
    Write-Host "PASS: $description"
}
foreach ($path in $root,$state,$key,$link,"$HOME\.ollama","$env:LOCALAPPDATA\Programs\Ollama") {
    if (Test-Path -LiteralPath $path) { throw 'Unexpected pre-existing installation or data' }
}
Require (!(Get-Command forgeai,ollama -ErrorAction Ignore)) 'no ForgeAI or Ollama on initial PATH'
Require ([Environment]::Is64BitOperatingSystem -and $env:PROCESSOR_ARCHITECTURE -eq 'AMD64') 'Windows x64'
Write-Host 'Hosted runner has developer tools. Restricting the application PATH for the standalone checks.'
$initial = UserPath
function Invoke-Setup([string[]]$options, [bool]$expectSuccess = $true) {
    Write-Host "Starting setup $options"
    $p = Start-Process -FilePath $setup -ArgumentList $options -PassThru -WorkingDirectory $HOME
    if (!$p.WaitForExit(90000)) { throw "Setup did not finish: $($p.MainWindowTitle)" }
    Require (($p.ExitCode -eq 0) -eq $expectSuccess) "setup $options expected success=$expectSuccess; exit=$($p.ExitCode)"
}
function Check-Install {
    $registration = Get-ItemProperty -LiteralPath $key
    Require ($registration.InstallLocation -eq $root -and $registration.DisplayVersion -eq $version -and
        $registration.UninstallString -eq "`"$remove`"" -and (Test-Path -LiteralPath $remove)) 'registered uninstaller and folder'
    Require ((Test-Path -LiteralPath $cli) -and (Test-Path -LiteralPath "$root\_internal\python312.dll")) 'application and private Python runtime'
    Require (Test-Path -LiteralPath "$root\_internal\forgeai\tui\cyberforge.tcss") 'CyberForge stylesheet installed'
    Require (Test-Path -LiteralPath $link) 'Start Menu shortcut created'
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
    Require ($shortcut.TargetPath -eq $cli -and $shortcut.WorkingDirectory -eq $HOME) 'shortcut opens from home'
    $userPath = UserPath
    Require (($userPath -split ';')[0] -eq $root -and @($userPath -split ';' | Where-Object { $_ -eq $root }).Count -eq 1) 'single leading user PATH entry'
    $env:PATH = "$basePath;$userPath"
    Push-Location $HOME
    try {
        & $shell -NoProfile -NonInteractive -Command @'
$ErrorActionPreference = 'Stop'
if ((Get-Command forgeai).Source -ne "$env:LOCALAPPDATA\Programs\ForgeAI\forgeai.exe") { throw 'Wrong launcher' }
if ((forgeai --version) -ne $env:FORGEAI_ACCEPT_VERSION -or $LASTEXITCODE) { throw 'Wrong executable version' }
$help = forgeai
if ($LASTEXITCODE -or !($help -match 'Usage')) { throw 'Redirected invocation did not show help' }
Write-Host "PASS: new PowerShell from home resolved the installed executable; version $env:FORGEAI_ACCEPT_VERSION and redirected help"
'@
        Require ($LASTEXITCODE -eq 0) 'new PowerShell'
    } finally {
        Pop-Location
        $env:PATH = $oldPath
    }
}
function Remove-Installation($expectedPath) {
    $cmd = (Get-ItemProperty -LiteralPath $key).QuietUninstallString
    Require ($cmd -eq "`"$remove`" --quiet") 'exact quiet uninstall command'
    $p = Start-Process -FilePath $remove -ArgumentList '--quiet' -WorkingDirectory $HOME -PassThru
    if (!$p.WaitForExit(90000)) {
        Get-Process 'ForgeAI-Uninstall' -ErrorAction Ignore | Select-Object ProcessName,MainWindowTitle | Out-Host
        throw 'Registered uninstall did not finish in 90 seconds'
    }
    Require ($p.ExitCode -eq 0) "registered uninstall exit $($p.ExitCode)"
    Require (!(Test-Path $root) -and !(Test-Path $link) -and !(Test-Path $key)) 'registration, shortcut and application removed'
    # Windows holds the original executable until the waiting parent exits.
    $deadline = [DateTime]::UtcNow.AddSeconds(15)
    while (Get-ChildItem -LiteralPath (Split-Path $root) -Force -Filter '.ForgeAI-uninstall-*') {
        if ([DateTime]::UtcNow -gt $deadline) { throw 'Staged app files left after uninstall' }
        Start-Sleep -Milliseconds 200
    }
    Write-Host 'PASS: no application files left in staging'
    Require ((UserPath) -eq $expectedPath) 'other PATH entries preserved'
}
$env:PATH = $basePath
Require (!(Get-Command python,pip,uv,git -ErrorAction Ignore)) 'installer PATH contains no Python, pip, uv or Git'
Invoke-Setup @('--silent','--no-launch')
Check-Install
Invoke-Setup @('--silent','--no-launch')
Check-Install
if ($env:ACCEPTANCE -ne 'package') {
    uv run --locked python .github/scripts/first-launch.py
    Require ($LASTEXITCODE -eq 0) 'live runtime exercise'
    $initial = ((UserPath) -split ';' | Where-Object { $_ -ne $root }) -join ';'
}
Remove-Installation $initial

# The first release was a wheel. Exercise a real, isolated legacy launcher.
$env:UV_TOOL_DIR = Join-Path $env:RUNNER_TEMP 'legacy-tools'
$env:UV_TOOL_BIN_DIR = Join-Path $env:RUNNER_TEMP 'legacy-bin'
$wheel = Join-Path $env:RUNNER_TEMP 'forgeai-0.1.0-py3-none-any.whl'
Invoke-WebRequest "https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/forgeai-0.1.0-py3-none-any.whl" -OutFile $wheel -TimeoutSec 90
Require ((Get-FileHash $wheel).Hash -eq 'da45e52fdd8fa5da279ca4937d8fc9e5c375781a0aa913c0e489cf35270f86ec') 'published wheel digest'
uv tool install --python 3.12 $wheel
Require ($LASTEXITCODE -eq 0) 'isolated v0.1.0 uv installation'
$legacy = Join-Path $env:UV_TOOL_BIN_DIR 'forgeai.exe'
$project = New-Item -ItemType Directory -Path "$HOME\Demo café"
Set-Content "$project\sample.py" 'answer = 4'
$config = Join-Path $state 'config.toml'
if (Test-Path $config) { throw 'Unexpected settings before migration' }
Set-Content -LiteralPath $config -Value @('model = "qwen3:1.7b"', 'color = false') -Encoding ascii
Push-Location $project
try {
    Require ((& $legacy --version) -eq '0.1.0') 'legacy version'
    & $legacy sessions
    Require ($LASTEXITCODE -eq 0) 'legacy history created'
} finally { Pop-Location }
$preserve = @($config, "$project\sample.py", "$state\state\history.sqlite3", $legacy)
if ($env:ACCEPTANCE -ne 'package') {
    $preserve += @("$HOME\.ollama\server.json","$env:LOCALAPPDATA\Programs\Ollama\ollama.exe")
}
if ($env:ACCEPTANCE -eq 'model') {
    $preserve += @(Get-ChildItem "$HOME\.ollama\models" -Recurse -File | Select-Object -ExpandProperty FullName)
}
$before = Get-FileHash -LiteralPath $preserve
$withLegacy = "$env:UV_TOOL_BIN_DIR;$initial"
[Environment]::SetEnvironmentVariable('Path', $withLegacy, 'User')
$env:PATH = "$basePath;$withLegacy"
Invoke-Setup @('--silent','--no-launch') $false
Require (!(Test-Path $root) -and (UserPath) -eq $withLegacy) 'conflict leaves old installation intact'
Invoke-Setup @('--silent','--no-launch','--accept-existing-launcher')
Check-Install
foreach ($saved in $before) {
    if ((Get-FileHash -LiteralPath $saved.Path).Hash -ne $saved.Hash) { throw 'Upgrade changed a preserved file' }
}
# Exercise the actual settings migration with a scripted decision on this VM.
@'
import tomllib
from forgeai import config
path = config.USER_CONFIG
original = path.read_bytes()
assert config.load(None).color is False
try:
    config.update_user_model(config.DEFAULT_MODEL, lambda _: False)
except config.Blocked:
    pass
else:
    raise RuntimeError("Refusal was ignored")
assert path.read_bytes() == original
config.update_user_model(config.DEFAULT_MODEL, lambda text: "schema_version = 1" in text)
assert tomllib.loads(path.read_text("utf8")) == {"model": "qwen3:1.7b", "color": False, "schema_version": 1}
'@ | uv run --locked python -
Require ($LASTEXITCODE -eq 0) 'v0.1.0 configuration read, refusal and consented schema migration'
$before = Get-FileHash -LiteralPath $preserve
Remove-Installation $withLegacy
foreach ($saved in $before) {
    if ((Get-FileHash -LiteralPath $saved.Path).Hash -ne $saved.Hash) { throw 'Preservation failure' }
}
Require ((& $legacy --version) -eq '0.1.0') 'legacy launcher still works'
Write-Host 'PASS: migration and default removal preserved the legacy launcher, project, configuration, history and dependency fixtures.'
