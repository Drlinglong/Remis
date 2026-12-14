using System;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;

// Original test content only; never load a community Mod in this harness.
public class FixtureItem { public string name; public string id; }
public static class Fixture
{
    public static FixtureItem Cached = new FixtureItem { name = "Visible item", id = "fixture.item" };
    [MethodImpl(MethodImplOptions.NoInlining)]
    public static string Button() { return "Open the fixture"; }
    [MethodImpl(MethodImplOptions.NoInlining)]
    public static string Other() { return "Open the fixture"; }
    [MethodImpl(MethodImplOptions.NoInlining)]
    public static string Read()
    {
        using (var stream = typeof(Fixture).Assembly.GetManifestResourceStream("fixture.json"))
        using (var reader = new StreamReader(stream, System.Text.Encoding.UTF8)) return reader.ReadToEnd();
    }
}

public static class FixtureCatalog
{
    private static string text;
    public static string Locale = "en";
    public static bool ShouldTranslate
    {
        [MethodImpl(MethodImplOptions.AggressiveInlining)]
        get { return Locale == "en" || Locale.StartsWith("en-", StringComparison.Ordinal)
            || Locale.StartsWith("en_", StringComparison.Ordinal); }
    }
    public static void Load(string folder)
    {
        using (var stream = typeof(FixtureCatalog).Assembly.GetManifestResourceStream("catalog.json"))
        using (var reader = new StreamReader(stream, System.Text.Encoding.UTF8))
            text = (string)Newtonsoft.Json.Linq.JObject.Parse(reader.ReadToEnd())["text"]["Visible item"];
    }
    [MethodImpl(MethodImplOptions.NoInlining)]
    public static string TranslateText(string input) { return ShouldTranslate ? text : input; }
    [MethodImpl(MethodImplOptions.NoInlining)]
    public static string Translate(string key, string result, string table)
    {
        if (!ShouldTranslate) return result;
        return TranslateText(result);
    }
    [MethodImpl(MethodImplOptions.NoInlining)]
    public static string TranslateFormatted(string key, string result, string table, object[] arguments)
    {
        if (!ShouldTranslate) return result;
        return TranslateText(result);
    }
    [MethodImpl(MethodImplOptions.NoInlining)]
    public static string GetText() { return TranslateText("Visible item"); }
}
