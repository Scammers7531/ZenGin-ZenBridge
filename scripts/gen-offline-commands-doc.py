#!/usr/bin/env python3
"""Generuje docs/COMMANDS_OFFLINE.md z katalogu poleceń (zenbridge-offline --catalog)."""
import json, subprocess, sys

exe = sys.argv[1] if len(sys.argv) > 1 else "build/src/offline/zenbridge-offline"
out = sys.argv[2] if len(sys.argv) > 2 else "docs/COMMANDS_OFFLINE.md"
cat = json.loads(subprocess.check_output([exe, "--catalog"]))
lines = ["# Polecenia backendu offline (generowane)", "",
         f"Plik generowany przez `scripts/gen-offline-commands-doc.py` z `zenbridge-offline --catalog`. Wersja API: {cat['api_version']}, protokół: {cat['protocol']}. Nie edytuj ręcznie.", "",
         "Oznaczenia: **E** = wymaga sesji edycji (`begin_edit`), **X** = eksperymentalne. Parametr z `*` jest wymagany.", ""]
for c in cat["commands"]:
    flags = ("E" if c.get("requires_edit_session") else "") + ("X" if c.get("experimental") else "")
    lines.append(f"## `{c['command'] if 'command' in c else c['name']}`" + (f" [{flags}]" if flags else ""))
    lines.append("")
    lines.append(c["description"])
    lines.append("")
    for p in c.get("params", []):
        lines.append(f"- `{p['name']}`{'*' if p.get('required') else ''} ({p['type']}): {p['description']}")
    lines.append("")
open(out, "w", encoding="utf-8").write("\n".join(lines))
print("zapisano", out, len(cat["commands"]), "poleceń")
