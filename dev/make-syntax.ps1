# Generates the two TextMate themes used by [syntax] in theme.toml.
# Colours are resolved from Primary's own code palette (see primary.css, section
# 11) so the fence colours in Typora 2 match the Typora 1 build.
param(
  [string]$OutDir = "D:\Develop\gitrepository\primary-typora-theme-v2\primary\syntax"
)

function Convert-HslToHex {
  param([double]$h, [double]$s, [double]$l)
  $s = $s / 100.0; $l = $l / 100.0
  $c = (1 - [math]::Abs(2 * $l - 1)) * $s
  $hp = $h / 60.0
  $x = $c * (1 - [math]::Abs(($hp % 2) - 1))
  switch ($true) {
    ($hp -lt 1) { $r = $c; $g = $x; $b = 0; break }
    ($hp -lt 2) { $r = $x; $g = $c; $b = 0; break }
    ($hp -lt 3) { $r = 0; $g = $c; $b = $x; break }
    ($hp -lt 4) { $r = 0; $g = $x; $b = $c; break }
    ($hp -lt 5) { $r = $x; $g = 0; $b = $c; break }
    default { $r = $c; $g = 0; $b = $x }
  }
  $m = $l - $c / 2
  $to = { param($v) [int][math]::Round(($v + $m) * 255) }
  return ("#{0:x2}{1:x2}{2:x2}" -f (& $to $r), (& $to $g), (& $to $b))
}

$palettes = @{
  light = @{
    name   = "Primary Light"
    type   = "light"
    bg     = Convert-HslToHex 35 37 92
    fg     = Convert-HslToHex 35 28 40
    faint  = Convert-HslToHex 34 37 70
    muted  = Convert-HslToHex 35 28 40
    comment= Convert-HslToHex 34 29 60
    pink   = Convert-HslToHex 351 44 61
    purple = Convert-HslToHex 249 39 60
    cyan   = Convert-HslToHex 178 39 49
    yellow = Convert-HslToHex 42 89 46
    red    = Convert-HslToHex 0 58 53
    green  = Convert-HslToHex 146 37 49
    orange = Convert-HslToHex 30 66 52
    tag    = Convert-HslToHex 4 56 48
    ink    = Convert-HslToHex 31 45 24
  }
  dark = @{
    name   = "Primary Dark"
    type   = "dark"
    bg     = Convert-HslToHex 30 17 14
    fg     = Convert-HslToHex 35 27 55
    faint  = Convert-HslToHex 33 27 33
    muted  = Convert-HslToHex 35 27 55
    comment= Convert-HslToHex 34 24 46
    pink   = Convert-HslToHex 351 55 72
    purple = Convert-HslToHex 242 52 69
    cyan   = Convert-HslToHex 191 54 62
    yellow = Convert-HslToHex 43 69 63
    red    = Convert-HslToHex 4 88 61
    green  = Convert-HslToHex 152 51 54
    orange = Convert-HslToHex 26 85 58
    tag    = Convert-HslToHex 4 91 67
    ink    = Convert-HslToHex 32 48 85
  }
}

# scope group -> palette key; mirrors the .cm-* mapping of the Typora 1 sheet
$groups = [ordered]@{
  comment   = @('comment', 'comment.line', 'comment.block', 'punctuation.definition.comment', 'string.comment')
  pink      = @('keyword', 'keyword.control', 'keyword.other', 'storage', 'storage.type', 'storage.modifier', 'keyword.operator.new')
  purple    = @('constant.numeric', 'constant.language', 'constant.character', 'constant.other', 'support.constant', 'variable.language', 'variable.language.this')
  green     = @('string', 'string.quoted', 'string.quoted.single', 'string.quoted.double', 'string.template', 'markup.inline.raw')
  orange    = @('string.regexp', 'constant.character.escape', 'string.quoted.other')
  yellow    = @('entity.name.function', 'support.function', 'entity.name.function.member', 'meta.function-call', 'support.type.property-name.json', 'entity.other.attribute-name.class')
  cyan      = @('variable.other.property', 'support.type', 'support.class', 'entity.name.type', 'entity.name.class', 'variable.other.object', 'meta.object-literal.key')
  tag       = @('entity.name.tag', 'entity.name.tag.html', 'punctuation.definition.tag')
  red       = @('keyword.operator', 'keyword.operator.assignment', 'keyword.operator.arithmetic', 'keyword.operator.comparison', 'punctuation.separator', 'punctuation.term semi')
  muted     = @('variable', 'variable.other', 'variable.parameter', 'meta.definition.variable', 'entity.name')
  faint     = @('meta', 'meta.preprocessor', 'meta.tag', 'punctuation.definition', 'punctuation.bracket', 'punctuation.section')
  ink       = @('markup.heading', 'entity.name.section', 'markup.bold')
}

function New-Theme {
  param($Pal)
  $tokenColors = @()
  foreach ($key in $groups.Keys) {
    $color = $Pal[$key]
    $settings = @{ foreground = $color }
    if ($key -eq 'comment') { $settings.fontStyle = 'italic' }
    if ($key -eq 'ink') { $settings.fontStyle = 'bold' }
    $tokenColors += [ordered]@{ name = $key; scope = $groups[$key]; settings = $settings }
  }
  $tokenColors += [ordered]@{ name = 'invalid'; scope = @('invalid', 'invalid.illegal'); settings = @{ foreground = $Pal.red } }
  $tokenColors += [ordered]@{ name = 'markup.italic'; scope = @('markup.italic', 'markup.italic.markdown'); settings = @{ fontStyle = 'italic'; foreground = $Pal.cyan } }
  $tokenColors += [ordered]@{ name = 'markup.strikethrough'; scope = @('markup.strikethrough'); settings = @{ foreground = $Pal.comment } }
  return [ordered]@{
    name        = $Pal.name
    type        = $Pal.type
    colors      = [ordered]@{ 'editor.background' = $Pal.bg; 'editor.foreground' = $Pal.fg }
    tokenColors = $tokenColors
  }
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
foreach ($k in @('light', 'dark')) {
  $theme = New-Theme $palettes[$k]
  $json = $theme | ConvertTo-Json -Depth 8
  $path = Join-Path $OutDir ("primary-{0}.json" -f $k)
  Set-Content -Path $path -Value $json -Encoding UTF8
  "wrote $path ($($json.Length) bytes)"
}
