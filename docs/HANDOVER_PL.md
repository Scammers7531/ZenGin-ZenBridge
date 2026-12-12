# ZenBridge: dokument przekazania projektu (backend offline)

[English version](HANDOVER_EN.md) — wersja polska jest obowiązująca.

Stan: koniec etapu chmurowego, 2026-12-12. Gałąź: `claude/project-thread-eq9gdp`. Dokładny końcowy commit i pakiet Windows podaje raport końcowy oraz plik `REVISION.txt` w pakiecie. Ten dokument ma pozwolić kolejnemu agentowi AI (lub człowiekowi) kontynuować pracę **bez dostępu do dotychczasowych rozmów**; jedynym źródłem ciągłości jest repozytorium. Najpierw przeczytaj [AGENTS.md](../AGENTS.md), [PROJECT_VISION.md](PROJECT_VISION.md) i [SAFETY.md](SAFETY.md).

Oznaczenia wiarygodności (jak w AGENTS.md): **potwierdzone** (wynik na prawdziwych danych Gothica albo CI/ASan na danych syntetycznych — zawsze z podaniem którego), **test statyczny**, **hipoteza**. Brak oznaczenia nie oznacza potwierdzenia.

## 1. Stan projektu w jednym akapicie

ZenBridge ma być niezależnym edytorem światów Gothica II NK sterowanym programowo przez agentów AI (kryterium 1.0: pełna równoważność funkcjonalna ze Spacerem II, GUI niewymagane; Spacer II to minimum, nie maksimum — [DECISIONS.md](DECISIONS.md)). W chmurze powstał **backend offline**: program `zenbridge-offline` (C++20, ZenKit) z interfejsem JSON (126 poleceń), sesjami, edycją z undo/redo, analizą, zapisem eksperymentalnym i zestawami zmian. **Backend natywny (podgląd 3D przez ZenGin, kamera, zrzuty) nie jest częścią tej gałęzi** — rozwija go agent lokalny na osobnych gałęziach. **Wydanie 1.0 nie zostało ogłoszone** i nie jest bliskie: zapis światów nie jest potwierdzony na prawdziwych światach (§9), a macierz zgodności ze Spacerem II ma wiele luk (§10).

## 2. Architektura

```
agent AI ──JSON (stdin/stdout lub 1 żądanie w argumencie)──► zenbridge-offline (nadzorca)
                                                              │  JSON Lines
                                                              ▼
                                                        proces roboczy (świat, sesje, edycje)
                                                              │  procesy potomne z limitem czasu/pamięci
                                                              ▼
                              odczyt pliku ZEN (izolacja) · weryfikacja zapisu · VM Daedalus (ZenKit)
```

- `src/offline/` (≈10,6 tys. wierszy): `cli_main.cc` (nadzorca/proces roboczy/tryby potomne), `command_api.*` (rejestr 126 poleceń, schematy, `batch`, dziennik, `journal`/`replay`), `world_session.*` (sesja świata: zapytania, edycje, undo/redo, zapis, analiza), `world_changeset.cc`, `world_navigation.cc`, `class_properties.*` (typowane właściwości ~30 klas VOb), `vob_types.*` (fabryka 44 klas), `fingerprint.*` (odcisk świata i różnice), `waynet_analysis.*`, `asset_catalog.*` (VDF/MOD, konwersje), `script_catalog.*` (Daedalus), `model_import.*` (OBJ→MSH, modele proceduralne), `backend.*` (`IBackend`, `OfflineBackend`, `run_conformance`, `compare_backends`), `process.*`.
- **Izolacja:** parser może zawiesić się lub paść na wrogim pliku (potwierdzone na obciętych plikach ZEN). Dlatego CLI = nadzorca + proces roboczy: awaria lub timeout daje błąd JSON (`worker_crashed`, `worker_timeout`), nowy proces startuje przy następnym żądaniu; id sesji niosą epokę procesu (`ses_<epoka>_N`), a stare id dają `unknown_session` z `stale_session`. Otwarcie świata i weryfikacja zapisu odbywają się w kolejnych procesach potomnych z limitem czasu i pamięci (Job Object/`prlimit`).
- **Sesje i edycje:** edycja tylko po `begin_edit`; każde polecenie masowe to jeden krok undo; `batch` z `atomic=true` cofa wszystko po błędzie, `dry_run=true` raportuje zmiany i cofa. Polecenia niecofalne (zapisy, eksporty, montowanie zasobów) są odrzucane we wsadach atomowych (`kNotUndoable` w `command_api.cc`).
- **Zapis:** `save_experimental` — tylko do NOWEGO pliku, przez plik tymczasowy, obowiązkowa kopia zapasowa źródła, walidacja przed zapisem, ponowny odczyt w procesie potomnym i porównanie odcisków; rename dopiero po zgodności. Domyślnie wyłączony (`enabled=true`).
- **Kontrakt backendów:** [NATIVE_BACKEND_CONTRACT.md](NATIVE_BACKEND_CONTRACT.md), [NATIVE_INTEGRATION.md](NATIVE_INTEGRATION.md), interfejs `IBackend` w `src/offline/backend.hh`.

## 3. Zaimplementowane funkcjonalności (126 poleceń; pełny wykaz: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md), generowany)

Wszystko poniżej jest **testowane wyłącznie syntetycznie** (Debug 96 przypadków / ~42,4 tys. asercji; ASan+UBSan+LSan; CI Linux/Windows), o ile §9 nie mówi inaczej.

| Obszar | Polecenia (przykłady) |
|---|---|
| Sesje, protokół, introspekcja | `open_world`, `close_world`, `capabilities`, `describe_command`, `backend_info`, `batch`, `journal`, `replay`, `begin_edit`/`commit_edit`/`rollback_edit`, `undo`, `redo`, `changes` |
| Zapytania | `world_summary`, `find_vobs`, `get_hierarchy`, `get_object`, `find_near`, `find_in_box`, `surroundings`, `list_properties`, `find_references`, `dependency_graph`, `select`, `list_selections` |
| Edycja VOb | `set_property`, `move_object`, `rotate_object`, `rotate_group`, `add_object` (44 klasy), `remove_object`, `duplicate_object`, `rename_object`, `reparent_object`, `group_objects`, `copy_objects`, operacje masowe (`bulk_*`, `replace_in_property`), `camera_add_frame/remove_frame` |
| Rozmieszczanie, procedury | `place_on_ground`, `placement_check`, `raycast`, `find_overlaps`, `array_objects`, `scatter_objects`, `populate_region` (las, krzaki, obozowiska) |
| WayNet | analiza, ścieżki, `suggest_waypoints`, `navigation_analysis`, dodawanie/łączenie/scalanie/zmiana nazw, eksport/import, freepointy |
| Geometria i materiały | `geometry_summary`, `geometry_analysis`, `uv_analysis`, `get_polygon`, `set_polygon_uv`, `transform_uv`, `find_polygons`, `set_polygon_material`, `set_material`, `list_materials`, `export_mesh_obj` (bez edycji wierzchołków) |
| Światła | biblioteka presetów po stronie ZenBridge (`light_preset_*`), eksport/import JSON |
| Zasoby | `asset_mount`, `asset_mount_game`, `asset_list/info/export/extract/resolve/dependencies/thumbnail/create_archive`, `check_world_assets` (VDF/MOD, TEX/MRM/MDL/MDH/MDM/MAN przez ZenKit) |
| Skrypty Daedalus | `script_load` (wiele DAT), `script_load_dir`, `script_list`, `script_unload`, `script_find`, `script_instance` (VM ZenKit w procesie potomnym), `script_instance_to_daedalus`, `check_world_scripts` |
| Walidacja, naprawa | `validate_world` (kody, `counts`, `informational`), `diagnose_world`, `repair_world` (domyślnie tylko bezpieczne naprawy) |
| Porównanie i przenoszenie zmian | `compare_worlds`, odcisk świata (`fingerprint`), `changeset_create`/`changeset_apply` ([CHANGESET.md](CHANGESET.md)) |
| Prefaby i modele | `export_prefab`, `export_region_prefab`, `import_prefab` (prefiks nazw, konflikty), `import_obj_model` (OBJ→MSH), `generate_model` (skrzynie, ściany z otworem, schody, rampy, walce) — modele eksperymentalne |
| Zapis | `save_experimental` (eksperymentalny, domyślnie wyłączony; `keep_failed` do diagnozy) |
| Klient i zgodność | `examples/agent/zenbridge_client.py` (offline i propozycja transportu plikowego natywnego), `run_conformance`, `compare_backends` |

## 4. Kompilacja, uruchamianie, testowanie

**Z pakietu (bez sieci, bez plików z chmury):** pakiet `zenbridge-offline-windows-x64.zip` zawiera program, dokumentację, przykłady, skrypty, `source/` (źródła w rewizji z `REVISION.txt` + ZenKit z łatkami + nlohmann/json), `SHA256SUMS`. Odtworzenie: `build-from-source.ps1` (Windows, VS 2022) lub `build-from-source.sh`. **Test statyczny/potwierdzone:** kompilacja i test z rozpakowanego `source/` przy `FETCHCONTENT_FULLY_DISCONNECTED=ON` przeszły na Linux/GCC (Debug, 1/1 ctest); wariant Windows to ten sam CMake, sprawdzany w CI pakietu.

**Z repozytorium:**
```sh
git clone https://github.com/Scammers7531/ZenGin-ZenBridge && cd ZenGin-ZenBridge
git checkout claude/project-thread-eq9gdp
git config core.autocrlf false          # Windows: inaczej łatki ZenKit się nie nałożą
scripts/fetch-zenkit.sh                  # ZenKit b2fb9e19 + patches/zenkit (Git Bash na Windows)
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release   # Windows: -G "Visual Studio 17 2022" -A x64
cmake --build build --parallel
ctest --test-dir build --output-on-failure       # ok. 1 minuta (Debug)
python3 scripts/gen-offline-commands-doc.py      # po zmianie katalogu poleceń
```
Wersja ASan: osobny katalog (np. `/tmp/zb_asan_build`) z `-fsanitize=address,undefined`; uruchamiaj z `ASAN_OPTIONS=detect_leaks=1`. Testy pythonowe (`tests/offline/*.py`) uruchamia CTest.

**Uruchomienie:** `zenbridge-offline "{\"command\":\"capabilities\"}"` (jedno żądanie) albo JSON Lines na stdin. Dla agentów: [AI_USAGE.md](AI_USAGE.md) i `examples/agent/`.

**CI:** `.github/workflows/offline-ci.yml` (Linux GCC, Linux ASan/UBSan/LSan, Windows MSVC) oraz `offline-portable-windows.yml` (pakiet; `workflow_dispatch`, tagi `v*`, push zmieniający pliki pakowania). Zasada projektu: wyłącznie darmowe runnery, zmiany grupować, by ograniczyć liczbę przebiegów.

## 5. Komunikacja agenta AI z backendem

- Żądanie `{"command","params","id"?}`; odpowiedź `{"ok":true,"result":…}` lub `{"ok":false,"error":{"code","message","details"}}`; protokół 1.
- Wykrywanie możliwości: `backend_info` (backend, `features`, `reserved_native_commands`, `experimental_commands`) i `capabilities` (parametry, `requires_edit_session`, `experimental`). Nie zgaduj poleceń.
- Typowy przebieg: `open_world` → zapytania → `begin_edit` → edycje (najpierw `dry_run`/`batch atomic`) → `validate_world` → `commit_edit` → `save_experimental` do NOWEGO pliku → ponowne `open_world` i `compare_worlds`.
- Błędy mają stabilne kody (`unknown_session`, `invalid_params`, `rotation_corrupt`, `verification_failed`, `unsupported_by_backend`, `worker_crashed`, …). Szczegóły i wzorce: [AI_USAGE.md](AI_USAGE.md).

## 6. Najważniejsze decyzje techniczne

| Decyzja | Uzasadnienie |
|---|---|
| ZenKit jako warstwa formatów, z 6 łatkami (`patches/zenkit/`) | MIT, czyta wszystkie światy testowe; własny parser byłby wtórny. Łatki: strftime MSVC, 15 wad zapisu, BSP pusty/wskaźniki liści, ASCII, transpozycja `originalPose` kamer, `alphaFunc` materiałów zapisywany jako enum (0006). |
| Zapis tylko do nowego pliku, weryfikacja w osobnym procesie, kopia obowiązkowa | Zapis ZenKit jest stratny na prawdziwych światach ([badanie](research/2026-12-11-zenkit-worlds.md)); oryginały nigdy nie są nadpisywane. |
| Zapis domyślnie wyłączony | Brak potwierdzenia na prawdziwych światach (§9). |
| Nadzorca + proces roboczy | Odporność na zawieszenia/awarie parsera. |
| Dane zastane ≠ nowe edycje (walidacja) | Oryginalne światy Noc Kruka mają odchylenia macierzy obrotu; blokowanie zapisu za dane zastane było błędem. Zasady: [badanie](research/2026-12-12-walidacja-danych-zastanych.md). **Nie normalizuj** oryginalnych macierzy. Progi są hipotezą. |
| Samokrawędź WayNetu = ostrzeżenie, nie błąd | Występuje w oryginalnym OLDWORLD; nie usuwamy danych automatycznie. |
| Identyfikacja obiektów w zestawie zmian: typ+nazwa | Niezależność od indeksów i od zapisu ZEN; obiekty bez nazwy: typ+wizualizacja+pozycja ([CHANGESET.md](CHANGESET.md)). |
| Brak ZenGin w tej gałęzi | `src/native/` i komponenty agenta lokalnego są poza zakresem. |
| Licencja ZenBridge niewybrana | Decyzja właściciela; nie dodawaj pliku licencji. |

## 7. Zależności, rewizje, licencje, własne poprawki

| Zależność | Rewizja | Licencja | Uwagi |
|---|---|---|---|
| ZenKit | `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` (1.3.0) + 6 łatek; drzewo po łatkach `56d5cd5269ef157d50a51270275f48873ea16008` | MIT | `scripts/fetch-zenkit.sh` (klon, podmoduły, `git am`); w pakiecie: `source/reference/ZenKit` bez testów |
| nlohmann/json | `9cca280a4d0ccf0c08f47a99aa71d1b0e52f8d03` (v3.11.3) | MIT | FetchContent; w pakiecie `source/third_party/json` (CMake używa go automatycznie) |
| doctest | z podmodułu ZenKit (`vendor/doctest`) | MIT | tylko testy |
| Narzędzia: CMake ≥ 3.20, GCC 13 / MSVC 2022, Python 3 | — | — | niedystrybuowane |

Własne poprawki ZenKit: [patches/zenkit/README.md](../patches/zenkit/README.md). Zakaz użycia kodu projektów bez licencji (AST World Editor, UnionProject). Pełny wykaz i referencje: [DEPENDENCIES.md](DEPENDENCIES.md), [REFERENCE_PROJECTS.md](REFERENCE_PROJECTS.md), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## 8. Znane błędy, ograniczenia, niedokończone funkcje

1. **Weryfikacja zapisu kończy się `verification_failed` dla ADDONWORLD i NEWWORLD** (raport agenta lokalnego, build `fc8ecbd`, [raport](research/2026-12-12-acceptance-noc-kruka.md)). Przyczyna nieustalona. Diagnostyka dodana w końcowym commicie: błąd zawiera `differences_by_field`, `total_differences`, pierwsze 50 różnic z typem/nazwą obiektu, a `keep_failed=true` zachowuje plik jako `<output>.verification_failed`. **Pierwszy krok następnego agenta:** powtórzyć zapis tych dwóch światów na bieżącym pakiecie z `keep_failed=true` i odczytać histogram.
2. `check_world_scripts` raportowało 100% braków po wczytaniu 7 plików DAT. **Hipoteza:** w `fc8ecbd` kolejny `script_load` zastępował poprzedni katalog; od późniejszych commitów katalogi są kumulowane (test syntetyczny). Nie potwierdzono na prawdziwych DAT.
3. Zapis niepotwierdzony w Spacerze/grze; ZenKit pomija nieznane klasy VOb z poddrzewem (blokada `unknown_classes_would_be_lost`); brak kompilacji BSP/świateł; brak edycji wierzchołków siatki świata.
4. `generate_model`/`import_obj_model`: MSH przechodzi odczyt ZenKit (log „1 bytes overflowed in section b020” przy odczycie — **hipoteza:** nieszkodliwa nadwyżka w zapisie `Mesh::save`, do zbadania); załadowanie w grze nie sprawdzone. MRM/animacje/TEX↔TGA/PFX z `.DAT` — niezaimplementowane.
5. Kolejność montowania VDF/MOD (`asset_mount_game`) odzwierciedla hipotezę o kolejności silnika.
6. Progi macierzy obrotu (`rotation_corrupt`, 1e-3, +1e-4) to hipotezy; rozkład na prawdziwych światach nieznany. Oczekiwane dane: `informational.rotation_drift.max_deviation`.
7. Wydajność: `changeset_create` dwóch światów po 50 tys. VOb ≈ 10 s w Debug (serializacja JSON); inne operacje < 2 s. Brak testów pamięci/długiej sesji ponad cykl edycji/undo.
8. `save_experimental` ASCII: łatka 0004, tylko dane syntetyczne.
9. Dokumenty `*.en.md` są tłumaczeniami skrótowymi; w razie rozbieżności obowiązuje polski.
10. Szczegółowy rejestr: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 9. Potwierdzone na prawdziwych światach vs tylko syntetycznie

**Potwierdzone na prawdziwych światach Gothic II NK** (źródła: raporty agenta lokalnego na gałęziach `claude/project-thread-qyf0co` i badania 2026-12-11):
- ZenKit czyta 6/6 pełnych światów (NK i G2 klasyczny) bez ostrzeżeń; liczby obiektów zgodne z niezależnym czytnikiem.
- `zenbridge-offline` otwiera OLDWORLD, ADDONWORLD, NEWWORLD (kopie); `validate_world` na `fc8ecbd` dawał 58/235/211 błędów macierzy (oryginalne dane, nie wady edycji) — po poprawce 1/0/0 błędów (OLDWORLD: samokrawędź WayNet, od tamtej pory ostrzeżenie).
- Edycja 3 obiektów (`begin_edit`, `move_object`, `commit_edit`) przechodzi na wszystkich trzech światach.
- Zasoby: OLDWORLD 252/255 znalezionych, NEWWORLD 369/383, ADDONWORLD 309/321 (po zamontowaniu 12 archiwów; heurystyka rozszerzeń).
- Zapis ZenKit bez łatek jest stratny (badanie 2026-12-11).

**Tylko syntetycznie (CI/ASan):** cały pozostały zakres, w tym zapis (poza dowodem negatywnym wyżej), undo/redo, zestawy zmian, WayNet, nawigacja, prefaby, modele, skrypty Daedalus, wydajność, pakiet Windows (budowa i test dymny w CI; uruchomienie pakietu przez agenta lokalnego — oczekuje).

**Nie sprawdzano:** otwarcie wyniku zapisu w Spacerze/Gothicu, kompatybilność MSH z silnikiem, mody spoza NK.

## 10. Macierz zgodności ze Spacerem II

Pełna: [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md) (25 obszarów; lista funkcji pochodzi z eksportów `Extern_*` SpacerNET_Union — **hipoteza**, że pokrywa Spacera II). Stan po etapie 11: **O (offline, synt.)** 10 · **C (częściowo)** 11 · **N (wymaga silnika)** 3 (kompilacja BSP/świateł, podgląd 3D, dźwięk/muzyka/pogoda) · **B (zablokowane)** 1 (spawn). Status „O” nie oznacza zgodności z Gothikiem. Luki wobec Spacera II nieznane do czasu przeglądu jego dokumentacji i testu lokalnego.

## 11. Dalsze prace do ZenBridge 1.0 (priorytety)

1. **Zapis na prawdziwych światach:** diagnoza `verification_failed` (§8.1), potem cykl: zapis → ponowny odczyt → `compare_worlds` → otwarcie w Spacerze/Gothicu (tylko kopie testowe). Dopiero potwierdzony zapis wolno uznać za nieeksperymentalny.
2. Powtórzenie akceptacji na pakiecie: `script_load_dir` + `asset_mount_game`; zebranie `rotation_drift`; strojenie progów.
3. Integracja z backendem natywnym ([INTEGRACJA_GALEZI.md](INTEGRACJA_GALEZI.md)): wspólny kontrakt odpowiedzi, id, `backend_info`; podgląd 3D, kamera, zrzuty, zaznaczanie z widoku.
4. Przegląd Spacera II (dokumentacja G2MDK, instalacja lokalna) i uzupełnienie macierzy; implementacja luk offline.
5. Kompilacja świata (BSP/światła) przez silnik; edycja geometrii; zapis skompilowanych światów.
6. Zasoby: TEX↔TGA, materiały, MDS/MDL/MAN, definicje PFX z `.DAT`, MRM; weryfikacja MSH w grze.
7. Nieznane klasy VOb (zachowanie przy zapisie), mody.
8. Spawn/NPC (Daedalus + funkcje zewnętrzne silnika).
9. Testy długiej sesji i pamięci; optymalizacja serializacji JSON dla bardzo dużych światów.
10. Wybór licencji, instalator/wydanie (decyzje właściciela), pełne `*.en.md`.

## 12. Instrukcja przejęcia przez kolejnego agenta (bez dostępu do rozmów)

1. Przeczytaj w kolejności: [AGENTS.md](../AGENTS.md) → [PROJECT.md](../PROJECT.md) → [PROJECT_VISION.md](PROJECT_VISION.md) → ten dokument → [DECISIONS.md](DECISIONS.md) → [SAFETY.md](SAFETY.md) → [INTEGRACJA_GALEZI.md](INTEGRACJA_GALEZI.md) → [AI_USAGE.md](AI_USAGE.md) → [QUEUE_PL.md](QUEUE_PL.md) (tabele etapów 4–11) → [CHANGELOG.md](../CHANGELOG.md).
2. Sprawdź `git status`, `git log`, gałęzie zdalne. Nie nadpisuj historii; nie rób force push; nie modyfikuj `main` bez zgody właściciela (Jan, `Scammers7531`).
3. Zbuduj i uruchom testy (§4). Oczekiwany wynik: Debug 96/96 przypadków. Jeśli nie przechodzą, najpierw to napraw.
4. Zacznij od §8.1 i §11.1. Wyniki testów lokalnych na prawdziwych światach mają najwyższy priorytet.
5. Reguły, które obowiązywały i nadal obowiązują: oryginalnych światów nie modyfikuj (zapis tylko do nowych plików, kopie w `sandbox/`); nie publikuj danych gry, sekretów ani binariów poza własnym pakietem; nie używaj kodu projektów bez licencji; nie ogłaszaj 1.0; każde twierdzenie oznaczaj (hipoteza/test statyczny/potwierdzone); nie uznawaj funkcji za zgodną z Gothikiem na podstawie testów syntetycznych; nie normalizuj automatycznie macierzy oryginalnych obiektów; nie usuwaj automatycznie oryginalnych danych.
6. Pułapki techniczne: C++20 range-for po tymczasowym JSON (`f()["x"]`) daje dangling reference — przypisz do zmiennej (ASan wykrył to trzykrotnie); na Windows unikaj identyfikatorów `near`/`far`; katalogi budowania nie są commitowane; po zmianie katalogu poleceń uruchom `scripts/gen-offline-commands-doc.py`; commity: angielski opis, autor wyłącznie zatwierdzony adres noreply GitHub, bez stopek identyfikujących model.
7. Po zakończeniu pracy zaktualizuj ten dokument, [QUEUE_PL.md](QUEUE_PL.md), CHANGELOG PL/EN i macierz zgodności.

## 13. Statystyki etapu chmurowego (offline)

96 commitów na gałęzi od `682f997` (2026-12-11 → 2026-12-12), 75 plików zmienionych, ≈17,5 tys. wierszy dodanych (kod `src`: ≈10,7 tys.; testy: 3,7 tys. wierszy w `offline_tests.cc`), 126 poleceń, 96 przypadków testowych (~42,4 tys. asercji), etapy 4–11 zapisane w [QUEUE_PL.md](QUEUE_PL.md).
