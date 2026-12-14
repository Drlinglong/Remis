param(
    [Parameter(Mandatory=$true)][string]$GameRoot,
    [Parameter(Mandatory=$true)][string]$Compiler
)
$ErrorActionPreference = 'Stop'
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$managed = Join-Path $GameRoot 'Probably Stolen_Data\Managed'
$destination = Join-Path $repo 'data\probably_stolen_companion'
New-Item -ItemType Directory -Path $destination -Force | Out-Null
$source = Join-Path $PSScriptRoot 'TranslationMod.cs'
$output = Join-Path $destination 'Remis.ProbablyStolen.Translation.dll'
$arguments = @('/noconfig', '/nostdlib+', '/target:library', '/langversion:9', '/deterministic+', '/optimize+', '/warnaserror+', "/out:$output")
$arguments += Get-ChildItem -LiteralPath $managed -Filter '*.dll' | ForEach-Object { '/reference:' + $_.FullName }
$arguments += $source
& $Compiler @arguments
if ($LASTEXITCODE -ne 0) { throw 'Companion compilation failed' }
$receipt = [ordered]@{
    schema_version = 1
    binary_sha256 = (Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash.ToLowerInvariant()
    source_sha256 = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    reference_assembly_sha256 = (Get-FileHash -LiteralPath (Join-Path $managed 'Assembly-CSharp.dll') -Algorithm SHA256).Hash.ToLowerInvariant()
    runtime_verified = $false
}
[IO.File]::WriteAllText((Join-Path $destination 'build.json'), ($receipt | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
$receipt | ConvertTo-Json
