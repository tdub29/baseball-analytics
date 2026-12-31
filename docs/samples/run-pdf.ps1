# Generate season + per-game PDFs from usd_2026_battles_working.txt
# Requires Node.js in PATH and `npm install` in this folder.
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DataDir = Join-Path $ScriptDir "..\..\data\pbp"
$InputTxt = Join-Path $DataDir "validation\usd_2026_battles_working.txt"
$PbpCsv = Join-Path $DataDir "usd_2026_pbp_working.csv"
$Logo = Join-Path $ScriptDir "sd_logo.png"
$OutPdf = Join-Path $ScriptDir "season_battle_report.pdf"

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Error "Node.js not found. Add Node to PATH or run from a terminal where 'node' works."
    exit 1
}
if (-not (Test-Path $InputTxt)) {
    Write-Error "Battle output not found: $InputTxt. Run baseballr_battle_calc.py first."
    exit 1
}

Set-Location $ScriptDir
& node generate-pdf.mjs $InputTxt $OutPdf $PbpCsv $Logo
if ($LASTEXITCODE -eq 0) {
    Write-Host "PDFs written to $ScriptDir (season_battle_report.pdf + one PDF per game)"
}
