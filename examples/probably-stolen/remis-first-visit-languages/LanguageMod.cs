using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;

namespace Remis.FirstVisit.Languages
{
    public sealed class LanguageMod : IMod
    {
        public const string Id = "remis.translation.45252b86394aaedb6ab8d956";
        public const string SourceId = "remis.first_visit";
        private const string SourceMvid = "ab3099d4-8e84-4340-a8a3-f060f9260fdd";
        private static LanguageMod active;
        private bool enabled;
        private LoadedMod own;
        private LoadedMod source;
        private Harmony harmony;
        private MethodBase patched;
        private ModLog log;

        public void Init(ModManifest manifest) { log = new ModLog(manifest); }

        public void OnEnable()
        {
            if (enabled) return;
            enabled = true;
            ModHook.OnModAssetsLoaded += Assets;
            ModHook.OnGameLoadedInit += Refresh;
            Refresh();
        }

        private void Assets(LoadedMod mod)
        {
            if (mod.Manifest.ID == Id || mod.Manifest.ID == SourceId) Refresh();
        }

        private void Refresh()
        {
            if (!enabled || harmony != null) return;
            own = ModLoader.Mods.Find(m => m.Manifest.ID == Id && m.IsEnabled);
            source = ModLoader.Mods.Find(m => m.Manifest.ID == SourceId && m.IsEnabled);
            if (own == null || source == null || own.Localization.Count == 0 || source.Assembly == null) return;
            try
            {
                Guid expected = new Guid(SourceMvid);
#if REMIS_TESTING
                expected = typeof(Remis.FirstVisit.RemisVisitMod).Module.ModuleVersionId;
#endif
                if (source.Assembly.ManifestModule.ModuleVersionId != expected)
                    throw new InvalidOperationException("Original demo version changed; language adapter requires review.");
                var type = source.Assembly.GetType("Remis.FirstVisit.RemisVisitMod", true);
                var method = type.GetMethod("Text", BindingFlags.NonPublic | BindingFlags.Public | BindingFlags.Static,
                    null, new[] { typeof(string) }, null);
                if (method == null || method.ReturnType != typeof(string))
                    throw new InvalidOperationException("Original demo text entrypoint changed.");
                if (active != null && active != this)
                    throw new InvalidOperationException("Another demo language adapter is active.");
                harmony = new Harmony(Id);
                active = this;
                patched = method;
                harmony.Patch(method, prefix: new HarmonyMethod(typeof(LanguageMod), nameof(Prefix)));
                log.Log("Independent language adapter ready. Original demo DLL and Chinese table are unchanged.");
            }
            catch (Exception error)
            {
                Cleanup();
                log.Warning("Language adapter not applied: " + error.Message);
            }
        }

        public static bool Prefix(string key, ref string __result)
        {
            var mod = active;
            if (mod == null || !mod.enabled || mod.own == null || mod.source == null
                || !mod.own.IsEnabled || !mod.source.IsEnabled) return true;
            var locale = ModHelper.GetCurrentLocale();
            string code = locale == null ? "zh" : locale.Identifier.Code;
            if (string.IsNullOrEmpty(code) || code == "zh" || code == "zh-CN") return true;
            Dictionary<string, string> table;
            string text;
            if (!mod.own.Localization.TryGetValue(code, out table) || !table.TryGetValue(key, out text)
                || string.IsNullOrEmpty(text)) return true;
            __result = text;
            return false;
        }

        private void Cleanup()
        {
            if (harmony != null && patched != null) harmony.Unpatch(patched, HarmonyPatchType.All, Id);
            patched = null;
            harmony = null;
            if (active == this) active = null;
        }

        public void OnDisable()
        {
            enabled = false;
            ModHook.OnModAssetsLoaded -= Assets;
            ModHook.OnGameLoadedInit -= Refresh;
            Cleanup();
            own = null;
            source = null;
        }
    }
}
