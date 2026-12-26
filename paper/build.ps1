param(
    [string]$Python = "C:\Users\NITRO\ml-global-env\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    if (-not (Test-Path $Python)) { $Python = "python" }

    Write-Host "[1/4] Regenerating numbers and tables from runs/ ..."
    & $Python make_paper_numbers.py

    Write-Host "[2/4] Regenerating figures and diagrams from runs/ ..."
    & $Python make_paper_figures.py
    & $Python generate_diagrams.py

    Write-Host "[3/4] Compiling main.pdf with Tectonic ..."
    $env:TECTONIC_CACHE_DIR = Join-Path $PSScriptRoot "tools\tectonic-cache"
    # Tectonic writes "Fontconfig error: ..." to stderr on this machine even when
    # it succeeds; with $ErrorActionPreference = "Stop" PowerShell turns that into
    # a terminating NativeCommandError. Keep stderr visible but decide success by
    # the real exit code.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & (Join-Path $PSScriptRoot "tools\tectonic.exe") -X compile --keep-logs main.tex 2>&1 |
        Where-Object { $_ -notmatch "Fontconfig error" }
    $tectonicExit = $LASTEXITCODE
    $ErrorActionPreference = $previous
    if ($tectonicExit -ne 0) { throw "Tectonic failed with exit code $tectonicExit" }

    Write-Host "[4/4] Syncing paper figures and PDF to website/assets and runs/figures/paper ..."
    $RootDir = Split-Path -Parent $PSScriptRoot
    $FigDir = Join-Path $PSScriptRoot "figures"
    $WebFigs = Join-Path $RootDir "website\assets\figures"
    $WebPdf = Join-Path $RootDir "website\assets\pdf\MHsoy2_manuscript.pdf"
    $RunsFigs = Join-Path $RootDir "runs\figures\paper"
    $SyncNames = @(1..14 | ForEach-Object { "fig{0:D2}_*" -f $_ }) + @("fig_flow_clean.*", "fig_arch_clean.*", "fig_app_ui.*")
    if (Test-Path $WebFigs) {
        foreach ($pat in $SyncNames) {
            Get-ChildItem -Path $FigDir -Filter ($pat -replace '\.\*$', '.png') -ErrorAction SilentlyContinue |
                ForEach-Object { Copy-Item $_.FullName -Destination (Join-Path $WebFigs $_.Name) -Force }
        }
    }
    if (Test-Path (Split-Path -Parent $WebPdf)) {
        Copy-Item (Join-Path $PSScriptRoot "main.pdf") -Destination $WebPdf -Force
    }
    if (Test-Path $RunsFigs) {
        foreach ($pat in $SyncNames) {
            Get-ChildItem -Path $FigDir -Filter ($pat -replace '\.\*$', '.*') -ErrorAction SilentlyContinue |
                Where-Object { $_.Extension -in ".png", ".pdf" } |
                ForEach-Object { Copy-Item $_.FullName -Destination (Join-Path $RunsFigs $_.Name) -Force }
        }
        if (Test-Path (Join-Path $FigDir "CAPTIONS.md")) {
            Copy-Item (Join-Path $FigDir "CAPTIONS.md") -Destination (Join-Path $RunsFigs "CAPTIONS.md") -Force
        }
    }

    Write-Host "Done: $PSScriptRoot\main.pdf"
}
finally {
    Pop-Location
}
