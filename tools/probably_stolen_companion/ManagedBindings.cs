using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace Remis.ProbablyStolen.Managed
{
    public sealed class Location
    {
        public string kind;
        public string resource;
        public string[] pointer;
        public int method_token;
        public int ordinal;
    }
    public sealed class Entry
    {
        public string id;
        public string source;
        public string expected;
        public Location location;
    }
    public sealed class Reader { public int method_token; }
    public sealed class Root { public int field_token; }
    public sealed class Resource { public string name; public string sha256; }
    public sealed class AssemblyBinding
    {
        public string file;
        public string name;
        public string sha256;
        public string mvid;
        public int catalog_reload_token;
        public int catalog_locale_guard_token;
        public List<Entry> entries;
        public List<Reader> resource_readers;
        public List<Root> static_roots;
        public List<Resource> resources;
        [JsonIgnore] public Assembly Loaded;
    }
    public sealed class BindingFile
    {
        public int schema_version;
        public string source_mod_id;
        public List<AssemblyBinding> assemblies;
    }

    internal static class Bindings
    {
        internal static string Hash(byte[] bytes)
        {
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }

        internal static BindingFile Load(string ownFolder, LoadedMod source)
        {
            var file = new FileInfo(Path.Combine(ownFolder, "remis-bindings.json"));
            if (!file.Exists || file.Length > 16 * 1024 * 1024) throw new InvalidDataException("Invalid binding file size");
            var config = JsonConvert.DeserializeObject<BindingFile>(File.ReadAllText(file.FullName, System.Text.Encoding.UTF8));
            if (config == null || config.schema_version != 1 || config.source_mod_id != source.Manifest.ID)
                throw new InvalidDataException("Wrong binding identity");
            foreach (var binding in config.assemblies)
            {
                if (Path.GetFileName(binding.file) != binding.file) throw new InvalidDataException("Invalid DLL path");
                string path = Path.GetFullPath(Path.Combine(source.FolderPath, binding.file));
                binding.Loaded = AppDomain.CurrentDomain.GetAssemblies().FirstOrDefault(a => !a.IsDynamic
                    && a.GetName().Name == binding.name && string.Equals(Path.GetFullPath(a.Location), path, StringComparison.OrdinalIgnoreCase));
                if (binding.Loaded == null || binding.Loaded.ManifestModule.ModuleVersionId.ToString() != binding.mvid
                    || Hash(File.ReadAllBytes(path)) != binding.sha256)
                    throw new InvalidDataException("Original Mod assembly changed or is not loaded: " + binding.file);
            }
            return config;
        }

        internal static Stream Rewrite(Stream original, AssemblyBinding binding, string name, Func<Entry, string> translate)
        {
            var resource = binding.resources.FirstOrDefault(r => r.name == name);
            var entries = binding.entries.Where(e => e.location.kind == "resource_json" && e.location.resource == name).ToList();
            if (original == null || resource == null || entries.Count == 0 || !original.CanSeek
                || original.Length > 8 * 1024 * 1024) return original;
            long before = original.Position;
            try
            {
                original.Position = 0;
                byte[] bytes;
                using (var copy = new MemoryStream()) { original.CopyTo(copy); bytes = copy.ToArray(); }
                if (Hash(bytes) != resource.sha256) throw new InvalidDataException("Resource hash mismatch");
                var document = JToken.Parse(System.Text.Encoding.UTF8.GetString(bytes).TrimStart('\uFEFF'));
                foreach (var entry in entries)
                {
                    JToken node = document;
                    foreach (string part in entry.location.pointer)
                        node = node is JArray ? node[int.Parse(part)] : node[part];
                    if (node == null || node.Type != JTokenType.String || (string)node != (entry.expected ?? entry.source))
                        throw new InvalidDataException("Resource source mismatch");
                    var value = translate(entry);
                    if (value != null)
                    {
                        if (entry.location.pointer.Length == 0) document = new JValue(value);
                        else node.Replace(new JValue(value));
                    }
                }
                var output = new MemoryStream(System.Text.Encoding.UTF8.GetBytes(document.ToString(Formatting.None)), false);
                original.Dispose();
                return output;
            }
            catch { original.Position = before; throw; }
        }
    }
}
