# Natural Type Emulator: one-line installer and launcher for Windows.
#
# PowerShell:
#   irm https://raw.githubusercontent.com/alexctrl/natural-type-emulator/main/install.ps1 | iex
# cmd.exe (also works in PowerShell):
#   powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/alexctrl/natural-type-emulator/main/install.ps1 | iex"
#
# Installs, or updates to, the latest GitHub release in
# %LOCALAPPDATA%\NaturalTypeEmulator (installing Python with winget if there is
# none), then starts the server and opens the web UI. Run it again to update
# and start again. Ctrl+C stops the server.
#
# Options for the server go after the script block:
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/alexctrl/natural-type-emulator/main/install.ps1))) --port 9000
#
# Environment overrides:
#   NATURAL_TYPE_HOME      install folder
#   NATURAL_TYPE_PACKAGE   pip requirement to install instead of the latest
#                          release (a wheel path or URL; for testing)

& {
    $ErrorActionPreference = 'Continue'
    $repo = 'alexctrl/natural-type-emulator'
    $serveArgs = @($args)

    function Write-Step([string]$text) { Write-Host "==> $text" -ForegroundColor Cyan }

    function Test-Python([string]$exe, [string[]]$pre) {
        try {
            $out = & $exe @pre -c 'import sys; print(int(sys.version_info >= (3, 10)))' 2>$null
        } catch {
            return $false
        }
        return ($LASTEXITCODE -eq 0 -and "$out".Trim() -eq '1')
    }

    function Find-Python {
        $candidates = @(
            @{ Exe = 'py'; Pre = @('-3') },
            @{ Exe = 'python'; Pre = @() },
            @{ Exe = 'python3'; Pre = @() }
        )
        $installed = @(Get-ChildItem -ErrorAction SilentlyContinue -Path `
                "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", `
                "$env:ProgramFiles\Python3*\python.exe" |
            Sort-Object FullName -Descending)
        foreach ($file in $installed) { $candidates += @{ Exe = $file.FullName; Pre = @() } }
        foreach ($c in $candidates) {
            if ((Get-Command $c.Exe -ErrorAction SilentlyContinue) -and (Test-Python $c.Exe $c.Pre)) {
                return $c
            }
        }
        return $null
    }

    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072
    } catch { }

    $root = $env:NATURAL_TYPE_HOME
    if (-not $root) { $root = Join-Path $env:LOCALAPPDATA 'NaturalTypeEmulator' }
    $venv = Join-Path $root 'venv'
    $venvPy = Join-Path $venv 'Scripts\python.exe'

    # 1. A Python 3.10+ virtual environment.
    if (-not ((Test-Path $venvPy) -and (Test-Python $venvPy @()))) {
        $py = Find-Python
        if (-not $py) {
            if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
                throw 'Python 3.10 or newer is required. Install it from https://www.python.org/downloads/ and run this again.'
            }
            Write-Step 'Installing Python 3.13 with winget...'
            winget install --exact --id Python.Python.3.13 --scope user --silent `
                --accept-package-agreements --accept-source-agreements
            $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'Machine')
            $py = Find-Python
            if (-not $py) {
                throw 'Python was installed but cannot be found yet. Open a new terminal and run this again.'
            }
        }
        Write-Step "Creating the environment in $venv"
        if (Test-Path $venv) { Remove-Item -Recurse -Force $venv }
        New-Item -ItemType Directory -Force -Path $root | Out-Null
        $pre = $py.Pre
        & $py.Exe @pre -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
    }

    # 2. The latest release, unless it is already installed.
    $spec = $env:NATURAL_TYPE_PACKAGE
    $force = [bool]$spec
    if (-not $spec) {
        Write-Step 'Checking the latest release...'
        try {
            $release = Invoke-RestMethod -ErrorAction Stop "https://api.github.com/repos/$repo/releases/latest"
        } catch {
            throw "Could not reach GitHub: $($_.Exception.Message)"
        }
        $wheel = $release.assets | Where-Object { $_.name -like '*.whl' } | Select-Object -First 1
        if (-not $wheel) { throw "Release $($release.tag_name) has no wheel to install." }
        $spec = $wheel.browser_download_url
        $latest = $release.tag_name.TrimStart('v')
        $current = & $venvPy -c 'import natural_type; print(natural_type.__version__)' 2>$null
        if ($LASTEXITCODE -eq 0 -and "$current".Trim() -eq $latest) {
            Write-Step "Natural Type Emulator $latest is up to date."
            $spec = $null
        } else {
            Write-Step "Installing Natural Type Emulator $latest..."
        }
    }
    if ($spec) {
        $pipArgs = @('-m', 'pip', 'install', '--disable-pip-version-check', '--quiet', '--upgrade')
        if ($force) { $pipArgs += '--force-reinstall' }
        & $venvPy @pipArgs $spec
        if ($LASTEXITCODE -ne 0) { throw 'Installation failed; see the messages above.' }
    }

    # 3. Run it.
    Write-Step 'Starting the server. Ctrl+C stops it.'
    & $venvPy -m natural_type serve --open @serveArgs
} @args
