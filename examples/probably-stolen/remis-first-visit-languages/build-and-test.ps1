param(
    [Parameter(Mandatory=$true)][string]$GameRoot,
    [Parameter(Mandatory=$true)][string]$Compiler,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
$destination = [IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $destination) { throw 'Use a fresh build/diagnostic directory outside the game folders' }
New-Item -ItemType Directory -Path $destination | Out-Null
$managed = Join-Path $GameRoot 'Probably Stolen_Data/Managed'
$source = Join-Path $PSScriptRoot 'LanguageMod.cs'
$binary = Join-Path $destination 'Remis.FirstVisit.Languages.dll'
$references = Get-ChildItem -LiteralPath $managed -Filter '*.dll' | ForEach-Object { '/reference:' + $_.FullName }
& $Compiler /noconfig /nostdlib+ /target:library /langversion:9 /optimize+ /deterministic+ /warnaserror+ ('/out:' + $binary) @references $source
if ($LASTEXITCODE -ne 0) { throw 'Demo adapter build failed' }
$testReferences = @('/reference:System.dll', '/reference:System.Core.dll')
foreach ($name in @('0Harmony.dll', 'netstandard.dll')) {
    Copy-Item -LiteralPath (Join-Path $managed $name) -Destination (Join-Path $destination $name)
    $testReferences += '/reference:' + (Join-Path $destination $name)
}
$harness = Join-Path $destination 'Harness.exe'
& $Compiler /noconfig /target:exe /langversion:9 /define:REMIS_TESTING /optimize+ /deterministic+ /warnaserror+ ('/out:' + $harness) @testReferences $source (Join-Path $PSScriptRoot 'tests/Harness.cs')
if ($LASTEXITCODE -ne 0) { throw 'Demo adapter test compilation failed' }
& $harness
if ($LASTEXITCODE -ne 0) { throw 'Demo adapter runtime checks failed' }
$receipt = [ordered]@{
    source_sha256 = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    binary_sha256 = (Get-FileHash -LiteralPath $binary -Algorithm SHA256).Hash.ToLowerInvariant()
    runtime_verified_in_game = $false
    requires_original_mod = 'remis.first_visit'
    packaged = $false
    installed = $false
}
[IO.File]::WriteAllText((Join-Path $destination 'build.json'), ($receipt | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
