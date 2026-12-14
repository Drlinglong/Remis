param(
    [Parameter(Mandatory=$true)][string]$GameRoot,
    [Parameter(Mandatory=$true)][string]$Compiler,
    [Parameter(Mandatory=$true)][string]$Python,
    [Parameter(Mandatory=$true)][string]$NewtonsoftPath,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\..'))
$destination = [IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $destination) { throw 'Use a fresh diagnostic directory' }
New-Item -ItemType Directory -Path $destination | Out-Null
$references = @('/reference:System.dll', '/reference:System.Core.dll')
$managed = Join-Path $GameRoot 'Probably Stolen_Data\Managed'
$references += '/reference:' + (Join-Path $managed 'netstandard.dll')
foreach ($name in @('0Harmony.dll', 'netstandard.dll')) {
    Copy-Item -LiteralPath (Join-Path $managed $name) -Destination (Join-Path $destination $name)
    $references += '/reference:' + (Join-Path $destination $name)
}
Copy-Item -LiteralPath $NewtonsoftPath -Destination (Join-Path $destination 'Newtonsoft.Json.dll')
$references += '/reference:' + (Join-Path $destination 'Newtonsoft.Json.dll')
$common = @('/noconfig', '/langversion:9', '/optimize+', '/deterministic+', '/warnaserror+') + $references
& $Compiler @common /target:library ('/out:' + (Join-Path $destination 'Fixture.dll')) ('/resource:' + (Join-Path $PSScriptRoot 'fixture.json') + ',fixture.json') ('/resource:' + (Join-Path $PSScriptRoot 'catalog.json') + ',catalog.json') (Join-Path $PSScriptRoot 'Fixture.cs')
if ($LASTEXITCODE -ne 0) { throw 'Fixture compilation failed' }
& $Python (Join-Path $PSScriptRoot 'prepare_fixture.py') $destination
if ($LASTEXITCODE -ne 0) { throw 'Static fixture inspection failed' }
$sources = @('ManagedTranslationMod.cs', 'ManagedBindings.cs', 'GraphPatches.cs') | ForEach-Object { Join-Path (Split-Path $PSScriptRoot) $_ }
& $Compiler @common /target:exe ('/out:' + (Join-Path $destination 'ManagedHarness.exe')) ('/reference:' + (Join-Path $destination 'Fixture.dll')) (Join-Path $PSScriptRoot 'ManagedHarness.cs') @sources
if ($LASTEXITCODE -ne 0) { throw 'Harness compilation failed' }
& (Join-Path $destination 'ManagedHarness.exe') $destination
if ($LASTEXITCODE -ne 0) { throw 'Managed runtime checks failed' }
