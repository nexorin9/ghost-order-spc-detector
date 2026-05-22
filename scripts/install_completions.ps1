# Install shell completions for Ghost Order SPC Detector
# Usage: .\install_completions.ps1   (run in PowerShell)

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$CompletionDir = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\PowerShell\Completions"
$CompletionFile = "$CompletionDir\ghost-order-spc.ps1"

Write-Host "Installing PowerShell completions for ghost-order-spc..."

try {
    # Check if the CLI works
    $env:PYTHONPATH = $ProjectRoot
    $test = python "$ProjectRoot\src\__main__.py" --help 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: CLI not working. Please ensure dependencies are installed."
        exit 1
    }

    # Create completion directory if it doesn't exist
    if (-not (Test-Path $CompletionDir)) {
        New-Item -ItemType Directory -Path $CompletionDir -Force | Out-Null
    }

    # Generate and save completions
    $completions = python "$ProjectRoot\src\__main__.py" --completions powershell 2>&1
    if ($LASTEXITCODE -eq 0) {
        Set-Content -Path $CompletionFile -Value $completions -Encoding UTF8
        Write-Host "Completions installed to: $CompletionFile"
        Write-Host "NOTE: You may need to restart PowerShell for completions to take effect."
    } else {
        Write-Host "Could not generate completions. CLI may not support --completions flag."
        Write-Host "Completions feature requires Click's built-in shell completion support."
    }
} catch {
    Write-Host "Error: $_"
    exit 1
}