using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.CompilerServices;
using HarmonyLib;
using Newtonsoft.Json;
using Remis.ProbablyStolen.Managed;

// Minimal host lifecycle doubles, with real Harmony and real resource streams.
public interface IMod { void Init(ModManifest m); void OnEnable(); void OnDisable(); }
public class ModManifest { public string ID; public List<string> Prerequisites = new List<string>(); }
public class LoadedMod
{
    public ModManifest Manifest; public bool IsEnabled = true; public string FolderPath;
    public Dictionary<string, Dictionary<string, string>> Localization = new Dictionary<string, Dictionary<string, string>>();
}
public static class ModLoader { public static List<LoadedMod> Mods = new List<LoadedMod>(); }
public class Locale { public Identifier Identifier = new Identifier(); }
public class Identifier { public string Code = "zh"; }
public static class ModHelper { public static Locale Current = new Locale(); public static Locale GetCurrentLocale() { return Current; } }
public static class ModHook
{
    public static event Action<LoadedMod> OnModAssetsLoaded;
    public static event Action OnGameLoadedInit;
    public static void Fire(LoadedMod mod) { OnModAssetsLoaded?.Invoke(mod); OnGameLoadedInit?.Invoke(); }
}
public class ModLog
{
    public static int Errors;
    public ModLog(ModManifest m) { }
    public void Log(string s) { Console.WriteLine(s); }
    public void Warning(string s) { Console.WriteLine("WARNING " + s); }
    public void Error(string s) { Errors++; Console.WriteLine("ERROR " + s); }
}
public static class ManagedHarness
{
    private static int checks;
    private static int foreignCalls;
    public static void ForeignPrefix() { foreignCalls++; }
    static void Check(bool ok, string label) { if (!ok) throw new Exception(label); checks++; }
    [MethodImpl(MethodImplOptions.NoInlining)]
    static string Button() { return Fixture.Button(); }
    static void Locale(string code) { ModHelper.Current.Identifier.Code = code; FixtureCatalog.Locale = code; }
    static void Main(string[] args)
    {
        try { Run(args); }
        catch (Exception ex) { Console.WriteLine(ex.GetType().FullName); Console.WriteLine(ex.Message); Environment.ExitCode = 1; }
    }
    [MethodImpl(MethodImplOptions.NoInlining)]
    static void Run(string[] args)
    {
        string root = Path.GetFullPath(args[0]);
        string path = Path.Combine(root, "remis-bindings.json");
        string originalConfig = File.ReadAllText(path, System.Text.Encoding.UTF8);
        var binding = JsonConvert.DeserializeObject<BindingFile>(originalConfig);
        var before = Bindings.Hash(File.ReadAllBytes(Path.Combine(root, "Fixture.dll")));
        var source = new LoadedMod { FolderPath = root, Manifest = new ModManifest { ID = binding.source_mod_id } };
        var own = new LoadedMod { FolderPath = root, Manifest = new ModManifest { ID = "fixture.translation", Prerequisites = new List<string> { source.Manifest.ID } } };
        var foreign = new Harmony("fixture.foreign.owner");
        foreign.Patch(typeof(FixtureCatalog).GetMethod("TranslateText"), prefix: new HarmonyMethod(typeof(ManagedHarness), nameof(ForeignPrefix)));
        foreach (string code in new[] { "de", "ja", "ru", "fr", "es", "pl" })
            own.Localization[code] = binding.assemblies.SelectMany(a => a.entries).ToDictionary(e => e.id, e => code + " " + e.source);
        ModLoader.Mods.Add(source); ModLoader.Mods.Add(own);
        Locale("en");
        FixtureCatalog.Load(null);
        Check(FixtureCatalog.GetText() == "English item", "author catalog baseline");
        Locale("ja");
        Check(!FixtureCatalog.ShouldTranslate && FixtureCatalog.GetText() == "Visible item", "English-only gate rejects Japanese before companion");
        Check(Button() == "Open the fixture", "baseline IL");
        Check(Fixture.Cached.name == "Visible item", "pre-initialized cached fixture");
        var mod = new ManagedTranslationMod(); mod.Init(own.Manifest); mod.OnEnable(); ModHook.Fire(own);
        Check(ModLog.Errors == 0, "runtime install errors");
        Check(FixtureCatalog.GetText() == "ja Visible item", "Japanese lookup passes originally English-only gate");
        Check(!FixtureCatalog.ShouldTranslate, "original getter remains English-only outside bound call sites");
        bool changedGuardBlocked = false;
        try { ManagedTranslationMod.CatalogTranspile(new CodeInstruction[0], typeof(FixtureCatalog).GetMethod("TranslateText")).ToList(); }
        catch (InvalidDataException) { changedGuardBlocked = true; }
        Check(changedGuardBlocked, "missing bound guard call fails closed");
        foreach (string code in new[] { "de", "ja", "ru", "fr", "es", "pl" })
        {
            Locale(code);
            Check(FixtureCatalog.GetText() == code + " Visible item", code + " dialogue lookup");
            Check(FixtureCatalog.Translate("key", "Visible item", "table") == code + " Visible item", code + " table lookup");
            Check(FixtureCatalog.TranslateFormatted("key", "Visible item", "table", new object[0]) == code + " Visible item", code + " formatted lookup");
        }
        Locale("en");
        Check(FixtureCatalog.GetText() == "English item", "native English catalog preserved");
        Locale("en-US");
        Check(FixtureCatalog.GetText() == "English item", "native English regional locale preserved");
        Locale("ja");
        Check(Button() == "ja Open the fixture", "selected IL method");
        Check(Fixture.Other() == "Open the fixture", "same literal in other method untouched");
        Check(Fixture.Read().Contains("ja Visible item"), "resource stream rewrite");
        Check(Fixture.Read().Contains("\"id\":\"fixture.item\""), "JSON identifiers untouched");
        Check(Fixture.Cached.name == "ja Visible item", "cached fields");
        Check(Fixture.Cached.id == "fixture.item", "cached identifiers untouched");
        Locale("it");
        Check(FixtureCatalog.GetText() == "Visible item", "unsupported locale does not activate catalog");
        Check(Button() == "Open the fixture", "missing locale fallback");
        Check(!Fixture.Read().Contains("ja Visible item"), "missing resource locale fallback");
        Locale("zh");
        Check(FixtureCatalog.GetText() == "Visible item", "Chinese original fallback");
        own.Localization["it"] = new Dictionary<string, string>(); Locale("it");
        Check(FixtureCatalog.GetText() == "Visible item", "empty locale table does not activate catalog");
        ModHook.Fire(own);
        Check(Fixture.Cached.name == "Visible item", "cached locale refresh");
        Locale("ja"); ModHook.Fire(own);
        Check(FixtureCatalog.GetText() == "ja Visible item", "catalog restores selected locale");
        own.IsEnabled = false;
        Check(FixtureCatalog.GetText() == "Visible item", "disabled companion does not activate catalog");
        own.IsEnabled = true; source.IsEnabled = false;
        Check(FixtureCatalog.GetText() == "Visible item", "disabled source does not activate catalog");
        source.IsEnabled = true;
        Fixture.Cached.name = "Later owner value";
        mod.OnDisable();
        Check(FixtureCatalog.GetText() == "Visible item", "English-only condition restored after disable");
        int previousForeignCalls = foreignCalls;
        Locale("en");
        Check(FixtureCatalog.GetText() == "English item", "native English restored after disable");
        Check(foreignCalls > previousForeignCalls, "disable preserves another Harmony owner's patch");
        Locale("ja");
        Check(Fixture.Cached.name == "Later owner value", "disable preserves later changes");
        Check(Button() == "Open the fixture" && !Fixture.Read().Contains("ja Visible item"), "unpatch on disable");
        Fixture.Cached.name = "Visible item";
        mod.OnEnable(); ModHook.Fire(own); mod.OnDisable();
        Check(Fixture.Cached.name == "Visible item", "restore owned cached changes");
        binding.assemblies[0].sha256 = new string('0', 64);
        File.WriteAllText(path, JsonConvert.SerializeObject(binding), System.Text.Encoding.UTF8);
        int previousErrors = ModLog.Errors;
        mod.OnEnable(); ModHook.Fire(own);
        Check(ModLog.Errors > previousErrors && Button() == "Open the fixture", "changed DLL blocks installation");
        mod.OnDisable(); File.WriteAllText(path, originalConfig, System.Text.Encoding.UTF8);
        Check(Bindings.Hash(File.ReadAllBytes(Path.Combine(root, "Fixture.dll"))) == before, "source DLL never modified");
        foreign.Unpatch(typeof(FixtureCatalog).GetMethod("TranslateText"), HarmonyPatchType.All, foreign.Id);
        Console.WriteLine("PASS " + checks + " managed runtime checks; synthetic host, not in-game acceptance");
    }
}
