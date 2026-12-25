$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    $python = Get-Command python -ErrorAction SilentlyContinue
    $found = $false
    if ($launcher) {
        & $launcher.Source -3.11 -c 'import sys; print(sys.version)' 2>$null
        if ($LASTEXITCODE -eq 0) {
            & $launcher.Source -3.11 -m venv .venv
            if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
            $found = $true
        }
    }
    if (-not $found -and $python) {
        $version = & $python.Source -c 'import sys; print(str(sys.version_info.major) + "." + str(sys.version_info.minor))' 2>$null
        if ($LASTEXITCODE -eq 0 -and $version -eq '3.11') {
            & $python.Source -m venv .venv
            if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
            $found = $true
        }
    }
    if (-not $found) {
        throw 'Install 64-bit Python 3.11 from https://www.python.org/downloads/ and enable the Python launcher, then run setup again.'
    }
}
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed. Check your internet connection.' }
& $venvPython -m pip install -r requirements-windows.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Check the messages above.' }
& $venvPython -c 'import cv2, mediapipe, PIL; print("HandMouse dependencies are ready.")'
if ($LASTEXITCODE -ne 0) { throw 'Dependency validation failed.' }
