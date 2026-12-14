# Remis First Visit: fixed-Chinese lookup adapter

This authored example preserves the independent language adapter used with the Chinese-only
`remis.first_visit` demo, version `0.1.1-local`, module MVID
`ab3099d4-8e84-4340-a8a3-f060f9260fdd`. It patches only
`Remis.FirstVisit.RemisVisitMod.Text(string)` in memory. The original Chinese lookup,
gameplay, images, gift delivery and DLL remain unchanged. It returns the companion's
current-locale value, falling back for Chinese, absent/empty keys or disabled dependencies.

`LanguageMod.cs` is owned source, not extracted community code. `tests/Harness.cs` supplies
an owned synthetic source and lifecycle doubles with real Harmony; `REMIS_TESTING` changes
the source-module assertion only in the test executable. Never ship that test executable.

```powershell
./examples/probably-stolen/remis-first-visit-languages/build-and-test.ps1 `
  -GameRoot $GameRoot -Compiler $Compiler -OutputDirectory $FreshDiagnosticDirectory
```

The script builds the adapter against the user's game references and runs 19 synthetic checks.
It does not translate, package, install, modify originals, or publish. Game references and Harmony
are copied only into the diagnostic output; they are not distributable companion assets.
Build outside the game/Workshop folders. Do not replace the fixed MVID after an original update
without rechecking source behavior and the method signature.

The installable companion ID is `remis.translation.45252b86394aaedb6ab8d956`; the manifest must
depend on `remis.first_visit`, declare the adapter assembly and reflection-external/dynamic-code
capabilities, and include its own Remis-produced `Localization/<locale>.csv` values for the
same eight keys. The original demo and language pack are enabled together. Restart after install.

This is a reviewed dedicated adapter example, **not** a generic automatic export profile.
The generic native bridge cannot alter a hardcoded `Localization["zh"]` call. Building this DLL
does not make an arbitrary authored ZIP a registered Remis export: package provenance, runtime
hash, dependency and language coverage need development review and approved Agent installation.
Translations and private delivery receipts stay in managed local storage and are not bundled here.
For other Mods, follow the [patch-selection guide](../../../docs/zh/developer/probably-stolen-runtime-and-patch-selection.md).
