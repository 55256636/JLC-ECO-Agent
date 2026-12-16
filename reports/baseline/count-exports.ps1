$sch = Get-Content -Raw 'reports/baseline/exports/schematic-netlist-jlceda.json' | ConvertFrom-Json -AsHashtable
$pcb = Get-Content -Raw 'reports/baseline/exports/pcb-netlist-jlceda.json' | ConvertFrom-Json -AsHashtable
function Get-BomRows([string]$Path) {
    $text = [System.IO.File]::ReadAllText((Resolve-Path $Path))
    $lines = @($text -split "`r?`n" | Where-Object { $_ -ne '' })
    $headers = @($lines[0] -split "`t")
    foreach ($line in $lines | Select-Object -Skip 1) {
        $cells = @($line -split "`t", $headers.Count)
        $row = [ordered]@{}
        for ($i=0; $i -lt $headers.Count; $i++) { $row[$headers[$i]] = if ($i -lt $cells.Count) { $cells[$i] } else { '' } }
        [pscustomobject]$row
    }
}
$nets = [System.Collections.Generic.SortedSet[string]]::new([System.StringComparer]::Ordinal)
$pinCount = 0
foreach ($component in $sch.components.Values) {
    foreach ($pin in $component.pinInfoMap.Values) {
        $pinCount++
        if ($pin.net) { [void]$nets.Add([string]$pin.net) }
    }
}
$schBom = @(Get-BomRows 'reports/baseline/exports/schematic-bom.csv')
$pcbBom = @(Get-BomRows 'reports/baseline/exports/pcb-bom.csv')
$summary = [ordered]@{
    source = '嘉立创EDA专业版 v4.1.128 bridge API exports, see raw invoke logs'
    schematic = [ordered]@{ components = $sch.components.Count; pins = $pinCount; connectedNets = $nets.Count; bomItems = $schBom.Count; bomQuantityTotal = (($schBom | ForEach-Object {[int]$_.Quantity} | Measure-Object -Sum).Sum) }
    pcb = [ordered]@{ components = $pcb.components.Count; connectedNets = @($pcb.components.Values | ForEach-Object {$_.pinInfoMap.Values | ForEach-Object {$_.net}} | Where-Object {$_} | Sort-Object -Unique).Count; bomItems = $pcbBom.Count; bomQuantityTotal = (($pcbBom | ForEach-Object {[int]$_.Quantity} | Measure-Object -Sum).Sum); layerEntries = @(Get-Content -Raw 'reports/baseline/exports/pcb-layers.json' | ConvertFrom-Json).Count }
}
$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath 'reports/baseline/exports/counts.json' -Encoding UTF8
$summary | ConvertTo-Json -Depth 8
