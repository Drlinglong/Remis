"""Generate bindings from the same static scanner used by the Agent API."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.core.services.probably_stolen_managed_scan import inspect_mod
from scripts.core.services.probably_stolen_preparation import build_bindings

root = Path(sys.argv[1])
(root / "manifest.xml").write_text('<Manifest><ID>fixture.original</ID><Assemblies><Assembly>Fixture.dll</Assembly></Assemblies></Manifest>', encoding="utf-8")
scan = inspect_mod(root)
assert not scan["diagnostics"], scan["diagnostics"]
assembly = scan["assemblies"][0]
assert not assembly["diagnostics"], assembly["diagnostics"]
selected = [e["id"] for e in assembly["entries"] if e["status"] == "recommended"
            or e["location"].get("method") == "Button" or e["location"].get("resource") == "catalog.json"]
roots = [{"assembly": assembly["file"], "field_token": r["field_token"]} for r in assembly["static_roots"] if r["field"] == "Cached"]
bindings = build_bindings(scan, selected, roots)
target = bindings["assemblies"][0]
for entry in target["entries"]:
    if entry["location"].get("resource") == "catalog.json":
        entry["expected"], entry["source"] = entry["source"], "Visible item"
methods = {m["name"]: m["token"] for m in assembly["methods"] if m["type"] == "FixtureCatalog"}
target["catalog_reload_token"] = methods["Load"]
target["catalog_locale_guard_token"] = methods["get_ShouldTranslate"]
for name, data in [("remis-bindings.json", bindings), ("scan.json", scan)]:
    (root / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"selected": len(selected), "static_roots": len(roots), "readers": len(assembly["resource_readers"])}))
