[CmdletBinding()]
param(
    [switch]$RecreateEnvironment
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$EnvironmentPath = Join-Path $ProjectRoot '.venv-verify'
$PythonPath = Join-Path $EnvironmentPath 'Scripts\python.exe'

function Invoke-Checked {
    param([string]$Label, [string]$Executable, [string[]]$Arguments)
    Write-Host "`n=== $Label ===" -ForegroundColor Cyan
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE"
    }
}

Set-Location $ProjectRoot
if ($RecreateEnvironment -and (Test-Path $EnvironmentPath)) {
    Remove-Item -LiteralPath $EnvironmentPath -Recurse -Force
}
if (-not (Test-Path $PythonPath)) {
    & py -3 -m venv $EnvironmentPath
    if ($LASTEXITCODE -ne 0) { throw 'Creating the isolated verification environment failed.' }
}

$PythonVersion = & $PythonPath -c "import sys; print('%s.%s.%s' % sys.version_info[:3])"
if ($LASTEXITCODE -ne 0) { throw 'Could not query the isolated Python version.' }
$VersionParts = $PythonVersion.Split('.') | ForEach-Object { [int]$_ }
if ($VersionParts[0] -lt 3 -or ($VersionParts[0] -eq 3 -and $VersionParts[1] -lt 11)) {
    throw "Python 3.11 or newer is required; found $PythonVersion"
}

# Deliberately install only into the isolated project venv; never mutate global Python.
Invoke-Checked 'Upgrade pip in isolated environment' $PythonPath @('-m','pip','install','--upgrade','pip')
Invoke-Checked 'Install package and test extras' $PythonPath @('-m','pip','install','-e','.[test]')
Invoke-Checked 'Dependency consistency' $PythonPath @('-m','pip','check')
Invoke-Checked 'Package manifest verification' $PythonPath @('tools/verify_package_manifest.py','--root',$ProjectRoot)
Invoke-Checked 'Python compile' $PythonPath @('-m','compileall','-q','fahmyar_core','tests','tools','verify_corpus.py')
Invoke-Checked 'Python test suite' $PythonPath @('-m','pytest','-q')
Invoke-Checked 'Operation contract registry' $PythonPath @('tools/extract_operation_contracts.py','--check')
Invoke-Checked '126-operation evidence matrix' $PythonPath @('tools/audit_operation_evidence_matrix.py','--check')
Invoke-Checked 'Version metadata consistency' $PythonPath @('tools/audit_version_metadata.py','--check')
Invoke-Checked 'Exact unit catalog audit' $PythonPath @('tools/audit_unit_catalog.py','--check')
Invoke-Checked 'Native Windows Job Object CPU and memory probes' $PythonPath @('tools/probe_windows_job_object_batch20.py')
Invoke-Checked 'Planner contract audit' $PythonPath @('tools/audit_planner.py','--out','reports/PLANNER_CONTRACT_AUDIT_v0.8.3-alpha.json')
Invoke-Checked 'API smoke' $PythonPath @('tools/api_smoke_0_8_3.py')
Invoke-Checked 'Web asset parity' $PythonPath @('tools/verify_web_asset_parity.py')

$Node = Get-Command node -ErrorAction SilentlyContinue
if ($null -ne $Node) {
    Invoke-Checked 'JavaScript application syntax' $Node.Source @('--check','web/app.js')
    Invoke-Checked 'JavaScript import helper syntax' $Node.Source @('--check','web/input_import.js')
    Invoke-Checked 'JavaScript input import tests' $Node.Source @('--test','tests/js/input_import.test.cjs')
} else {
    Write-Warning 'Node.js not installed: browser JavaScript tests are NOT_RUN.'
}

Write-Host "`nCLEAN WINDOWS VERIFICATION COMPLETED" -ForegroundColor Green
Write-Host "Environment: $EnvironmentPath"
Write-Host 'Note: this script does not perform deployment, account creation, payment, or external data transfer.'
