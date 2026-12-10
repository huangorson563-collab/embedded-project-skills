param(
    [Parameter(Mandatory)]
    [string]$ProjectRoot
)

$ErrorActionPreference = 'Stop'
$root = Get-Item -LiteralPath $ProjectRoot -Force
if (-not $root.PSIsContainer) { throw "Expected a directory: $ProjectRoot" }
$packageParents = @(
    (Join-Path $root.FullName '04_Software/01_Source_Code')
    (Join-Path $root.FullName '04_Software/00_Ref/00_SDK')
)

function Write-Children([string]$Directory, [string]$Prefix) {
    $children = @(Get-ChildItem -LiteralPath $Directory -Directory -Force | Sort-Object Name)
    for ($i = 0; $i -lt $children.Count; $i++) {
        $child = $children[$i]
        $last = $i -eq $children.Count - 1
        $branch = if ($last) { '└─' } else { '├─' }
        "$Prefix$branch$($child.Name)"
        if ($Directory -notin $packageParents -and -not ($child.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            $indent = if ($last) { '   ' } else { '│  ' }
            Write-Children $child.FullName ($Prefix + $indent)
        }
    }
}

"$($root.Name)/"
Write-Children $root.FullName ''
