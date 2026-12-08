<#
    Installs primary/ into Typora 2's Themes folder, launches Typora on the demo
    document with a DevTools port, probes the live renderer (dev/probe-theme.mjs),
    maximises the window for a screenshot, then puts everything back.

    Usage:  pwsh -File dev/try-in-typora.ps1 [-Keep] [-WaitSeconds 14]
      -Keep   leave the theme installed and selected, and Typora running
#>
param(
  [switch]$Keep,
  [int]$WaitSeconds = 14,
  [int]$Port = 9333,
  [ValidateSet('light', 'dark', 'auto')][string]$Mode = 'light',
  [ValidateSet('plain', 'dots', 'grid')][string]$Variant = 'plain',
  [int]$PageDown = 0,
  [string]$Shot = ''
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing

$themeName = 'primary'
# The id Typora 2 writes into settings.toml for a theme folder is not the folder
# name: it is `user.local/<folder>`. Selecting `primary` selects nothing.
$themeId   = "user.local/$themeName"
$repo      = Split-Path $PSScriptRoot -Parent
$srcDir    = Join-Path $repo 'primary'
$demo      = Join-Path $repo 'docs\demo.md'
$probe     = Join-Path $repo 'dev\probe-theme.mjs'
$themesDir = Join-Path $env:USERPROFILE '.config\Typora\Themes'
$settings  = Join-Path $env:USERPROFILE '.config\Typora\settings.toml'
$backup    = "$settings.bak-$(Get-Date -f yyyyMMdd-HHmmss)"
$exe       = 'D:\Program Files\TyporaV2\Typora.exe'
$node      = 'C:\Users\Lenovo\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'

# ── window helpers ─────────────────────────────────────────────────────────
if (-not ('TyporaWindow' -as [type])) {
  Add-Type -Namespace '' -Name 'TyporaWindow' -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int cmd);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool GetWindowRect(System.IntPtr h, out RECT r);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool IsWindowVisible(System.IntPtr h);
// PW_RENDERFULLCONTENT (2) captures a DWM-composited WebView2 window even when another window covers it
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool PrintWindow(System.IntPtr h, System.IntPtr hdc, uint flags);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, System.UIntPtr extra);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern void mouse_event(uint flags, int dx, int dy, int data, System.UIntPtr extra);
[System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
'@
}

New-Item -ItemType Directory -Force -Path $themesDir | Out-Null
Copy-Item $settings $backup
Copy-Item $srcDir (Join-Path $themesDir $themeName) -Recurse -Force
Write-Host "installed  -> $(Join-Path $themesDir $themeName)"

$original = Get-Content $settings -Raw
$patched = $original -replace '(?m)^theme = ".*"\r?$', "theme = `"$themeId`"" `
                     -replace '(?m)^darkTheme = ".*"\r?$', "darkTheme = `"$themeId`"" `
                     -replace '(?m)^mode = ".*"\r?$', "mode = `"$Mode`""
# The paper variant lives inside [appearance.themeVariants."<id>"]; the same key
# name also appears under [export.profiles.options], so anchor on the header.
$variantHeader = [regex]::Escape("[appearance.themeVariants.`"$themeId`"]")
$patched = [regex]::Replace($patched,
  "(?ms)(^$variantHeader\r?\n(?:(?!^\[).*\r?\n)*?)^paper = `"[^`"]*`"\r?$",
  "`$1paper = `"$Variant`"")
Set-Content -Path $settings -Value $patched -NoNewline -Encoding UTF8
Write-Host "selected   -> theme = $themeId, mode = $Mode, paper = $Variant"

$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=$Port"
$proc = Start-Process -FilePath $exe -ArgumentList @($demo) -PassThru
Write-Host "launched   -> pid $($proc.Id), devtools on $Port; waiting ${WaitSeconds}s"
Start-Sleep -Seconds $WaitSeconds

# ── probe the live renderer ────────────────────────────────────────────────
Write-Host "`n=== renderer probe ==="
try {
  & $node $probe $Port
} catch {
  Write-Warning "probe failed: $($_.Exception.Message)"
}

# ── screenshot of the Typora window only ───────────────────────────────────
try {
  $win = 0
  try { $win = (Get-Process -Id $proc.Id -ErrorAction Stop).MainWindowHandle } catch { }
  if (-not $win) {
    $win = (Get-Process Typora -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } |
            Sort-Object StartTime -Descending | Select-Object -First 1).MainWindowHandle
  }
  if ($win -ne 0) {
    # Windows refuses SetForegroundWindow to a background process, so tap Alt
    # first (the documented way around the foreground lock) and retry.
    for ($i = 0; $i -lt 6 -and [TyporaWindow]::GetForegroundWindow() -ne $win; $i++) {
      [void][TyporaWindow]::ShowWindow($win, 6)         # SW_MINIMIZE
      Start-Sleep -Milliseconds 250
      [void][TyporaWindow]::ShowWindow($win, 3)         # SW_MAXIMIZE
      [TyporaWindow]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero)
      [TyporaWindow]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
      [void][TyporaWindow]::SetForegroundWindow($win)
      Start-Sleep -Milliseconds 500
    }
    $fg = [TyporaWindow]::GetForegroundWindow()
    Write-Host "foreground -> $fg (target $win, match: $($fg -eq $win))"
    Start-Sleep -Seconds 2
    # jump to the top of the document so the screenshot starts with the title
    $r2 = New-Object TyporaWindow+RECT
    [void][TyporaWindow]::GetWindowRect($win, [ref]$r2)
    $ws = New-Object -ComObject WScript.Shell
    [void]$ws.AppActivate($proc.Id)
    Start-Sleep -Milliseconds 400
    $ws.SendKeys('^{HOME}')
    Start-Sleep -Milliseconds 1200
    # The caret may not be in the document yet, so scroll with the wheel over
    # the page instead of sending page-down keys to whatever has focus.
    [void][TyporaWindow]::SetCursorPos(($r2.Left + [int]($r2.Right - $r2.Left) * 0.55), ($r2.Top + [int]($r2.Bottom - $r2.Top) * 0.6))
    for ($i = 0; $i -lt ($PageDown * 4); $i++) {
      [TyporaWindow]::mouse_event(0x0800, 0, 0, -120, [UIntPtr]::Zero)   # MOUSEEVENTF_WHEEL
      Start-Sleep -Milliseconds 60
    }
    Start-Sleep -Milliseconds 900
    $r = New-Object TyporaWindow+RECT
    [void][TyporaWindow]::GetWindowRect($win, [ref]$r)
    $w = $r.Right - $r.Left; $h = $r.Bottom - $r.Top
    $bmp = New-Object System.Drawing.Bitmap $w, $h
    $gfx = [System.Drawing.Graphics]::FromImage($bmp)
    $hdc = $gfx.GetHdc()
    $ok = [TyporaWindow]::PrintWindow($win, $hdc, 2)
    $gfx.ReleaseHdc($hdc)
    $suffix = if ($PageDown -gt 0) { "-p$PageDown" } else { '' }
    if (-not $ok) {
      # A screen copy is not a clean capture: it takes whatever is in front of
      # the window, including the taskbar and any other app. Say so in the file
      # name, so it can never be mistaken for one. The README images do not
      # come from here — dev/make-screenshots.py renders them from an export.
      Write-Warning 'PrintWindow failed — this will be a SCREEN COPY and may show other windows'
      $suffix = "$suffix-screencopy"
      $gfx.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size $w, $h))
    }
    if (-not $Shot) {
      $Shot = "docs\verify-typora2-$Mode-$Variant$suffix.png"
    }
    $shot = if ([System.IO.Path]::IsPathRooted($Shot)) { $Shot } else { Join-Path $repo $Shot }
    $bmp.Save($shot, [System.Drawing.Imaging.ImageFormat]::Png)
    $gfx.Dispose(); $bmp.Dispose()
    Write-Host "`nscreenshot -> $shot (${w}x${h})"
  } else {
    Write-Warning 'no Typora window handle found'
  }
} catch {
  Write-Warning "screenshot failed: $($_.Exception.Message)"
}

if (-not $Keep) {
  Get-Process Typora -ErrorAction SilentlyContinue | Stop-Process -Force
  Copy-Item $backup $settings -Force
  Remove-Item (Join-Path $themesDir $themeName) -Recurse -Force
  Write-Host 'restored   -> settings.toml and Themes folder are back to how they were'
} else {
  Write-Host 'kept       -> theme stays installed, selected and running'
}








