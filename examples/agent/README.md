# Przykłady dla agentów AI (zenbridge-offline)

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

`zb_client.py` (Python standard library only) talks to `zenbridge-offline` over JSON Lines. See the table above: inspect (read-only), edit with dry-run/atomic batches/undo, WayNet and light presets, and the safe experimental save with mandatory backup and verification. Recommended agent loop: open → `begin_edit` → `batch(dry_run)` → `batch(atomic)` → review `changes` → `commit_edit`/`rollback_edit` → optional `save_experimental` (writes a new file only).
