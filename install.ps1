# FlowHands installer: run install.cmd (double-click) or
#   powershell -ExecutionPolicy Bypass -File install.ps1 [-Yes] [-NoRegister]
# 1) finds Python 3.10+  2) creates .venv and installs the libraries  3) registers the MCP server with
# Claude Code and Codex (if they are installed; asks first)  4) runs the self check (flowhands.py doctor)
param([switch]$Yes, [switch]$NoRegister)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here
$ja = ((Get-UICulture).Name -like "ja*") -or ((Get-Culture).Name -like "ja*") -or ([Globalization.CultureInfo]::InstalledUICulture.Name -like "ja*")
function M($j, $e) { if ($ja) { $j } else { $e } }
function Say($j, $e) { Write-Host (M $j $e) }
function Ask($j, $e) {
  if ($Yes) { return $true }
  $a = Read-Host ((M $j $e) + " [y/N]")
  return $a -match '^(y|yes|はい)$'
}

Say "=== FlowHands のインストール ===" "=== Installing FlowHands ==="
Say "場所: $here" "Folder: $here"

# ---- 1) Python
$py = $null
foreach ($c in @(@("py", "-3.12"), @("py", "-3.11"), @("py", "-3.13"), @("py", "-3"), @("python"))) {
  try {
    $v = & $c[0] $c[1..9] -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
    if ($LASTEXITCODE -eq 0 -and $v -and ([version]$v -ge [version]"3.10")) { $py = $c; break }
  } catch {}
}
if (-not $py) {
  Say "Python 3.10 以上が見つかりません。" "Python 3.10+ was not found."
  if ((Get-Command winget -ErrorAction SilentlyContinue) -and (Ask "winget で Python 3.12 を入れますか？" "Install Python 3.12 with winget?")) {
    winget install -e --id Python.Python.3.12 --accept-source-agreements
    Say "入れ終わったら、このウィンドウを閉じて install.cmd をもう一度実行してください。" "When it finishes, close this window and run install.cmd again."
  } else {
    Say "https://www.python.org/downloads/ から入れて（「Add python.exe to PATH」にチェック）、もう一度実行してください。" "Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH') and run this again."
  }
  exit 1
}
Say "Python: $($py -join ' ') ($v)" "Python: $($py -join ' ') ($v)"

# ---- 2) venv + libraries
$vpy = Join-Path $here ".venv\Scripts\python.exe"
if (-not (Test-Path $vpy)) {
  Say "作業用の環境（.venv）を作っています…" "Creating the virtual environment (.venv)..."
  & $py[0] $py[1..9] -m venv .venv
}
Say "ライブラリを入れています（数分かかることがあります）…" "Installing libraries (may take a few minutes)..."
& $vpy -m pip install --disable-pip-version-check -q --upgrade pip
& $vpy -m pip install --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { Say "ライブラリのインストールに失敗しました。上のエラーを確認してください。" "Installing libraries failed: see the error above."; exit 1 }

# ---- 3) registration
$server = Join-Path $here "mcp_server.py"
if (-not $NoRegister) {
  $claude = Get-Command claude -ErrorAction SilentlyContinue
  if ($claude) {
    $list = (& claude mcp list 2>$null) -join "`n"
    if ($list -match [regex]::Escape($server)) {
      Say "Claude Code：登録済み" "Claude Code: already registered"
    } elseif (Ask "Claude Code に FlowHands を登録しますか？" "Register FlowHands with Claude Code?") {
      & claude mcp add -s user flowhands -- $vpy $server
      Say "Claude Code：登録しました（Claude Code を起動し直すと使えます）" "Claude Code: registered (restart Claude Code to use it)"
    }
  } else { Say "Claude Code は見つかりませんでした（登録は飛ばします）" "Claude Code not found (skipped)" }

  $toml = Join-Path $env:USERPROFILE ".codex\config.toml"
  if (Test-Path (Split-Path $toml)) {
    $cur = if (Test-Path $toml) { Get-Content $toml -Raw -Encoding UTF8 } else { "" }
    if ($cur -and $cur.Replace('\\', '\').ToLower().Contains($server.ToLower())) {
      Say "Codex：登録済み" "Codex: already registered"
    } elseif ($cur -match '\[mcp_servers\.flowhands\]') {
      Say "Codex：[mcp_servers.flowhands] が別の場所を指しています。config.toml を確かめてください。" "Codex: [mcp_servers.flowhands] points elsewhere; check config.toml."
    } elseif (Ask "Codex に FlowHands を登録しますか？（config.toml に追記、元は控えを残す）" "Register FlowHands with Codex? (appends to config.toml, keeps a backup)") {
      if (Test-Path $toml) { Copy-Item $toml "$toml.bak-$(Get-Date -Format yyyyMMddHHmmss)" }
      $block = "`n[mcp_servers.flowhands]`ncommand = '$vpy'`nargs = ['$server']`nstartup_timeout_sec = 30`n"
      [IO.File]::AppendAllText($toml, $block, (New-Object Text.UTF8Encoding $false))
      Say "Codex：登録しました（Codex を完全に終了して起動し直すと使えます）" "Codex: registered (quit Codex fully and start it again)"
    }
  }
}

# ---- 4) self check
Write-Host ""
& $vpy (Join-Path $here "flowhands.py") doctor
$ok = $LASTEXITCODE -eq 0
Write-Host ""
Say "AI に進め方を教えるには、WORKFLOW.ja.md の内容を CLAUDE.md（Claude Code）や AGENTS.md（Codex）に書いておきます。" "To teach your agent the way of working, point its CLAUDE.md / AGENTS.md at WORKFLOW.md."
if ($ok) { Say "インストール完了。" "Done." } else { Say "いくつか直す点があります（上の -> を参照）。" "Some things need fixing (see -> above)." }
if ($ok) { exit 0 } else { exit 1 }
