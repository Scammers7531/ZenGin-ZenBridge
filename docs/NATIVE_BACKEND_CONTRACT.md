# Kontrakt integracyjny backendów ZenBridge (szkic 1.0)

> **Dokument historyczny.** Opisuje wcześniejszy etap projektu i nie jest aktualną instrukcją. Aktualny stan: [README](../README.md), [PROJECT_STATUS.md](PROJECT_STATUS.md), [APP.md](APP.md).

[English version](NATIVE_BACKEND_CONTRACT.en.md)

Stan na 2026-12-11. Dokument opisuje, co musi spełnić każdy backend (offline, w przyszłości natywny), aby agent AI korzystał z jednego interfejsu. **Nie opisuje implementacji ZenGin i nie zawiera atrap.** Polecenia zarezerwowane dla backendu natywnego nie są zaimplementowane w offline.

## Zasady

- Żądanie: `{"command": "...", "params": {...}}`, odpowiedź: `{"ok": true, "result": ...}` albo `{"ok": false, "error": {"code", "message", "details"}}`.
- `backend_info` zwraca `backend`, `contract_version`, mapę `features` (nazwy zaimplementowanych poleceń), listę `reserved_native_commands` i `experimental_commands`. Agent ma na tej podstawie wykrywać możliwości, a nie zgadywać.
- `capabilities` zwraca pełny wykaz poleceń z parametrami, flagami `requires_edit_session` i `experimental`.
- Identyfikatory: VOb `vob:N` (stabilny w sesji, nie używany ponownie), waypoint `wp:<nazwa>`, materiał `mat:<indeks>`. Backend natywny **musi** zachować te formaty (lub przetłumaczyć je w swojej warstwie).
- Edycja tylko w sesji edycji (`begin_edit` … `commit_edit`/`rollback_edit`), z `undo`/`redo` i raportem zmian. Operacje masowe są atomowe.
- Polecenia eksperymentalne (zapis, eksport) wymagają jawnego `enabled=true` lub zapisują wyłącznie do nowych plików.
- Brak funkcji w backendzie: błąd `unsupported_by_backend` (polecenie zarezerwowane) albo `unknown_command`. Nigdy udawany sukces.

## Zarezerwowane polecenia natywne (nie zaimplementowane)

| Polecenie | Zamiar |
|---|---|
| `camera_get`, `camera_set` | pozycja i orientacja kamery podglądu 3D |
| `screenshot` | zrzut ekranu podglądu (plik) |
| `pick_object` | obiekt pod punktem ekranu lub promieniem z kamery |
| `select_in_view` | zaznaczenie obiektów widocznych w kadrze |
| `live_world_attach` | podłączenie do działającego świata ZenGin |
| `render_info` | informacje o stanie renderowania |

Zasady rozszerzania: nowe polecenia dodaje się w `command_api.cc` z opisem parametrów; przed implementacją natywną należy zdecydować z właścicielem projektu (zob. AGENTS.md — architektura hybrydowa nie jest przesądzona). Wspólne polecenia (`find_vobs`, `get_object`, `set_property`, `raycast` itd.) powinny zwracać ten sam kształt wyniku w obu backendach; różnice (np. dokładność `raycast` względem kolizji silnika) trzeba zaznaczać w `backend_info.notes`.

## Status

Szkic: **test statyczny** (polecenie `backend_info` i błąd `unsupported_by_backend` mają testy jednostkowe). Zgodność z faktycznym backendem natywnym nie była sprawdzana, bo ten nie istnieje w tej gałęzi.
