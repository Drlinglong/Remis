using System;
using System.Collections.Generic;

namespace Remis.ProbablyStolen
{
    // Own code only. Uses the public native Mod objects; no Harmony patches,
    // reflection, file IO, network, saves or modifications to source assemblies.
    public sealed class TranslationMod : IMod
    {
        private sealed class Change
        {
            public Dictionary<string, string> Table;
            public string Key;
            public string Before;
            public string Applied;
            public bool Existed;
            public string Identity;
        }

        private static readonly Dictionary<string, string> Owners = new Dictionary<string, string>();
        private readonly List<Change> changes = new List<Change>();
        private readonly HashSet<string> ready = new HashSet<string>();
        private string ownId;
        private string sourceId;
        private bool enabled;
        private ModLog log;

        public void Init(ModManifest manifest)
        {
            ownId = manifest.ID;
            if (manifest.Prerequisites.Count != 1 || manifest.Prerequisites[0] == ownId)
                throw new InvalidOperationException("Translation companion requires exactly one different source Mod.");
            sourceId = manifest.Prerequisites[0];
            log = new ModLog(manifest);
        }

        public void OnEnable()
        {
            if (enabled) return;
            enabled = true;
            ModHook.OnModAssetsLoaded += AssetsLoaded;
            // Native loader loads locale tables before this game event.
            ModHook.OnGameLoadedInit += GameLoaded;
        }

        private void AssetsLoaded(LoadedMod mod)
        {
            ready.Add(mod.Manifest.ID);
            if (ready.Contains(ownId) && ready.Contains(sourceId)) Apply();
        }

        private void GameLoaded()
        {
            Apply();
        }

        private void Apply()
        {
            if (!enabled || changes.Count != 0) return;
            LoadedMod own = ModLoader.Mods.Find(m => m.Manifest.ID == ownId && m.IsEnabled);
            LoadedMod source = ModLoader.Mods.Find(m => m.Manifest.ID == sourceId && m.IsEnabled);
            if (own == null || source == null || own.Localization.Count == 0) return;
            foreach (var locale in own.Localization)
            {
                Dictionary<string, string> target;
                if (!source.Localization.TryGetValue(locale.Key, out target))
                {
                    target = new Dictionary<string, string>();
                    source.Localization.Add(locale.Key, target);
                }
                foreach (var entry in locale.Value)
                {
                    string identity = sourceId + "\n" + locale.Key.ToLowerInvariant() + "\n" + entry.Key;
                    if (Owners.ContainsKey(identity))
                    {
                        log.Warning("Another Remis translation owns " + locale.Key + ":" + entry.Key + "; entry skipped.");
                        continue;
                    }
                    string before;
                    bool existed = target.TryGetValue(entry.Key, out before);
                    changes.Add(new Change { Table = target, Key = entry.Key, Before = before,
                        Applied = entry.Value, Existed = existed, Identity = identity });
                    Owners.Add(identity, ownId);
                    target[entry.Key] = entry.Value;
                }
            }
            log.Log("Applied " + changes.Count + " native locale entries to enabled Mod " + sourceId + ".");
        }

        public void OnDisable()
        {
            enabled = false;
            ModHook.OnModAssetsLoaded -= AssetsLoaded;
            ModHook.OnGameLoadedInit -= GameLoaded;
            foreach (var change in changes)
            {
                string current;
                // Do not undo a later change owned by another Mod.
                if (change.Table.TryGetValue(change.Key, out current) && current == change.Applied)
                {
                    if (change.Existed) change.Table[change.Key] = change.Before;
                    else change.Table.Remove(change.Key);
                }
                Owners.Remove(change.Identity);
            }
            changes.Clear();
            ready.Clear();
        }
    }
}
