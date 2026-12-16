$ErrorActionPreference = 'Stop'
$root = (Resolve-Path 'data/baseline/STM32f103c8t6最小系统板').Path
$entryRel = 'STM32f103c8t6最小系统板.eprj3'
$allFiles = @(Get-ChildItem -LiteralPath $root -File -Recurse)
$relativePaths = [string[]]@($allFiles | ForEach-Object { $_.FullName.Substring($root.Length + 1).Replace('\\', '/') })
[Array]::Sort($relativePaths, [System.StringComparer]::Ordinal)
$byRelativePath = @{}
foreach ($file in $allFiles) { $byRelativePath[$file.FullName.Substring($root.Length + 1).Replace('\\', '/')] = $file }
$items = foreach ($relative in $relativePaths) {
    $file = $byRelativePath[$relative]
    $stream = [System.IO.File]::Open($file.FullName, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
    try { $hash = [Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData($stream)).ToLowerInvariant() }
    finally { $stream.Dispose() }
    [ordered]@{ path = $relative; bytes = $file.Length; sha256 = $hash }
}
$treeLines = @($items | ForEach-Object { "$($_.path)`t$($_.bytes)`t$($_.sha256)" })
$treeMaterial = ($treeLines -join "`n") + "`n"
$utf8 = [System.Text.UTF8Encoding]::new($false)
$treeSha = [Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData($utf8.GetBytes($treeMaterial))).ToLowerInvariant()
$entry = $items | Where-Object { $_.path -ceq $entryRel }
$manifest = [ordered]@{
    algorithm = 'SHA256'
    treeHashDefinition = 'SHA256(UTF-8 without BOM of ordinal-sorted relativePath<TAB>bytes<TAB>fileSha256 lines, each terminated by LF)'
    root = $root.Replace('\\', '/')
    entry = $entry
    fileCount = $items.Count
    treeSha256 = $treeSha
    files = $items
}
$manifest | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath 'reports/baseline/project-manifest.json' -Encoding UTF8
$datasheets = foreach ($name in @('STM32F103C8T6.pdf', 'GD32F103C8T6.pdf')) {
    $path = Join-Path 'data/datasheets' $name
    if (Test-Path -LiteralPath $path) {
        $file = Get-Item -LiteralPath $path
        [ordered]@{ path = (Resolve-Path $path).Path.Replace('\\', '/'); exists = $true; bytes = $file.Length; sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
    } else { [ordered]@{ path = (Join-Path (Get-Location) $path).Replace('\\', '/'); exists = $false; bytes = $null; sha256 = $null } }
}
$datasheets | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath 'reports/baseline/datasheet-availability.json' -Encoding UTF8
Get-Content -Raw 'reports/baseline/project-manifest.json' | ConvertFrom-Json | Select-Object root,entry,fileCount,treeSha256 | Format-List
