using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;

namespace Remis.ProbablyStolen.Managed
{
    internal sealed class GraphPatches
    {
        private sealed class ReferenceComparer : IEqualityComparer<object>
        {
            public new bool Equals(object a, object b) { return ReferenceEquals(a, b); }
            public int GetHashCode(object value) { return RuntimeHelpers.GetHashCode(value); }
        }
        private readonly List<Action> undo = new List<Action>();

        internal void Restore(ModLog log)
        {
            for (int i = undo.Count - 1; i >= 0; i--)
            {
                try { undo[i](); }
                catch (Exception ex) { log.Warning("Cached field restore failed; restart required: " + ex.Message); }
            }
            undo.Clear();
        }

        internal void Apply(BindingFile config, Func<Entry, string> translate, ModLog log)
        {
            Restore(log);
            var seen = new HashSet<object>(new ReferenceComparer());
            foreach (var binding in config.assemblies)
            {
                var entries = binding.entries.Where(e => e.location.kind == "resource_json").ToList();
                foreach (var root in binding.static_roots)
                {
                    var field = binding.Loaded.ManifestModule.ResolveField(root.field_token);
                    if (!field.IsStatic || field.IsLiteral) throw new InvalidOperationException("Invalid approved field root");
                    Walk(field.GetValue(null), field.Name, config, entries, translate, seen, 0);
                }
            }
            log.Log("Applied " + undo.Count + " cached text fields from reviewed static roots; restart after locale changes.");
        }

        private string Replacement(string value, string field, List<Entry> entries, Func<Entry, string> translate)
        {
            string normalized = field.StartsWith("<") && field.Contains(">") ? field.Substring(1, field.IndexOf('>') - 1) : field;
            var matches = entries.Where(e => e.source == value && e.location.pointer.Length > 0
                && string.Equals(e.location.pointer.Last(), normalized, StringComparison.OrdinalIgnoreCase)).ToList();
            var values = matches.Select(translate).Where(v => v != null).Distinct().ToList();
            return values.Count == 1 ? values[0] : null;
        }

        private void Set(Func<string> read, Action<string> write, string field, List<Entry> entries, Func<Entry, string> translate)
        {
            string before = read();
            string after = Replacement(before, field, entries, translate);
            if (after == null || before == after) return;
            write(after);
            undo.Add(() => { if (read() == after) write(before); });
        }

        private void Walk(object value, string field, BindingFile config, List<Entry> entries,
                          Func<Entry, string> translate, HashSet<object> seen, int depth)
        {
            if (value == null || value is string || depth > 16 || !seen.Add(value)) return;
            if (seen.Count > 20000) throw new InvalidOperationException("Cached graph traversal limit reached");
            Type type = value.GetType();
            if (type.IsPrimitive || type.IsEnum || value is Delegate || type.IsValueType) return;
            bool collection = type.IsArray || type.Namespace == "System.Collections.Generic";
            if (collection && value is IDictionary dictionary)
            {
                var keys = new List<object>(); foreach (object key in dictionary.Keys) keys.Add(key);
                foreach (object key in keys)
                {
                    object current = dictionary[key];
                    if (current is string && key is string name)
                        Set(() => (string)dictionary[key], v => dictionary[key] = v, name, entries, translate);
                    else Walk(current, field, config, entries, translate, seen, depth + 1);
                }
                return;
            }
            if (collection && value is IList list)
            {
                for (int i = 0; i < list.Count; i++)
                {
                    int index = i;
                    if (list[i] is string)
                        Set(() => (string)list[index], v => list[index] = v, field, entries, translate);
                    else Walk(list[i], field, config, entries, translate, seen, depth + 1);
                }
                return;
            }
            if (!config.assemblies.Any(a => a.Loaded == type.Assembly)) return;
            foreach (var member in type.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic))
            {
                if (member.FieldType == typeof(string) && !member.IsInitOnly)
                    Set(() => (string)member.GetValue(value), v => member.SetValue(value, v), member.Name, entries, translate);
                else Walk(member.GetValue(value), member.Name, config, entries, translate, seen, depth + 1);
            }
        }
    }
}
