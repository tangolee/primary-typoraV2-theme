<#
    Exports docs/demo.md with Typora 2's headless exporter, once per paper
    variant, so dev/make-screenshots.py has a compiled theme to render.

    Why this is a separate step
    ---------------------------
    When Typora is launched as a child of the Python that renders the images,
    it inherits that process's restricted token, and the file it writes comes
    back with an ACL that does not grant the current user anything — it cannot
    be read back, not even to read its own security descriptor. Launched from a
    normal shell it is fine. So the export lives here, and the renderer only
    ever reads files.

    Usage
    -----
      pwsh -File dev/export-demo.ps1
      pwsh -File dev/export-demo.ps1 -Variants plain,dots,grid
      pwsh -File dev/export-demo.ps1 -OutDir C:\some\dir

    Writes <OutDir>/export.html for `plain`, and export-<variant>.html for the
    others. settings.toml is put back, byte for byte, when the script ends.
#>

param(
  [string]$OutDir = (Join-Path $env:LOCALAPPDATA 'Temp\primary-v2-export'),
  [string[]]$Variants = @('plain')
)

$ErrorActionPreference = 'Stop'

$repo     = Split-Path $PSScriptRoot -Parent
$demo     = Join-Path $repo 'docs\demo.md'
$typora   = 'D:\Program Files\TyporaV2\typora.cmd'
$themeId  = 'user.local/primary'
$settings = Join-Path $env:USERPROFILE '.config\Typora\settings.toml'

if (-not (Test-Path $typora)) { throw "Typora 2 not found at $typora" }
if (-not (Test-Path $settings)) { throw "no settings.toml at $settings" }

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

# Keep the bytes so the file can be restored exactly, line endings and all.
$original = [System.IO.File]::ReadAllBytes($settings)

function Set-Appearance {
  param([string]$Variant)

  $text = [System.Text.Encoding]::UTF8.GetString($original)
  $text = $text -replace '(?m)^theme = ".*"\r?$',      "theme = `"$themeId`""
  $text = $text -replace '(?m)^darkTheme = ".*"\r?$',  "darkTheme = `"$themeId`""
  $text = $text -replace '(?m)^mode = ".*"\r?$',       'mode = "light"'

  # The paper variant lives inside [appearance.themeVariants."<id>"]; the same
  # key name also appears under [export.profiles.options], so anchor on the
  # section header rather than replacing every `paper = ` line.
  $header = [regex]::Escape("[appearance.themeVariants.`"$themeId`"]")
  $pattern = "(?ms)(^$header\r?\n(?:(?!^\[).*\r?\n)*?)^paper = `"[^`"]*`"\r?$"
  $text = [regex]::Replace($text, $pattern, "`$1paper = `"$Variant`"")

  if ($text -notmatch "paper = `"$Variant`"") { throw "could not set the paper variant to $Variant" }
  [System.IO.File]::WriteAllBytes($settings, [System.Text.Encoding]::UTF8.GetBytes($text))
}

try {
  foreach ($variant in $Variants) {
    Get-Process Typora, msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 800

    Set-Appearance -Variant $variant

    $name = if ($variant -eq 'plain') { 'export.html' } else { "export-$variant.html" }
    $out  = Join-Path $OutDir $name

    & $typora export $demo -o $out --math svg --embed-images --json | Out-Null
    if (-not (Test-Path $out)) { throw "export produced no file for $variant" }

    $len = (Get-Item $out).Length
    Write-Host ("exported  {0,-22} {1,6:N1} MiB" -f $name, ($len / 1MB))
  }
}
finally {
  Get-Process Typora, msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  [System.IO.File]::WriteAllBytes($settings, $original)
  Write-Host 'restored  settings.toml'
}

Write-Host "out dir   $OutDir"
