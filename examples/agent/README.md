# Przykłady dla agentów AI

**Do pracy z programem ZenBridge (`zenbridge.cmd stdio`, to jest zalecany interfejs) służy `zenbridge_app_client.py`**: klasa `ZenBridge` uruchamia jeden proces na całą sesję, `call("polecenie", parametr=...)` zwraca wynik albo zgłasza `ZenBridgeError` z kodem. Uruchomienie bez zmian pliku: `python zenbridge_app_client.py worlds/OLDWORLD.ZEN`. Polecenia i parametry: `describe` ([AGENT_GUIDE.md](../../docs/AGENT_GUIDE.md)).

Pozostałe pliki (`zb_client.py`, `01`–`04`) rozmawiają bezpośrednio z silnikiem offline (`zenbridge-offline`, inny protokół z sesjami i `begin_edit`) i służą do pracy bez programu.

## Silnik offline (zenbridge-offline)

Klient `zb_client.py` (tylko biblioteka standardowa Pythona) rozmawia z `zenbridge-offline` przez JSON Lines. Przykłady:

| Plik | Co pokazuje |
|---|---|
| `01_inspect.py` | odczyt: podsumowanie, walidacja, WayNet, wyszukiwanie VObów |
| `02_edit_batch.py` | edycja: dry-run, wsad atomowy, błędne wartości, undo/redo, zatwierdzenie |
| `03_waynet_and_lights.py` | WayNet (analiza, ścieżka) i presety świateł |
| `04_safe_save.py` | zapis eksperymentalny z kopią zapasową i weryfikacją, porównanie światów |

Uruchomienie: `python3 01_inspect.py --exe /ścieżka/zenbridge-offline --world /ścieżka/NEWWORLD.ZEN`. Przykłady 1–3 nie zmieniają plików; przykład 4 zapisuje tylko nowy plik wskazany w `--out`.
Zalecany wzorzec dla agentów: otwórz świat → `begin_edit` → `batch` z `dry_run` → `batch` z `atomic` → sprawdź `changes` → `commit_edit` albo `rollback_edit` → (opcjonalnie) `save_experimental`. Błędy mają kody (`unknown_property`, `invalid_params`, ...), a nie awarie.
Skrypty Daedalus: `script_load` z `GOTHIC.DAT`, potem `check_world_scripts` sprawdza, czy instancje przedmiotów/NPC, funkcje wyzwalaczy i efekty PFX istnieją.

# Examples for AI agents (EN)

**For the ZenBridge program (`zenbridge.cmd stdio`, the recommended interface) use `zenbridge_app_client.py`**: the `ZenBridge` class starts one process for the whole session, `call("command", param=...)` returns the result or raises `ZenBridgeError` with a code. Run without changing any file: `python zenbridge_app_client.py worlds/OLDWORLD.ZEN`. Commands and parameters: `describe` ([AGENT_GUIDE.en.md](../../docs/AGENT_GUIDE.en.md)).

The other files (`zb_client.py`, `01`–`04`) talk directly to the offline engine (`zenbridge-offline`, a different protocol with sessions and `begin_edit`) and serve work without the program.

## Offline engine (zenbridge-offline)

`zb_client.py` (Python standard library only) talks to `zenbridge-offline` over JSON Lines. See the table above: inspect (read-only), edit with dry-run/atomic batches/undo, WayNet and light presets, and the safe experimental save with mandatory backup and verification. Recommended agent loop: open → `begin_edit` → `batch(dry_run)` → `batch(atomic)` → review `changes` → `commit_edit`/`rollback_edit` → optional `save_experimental` (writes a new file only).
