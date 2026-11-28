: << '__POSIX_SH__'
@echo off
setlocal
cd /d "%~dp0"
set "CLIPCRAFT_ROOT=%~dp0"
set "CLIPCRAFT_SCRIPT=%~f0"
set "NO_PAUSE=%~1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c=[IO.File]::ReadAllText($env:CLIPCRAFT_SCRIPT,[Text.Encoding]::UTF8); $m1='# __PS1_'+'START__'; $m2='# __PS1_'+'END__'; $s=$c.IndexOf($m1); $e=$c.IndexOf($m2); if($s -lt 0 -or $e -le $s){exit 2}; & ([scriptblock]::Create($c.Substring($s,$e-$s)))"
set "EXIT_CODE=%errorlevel%"
if %EXIT_CODE% neq 0 goto :win_fail
setlocal enabledelayedexpansion
set "CMD_LINE=%cmdcmdline%"
echo "!CMD_LINE!" | find /i "/c" >nul
if not %errorlevel%==0 exit /b 0
endlocal
if /i "%NO_PAUSE%"=="--no-pause" exit /b 0
pause
exit /b 0

:win_fail
echo.
echo [ERROR] Installation failed with code %EXIT_CODE%.
if /i not "%NO_PAUSE%"=="--no-pause" pause
exit /b %EXIT_CODE%
__POSIX_SH__

# ==============================================================================
# macOS & Linux Universal Setup (executed by sh / bash / zsh)
# ==============================================================================
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo ""
echo "=========================================================="
echo "  Local ClipCraft by WPM - One-Command Setup (macOS/Linux)"
echo "=========================================================="
echo ""

OS_NAME="$(uname -s)"

is_compat_python_bin() {
  cand="$1"
  [ -n "$cand" ] || return 1
  resolved=""
  if [ -x "$cand" ]; then
    resolved="$cand"
  elif command -v "$cand" >/dev/null 2>&1; then
    resolved="$(command -v "$cand")"
  fi
  [ -n "$resolved" ] || return 1
  if [ "$OS_NAME" = "Darwin" ] && [ "$resolved" = "/usr/bin/python3" ]; then
    xcode-select -p >/dev/null 2>&1 || return 1
  fi
  "$resolved" -c "import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] <= (3,14) else 1)" >/dev/null 2>&1
}

find_compat_python() {
  for cand in ".venv/bin/python" \
    python3.12 /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12 \
    /opt/homebrew/opt/python@3.12/bin/python3.12 /usr/local/opt/python@3.12/bin/python3.12 \
    python3.13 /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13 \
    python3.14 /opt/homebrew/bin/python3.14 /usr/local/bin/python3.14 \
    python3.11 /opt/homebrew/bin/python3.11 /usr/local/bin/python3.11 \
    /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
    if is_compat_python_bin "$cand"; then
      if [ -x "$cand" ]; then
        printf '%s\n' "$cand"
      else
        command -v "$cand"
      fi
      return 0
    fi
  done
  return 1
}

setup_brew_env() {
  if command -v brew >/dev/null 2>&1; then
    return 0
  fi
  for brew_bin in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    if [ -x "$brew_bin" ]; then
      eval "$("$brew_bin" shellenv sh 2>/dev/null || "$brew_bin" shellenv)"
      return 0
    fi
  done
  return 1
}

run_priv() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    echo "[ERROR] Need root/sudo privileges to install system packages: $*"
    return 1
  fi
}

echo "[1/4] Checking system tools (FFmpeg, Node.js, Python 3.11-3.14)..."
NEED_FFMPEG=0
NEED_NODE=0
NEED_PY=0
command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1 || NEED_FFMPEG=1
command -v node >/dev/null 2>&1 || NEED_NODE=1
PY_BIN="$(find_compat_python || true)"
[ -z "$PY_BIN" ] && NEED_PY=1

if [ "$NEED_FFMPEG" -eq 1 ] || [ "$NEED_NODE" -eq 1 ] || [ "$NEED_PY" -eq 1 ]; then
  if [ "$OS_NAME" = "Darwin" ]; then
    PKGS=""
    [ "$NEED_FFMPEG" -eq 1 ] && PKGS="$PKGS ffmpeg"
    [ "$NEED_NODE" -eq 1 ] && PKGS="$PKGS node"
    [ "$NEED_PY" -eq 1 ] && PKGS="$PKGS python@3.12"

    if ! setup_brew_env; then
      echo ""
      echo "[!] Homebrew is not installed on this Mac."
      echo "    Missing tools needed by ClipCraft:$PKGS"
      printf "    Install Homebrew first? Type Y and press Enter to install (anything else cancels): "
      REPLY=""
      if read -r REPLY; then :; else REPLY=""; fi
      REPLY="$(printf '%s' "$REPLY" | tr -d '[:space:]')"
      case "$REPLY" in
        [Yy]|[Yy][Ee][Ss])
          if ! command -v curl >/dev/null 2>&1; then
            echo "[ERROR] 'curl' was not found. Install Homebrew manually from https://brew.sh then run: brew install$PKGS"
            exit 1
          fi
          echo "Installing Homebrew (follow any macOS password / Xcode CLT prompts)..."
          if ! BREW_SCRIPT="$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" || [ -z "$BREW_SCRIPT" ]; then
            echo "[ERROR] Failed to download the Homebrew installer from https://brew.sh."
            exit 1
          fi
          /bin/bash -c "$BREW_SCRIPT"
          if ! setup_brew_env; then
            echo "[ERROR] Homebrew installation finished, but 'brew' was not found in PATH."
            echo "        Open a new Terminal window or add Homebrew to your PATH, then re-run install.bat."
            exit 1
          fi
          ;;
        *)
          echo ""
          echo "[!] Setup cancelled. Install Homebrew from https://brew.sh, then run:"
          echo "    brew install$PKGS"
          echo "    Or re-run this script and type Y when prompted."
          exit 1
          ;;
      esac
    fi

    echo "Installing missing tools via Homebrew:$PKGS ..."
    brew install $PKGS
  elif [ "$OS_NAME" = "Linux" ]; then
    if command -v apt-get >/dev/null 2>&1; then
      PKGS=""
      [ "$NEED_FFMPEG" -eq 1 ] && PKGS="$PKGS ffmpeg"
      [ "$NEED_NODE" -eq 1 ] && PKGS="$PKGS nodejs npm"
      if [ "$NEED_PY" -eq 1 ]; then
        PKGS="$PKGS python3 python3-venv python3-pip"
      elif ! command -v uv >/dev/null 2>&1 && ! "$PY_BIN" -c "import venv, ensurepip" >/dev/null 2>&1; then
        PY_VENV_PKG="$("$PY_BIN" -c "import sys; print(f'python{sys.version_info[0]}.{sys.version_info[1]}-venv')" 2>/dev/null || printf 'python3-venv')"
        if apt-cache show "$PY_VENV_PKG" >/dev/null 2>&1; then
          PKGS="$PKGS $PY_VENV_PKG"
        else
          PKGS="$PKGS python3-venv"
        fi
      fi
      if [ -n "$PKGS" ]; then
        echo "Installing missing tools via apt:$PKGS ..."
        run_priv apt-get update
        run_priv apt-get install -y $PKGS
      fi
    elif command -v dnf >/dev/null 2>&1; then
      PKGS=""
      [ "$NEED_FFMPEG" -eq 1 ] && PKGS="$PKGS ffmpeg"
      [ "$NEED_NODE" -eq 1 ] && PKGS="$PKGS nodejs"
      if [ "$NEED_PY" -eq 1 ]; then
        if dnf info python3.12 >/dev/null 2>&1; then
          PKGS="$PKGS python3.12"
        else
          PKGS="$PKGS python3"
        fi
      fi
      echo "Installing missing tools via dnf:$PKGS ..."
      run_priv dnf install -y $PKGS
    elif command -v pacman >/dev/null 2>&1; then
      PKGS=""
      [ "$NEED_FFMPEG" -eq 1 ] && PKGS="$PKGS ffmpeg"
      [ "$NEED_NODE" -eq 1 ] && PKGS="$PKGS nodejs npm"
      [ "$NEED_PY" -eq 1 ] && PKGS="$PKGS python"
      echo "Installing missing tools via pacman:$PKGS ..."
      run_priv pacman -Sy --noconfirm $PKGS
    else
      echo "[!] Unsupported Linux package manager. Install ffmpeg, nodejs, and python3.12 manually."
      exit 1
    fi
  fi
fi

echo "[2/4] Verifying Python & creating .venv..."
if [ -e ".venv" ] && ! is_compat_python_bin ".venv/bin/python"; then
  echo "Existing .venv uses an incompatible or broken Python; recreating..."
  rm -rf ".venv"
fi
if [ ! -x ".venv/bin/python" ]; then
  if command -v uv >/dev/null 2>&1; then
    PY_BIN="$(find_compat_python || true)"
    if [ -n "$PY_BIN" ]; then
      uv venv --python "$PY_BIN" --seed .venv
    else
      uv venv --python 3.12 --seed .venv
    fi
  else
    PY_BIN="$(find_compat_python || command -v python3 || true)"
    if [ -z "$PY_BIN" ]; then
      echo "[ERROR] Compatible Python (3.11-3.14) not found."
      exit 1
    fi
    "$PY_BIN" -m venv .venv
  fi
fi

echo "[3/4] Installing/updating all packages from requirements.txt..."
if command -v uv >/dev/null 2>&1; then
  uv pip install --upgrade --python .venv/bin/python -r requirements.txt
else
  .venv/bin/python -m ensurepip --upgrade >/dev/null 2>&1 || true
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install --upgrade -r requirements.txt
fi

echo "[4/4] Verifying imports & caching face tracker model..."
PYTHONPATH="$SCRIPT_DIR" .venv/bin/python -c "import fastapi, uvicorn, yt_dlp, yt_dlp_ejs, faster_whisper, numpy, scipy.ndimage, pysubs2, python_multipart, cv2, websockets; from app.face_tracker import ensure_yunet_model; p = ensure_yunet_model(); print('Verified! YuNet cached:', bool(p))"

echo ""
echo "=========================================================="
echo "  ALL SET! Start ClipCraft with: .venv/bin/python run.py  "
echo "  Then open: http://127.0.0.1:8000                        "
echo "=========================================================="
echo ""
exit 0

# __PS1_POSIX_SKIP__
: << '__PS1_POSIX_SKIP__'
# __PS1_START__
$ErrorActionPreference = 'Stop'
$Root = ($env:CLIPCRAFT_ROOT).TrimEnd('\', '/')
if (-not $Root) { $Root = (Get-Location).Path }
if ($Root -match '^[A-Za-z]:$') { $Root = "$Root\" }
Set-Location -Path $Root

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Yellow
Write-Host "  Local ClipCraft by WPM - One-Command Setup (Windows)" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Yellow
Write-Host ""

function Invoke-NativeChecked([scriptblock]$Action, [string]$FailMessage) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Action
        if ($LASTEXITCODE -ne 0) {
            throw "$FailMessage (exit $LASTEXITCODE)."
        }
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

function Refresh-SessionPath {
    $machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    $seen = @{}
    $merged = @()
    foreach ($chunk in @($machinePath, $userPath, $env:Path)) {
        if (-not $chunk) { continue }
        foreach ($entry in ($chunk -split ';')) {
            $trimmed = $entry.Trim()
            if ($trimmed -and -not $seen.ContainsKey($trimmed.ToLowerInvariant())) {
                $seen[$trimmed.ToLowerInvariant()] = $true
                $merged += $trimmed
            }
        }
    }
    if ($merged.Count -gt 0) {
        $env:Path = ($merged -join ';')
    }
}

function Find-FFmpegDir {
    $cmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if ($cmd) {
        $dir = Split-Path -Parent $cmd.Source
        if ((Test-Path (Join-Path $dir 'ffprobe.exe')) -or (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
            return $dir
        }
    }
    $wingetPkg = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'
    if (Test-Path $wingetPkg) {
        $hits = Get-ChildItem -Path $wingetPkg -Filter 'ffmpeg.exe' -Recurse -ErrorAction SilentlyContinue
        foreach ($hit in $hits) {
            if (Test-Path (Join-Path $hit.DirectoryName 'ffprobe.exe')) {
                return $hit.DirectoryName
            }
        }
    }
    return $null
}

function Find-NodeExe {
    $cmd = Get-Command node -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($cand in @('C:\Program Files\nodejs\node.exe', 'C:\Program Files (x86)\nodejs\node.exe')) {
        if (Test-Path $cand) { return $cand }
    }
    return $null
}

function Get-PythonVersionTuple([string]$ExePath) {
    if (-not $ExePath -or -not (Test-Path $ExePath)) { return $null }
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $ver = & $ExePath -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')" 2>$null
        if ($LASTEXITCODE -eq 0 -and ($ver -join '') -match '^(\d+)\.(\d+)$') {
            return @([int]$Matches[1], [int]$Matches[2])
        }
    } catch { } finally {
        $ErrorActionPreference = $prevEap
    }
    return $null
}

function Is-CompatiblePython([string]$ExePath) {
    $vt = Get-PythonVersionTuple $ExePath
    return [bool]($vt -and $vt[0] -eq 3 -and $vt[1] -ge 11 -and $vt[1] -le 14)
}

function Find-CompatiblePython {
    $candidates = @()
    $venvPy = Join-Path $Root '.venv\Scripts\python.exe'
    if (Test-Path $venvPy) { $candidates += $venvPy }

    if (Get-Command py -ErrorAction SilentlyContinue) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            foreach ($tag in @('-3.12', '-3.13', '-3.14', '-3.11')) {
                $resolved = (& py $tag -c "import sys; print(sys.executable)" 2>$null)
                if ($LASTEXITCODE -eq 0 -and $resolved -and (Test-Path ($resolved | Select-Object -First 1).Trim())) {
                    $candidates += ($resolved | Select-Object -First 1).Trim()
                }
            }
        } catch { } finally {
            $ErrorActionPreference = $prevEap
        }
    }

    foreach ($dirName in @('Python312', 'Python313', 'Python314', 'Python311')) {
        $candidates += (Join-Path $env:LOCALAPPDATA "Programs\Python\$dirName\python.exe")
        $candidates += "C:\Program Files\$dirName\python.exe"
        $candidates += "C:\$dirName\python.exe"
    }

    $pathPy = Get-Command python -ErrorAction SilentlyContinue
    if ($pathPy) { $candidates += $pathPy.Source }

    foreach ($cand in $candidates) {
        if (Is-CompatiblePython $cand) {
            return $cand
        }
    }
    return $null
}

function Install-WingetPackage([string]$PackageId, [string]$FriendlyName) {
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if (-not $winget) {
        throw "$FriendlyName is missing and Windows 'winget' is unavailable. Please install $FriendlyName manually, then re-run install.bat."
    }
    Write-Host "Installing $FriendlyName via winget..." -ForegroundColor Cyan
    Invoke-NativeChecked {
        & winget install -e --id $PackageId --accept-package-agreements --accept-source-agreements
    } "Could not install $FriendlyName automatically"
    Refresh-SessionPath
}

Write-Host "[1/4] Checking FFmpeg..." -ForegroundColor White
$ffDir = Find-FFmpegDir
if (-not $ffDir) {
    Install-WingetPackage 'Gyan.FFmpeg' 'FFmpeg'
    $ffDir = Find-FFmpegDir
}
if ($ffDir) {
    Write-Host "  OK FFmpeg found: $ffDir" -ForegroundColor Green
} else {
    Write-Host "  WARN FFmpeg not detected yet. Restart terminal or install from https://ffmpeg.org/download.html" -ForegroundColor Yellow
}

Write-Host "[2/4] Checking Node.js..." -ForegroundColor White
$nodeExe = Find-NodeExe
if (-not $nodeExe) {
    Install-WingetPackage 'OpenJS.NodeJS.LTS' 'Node.js LTS'
    $nodeExe = Find-NodeExe
}
if ($nodeExe) {
    Write-Host "  OK Node.js found: $nodeExe" -ForegroundColor Green
} else {
    Write-Host "  WARN Node.js not detected; YouTube downloads work best with Node.js LTS installed." -ForegroundColor Yellow
}

Write-Host "[3/4] Checking Python (3.11-3.14) & virtual environment..." -ForegroundColor White
$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
$venvDir = Join-Path $Root '.venv'
$venvPy = Join-Path $venvDir 'Scripts\python.exe'
if ((Test-Path $venvDir) -and -not (Is-CompatiblePython $venvPy)) {
    Write-Host "  Existing .venv uses an incompatible or broken Python; recreating..." -ForegroundColor Yellow
    Remove-Item -Recurse -Force $venvDir
}
$compatPy = Find-CompatiblePython

if (-not (Test-Path $venvPy)) {
    if ($uvCmd) {
        $pyArg = if ($compatPy) { $compatPy } else { '3.12' }
        Write-Host "  Creating .venv with Python ($pyArg) via uv..." -ForegroundColor Cyan
        Invoke-NativeChecked { & uv venv --python "$pyArg" --seed "$venvDir" } "uv failed to create .venv"
    } else {
        if (-not $compatPy) {
            Install-WingetPackage 'Python.Python.3.12' 'Python 3.12'
            $compatPy = Find-CompatiblePython
        }
        if (-not $compatPy) {
            throw "Compatible Python (3.11-3.14) could not be located. Download Python 3.12 from https://www.python.org/downloads/ (check 'Add Python to PATH') and run install.bat again."
        }
        Write-Host "  Creating .venv using $compatPy ..." -ForegroundColor Cyan
        Invoke-NativeChecked { & $compatPy -m venv "$venvDir" } "Failed to create .venv virtual environment"
    }
}
Write-Host "  OK Virtual environment ready: .venv" -ForegroundColor Green

Write-Host "[4/4] Installing/updating all requirements from requirements.txt..." -ForegroundColor White
$reqFile = Join-Path $Root 'requirements.txt'
$prevEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& $venvPy -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('pip') else 1)"
$hasPip = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEap

if ($uvCmd) {
    if (-not $hasPip) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & $venvPy -m ensurepip --upgrade 2>$null | Out-Null
        $ErrorActionPreference = $prevEap
    }
    Invoke-NativeChecked { & uv pip install --upgrade --python "$venvPy" -r "$reqFile" } "Failed installing requirements with uv"
} else {
    if (-not $hasPip) {
        Invoke-NativeChecked { & $venvPy -m ensurepip --upgrade } "Failed bootstrapping pip via ensurepip"
    }
    Invoke-NativeChecked { & $venvPy -m pip install --upgrade pip } "Failed upgrading pip"
    Invoke-NativeChecked { & $venvPy -m pip install --upgrade -r "$reqFile" } "Failed installing requirements with pip"
}

Write-Host "Verifying setup & caching lightweight face tracker..." -ForegroundColor White
$env:PYTHONPATH = $Root
Invoke-NativeChecked {
    & $venvPy -c "import fastapi, uvicorn, yt_dlp, yt_dlp_ejs, faster_whisper, numpy, scipy.ndimage, pysubs2, python_multipart, cv2, websockets; from app.face_tracker import ensure_yunet_model; p = ensure_yunet_model(); print('Verified! YuNet cached:', bool(p))"
} "Verification check failed"

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "  ALL SET! Double-click start.bat to launch ClipCraft!    " -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host ""
# __PS1_END__
__PS1_POSIX_SKIP__
