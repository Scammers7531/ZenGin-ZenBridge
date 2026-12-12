# Integracja gałęzi chmurowej z rozwojem natywnym

[English version](INTEGRATION_BRANCHES.en.md)

Stan: 2026-12-12. Instrukcja dla lokalnego agenta/właściciela. **Cloud nie scalał niczego i nie zmieniał `main`.** Wszystkie polecenia poniżej wykonuje się lokalnie, po decyzji właściciela.

## 1. Gałęzie

| Gałąź | Zawartość | Relacja do gałęzi chmurowej |
|---|---|---|
| `main` | przygotowanie (`682f997`) | przodek `claude/project-thread-eq9gdp` (scalenie = fast-forward) |
| `claude/project-thread-eq9gdp` | backend offline (`src/offline/`, `tests/offline/`, `scripts/`, workflow, dokumentacja, `patches/zenkit/`) | gałąź chmurowa |
| `claude/project-thread-05y4en` | plugin natywny: `src/native/CMakeLists.txt`, `src/native/plugin/zenbridge_plugin.cc`, badania | wspólny przodek `682f997`; zmienia 4 pliki, **żaden nie zmieniany w gałęzi chmurowej** |
| `claude/project-thread-qyf0co` | raporty akceptacji na kopiach światów (`docs/research/2026-12-12-acceptance-noc-kruka.md`, skrypty PS7) | oparta na wcześniejszym commicie gałęzi chmurowej (`7b27c0c`) |

**Test statyczny (`git merge-tree`, 2026-12-12):** scalenie gałęzi chmurowej z `05y4en` i z `qyf0co` odbywa się bez konfliktów (zestawy zmienionych plików nie mają części wspólnej). Nie jest to dowód, że całość się buduje po scaleniu — sprawdź po scaleniu.

## 2. Zalecana kolejność (do wykonania lokalnie)

```sh
git fetch origin
git checkout -b integracja origin/claude/project-thread-eq9gdp      # nie ruszaj main
git merge --no-ff origin/claude/project-thread-qyf0co               # raporty (tylko dokumenty/skrypty)
git merge --no-ff origin/claude/project-thread-05y4en               # plugin natywny
scripts/fetch-zenkit.sh && cmake -S . -B build && cmake --build build && ctest --test-dir build
```
Po zielonych testach i przeglądzie właściciela: scalenie `integracja` do `main` (decyzja właściciela). Plugin natywny budujesz **osobno** (x86, MSVC 32-bit, Union API + gothic-api z `reference/apis`, patrz nagłówek `src/native/CMakeLists.txt`); korzeń `CMakeLists.txt` (x64, offline) nie dodaje `src/native` — i tak ma pozostać, bo wymagają innych architektur.

## 3. Zależności i elementy do ujednolicenia

| Temat | Stan | Do zrobienia |
|---|---|---|
| Format poleceń | offline: JSON `{"command","params","id"}` → `{"ok",…}`; plugin: plik `System\zenbridge-command.txt` (tekst: `ping`, `state`, `render`, `list_vobs`, …) → `zenbridge-response.json` (`{"ok":true,"command":…}`) | wspólny format wg [NATIVE_BACKEND_CONTRACT.md](NATIVE_BACKEND_CONTRACT.md): koperta `{"ok","result"|"error"}`, `id`, kody błędów; klient `examples/agent/zenbridge_client.py` ma transport plikowy (propozycja `zenbridge-command.json`) |
| Nazwy poleceń | plugin: `list_vobs`, `vob_move`, `camera_move`, `render`, `shot` · kontrakt: `camera_get/set`, `screenshot`, `pick_object`, `select_in_view`, `render_info` · offline: `find_vobs`, `move_object` | zmapować nazwy pluginu na kontrakt; wspólne polecenia mają działać identycznie (`compare_backends` pokaże różnice) |
| Identyfikatory | offline: `vob:N` (stabilne w sesji), `wp:nazwa`, `mat:N`; silnik: wskaźniki | backend natywny tłumaczy wskaźniki na `vob:N` w swojej warstwie |
| `backend_info`/`capabilities` | offline: zaimplementowane; plugin: brak | dodać; `reserved_native_commands` zmieniają status z `unsupported_by_backend` na zaimplementowane |
| Zestaw zgodności | `run_conformance(backend, świat, expect_native)` w `src/offline/backend.*` | uruchomić na backendzie natywnym (oba tryby); dziś nie sprawdzono — **hipoteza**, że kontrakt wystarcza |
| Wątki | plugin wykonuje polecenia w wątku silnika (hooki Union) co ≤ 200 ms | offline jest synchroniczny; klient musi znosić opóźnienia i timeouty |
| Świat w pamięci silnika vs plik | offline edytuje plik ZEN; natywny — działający świat | zdecydować (właściciel) o przepływie: edycja offline + podgląd w grze po zapisie, albo edycja w silniku (SpacerNET) |
| Zapis | offline: `save_experimental` (ZenKit, niepotwierdzony na prawdziwych światach), natywny zapis (SpacerNET_Union) — badanie w `docs/research/2026-12-11-native-save-spacernet.md` | porównać wyniki obu zapisów `compare_worlds`; użyć natywnego jako wzorca |
| Walidacja i zasady danych | offline: dane zastane ≠ nowe edycje ([badanie](research/2026-12-12-walidacja-danych-zastanych.md)) | ta sama polityka w backendzie natywnym (nie normalizować macierzy) |
| Pakowanie | offline: CMake x64, ZenKit + json; natywny: x86 + Union/gothic-api (`reference/`, ignorowane) | osobne przepływy budowania; wspólny pakiet tylko jako katalog `ZenBridge/` z dwiema częściami |
| Dokumentacja | `HANDOVER_OFFLINE_*` (starsze, odsyła do `HANDOVER_PL.md`), `NATIVE_INTEGRATION.md` | po integracji zaktualizować `HANDOVER_PL.md` i macierz zgodności |

## 4. Potencjalne konflikty przy dalszej pracy

- `docs/QUEUE_PL.md`, `CHANGELOG.md/.en.md`, `docs/PROJECT_STATUS.md`, `docs/SPACER_PARITY_MATRIX.*`, `README*` — edytowane przez wiele gałęzi; scalaj ręcznie, zachowaj oba zestawy wpisów.
- `docs/research/*` — nie nadpisuj wyników badań.
- `.github/workflows/offline-ci.yml` budują wyłącznie `src/offline`; plugin natywny wymaga lokalnego Windows/MSVC x86 (brak darmowego runnera z grą — nie próbuj uruchamiać Gothica w CI).
- Hasło „nie modyfikuj `src/native/`” obowiązywało w tej gałęzi; po integracji obowiązują zasady właściciela.

## 5. Test akceptacyjny po integracji

1. Zbuduj offline z `integracja`, uruchom `ctest` (oczekiwane: 96/96).
2. Powtórz akceptację na kopiach światów (`scripts/acceptance-real-worlds.py`, `scripts/acceptance-ps7-*.ps1` z gałęzi `qyf0co`) z `script_load_dir` i `asset_mount_game`; zbierz `informational.rotation_drift` i `verification_failed.differences_by_field` (zapis z `keep_failed=true`).
3. Dopiero potem rozpocznij integrację natywną (§3).
