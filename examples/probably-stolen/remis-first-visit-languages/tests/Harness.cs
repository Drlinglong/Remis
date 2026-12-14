using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.CompilerServices;
using Remis.FirstVisit.Languages;

internal static class Harness
{
    private static int checks;
    private static void Check(bool value, string label)
    {
        if (!value) throw new Exception(label);
        checks++;
        Console.WriteLine("PASS " + label);
    }
    private static LanguageMod NewMod()
    {
        var mod = new LanguageMod(); mod.Init(new ModManifest { ID = LanguageMod.Id }); return mod;
    }
    private static void Main()
    {
        var original = new LoadedMod { Manifest = new ModManifest { ID = LanguageMod.SourceId }, Assembly = Assembly.GetExecutingAssembly() };
        var own = new LoadedMod { Manifest = new ModManifest { ID = LanguageMod.Id } };
        foreach (string code in new[] { "en", "de", "ja", "ru", "fr", "es", "pl" })
            own.Localization[code] = new Dictionary<string, string> { ["hello"] = code + " translated", ["empty"] = "" };
        var mod = NewMod(); mod.OnEnable();
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "zh original", "no source: original behavior");
        ModLoader.Mods.Add(original); ModHook.Fire(original);
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "zh original", "missing companion assets: original behavior");
        ModLoader.Mods.Add(own); ModHook.Fire(own); mod.OnEnable();
        foreach (string code in new[] { "en", "de", "ja", "ru", "fr", "es", "pl" })
        {
            ModHelper.Code = code;
            Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == code + " translated", "real Harmony interception: " + code);
        }
        Check(Remis.FirstVisit.RemisVisitMod.Text("missing") == "zh original", "missing key falls back");
        Check(Remis.FirstVisit.RemisVisitMod.Text("empty") == "zh original", "empty target falls back");
        ModHelper.Code = "zh";
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "zh original", "Chinese untouched");
        ModHelper.Code = "unknown";
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "zh original", "unsupported locale falls back");
        ModHelper.Code = "de"; original.IsEnabled = false;
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "zh original", "disabled original never translated");
        original.IsEnabled = true; own.IsEnabled = false;
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "zh original", "disabled companion never translated");
        own.IsEnabled = true; mod.OnDisable(); mod.OnDisable();
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "zh original", "disable removes the real Harmony hook");
        Check(ModHook.Subscribers == 0, "events removed on disable");
        ModLoader.Mods.Clear(); ModLoader.Mods.Add(own); ModLoader.Mods.Add(original);
        mod = NewMod(); mod.OnEnable();
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "de translated", "opposite asset order / already loaded");
        mod.OnDisable(); original.Assembly = typeof(string).Assembly;
        mod = NewMod(); mod.OnEnable();
        Check(Remis.FirstVisit.RemisVisitMod.Text("hello") == "zh original", "wrong source module rejected");
        mod.OnDisable();
        Console.WriteLine("Independent language checks passed: " + checks);
    }
}

namespace Remis.FirstVisit
{
    public static class RemisVisitMod
    {
        [MethodImpl(MethodImplOptions.NoInlining)]
        public static string Text(string key) { return "zh original"; }
    }
}
public interface IMod { void Init(ModManifest manifest); void OnEnable(); void OnDisable(); }
public class ModManifest { public string ID; }
public class ModLog { public ModLog(ModManifest manifest) { } public void Log(string text) { } public void Warning(string text) { Console.WriteLine(text); } }
public class LoadedMod
{
    public ModManifest Manifest;
    public bool IsEnabled = true;
    public Assembly Assembly;
    public Dictionary<string, Dictionary<string, string>> Localization = new Dictionary<string, Dictionary<string, string>>();
}
public static class ModLoader { public static List<LoadedMod> Mods = new List<LoadedMod>(); }
public static class ModHook
{
    public static event Action<LoadedMod> OnModAssetsLoaded;
    public static event Action OnGameLoadedInit;
    public static int Subscribers => (OnModAssetsLoaded?.GetInvocationList().Length ?? 0) + (OnGameLoadedInit?.GetInvocationList().Length ?? 0);
    public static void Fire(LoadedMod mod) { OnModAssetsLoaded?.Invoke(mod); OnGameLoadedInit?.Invoke(); }
}
public class Locale { public Identifier Identifier = new Identifier(); }
public class Identifier { public string Code; }
public static class ModHelper
{
    public static string Code = "en";
    public static Locale GetCurrentLocale() { return new Locale { Identifier = new Identifier { Code = Code } }; }
}
