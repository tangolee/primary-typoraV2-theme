<#
    Packs primary/ into the .typora-theme file a release ships.

    Typora 2 installs a .typora-theme by unzipping it into the Themes folder and
    keeping the folder's own name, so the archive has to contain the theme
    folder itself ("primary/…"), not its contents loose at the root.

    Usage:  pwsh -File dev/pack-release.ps1 [-Version 0.1.0]
    Output: dist/primary-<version>.typora-theme
#>
param([string]$Version)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem

$repo = Split-Path $PSScriptRoot -Parent
$themeDir = Join-Path $repo 'primary'
$toml = Join-Path $themeDir 'theme.toml'

if (-not $Version) {
  $Version = (Select-String -Path $toml -Pattern '^version = "([^"]+)"').Matches[0].Groups[1].Value
}
# the version in theme.toml is what Typora shows; the archive name has to agree
$declared = (Select-String -Path $toml -Pattern '^version = "([^"]+)"').Matches[0].Groups[1].Value
if ($declared -ne $Version) {
  throw "theme.toml says version = `"$declared`" but the package would be $Version — bump theme.toml first."
}

$dist = Join-Path $repo 'dist'
New-Item -ItemType Directory -Force -Path $dist | Out-Null
$out = Join-Path $dist "primary-$Version.typora-theme"
if (Test-Path $out) { Remove-Item $out -Force }

Add-Type -AssemblyName System.IO.Compression
$zip = [System.IO.Compression.ZipFile]::Open($out, [System.IO.Compression.ZipArchiveMode]::Create)
try {
  $root = Split-Path $themeDir -Parent
  Get-ChildItem $themeDir -Recurse -File | ForEach-Object {
    # entry names are what Typora unzips to: "primary/theme.toml", "primary/fonts/…"
    $entryName = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
    [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
      $zip, $_.FullName, $entryName, [System.IO.Compression.CompressionLevel]::Optimal)
  }
} finally {
  $zip.Dispose()
}

$size = [math]::Round((Get-Item $out).Length / 1MB, 1)
$count = ([System.IO.Compression.ZipFile]::OpenRead($out)).Entries.Count
Write-Host "packed -> $out ($size MiB, $count entries)"
