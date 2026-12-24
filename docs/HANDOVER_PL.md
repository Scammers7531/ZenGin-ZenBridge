# ZenBridge: dokument przekazania projektu (backend offline)

> **Dokument historyczny.** Opisuje wcześniejszy etap projektu i nie jest aktualną instrukcją. Aktualny stan: [README](../README.md), [PROJECT_STATUS.md](PROJECT_STATUS.md), [APP.md](APP.md).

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
| Licencja ZenBridge | MIT ([LICENSE](../LICENSE)), decyzja właściciela. |

## 7. Zależności, rewizje, licencje, własne poprawki

| Zależność | Rewizja | Licencja | Uwagi |
|---|---|---|---|
| ZenKit | `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` (1.3.0) + 12 łatek; drzewo po łatkach `81b8927d735c64d91647de40981824b0b113f4b2` | MIT | `scripts/fetch-zenkit.sh` (klon, podmoduły, `git am`); w pakiecie: `source/reference/ZenKit` bez testów |
| nlohmann/json | `9cca280a4d0ccf0c08f47a99aa71d1b0e52f8d03` (v3.11.3) | MIT | FetchContent; w pakiecie `source/third_party/json` (CMake używa go automatycznie) |
| doctest | z podmodułu ZenKit (`vendor/doctest`) | MIT | tylko testy |
| Narzędzia: CMake ≥ 3.20, GCC 13 / MSVC 2022, Python 3 | — | — | niedystrybuowane |

Własne poprawki ZenKit: [patches/zenkit/README.md](../patches/zenkit/README.md). Zakaz użycia kodu projektów bez licencji (AST World Editor, UnionProject). Pełny wykaz i referencje: [DEPENDENCIES.md](DEPENDENCIES.md), [REFERENCE_PROJECTS.md](REFERENCE_PROJECTS.md), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## 8. Znane błędy, ograniczenia, niedokończone funkcje

1. **Weryfikacja zapisu (rozwiązana dla NEWWORLD i ADDONWORLD, otwarta dla OLDWORLD).** Przyczyna NEWWORLD: łatka ZenKit `0006` — `Material::save` zapisywał `alphaFunc` jako bool, więc wartości ≥2 (BLEND) wracały jako 1 (276 materiałów). Po łatce `save_experimental` z `keep_failed=true` daje `differences = 0` dla NEWWORLD i ADDONWORLD (odczyt w osobnym procesie; sprawdzone: VOby, WayNet, siatka z materiałami, BSP). Pliki wynikowe lokalnie w `sandbox/save-test/` (nie w git). **Historia (przed 2026-12-13):** OLDWORLD daje jedną różnicę w `vobs[750].props` (zCMover `EVT_OC_MAINGATE`, `vob:751`): pole `lerp_mode` w źródle ma wartość 132198264 (0x07E12F78), poza zakresem `MoverLerpType` (0/1), a format zapisu BINARY zapisuje enum jednym bajtem (120). Weryfikacja poprawnie blokuje zapis. **Decyzja (2026-12-13):** zapis w formacie BIN_SAFE (źródło OLDWORLD jest BIN_SAFE), bez normalizacji `lerp_mode`. Opcja `format: "binsafe"` w `save_experimental` (commit `aac1c23`). Zapisy NK OLDWORLD, NEWWORLD i ADDONWORLD przechodzą weryfikację ZenBridge (`differences: 0`, osobny proces odczytu). Różnice bajtowe względem źródła: §8.15. Odczyt w grze nie został wykonany. Skrypty: `scripts/tools/offline-save-verify.sh`, `scripts/tools/offline-mover-probe.sh`.
2. `check_world_scripts` raportowało 100% braków po wczytaniu 7 plików DAT. **Hipoteza:** w `fc8ecbd` kolejny `script_load` zastępował poprzedni katalog; od późniejszych commitów katalogi są kumulowane (test syntetyczny). Nie potwierdzono na prawdziwych DAT.
3. Zapis niepotwierdzony w Spacerze/grze; ZenKit pomija nieznane klasy VOb z poddrzewem (blokada `unknown_classes_would_be_lost`); brak kompilacji BSP/świateł; brak edycji wierzchołków siatki świata.
4. `generate_model`/`import_obj_model`: MSH przechodzi odczyt ZenKit (log „1 bytes overflowed in section b020” — przyczyna w zapisie ZenKit, naprawiona łatką 0010, patrz niżej); w grze działa jako kształt efektu cząsteczkowego, a zwykły obiekt potrzebuje MRM (2026-12-24). MRM/animacje/TEX↔TGA/PFX z `.DAT` — niezaimplementowane.
5. Kolejność montowania VDF/MOD (`asset_mount_game`) odzwierciedla hipotezę o kolejności silnika.
6. Progi macierzy obrotu (`rotation_corrupt`, 1e-3, +1e-4) to hipotezy; rozkład na prawdziwych światach nieznany. Oczekiwane dane: `informational.rotation_drift.max_deviation`.
7. Wydajność: `changeset_create` dwóch światów po 50 tys. VOb ≈ 10 s w Debug (serializacja JSON); inne operacje < 2 s. Brak testów pamięci/długiej sesji ponad cykl edycji/undo.
8. `save_experimental` ASCII: łatka 0004, tylko dane syntetyczne.
9. Dokumenty `*.en.md` są tłumaczeniami skrótowymi; w razie rozbieżności obowiązuje polski.
10. Szczegółowy rejestr: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
11. **Zapis: niepotwierdzone** — zgodność bajtowa (wyjścia mniejsze niż oryginały: NEWWORLD 73,3 MB wobec 75,4 MB; ADDONWORLD 44,4 MB wobec 45,2 MB), pole `dataRaw`, odczyt w grze.
12. **Zapis OLDWORLD:** patrz §8.1 (wartość `lerp_mode` poza zakresem w źródle; decyzja o formacie lub normalizacji).
13. **Test BINSAFE w `alphaFunc` round-trip (rozwiązane 2026-12-13):** wariant BINSAFE (`ArchiveFormat::BINSAFE`) zgłasza `bad_alloc` przy `read_object<Material>` w teście `material alphaFunc keeps its value through a ZenKit archive (patch 0006)`. Test obejmuje tylko BINARY. Przyczyna nieustalona (prawdopodobnie sposób użycia API archiwum w teście, nie błąd łatki; nie zbadano). **Stan 2026-12-13:** błąd w ścieżce zapisu BIN_SAFE (brak `write_header()` po zapisie świata, plik obcięty przed tabelą skrótów) znaleziony i naprawiony w `save_experimental`. **Rozwiązane (test statyczny + kontrola negatywna, 2026-12-13):** test `alphaFunc` nie wywoływał `write_header()`. Bez niego wariant BINSAFE zgłasza `bad allocation` (kontrola: format 1, alpha 0); z `write_header()` przechodzi. Test obejmuje teraz BINARY i BINSAFE; cały zestaw `zenbridge_offline_tests` 97/97, 42 430 asercji.
14. **Akceptacja natywna (etap 5): metryka obrazu niepotwierdzona.** Przebiegi OLDWORLD i NEWWORLD (`build/native-regression/20261212-220427`, `…-220753`) dają BŁĄD w kontrolach obrazu; obecność obiektu potwierdzona ręcznie na zrzutach. `freeze_world` wstrzymuje tylko `oCWorldTimer::Timer` — nie jest pełnym zamrożeniem (`zCTimer` nietknięty zgodnie z decyzją). Wtyczka nie raportuje bbox VOba. Kopia testowa `sandbox/native-regression/game` była częściowo edytowana ręcznie; nie odbudowano jej skryptem. Szczegóły: [NATIVE_REGRESSION.md](NATIVE_REGRESSION.md).
15. Diagnostyka skrótów: `ZENBRIDGE_FP_DEBUG=1` wypisuje skróty części `mesh_full_hash` na stderr (bez wpływu na wynik).
16. **Różnice bajtowe zapisu BIN_SAFE względem źródła (2026-12-13; porównanie `bsdump`, test statyczny; wpływ na grę nieznany):**
    - pola typu bool zapisane w źródle jako `4294967295` (0xFFFFFFFF) są zapisywane jako `1` (OLDWORLD 56 wierszy, NEWWORLD 131, ADDONWORLD 48). Semantycznie prawda w obu przypadkach, ale bajty się różnią. ZenKit czyta bool jako `read_uint() != 0`.
    - `colorAniList`: źródłowy łańcuch z błędnym tokenem `(0 0 255) (0 255 255) 255 (128 0 128) ` jest zapisywany jako `(0 0 255) (0 255 255) (255 255 255) (128 0 128)` (OLDWORLD 2, NEWWORLD 4, ADDONWORLD 16 wierszy). To rzeczywista normalizacja danych źródłowych. Wymaga decyzji właściciela albo łatki zachowującej surowe łańcuchy.
    - `zCCamTrj_KeyFrame`: identyfikator wersji obiektu w źródle 31489, w zapisie 52224 (NEWWORLD, 23 klatki). Wpływ na silnik nieznany.
    - Do zbadania: czy ZenGin toleruje te różnice (test w grze na kopii) i czy `dataRaw` zachowuje się tak samo.

## 9. Potwierdzone na prawdziwych światach vs tylko syntetycznie

**Potwierdzone na prawdziwych światach Gothic II NK** (źródła: raporty agenta lokalnego na gałęziach `claude/project-thread-qyf0co` i badania 2026-12-11):
- ZenKit czyta 6/6 pełnych światów (NK i G2 klasyczny) bez ostrzeżeń; liczby obiektów zgodne z niezależnym czytnikiem.
- `zenbridge-offline` otwiera OLDWORLD, ADDONWORLD, NEWWORLD (kopie); `validate_world` na `fc8ecbd` dawał 58/235/211 błędów macierzy (oryginalne dane, nie wady edycji) — po poprawce 1/0/0 błędów (OLDWORLD: samokrawędź WayNet, od tamtej pory ostrzeżenie).
- Edycja 3 obiektów (`begin_edit`, `move_object`, `commit_edit`) przechodzi na wszystkich trzech światach.
- Zasoby: OLDWORLD 252/255 znalezionych, NEWWORLD 369/383, ADDONWORLD 309/321 (po zamontowaniu 12 archiwów; heurystyka rozszerzeń).
- Zapis ZenKit bez łatek jest stratny (badanie 2026-12-11); łatka 0006 usuwa stratę `alphaFunc` materiałów.
- Zapis z weryfikacją po ponownym odczycie (osobny proces) bez różnic: NEWWORLD i ADDONWORLD (2026-12-12, kopie w `sandbox/save-test/`).
- Backend natywny (plugin Union, ta sama sekwencja poleceń na OLDWORLD i NEWWORLD): otwarcie, render, zrzuty TGA, dodanie i usunięcie VOba z liczeniem w tym samym takcie, ocena obecności obiektu na zrzucie ręcznie. Metryka obrazu niepotwierdzona (§8.14).

**Tylko syntetycznie (CI/ASan):** cały pozostały zakres, w tym zapis (poza dowodem negatywnym wyżej), undo/redo, zestawy zmian, WayNet, nawigacja, prefaby, modele, skrypty Daedalus, wydajność, pakiet Windows (budowa i test dymny w CI; uruchomienie pakietu przez agenta lokalnego — oczekuje).

**Nie sprawdzano:** otwarcie wyniku zapisu w Spacerze/Gothicu, kompatybilność MSH z silnikiem, mody spoza NK.

## 10. Macierz zgodności ze Spacerem II

Pełna: [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md) (25 obszarów; lista funkcji pochodzi z eksportów `Extern_*` SpacerNET_Union — **hipoteza**, że pokrywa Spacera II). Stan po etapie 11: **O (offline, synt.)** 10 · **C (częściowo)** 11 · **N (wymaga silnika)** 3 (kompilacja BSP/świateł, podgląd 3D, dźwięk/muzyka/pogoda) · **B (zablokowane)** 1 (spawn). Status „O” nie oznacza zgodności z Gothikiem. Luki wobec Spacera II nieznane do czasu przeglądu jego dokumentacji i testu lokalnego.

## 11. Dalsze prace do ZenBridge 1.0 (priorytety)

1. **Zapis na prawdziwych światach:** zapis BIN_SAFE trzech światów NK przechodzi weryfikację ZenBridge (§8.1). Dalej: różnice bajtowe (§8.15: bool, `colorAniList`, wersja `zCCamTrj_KeyFrame`), `dataRaw`, otwarcie w Spacerze/Gothicu (tylko kopie testowe). Dopiero potwierdzony zapis wolno uznać za nieeksperymentalny.
1a. Metryka obrazu w teście natywnym (§8.14): albo dodać bbox VOba i rzutowanie na ekran, albo pozostać przy weryfikacji strukturalnej i ocenie ręcznej; zamrożenie pełne wymaga zbadania `zCTimer` (decyzja właściciela).
2. Powtórzenie akceptacji na pakiecie: `script_load_dir` + `asset_mount_game`; zebranie `rotation_drift`; strojenie progów.
3. Integracja z backendem natywnym ([INTEGRACJA_GALEZI.md](INTEGRACJA_GALEZI.md)): wspólny kontrakt odpowiedzi, id, `backend_info`; podgląd 3D, kamera, zrzuty, zaznaczanie z widoku.
4. Przegląd Spacera II (dokumentacja G2MDK, instalacja lokalna) i uzupełnienie macierzy; implementacja luk offline.
5. Kompilacja świata (BSP/światła) przez silnik; edycja geometrii; zapis skompilowanych światów.
6. Zasoby: TEX↔TGA, materiały, MDS/MDL/MAN, definicje PFX z `.DAT`, MRM; weryfikacja MSH w grze.
7. Nieznane klasy VOb (zachowanie przy zapisie), mody.
8. Spawn/NPC (Daedalus + funkcje zewnętrzne silnika).
9. Testy długiej sesji i pamięci; optymalizacja serializacji JSON dla bardzo dużych światów.
10. Instalator/wydanie (decyzje właściciela), pełne `*.en.md`.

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

## 14. Stan na koniec 2026-12-12 i wznowienie w lokalnej sesji Claude Code

**Gałąź:** `claude/project-thread-yuynq2` (gałąź integracyjna; `main` nietknięty). Ostatnie commity: `a2aca6a` (łatka ZenKit 0006, diagnostyka skrótów), `1815fdb` (dokumentacja regresji natywnej), `ab415c9` (`freeze_world`, WIP), `880c806` (skrypty regresji natywnej). Każdy commit: autor i committer `Scammers7531 <41554147+Scammers7531@users.noreply.github.com>`, bez stopki modelu.

**Zakres zrobiony w tej sesji:** etap 5 (natywny backend, procedura, zamknięty z uczciwym stanem), etap 6 (zapis offline: przyczyna w ZenKit, NEWWORLD i ADDONWORLD bez różnic). Etapów 7–11 nie rozpoczęto.

**Wyniki testów (zob. §4):** `zenbridge_offline_tests`: test `material alphaFunc keeps its value through a ZenKit archive (patch 0006)` przechodzi (wariant BINARY, 5 wartości). Pełny zestaw na końcu sesji: `zenbridge_offline_tests` 97/97 przypadków przechodzi, 0 pominięć, 42 420 asercji (zob. `ctest` = 1 test, wynik OK). Test alphaFunc jest w tym zestawie. Wcześniejszy wynik: 96/96 bez pominięć, z Pythonem z `scripts/tools/New-LocalPython.ps1`.

**Co jest w git, a czego nie (sandbox i build są ignorowane):**
- w git: kod, testy, skrypty (`scripts/native/`, `scripts/tools/`), łatki (`patches/zenkit/`), dokumentacja.
- lokalnie, poza git: `game\` (dane gry, tylko do odczytu), `sandbox\worlds\` (wypakowane światy), `sandbox\union-overlay\`, `sandbox\native-regression\game\` (kopia testowa), `sandbox\save-test\` (wyniki zapisów), `backups\`, `build\` (w tym `build\zenkit-src\`, poprawiona kopia ZenKit z łatkami). Nie publikuj tych plików.

**Wznowienie (lokalnie, PowerShell 5.1 lub Git Bash):**

1. Gałąź i stan:
```powershell
cd <katalog-projektu-ZenBridge>
git fetch origin
git checkout claude/project-thread-yuynq2
git status
```
2. Toolchain (VS 2022 BuildTools, CMake, git): `pwsh -File scripts/verify-toolchain.ps1` (na Windows PowerShell 5.1: `powershell -File scripts/verify-toolchain.ps1`).
3. Python dla testów (bez tego testy Pythona zgłoszą FAIL, nie pominięcie):
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/tools/New-LocalPython.ps1
```
4. ZenKit z łatkami (drzewo `81b8927d735c64d91647de40981824b0b113f4b2`): `bash scripts/fetch-zenkit.sh` (lub kopia `build\zenkit-src` już z commitem łatki 0006). Nie modyfikuj `reference\ZenKit`.
5. Test offline (Release, x64): konfiguracja z `-DZENBRIDGE_ZENKIT_DIR=build/zenkit-src` i `-DPython3_EXECUTABLE=build/tools/python/python.exe`, następnie:
```powershell
cmake --build build\integration-x64 --config Release
ctest --test-dir build\integration-x64 -C Release --output-on-failure
```
6. Zapis offline na kopii (świat źródłowy tylko do odczytu; wynik do nowego pliku):
```powershell
bash scripts/tools/offline-save-verify.sh sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/NEWWORLD/NEWWORLD.ZEN sandbox/save-test/NEWWORLD/NEWWORLD_fixed.ZEN sandbox/save-test/NEWWORLD/backups2 sandbox/save-test/NEWWORLD/save_result2.json
```
7. Regresja natywna (wymaga ręcznie zweryfikowanej kopii gry; jeden świat na wywołanie): `scripts/native/New-NativeTestGame.ps1`, potem `scripts/native/Invoke-NativeRegression.ps1 -Worlds NEWWORLD.ZEN` (osobno OLDWORLD.ZEN). Uruchamiaj tylko kopię testową.

**Nie zrobione i nie uruchamiane w tej sesji:** zgodność bajtowa zapisu, `dataRaw`, odczyt w grze, decyzja o formacie zapisu OLDWORLD (§8.1), test BINSAFE (§8.13), metryka obrazu natywnego (§8.14), odbudowa kopii testowej skryptem, etapy 7–11.

## 15. Stan na 2026-12-13 (czyszczenie dysku i zapis BIN_SAFE)

- **Dysk C:** wolne miejsce wzrosło z 3,98 GB do 8,29 GB. Usunięto: zweryfikowany duplikat `engine-test` (jego 59 unikalnych lub różniących się plików przeniesiono do `sandbox/native-regression/_archive_engine-test/`, reszta zweryfikowana SHA-256 względem `native-regression/game`), folder pulpitowy `DO_USUNIECIA` (3,71 GB, usunięty na jednorazowe zatwierdzenie właściciela) oraz pozostałości instalatora sterowników AMD z `AppData\Local\Temp\Dbz00CAB` (1,22 GB, z 10 grudnia). Nie wykonano (wymagają uprawnień administratora): `powercfg -h off` i czyszczenie składników DISM bez `/resetbase`.
- **Zapis BIN_SAFE:** poprawka `write_header()` w `save_experimental`; opcja `format: "binsafe"` w `command_api`; weryfikacja `differences: 0` dla NK OLDWORLD, NEWWORLD i ADDONWORLD. Różnice bajtowe: §8.15.
- **Testy:** `ctest` zenbridge_offline przeszedł 1/1 po zmianach (162 s). Po dodaniu wariantu BINSAFE do testu `alphaFunc` zestaw `zenbridge_offline_tests` przechodzi 97/97 (42 430 asercji). Nie uruchamiano testów gry.
- **Nie zrobione:** odczyt w grze, `dataRaw`, etapy 5–9.
- Etykiety: **test statyczny** — porównanie `bsdump` i weryfikacja ZenBridge w osobnym procesie (`differences: 0`); **hipoteza** — wpływ różnic bajtowych na grę i przyczyna zmian bool/`colorAniList`; **nie potwierdzone w grze** — wszystkie zapisy BIN_SAFE.

**Reguły nadal obowiązujące:** oryginalnych światów i instalacji gry nie zmieniać; zapis tylko do nowych plików z kopią zapasową i sumą; dane gry, światy i binaria nie trafiają do git; nie tworzyć PR bez zgody; przed każdą publikacją sprawdzić ścieżki prywatne i sekrety; każde twierdzenie oznaczać jako hipoteza, test statyczny lub potwierdzone.
## 16. Stan na 2026-12-13 (cykl edycji w grze i ochrona MeshAndBsp)

**Potwierdzone w grze (kopia testowa; `scripts/native/Invoke-EditCycle.ps1`, wyniki w `build/edit-cycle/`):**
- Dla NEWWORLD, OLDWORLD i ADDONWORLD: przesunięcie VOb (przez `move_object`), zmiana nazwy i pozycji, dodanie VOb z istniejącą wizualizacją, zmiana `show_visual` dodanego VOb, dodanie i usunięcie obiektu testowego, zapis BIN_SAFE do nowego pliku, otwarcie zapisu w oryginalnym silniku. Silnik odczytuje pozycje w granicach 0,001, wizualizacje są identyczne, obiekt testowy nie istnieje.
- WayNet: dodanie dwóch punktów i krawędzi A–B działa w silniku (krawędź odczytana); punkt testowy usunięty; istniejące nazwane punkty mają w silniku pozycje zgodne z oryginałem.
- Liczba VObów w silniku rośnie dokładnie o 1 względem tego samego pliku źródłowego w przebiegach kontrolnych (NK OLDWORLD 8107→8108, NEWWORLD 23414→23415, ADDONWORLD 10297→10298). Porównanie bezwzględne z `world_summary` nie jest kryterium: backend i silnik liczą VObów inaczej.

**Otwarte rozbieżności:**
- Punkt ZB_WP_A w NEWWORLD i OLDWORLD trafia do silnika z Y wyższym o 47–49 jednostek (w ADDONWORLD zgodnie). Hipoteza (nie potwierdzona): punkt postawiony pod podłożem i przesunięty przez silnik na powierzchnię. Do rozstrzygnięcia testem z `place_on_ground`.

**Ochrona zapisu siatki (potwierdzone testami jednostkowymi i przebiegiem):**
- `mesh_preserved` = siatka nie była zmieniana w sesji i bufor oryginalnej sekcji MeshAndBsp jest niepusty. Flagę `mesh_dirty_` ustawiają: `apply_uv_edits`, `set_polygon_uv`, `transform_uv`, `set_polygon_material`, `set_material`.
- Zmienione materiały i UV zapisują się w `binsafe` bez zgody (od 2026-12-24, sprawdzone w grze: `scenario_mesh_edits.py`). Zmieniona siatka w `ascii` i `binary` blokuje zapis (`mesh_reserialization_blocked`); świadome nadpisanie wymaga `allow_mesh_reserialization=true`.
- Porównanie odcisków `world_fingerprint` i porównanie serializacji ZenKit NIE są podstawą decyzji. Odcisk pomija część pól materiałów. Serializacja ZenKit po odczycie nie jest deterministyczna: dwa wczytania tego samego pliku dają różne bajty (znacznik czasu w nagłówku podarchiwum BINARY w `Mesh::save`, oraz dane w sekcji, które w jednym wczytaniu są zerami). Hipoteza: ta sama przyczyna stoi za niezgodnością ponownie serializowanego MeshAndBsp w silniku (dane niezainicjalizowane przy odczycie). Do potwierdzenia analizą `Mesh::load` i pól materiałów.

**Testy:** zestaw offline 97 przypadków. Przy pełnym przebiegu niestabilne są dwa przypadki (wyścig `os.replace` z blokadą pliku w Windows; limit czasu weryfikatora). Oba przechodzą uruchomione samodzielnie. Nie wynika to ze zmian w zapisie.

**Nie zrobione (zostaje z priorytetów):**
- Niezależny walidator strukturalny BIN_SAFE (granice obiektów, rozmiary deklarowane, tabela skrótów).
- Diagnostyczne metryki obrazu: zachowane, bez zmiany progów, nadal nie przechodzą także na oryginale (§8.14). Brak wiarygodnego testu wizualnego z kontrolowaną kamerą.
- Wyjaśnienie przesunięcia Y waypointu (patrz wyżej).
- Dokumentacja HANDOVER_EN nie jest zsynchronizowana z PL.

## 17. Etap 1 (stabilizacja), stan na 2026-12-13

**Potwierdzone (test w grze lub test jednostkowy z wynikiem):**
- **Flaga siatki z historii.** `mesh_dirty_` jest wyliczana z historii (`push_mesh_op`, flaga `mesh` w `Op`); undo, redo i rollback_edit ją odwracają. Nieudana walidacja nie zmienia flagi. Przerwana w połowie mutacja ustawia `mesh_uncertain_` i blokuje zapis z MeshAndBsp. Test `mesh guard follows the operation history` (5 podprzypadków) przechodzi.
- **Stabilność testów.** Trzy kolejne pełne przebiegi `zenbridge_offline_tests`: 98/98 PASS (42562 asercje). Przyczyny wcześniejszych awarii: `os.replace` zwracał WinError 5 (klient i serwer testowy ponawiają `replace_file` w `examples/agent/zenbridge_client.py`) oraz limit czasu weryfikatora (nie wystąpił w trzech przebiegach).
- **Walidator BIN_SAFE.** `scripts/validate/binsafe_validate.py`, niezależny od ZenKit. Sprawdza nagłówek, `bs_version`, tabelę skrótów (zakresy, duplikaty, skrót klucza), granice i długości ładunków, sekwencję indeksów obiektów, zgodność liczby obiektów, bloki MeshAndBsp (chunki do 0xB060, wersja BSP). 15 testów w `tests/tools/test_binsafe_validator.py` (w tym mutacje: obcięcie, zła liczba obiektów, nieznany klucz, zły skrót, nieznany typ, brak zamknięcia, dane po tabeli, przepełnienie bloku, brak END). Cztery prawdziwe zapisy gry przechodzą.
- **Harness natywny.** Metryki obrazu są diagnostyczne (`Add-Diagnostic`, pole `diagnostics`); werdykt opiera się wyłącznie na `Assert-Check`. Progi bez zmian.

**Wysokość waypointów (NEWWORLD, kopia testowa; `build/waypoint-height/20261213-153004`):**
- Odczyt zwrotny po zapisie zgadza się z zadanymi pozycjami do 0,00013 (zapis BIN_SAFE, weryfikacja `differences=0`, `mesh_preserved=true`).
- Silnik nie zmienia sześciu istniejących waypointów (różnice do 0,0023). Naturalna wysokość waypointów NEWWORLD względem podłoża wynosi 50,0.
- Podłoże: pierwsze trafienie promienia pionowego w dół od wysokości kotwicy +10, z pominięciem materiałów `TREE` i `ALPHA` (przezroczyste powierzchnie silnik ignoruje w kolizji; to hipoteza wyprowadzona z jednego przypadku). Normalna zwracana przez `raycast` ma nieustalony znak, więc porównywana jest wartość bezwzględna.

| punkt | offset | set_y | silnik y | Δ silnika | zachowanie |
|---|---|---|---|---|---|
| ZB_HT_M50 | −50 | 5386,645 | 5386,645 | 0,000 | bez zmian (poniżej podłoża) |
| ZB_HT_M10 | −10 (wg raycastu) | −75,990 | −63,051 | +12,939 | patrz niżej |
| ZB_HT_P0 | 0 | 3362,402 | 3362,402 | 0,000 | bez zmian (na podłożu) |
| ZB_HT_P10 | +10 | 3395,341 | 3435,341 | +40,000 | podłoże + 50 |
| ZB_HT_P50 | +50 | 2930,567 | 2930,566 | 0,000 | bez zmian (już na podłoże + 50) |
| ZB_HT_P100 | +100 | 3114,990 | 3064,990 | −50,000 | podłoże + 50 |

**Wniosek (reguła, potwierdzona na pięciu z sześciu punktów):** silnik ustawia waypoint powyżej podłoża na wysokość podłoże + 50 (dla P10 i P100 Δ = +40 i −50); waypoint na podłożu lub poniżej pozostaje bez zmian. Dopasowanie jest do zmierzonego podłoża, a nie do wyniku przewidzianego przed pomiarem.

**Przypadek M10 (nie wyjaśniony):** pod punktem są kolejno powierzchnie −44,12 (`NW_MISC_FULLALPHA_01`), −65,99 (`NW_CITY_WOODBEAM_02`, normalna −1), −76,35 (ta sama belka, normalna +1), −113,05 (`NW_CITY_INSIDEFLOOR_11`), −792,0 (`NW_SHIP_HULL_01`). Silnik przyjął podłoże −113,05 (−63,05 = −113,05 + 50). Przyczyna pominięcia dwóch wyższych powierzchni nie jest ustalona. Materiały mają `disable_collision=false`, więc przyczyna nie leży w tej fladze. Hipotezy (niepotwierdzone): flagi poligonów spoza materiału albo różnica w orientacji trójkątów. Test rozstrzygający wymaga sprawdzenia flag poligonów w ZenKit.

**Wzorzec regresyjny:** `tests/native/waypoint-height-baseline.json` (Δ silnika dla każdego punktu i kotwicy). Ponowny przebieg porównuje Δ z wzorcem (`baseline_*`).

**Ostrzeżenie `Mesh: 1 bytes overflowed in section b020` (sekcja MATERIAL) — ustalone (2026-12-16).** Przyczyna leżała po stronie zapisu ZenKit: writer nie zapisywał bajtu `alpha_test`, który czytnik G2 oczekuje po podarchiwum MATERIAL. Naprawia to łatka `patches/zenkit/0010` (CHANGELOG, D2). Czytnik tylko zgłaszał objaw. Od 2026-12-16 odczyt zapisanego MSH w `import_obj_to_msh` i `msh_read_errors` zwraca każdy komunikat ERROR ZenKit i odrzuca plik (test `ZB-11: a MSH whose material section is shorter…`). Odczyt światów OLDWORLD i NEWWORLD nie zgłasza błędów (`reader_errors` pusta). Nie znaleziono wejścia, które wywołuje nadwyżkę na zapisanym MSH po łatce 0010, więc kontrola jest sprawdzona tylko na uszkodzonej kopii.

**Nie zrobione z Etapu 1 i kolejnych:** etapy 2–5 nie są zaczęte (rotacja, hierarchia, dźwięki, strefy, triggery, movery, kamery, efekty; podgląd 3D; geometria/BSP; praktyczne środowisko). Wizualny test z kontrolowaną kamerą nie istnieje. Dokumentacja EN (`HANDOVER_EN.md`) jest nieaktualna względem PL.

## 18. Etap 2 (partie 1 i 2), stan na 2026-12-13

**Potwierdzone w silniku** (Gothic II NK, kopia testowa, jeden zapis NEWWORLD z 16 obiektami testowymi, BIN_SAFE, ponowny odczyt i `vob_info`; wynik `build/stage2/20261213-165056/result.json`, 74 sprawdzenia PASS; skrypt `scripts/native/Invoke-Stage2Experiment.ps1`):
- **Obrót** (`rotate_object`, złożenie dwóch obrotów): wektory silnika `Right`, `Up`, `At` odpowiadają kolumnom 0, 1, 2 macierzy 3×3 zapisanej przez backend (kolumna j = `rotation[j]`, `rotation[3+j]`, `rotation[6+j]`). Konwencja „wiersze” daje 7 niezgodności, „kolumny” żadnej. Obiekt `ZB_S2_ROT_Y90` sprawdzony ręcznie: kolumna 0 = (0,0,−1), silnik = (0,0,−1).
- **Hierarchia** (`add_object` z `parent_id`): rodzic w silniku zgodny; pozycja w zapisie to pozycja świata w silniku (różnica ≤ 0,0005, to zaokrąglenie wyjścia silnika do 3 miejsc).
- **Przepięcie** (`reparent_object`): pozycja świata po przepięciu bez zmian, rodzic w silniku = nowy rodzic.
- **Kopia poddrzewa** (`duplicate_object`): dziecko kopii ma rodzica-kopię; całe poddrzewo przesunięte o offset; oryginał (pozycja i rodzic) bez zmian.
- **Światło** (`zCVobLight`): zasięg 777 odczytany w silniku.
- **Dźwięk** (`zCVobSound`): nazwa i promień.
- **Wyzwalacz** (`zCTrigger`): cel, liczba aktywacji, opóźnienia retrigger i fire.
- **Mover** (`zCMover`): czas otwarcia (`stay_open_time_sec`).
- **Kamera sekwencyjna** (`zCCSCamera`): czas całkowity i obiekt auto-ostrości.
- **Obiekt interaktywny** (`oCMobInter`): funkcja warunku, funkcja zmiany stanu, przedmiot.

**Ustalenie:** `duplicate_object` zachowuje nazwę źródła (potwierdzone offline: `find_vobs` dla dziecka zwraca oryginał i kopię). Test zmienia nazwy kopii po duplikacji, bo `vob_info` znajduje pierwszy VOb o danej nazwie. Do decyzji: czy backend ma nadawać unikalne nazwy kopiom.

**Nie potwierdzone w silniku** (brak deklaracji w nagłówkach Gothic API Addon, więc wtyczka nie może ich odczytać bez ręcznie ustalonych przesunięć):
- strefa mgły (`VZoneFog`) i strefa dalekiej płaszczyzny: brak deklaracji;
- kontroler cząsteczek (`VParticleEffectController`, klasa silnika `zCPFController`) i kontroler moverów (`VMoverController`): brak deklaracji;
- klatki kamery (`VCameraTrajectoryFrame`): pola klatki są w nagłówkach, odczyt listy klatek nie jest zaimplementowany;
- światło statyczne i dynamiczne (flagi `is_static`, `can_move`): wtyczka czyta `on` i `is_static`, test ich jeszcze nie ustawia;
- `VSoundDaytime`, `VZoneMusic` (pola częściowo w nagłówkach).

Dla klas z listy nieobjętych odczytem zapis i ponowny odczyt offline działają (testy jednostkowe), ale to nie jest potwierdzenie w silniku.

**Zmiany w wtyczce:** `vob_info` zwraca dodatkowo `parent`, `right`, `up`, `at` oraz pola klas: `light`, `sound`, `trigger`, `mover`, `cutscene_camera`, `interactive`. Przebudowa: `cmake --build build\integration-native-x86 --config Release --target zenbridge_plugin`.

**Gospodarka dyskiem:** wolne miejsce na C: 4,9 GB; usunięto dwa pośrednie zapisy (przez `DO_USUNIECIA`, po weryfikacji, że są odtwarzalne).

**Następny krok:** decyzja właściciela o sposobie odczytu klas bez deklaracji (ręczne przesunięcia z analizy binarnej Gothica albo rozszerzenie nagłówków). Etap 3 (podgląd świata dla agentów) nie został rozpoczęty.

## 19. Etap 3 (widok, rzut, wybór, raycast, bounding box), stan na 2026-12-13

**Potwierdzone w silniku** (Gothic II NK, kopia testowa, jeden zapis NEWWORLD z czterema VObami testowymi; wynik `build/stage3/20261213-191107/result.json`, 39 sprawdzeń: 38 PASS, 1 FAIL; skrypt `scripts/native/Invoke-Stage3Experiment.ps1`):
- **Kamera swobodna**: `cam_own` (własny VOb kamery, uśpiony, bez AI, wzór AST-World-Editor) + `cam_look` + `cam_info`; pozycja zgodna z zadaną (różnica 0,00004). Bez `cam_own` gra przesuwa kamerę między poleceniami.
- **Rzutowanie świat → ekran**: `project` przelicza punkt przez `camMatrix` (przestrzeń kamery), dopiero potem `zCCamera::Project`. Punkt na osi widzenia wypada w środku viewportu (800, 450). Ustalenie z helpera `GetProjection` w `z3d.h`.
- **Wybór po pikselu**: `pick` zwraca właściwy VOb dla każdego z czterech obiektów testowych (rzut → wybór, zgodne).
- **Raycast z geometrią i VObami**: `raycast` z flagami `164` (VOB_BBOX, STAT_POLY, POLY_NORMAL) trafia właściwy VOb (dystans 362–380). Długość wektora kierunku to zasięg promienia.
- **Bounding box**: `vob_bbox` daje osiem naroznikow w świecie; środek VOba w środku bboxa; rzut naroznikow daje prostokąt ekranowy zawierający rzut środka (4 obiekty).
- **Czysty obraz**: `suppress_menu` nie wystarcza; menu i HUD są widokami ekranu, potrzebne `screen_clear`. Zrzut (`build/stage3/20261213-175339/shot.png`) pokazuje świat bez menu i nakładek.
- **Stabilność zrzutu**: `shot` renderuje dwie klatki przed kopią bufora przedniego; szum między zrzutami bez zmian = 0 px.
- **Widoczność w wyborze** (`pick_grid`, 57600 próbek): liczy VObjy trafiane w siatce. To nie jest widoczność w renderze (patrz niżej).

**Mapowanie obrazu na rzut: potwierdzone** w pozie bez zasłonięcia (`docs/NATIVE_REGRESSION.md`, „Mapowanie obrazu na rzut etapu 3”): skala pozioma 1440/1600 (0,9), błąd środka 3–6 px, cztery obiekty; przebieg 194905, 39/39 PASS.

**Poprzedni stan (zamknięty):**
- **Mapowanie obrazu na rzut** (`image_projection_mapping`): w pozie testu obiekty etapu 3 nie zmieniają zrzutu (ON−OFF ≈ 0 px), choć wybór i raycast je trafiają. Kontrola renderowania (`docs/NATIVE_REGRESSION.md`, sekcja „Kontrola renderowania”): ten sam własny VOb kamery i te same ścieżki dodawania rysują obiekty w innej pozie (drzwi 37038 px, torch 1807 px przy szumie do 281 px). W pozie etapu 3 w centrum kadru leży duża ciemna bryła zasłaniająca punkt rzutu, także przy 150 jednostkach. Najpewniejsza przyczyna: zasłonięcie. Tożsamość bryły nieustalona. Hipoteza sektora nie jest potrzebna do wyjaśnienia danych, ale nie jest wykluczona.

**Ustalenia techniczne** (do zapamiętania):
- `zCCamera::Project` przyjmuje punkt w przestrzeni kamery; wynik to współrzędne pikselowe viewportu.
- `zCCamera::Project` i `PickScene` przy VObach przeniesionych przez `SetPositionWorld` nie zmieniają sektora rejestracji VOba: VOb wczytany z pliku przesunięty poza swój sektor nie był rysowany (hipoteza, nie potwierdzone).
- `vob_add_named` (nowy VOb z wizualizacją źródła, dodany do świata) — tego samego rodzaju obiekty dodane przez `vob_in_front` w regresji były rysowane; różnicę przyczyny nie ustalono.
- Zapisana pozycja VOba po `vob_place` nie zawsze jest żądaną (różnica do kilkudziesięciu jednostek przy fizyce); test korzysta z odczytu `vob_info`.

**Duplicate_object (zamknięcie ustalenia z etapu 2):** domyślne zachowanie nazw bez zmian; tryby `unique`, `prefix`, `map` i `remap_references` zaimplementowane w `src/offline/world_session.cc` i `command_api.cc`, test `duplicate_object naming modes and reference remapping inside the copied subtree`, pełny zestaw offline 99/99 PASS (43060 asercji). Opis w `docs/COMMANDS_OFFLINE.md`.

**Gospodarka dyskiem:** wolne miejsce na C: poniżej 5 GB (4,38 GB) po usunięciu 24 zapisów i 49 zrzutów z przebiegów roboczych (przez `DO_USUNIECIA`, po sprawdzeniu nazw). Zachowano dowody: `result.json` każdego przebiegu, zapis i zrzuty z przebiegu 191107 oraz zrzuty 174851 (menu) i 175339 (czysty świat).

**Nie rozpoczęte / otwarte:**
- Podgląd modeli (Etap 3, element priorytetu: podgląd modeli) — nie zrobiono.
- Odczyt klas bez deklaracji w nagłówkach (mgła, kontroler cząsteczek, kontroler moverów, klatki kamery, flagi świateł) — patrz sekcja 18 i `docs/KNOWN_LIMITATIONS.md`.
- Testy funkcjonalne triggerów, moverów, kamer (sama zawartość pól nie wystarcza).
- Etap 4 (geometria, materiały, kompilacja, ostrzeżenie ZenKit `Mesh: 1 bytes overflowed in section b020`) i Etap 5 — nie rozpoczęte.

**Następny krok:** zidentyfikować ciemną bryłę w pozie etapu 3 (pick bezpośrednio przed nią, albo przesunięcie obiektu ponad nią) i potwierdzić zasłonięcie; następnie powtórzyć test mapowania. Poprzedni opis: zbadać, dlaczego nowe VOby z wizualizacją nie są rysowane (test z kamerą gry przez inny mechanizm lub próbą `vob_in_front` z wizualizacją oCMobDoor z regresji; porównanie sektorów). Dopóki mapowanie obrazu nie jest potwierdzone, ograniczać się do deklaracji „rzut i wybór potwierdzone w silniku”.
