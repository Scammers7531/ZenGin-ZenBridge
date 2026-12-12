# Format zestawu zmian (`zenbridge-changeset-1`)

Zestaw zmian opisuje różnice między dwoma światami niezależnie od zapisu ZEN. Geometria świata, lightmapy i BSP nie wchodzą do zestawu. Stan: test syntetyczny (okrągły obieg, konflikty); nie sprawdzono na prawdziwych światach.

```json
{"format":"zenbridge-changeset-1","base":"a.zen","target":"b.zen","op_count":3,"counts":{},"ops":[...]}
```

Klucz obiektu: `typ|nazwa` (duplikaty `#n`; bez nazwy: `typ|@wizualizacja|pozycja`).

| op | pola |
|---|---|
| `add` | `key`, `type`, `name`, `position`, `rotation`, `visual`, `parent`, `properties`, `fields` |
| `remove` | `key`, `old` |
| `set` | `key`, `field`, `old`, `new` |
| `reparent` | `key`, `old`, `new` |
| `wp_add` / `wp_remove` / `wp_set` | `name`, `position`, `direction` |
| `edge_add` / `edge_remove` | `a`, `b` |

`changeset_apply`: `dry_run`, `on_conflict` (`skip`/`abort`), `only` (`indices`, `kinds`, `key_prefix`). Konflikt: niezgodna wartość `old`, istniejący klucz przy `add`, brak rodzica. Operacje są wykonywane atomowo i cofane jednym krokiem. Nowe obiekty podlegają ścisłej walidacji (np. macierze obrotu).
