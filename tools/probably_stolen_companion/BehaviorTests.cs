using System;
using System.Collections.Generic;
using Remis.ProbablyStolen;

// Synthetic public API doubles. The production DLL is separately compiled
// against the installed game and checked by its actual ModScanner.
public interface IMod { void Init(ModManifest m); void OnEnable(); void OnDisable(); }
public class ModManifest { public string ID; public List<string> Prerequisites = new List<string>(); }
public class LoadedMod
{
    public ModManifest Manifest;
    public bool IsEnabled = true;
    public Dictionary<string, Dictionary<string, string>> Localization = new Dictionary<string, Dictionary<string, string>>();
}
public static class ModLoader { public static List<LoadedMod> Mods = new List<LoadedMod>(); }
public class ModLog { public ModLog(ModManifest m) {} public void Log(string s) {} public void Warning(string s) {} }
public static class ModHook
{
    public static event Action<LoadedMod> OnModAssetsLoaded;
    public static event Action OnGameLoadedInit;
    public static void Assets(LoadedMod m) { OnModAssetsLoaded?.Invoke(m); }
    public static void Game() { OnGameLoadedInit?.Invoke(); }
}
internal static class BehaviorTests
{
    private static void Check(bool value, string message) { if (!value) throw new Exception(message); }
    private static LoadedMod Mod(string id, string value)
    {
        var m = new LoadedMod { Manifest = new ModManifest { ID = id } };
        m.Localization["zh"] = new Dictionary<string, string> { { "hello", value } };
        ModLoader.Mods.Add(m);
        return m;
    }
    private static TranslationMod Start(LoadedMod own)
    {
        own.Manifest.Prerequisites.Add("original");
        var plugin = new TranslationMod(); plugin.Init(own.Manifest); plugin.OnEnable(); return plugin;
    }
    private static void Order(bool originalFirst)
    {
        ModLoader.Mods.Clear();
        var original = Mod("original", "original text");
        var own = Mod("translation", "translated");
        own.Localization["zh"]["added"] = "additional";
        var plugin = Start(own);
        ModHook.Assets(originalFirst ? original : own);
        Check(original.Localization["zh"]["hello"] == "original text", "Wait for both assets");
        ModHook.Assets(originalFirst ? own : original);
        Check(original.Localization["zh"]["hello"] == "translated", "Apply independently of asset order");
        ModHook.Game();
        plugin.OnDisable();
        Check(original.Localization["zh"]["hello"] == "original text", "Restore prior value");
        Check(!original.Localization["zh"].ContainsKey("added"), "Remove inserted key");
        ModHook.Game();
        Check(original.Localization["zh"]["hello"] == "original text", "Disable unsubscribes");
    }
    private static void Conflicts()
    {
        ModLoader.Mods.Clear();
        var original = Mod("original", "original text");
        var first = Start(Mod("first", "one"));
        var second = Start(Mod("second", "two"));
        ModHook.Game();
        Check(original.Localization["zh"]["hello"] == "one", "Reject overlapping companion ownership");
        second.OnDisable();
        Check(original.Localization["zh"]["hello"] == "one", "Non-owner cannot restore");
        original.Localization["zh"]["hello"] = "later third-party change";
        first.OnDisable();
        Check(original.Localization["zh"]["hello"] == "later third-party change", "Preserve later unrelated change");
    }
    private static void MissingOrDisabled()
    {
        ModLoader.Mods.Clear();
        var plugin = Start(Mod("translation", "translated"));
        ModHook.Game();
        var original = Mod("original", "original text");
        original.IsEnabled = false;
        ModHook.Game();
        Check(original.Localization["zh"]["hello"] == "original text", "Ignore disabled dependency");
        plugin.OnDisable();
    }
    private static int Main()
    {
        Order(true); Order(false); Conflicts(); MissingOrDisabled();
        Console.WriteLine("PASS: both load orders, restore, unsubscribe, conflicts, later changes, missing/disabled source.");
        return 0;
    }
}
