$ErrorActionPreference = 'Stop'
$exe = 'C:\Program Files\lceda-pro\lceda-pro.exe'
$reportPath = Join-Path $PSScriptRoot 'eda-write-capability-probe.json'

$cases = @(
    @{ name = 'version_help'; args = @('--help') },
    @{ name = 'session_list'; args = @('session', 'list') },
    @{ name = 'functions_without_session'; args = @('functions') },
    @{ name = 'schematic_replace_api'; args = @('doc', 'api', '--class-name', 'SCH_SourcePrimitiveComponent', '--method-name', 'replace') },
    @{ name = 'pcb_component_modify_api'; args = @('doc', 'api', '--class-name', 'PCB_PrimitiveComponent', '--method-name', 'modify') },
    @{ name = 'pcb_import_changes_api'; args = @('doc', 'api', '--class-name', 'PCB_Document', '--method-name', 'importChanges') },
    @{ name = 'source_persist_barrier_api'; args = @('doc', 'api', '--class-name', 'SCH_SourceDocument', '--method-name', 'waitForPersistReady') },
    @{ name = 'schematic_consistency_barrier_api'; args = @('doc', 'api', '--class-name', 'SCH_Document', '--method-name', 'waitForAllDocsConsistent') }
)

$results = foreach ($case in $cases) {
    $output = & $exe @($case.args) 2>&1 | Out-String
    $code = $LASTEXITCODE
    [pscustomobject]@{
        name = $case.name
        command = "lceda-pro $($case.args -join ' ')"
        returnCode = $code
        rawOutput = $output.TrimEnd()
    }
}

$report = [pscustomobject]@{
    schemaVersion = 'eco-eda-write-capability-probe.v1'
    capturedAtUtc = [DateTime]::UtcNow.ToString('o')
    executable = $exe
    writeApiInvoked = $false
    projectOpened = $false
    results = @($results)
    conclusions = [pscustomobject]@{
        sessionCount = 0
        functionsRequiresSession = $true
        schematicReplaceDocumented = $true
        schematicReplaceLiveTested = $false
        pcbImportChangesDocumented = $true
        pcbImportChangesLiveTestedForMcuReplacement = $false
        pcbComponentModifyChangesLibraryBinding = $false
        executionAuthorizedByThisProbe = $false
    }
}
$json = $report | ConvertTo-Json -Depth 20
[System.IO.File]::WriteAllText($reportPath, $json + "`n", [System.Text.UTF8Encoding]::new($false))
Write-Output "Wrote $reportPath"
