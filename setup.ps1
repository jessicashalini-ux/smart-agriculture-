# Smart Agriculture & Crop Yield Intelligence Dashboard - Windows Setup Helper
# Usage:
#   .\setup.ps1 install   -> Create virtual environment & install pinned packages
#   .\setup.ps1 run       -> Launch the Streamlit dashboard
#   .\setup.ps1 test      -> Run the automated pytest suite

param(
    [ValidateSet("install", "run", "test")]
    [string]$Action = "run"
)

$ErrorActionPreference = "Stop"
$VenvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$VenvStreamlit = Join-Path $PSScriptRoot ".venv\Scripts\streamlit.exe"
$VenvPytest = Join-Path $PSScriptRoot ".venv\Scripts\pytest.exe"

switch ($Action) {
    "install" {
        if (Get-Command uv -ErrorAction SilentlyContinue) {
            Write-Host "Creating virtual environment with uv..." -ForegroundColor Green
            uv venv .venv --python 3.12
            uv pip install --python $VenvPython -r requirements.txt
        } else {
            Write-Host "Creating virtual environment with python -m venv..." -ForegroundColor Green
            python -m venv .venv
            & $VenvPython -m pip install --upgrade pip
            & $VenvPython -m pip install -r requirements.txt
        }
        if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
            Copy-Item ".env.example" ".env"
            Write-Host "Created starter .env from .env.example." -ForegroundColor Yellow
        }
        Write-Host "Setup complete! Run '.\setup.ps1 run' to launch the dashboard." -ForegroundColor Green
    }
    "run" {
        if (-not (Test-Path $VenvStreamlit)) {
            Write-Error "Virtual environment not found. Run '.\setup.ps1 install' first."
        }
        & $VenvStreamlit run app.py
    }
    "test" {
        if (-not (Test-Path $VenvPytest)) {
            Write-Error "Virtual environment not found. Run '.\setup.ps1 install' first."
        }
        & $VenvPytest -v tests/
    }
}
