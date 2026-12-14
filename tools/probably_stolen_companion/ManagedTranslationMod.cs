using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;

namespace Remis.ProbablyStolen.Managed
{
    public sealed class ManagedTranslationMod : IMod
    {
        private static readonly Dictionary<string, ManagedTranslationMod> Active = new Dictionary<string, ManagedTranslationMod>();
        private static readonly Dictionary<MethodBase, ManagedTranslationMod> Owners = new Dictionary<MethodBase, ManagedTranslationMod>();
        private string ownId;
        private string sourceId;
        private bool enabled;
        private bool initialized;
        private LoadedMod own;
        private LoadedMod source;
        private BindingFile bindings;
        private Dictionary<string, Entry> entriesById;
        private string catalogLocale;
        private bool loadingCatalog;
        private Harmony harmony;
        private ModLog log;
        private readonly List<MethodBase> patched = new List<MethodBase>();
        private readonly GraphPatches graph = new GraphPatches();

        public void Init(ModManifest manifest)
        {
            if (manifest.Prerequisites.Count != 1) throw new InvalidDataException("One original Mod is required");
            ownId = manifest.ID; sourceId = manifest.Prerequisites[0]; log = new ModLog(manifest);
        }

        public void OnEnable()
        {
            if (enabled) return;
            enabled = true;
            ModHook.OnModAssetsLoaded += Assets;
            ModHook.OnGameLoadedInit += Refresh;
        }

        private void Assets(LoadedMod mod) { if (mod.Manifest.ID == ownId) Refresh(); }

        private void Refresh()
        {
            if (!enabled) return;
            try
            {
                own = ModLoader.Mods.Find(m => m.Manifest.ID == ownId && m.IsEnabled);
                source = ModLoader.Mods.Find(m => m.Manifest.ID == sourceId && m.IsEnabled);
                if (own == null || source == null) return;
                if (!initialized)
                {
                    bindings = Bindings.Load(own.FolderPath, source);
                    entriesById = bindings.assemblies.SelectMany(a => a.entries).GroupBy(e => e.id).ToDictionary(g => g.Key, g => g.First());
                    if (Active.Values.Any(m => m.sourceId == sourceId))
                        throw new InvalidOperationException("Another managed translation companion targets this Mod");
                    Active.Add(ownId, this);
                    harmony = new Harmony("remis.managed." + ownId);
                    Install();
                    initialized = true;
                    log.Log("Managed translation hooks installed; source DLLs unchanged. Cached text needs approved field roots.");
                }
                EnsureCatalog();
                graph.Apply(bindings, Translate, log);
            }
            catch (Exception ex)
            {
                Cleanup();
                log.Error("Managed translation blocked: " + ex.Message);
            }
        }

        private void Install()
        {
            foreach (var binding in bindings.assemblies)
            {
                var tokens = binding.resource_readers.Select(r => r.method_token)
                    .Concat(binding.entries.Where(e => e.location.kind == "il_string").Select(e => e.location.method_token)).Distinct();
                foreach (int token in tokens)
                {
                    var method = binding.Loaded.ManifestModule.ResolveMethod(token);
                    if (method.ContainsGenericParameters || (method.IsConstructor && method.IsStatic))
                    { log.Warning("Generic/static constructor hook skipped: " + method); continue; }
                    if (Owners.ContainsKey(method)) throw new InvalidOperationException("Method already owned by another companion");
                    Owners.Add(method, this); patched.Add(method);
                    harmony.Patch(method, transpiler: new HarmonyMethod(typeof(ManagedTranslationMod), nameof(Transpile)));
                }
                if (binding.catalog_locale_guard_token != 0) InstallCatalog(binding);
            }
        }

        private void InstallCatalog(AssemblyBinding binding)
        {
            var guard = binding.Loaded.ManifestModule.ResolveMethod(binding.catalog_locale_guard_token) as MethodInfo;
            if (guard == null || !guard.IsStatic || guard.Name != "get_ShouldTranslate"
                || guard.ReturnType != typeof(bool) || guard.GetParameters().Length != 0)
                throw new InvalidDataException("Author catalog locale guard signature changed");
            string[] names = { "TranslateText", "Translate", "TranslateFormatted" };
            Type[][] signatures = { new[] { typeof(string) },
                new[] { typeof(string), typeof(string), typeof(string) },
                new[] { typeof(string), typeof(string), typeof(string), typeof(object[]) } };
            for (int i = 0; i < names.Length; i++)
            {
                var method = guard.DeclaringType.GetMethod(names[i], BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic,
                    null, signatures[i], null);
                if (method == null || method.ReturnType != typeof(string))
                    throw new InvalidDataException("Author catalog lookup signature changed: " + names[i]);
                if (Owners.ContainsKey(method)) throw new InvalidOperationException("Catalog lookup already owned");
                Owners.Add(method, this); patched.Add(method);
                harmony.Patch(method, prefix: new HarmonyMethod(typeof(ManagedTranslationMod), nameof(CatalogPrefix)),
                    transpiler: new HarmonyMethod(typeof(ManagedTranslationMod), nameof(CatalogTranspile)));
            }
        }

        public static IEnumerable<CodeInstruction> CatalogTranspile(IEnumerable<CodeInstruction> instructions, MethodBase __originalMethod)
        {
            var mod = Owners[__originalMethod];
            var binding = mod.bindings.assemblies.First(a => a.Loaded == __originalMethod.Module.Assembly);
            int replaced = 0;
            foreach (var instruction in instructions)
            {
                yield return instruction;
                var called = instruction.operand as MethodInfo;
                if (instruction.opcode != OpCodes.Call || called == null || called.Module != __originalMethod.Module
                    || called.MetadataToken != binding.catalog_locale_guard_token) continue;
                // Preserve the author's result, extending only these bound callers. The getter can be JIT-inlined.
                yield return new CodeInstruction(OpCodes.Ldstr, mod.ownId);
                yield return new CodeInstruction(OpCodes.Call, typeof(ManagedTranslationMod).GetMethod(nameof(CatalogEnabled)));
                replaced++;
            }
            if (replaced != 1) throw new InvalidDataException("Author catalog lookup locale condition changed");
        }

        public static bool CatalogEnabled(bool original, string owner)
        {
            ManagedTranslationMod mod;
            if (!Active.TryGetValue(owner, out mod) || !mod.enabled || !mod.initialized
                || mod.own == null || mod.source == null || !mod.own.IsEnabled || !mod.source.IsEnabled) return original;
            string code = ModHelper.GetCurrentLocale()?.Identifier.Code ?? "en";
            Dictionary<string, string> table;
            return original || (mod.catalogLocale == code && mod.own.Localization.TryGetValue(code, out table) && table.Count > 0);
        }

        public static void CatalogPrefix(MethodBase __originalMethod)
        {
            ManagedTranslationMod mod;
            if (Owners.TryGetValue(__originalMethod, out mod))
            {
                try { mod.EnsureCatalog(); }
                catch (Exception ex) { mod.log.Warning("Catalog locale refresh failed: " + ex.Message); }
            }
        }

        private void EnsureCatalog()
        {
            string locale = ModHelper.GetCurrentLocale()?.Identifier.Code ?? "en";
            if (loadingCatalog || !initialized || catalogLocale == locale) return;
            loadingCatalog = true;
            try { ReloadCatalogs(); catalogLocale = locale; }
            finally { loadingCatalog = false; }
        }

        private void ReloadCatalogs()
        {
            if (bindings == null) return;
            foreach (var binding in bindings.assemblies.Where(a => a.catalog_reload_token != 0))
            {
                var method = binding.Loaded.ManifestModule.ResolveMethod(binding.catalog_reload_token) as MethodInfo;
                if (method == null || !method.IsStatic || method.Name != "Load" || method.ReturnType != typeof(void)
                    || method.GetParameters().Length != 1 || method.GetParameters()[0].ParameterType != typeof(string))
                    throw new InvalidDataException("Author catalog reload signature changed");
                method.Invoke(null, new object[] { null });
            }
        }

        private string Translate(Entry entry)
        {
            if (!enabled || own == null || source == null || !own.IsEnabled || !source.IsEnabled) return null;
            var locale = ModHelper.GetCurrentLocale();
            string code = locale == null ? "en" : locale.Identifier.Code;
            Dictionary<string, string> table;
            string value;
            return own.Localization.TryGetValue(code, out table) && table.TryGetValue(entry.id, out value) ? value : null;
        }

        public static string Literal(string original, string owner, string key)
        {
            ManagedTranslationMod mod;
            if (!Active.TryGetValue(owner, out mod)) return original;
            Entry entry;
            return mod.entriesById.TryGetValue(key, out entry) && entry.source == original ? mod.Translate(entry) ?? original : original;
        }

        public static Stream OpenResource(Assembly assembly, string name)
        {
            Stream result = assembly.GetManifestResourceStream(name);
            foreach (var mod in Active.Values)
            {
                var binding = mod.bindings.assemblies.FirstOrDefault(a => a.Loaded == assembly);
                if (binding == null) continue;
                try { return Bindings.Rewrite(result, binding, name, mod.Translate); }
                catch (Exception ex) { mod.log.Warning("Resource unchanged: " + ex.Message); }
            }
            return result;
        }

        public static IEnumerable<CodeInstruction> Transpile(IEnumerable<CodeInstruction> instructions, MethodBase __originalMethod)
        {
            var mod = Owners[__originalMethod];
            var binding = mod.bindings.assemblies.First(a => a.Loaded == __originalMethod.Module.Assembly);
            var entries = binding.entries.Where(e => e.location.kind == "il_string" && e.location.method_token == __originalMethod.MetadataToken).ToList();
            int ordinal = 0;
            foreach (var instruction in instructions)
            {
                var called = instruction.operand as MethodInfo;
                if ((instruction.opcode == OpCodes.Call || instruction.opcode == OpCodes.Callvirt)
                    && called != null && called.DeclaringType == typeof(Assembly) && called.Name == "GetManifestResourceStream"
                    && called.GetParameters().Length == 1 && called.GetParameters()[0].ParameterType == typeof(string))
                {
                    instruction.opcode = OpCodes.Call;
                    instruction.operand = typeof(ManagedTranslationMod).GetMethod(nameof(OpenResource));
                }
                yield return instruction;
                if (instruction.opcode == OpCodes.Ldstr)
                {
                    var entry = entries.FirstOrDefault(e => e.location.ordinal == ordinal++);
                    if (entry == null) continue;
                    if ((string)instruction.operand != entry.source) throw new InvalidDataException("IL literal changed before patch");
                    yield return new CodeInstruction(OpCodes.Ldstr, mod.ownId);
                    yield return new CodeInstruction(OpCodes.Ldstr, entry.id);
                    yield return new CodeInstruction(OpCodes.Call, typeof(ManagedTranslationMod).GetMethod(nameof(Literal)));
                }
            }
        }

        private void Cleanup()
        {
            // Remove only this companion's Harmony patches, never other owners.
            if (harmony != null) foreach (var method in patched)
            {
                try { harmony.Unpatch(method, HarmonyPatchType.All, harmony.Id); }
                catch (Exception ex) { log.Warning("Hook removal failed; restart required: " + ex.Message); }
            }
            foreach (var method in patched) Owners.Remove(method);
            patched.Clear(); Active.Remove(ownId); graph.Restore(log); initialized = false;
            // Rebuild the author's original dictionaries after removing our resource hooks.
            if (catalogLocale != null)
            {
                try { ReloadCatalogs(); }
                catch (Exception ex) { log.Warning("Catalog restore failed; restart required: " + ex.Message); }
            }
            catalogLocale = null;
        }

        public void OnDisable()
        {
            enabled = false;
            ModHook.OnModAssetsLoaded -= Assets;
            ModHook.OnGameLoadedInit -= Refresh;
            Cleanup();
        }
    }
}
