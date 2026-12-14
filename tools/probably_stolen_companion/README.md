# Native translation companion

This is Remis-authored runtime code. Compile against a legally installed game;
never bundle the reference assemblies. The shipped DLL contains no translations,
source Mod code, embedded game localization, assets, reflection or Harmony patch.

```powershell
./build.ps1 -GameRoot '<installed Probably Stolen>' -Compiler '<Roslyn csc.exe>'
```

`build.json` records binary, source and installed reference hashes. The export
service checks the binary hash and binds it to each approval plan. Rebuild and
rescan when changing this source or the target native API.

For synthetic lifecycle tests, compile `TranslationMod.cs` together with
`BehaviorTests.cs` as an executable using the same compiler (without game
references), then run it. These doubles test lifecycle behavior, not the game.
Separately compile the library against the installed game's Managed assemblies
and run that game's `ModScanner.Scan` with its assembly-name allowlist. Do not
relax a scanner refusal or add undeclared capabilities to bypass it.

The current artifact was compiled against Build 26284217. Official scanning
returned no refusal, capabilities or hard flags. Actual gameplay is not verified.
The companion requires the original Mod enabled. Use one companion per source
Mod and target language; restart after changing enabled Mods. Hard-coded or
already-cached strings are outside native dictionary coverage.
