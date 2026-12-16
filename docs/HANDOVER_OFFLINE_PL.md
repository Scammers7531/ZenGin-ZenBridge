# Instrukcja przejęcia backendu offline ZenBridge (dla agenta lokalnego)

> **Dokument historyczny.** Opisuje wcześniejszy etap projektu i nie jest aktualną instrukcją. Aktualny stan: [README](../README.md), [PROJECT_STATUS.md](PROJECT_STATUS.md), [APP.md](APP.md).

> **Dokument historyczny (2026-12-11).** Aktualne przekazanie projektu: [HANDOVER_PL.md](HANDOVER_PL.md). Liczby i statusy poniżej mogą być nieaktualne.

Stan na 2026-12-11, gałąź `claude/project-thread-eq9gdp` (utworzona z `682f997`, bez zmian w `main` i `src/native/`). Obowiązują [AGENTS.md](../AGENTS.md) i [CLOUD_HANDOFF.md](CLOUD_HANDOFF.md). Opis komponentu: [OFFLINE_BACKEND.md](OFFLINE_BACKEND.md). Pełny wykaz poleceń (generowany): [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md). Kontrakt dla backendu natywnego: [NATIVE_BACKEND_CONTRACT.md](NATIVE_BACKEND_CONTRACT.md).

Oznaczenia wiarygodności: **potwierdzone** (test na danych syntetycznych lub dowód z ASan/CI), **test statyczny** (analiza kodu), **hipoteza**. Nic poniżej nie zostało potwierdzone na prawdziwych światach Gothica.

## 1. Co jest w repozytorium

- `scripts/fetch-zenkit.sh` — pobiera ZenKit (`b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89`), podmoduły i nakłada `patches/zenkit/*.patch` (12 łatek); sprawdza drzewo git `56d5cd5269ef157d50a51270275f48873ea16008`.
- `src/offline/` — biblioteka `zenbridge_offline` i program `zenbridge-offline`:
  - `world_session.*` — sesja świata: zapytania, edycja z undo/redo, zapis eksperymentalny, analiza przestrzenna, relacje obiektów;
  - `command_api.*` — interfejs JSON (103 poleceń, walidacja, batch, dry-run, dziennik);
  - `class_properties.*` — typowane właściwości klas VOb; `vob_types.*` — fabryka 44 klas;
  - `fingerprint.*` — odcisk świata (VOby z właściwościami klas, WayNet, siatka z materiałami, BSP) i różnice;
  - `waynet_analysis.*` — graf WayNet; `asset_catalog.*` — archiwa VDF/MOD i konwersje zasobów;
  - `process.*` — procesy potomne z limitem czasu (izolowane odczyty); `cli_main.cc` — wejście JSON.
- `tests/offline/offline_tests.cc` — 63 przypadki, 28089 asercji (dane syntetyczne, test wydajności na 20 tys. VObów).
- `.github/workflows/offline-ci.yml` — Linux/GCC, Linux ASan+UBSan, Windows/MSVC (standardowe darmowe runnery).
- `scripts/gen-offline-commands-doc.py` — generuje `docs/COMMANDS_OFFLINE.md`.

## 2. Kompilacja

Wymagania: CMake ≥ 3.20, kompilator C++20 (GCC 13, MSVC 2022), Git z dostępem do github.com. Gothic, Spacer i uprawnienia administratora nie są potrzebne.

```sh
git fetch origin && git checkout claude/project-thread-eq9gdp
git config --global core.autocrlf false          # Windows: inaczej łatki ZenKit się nie nałożą
scripts/fetch-zenkit.sh                          # Windows: Git Bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure
python scripts/gen-offline-commands-doc.py       # odświeżenie COMMANDS_OFFLINE.md
```

Zależności pobierane przy konfiguracji: nlohmann/json v3.11.3 (FetchContent, przypięty commit). Do przeniesienia całego środowiska do jednego folderu wystarczy skopiować `reference/ZenKit`, `build/_deps` i narzędzia (CMake/Ninja) — nie sprawdzano trybu w pełni offline (hipoteza).

## 3. Wyniki testów (2026-12-11)

- Linux/GCC 13 Debug i Release: 45/63 przypadki, 28089 asercji — **potwierdzone**.
- ASan+UBSan (lokalnie i w CI): wszystkie przypadki zaliczone — **potwierdzone**. ASan wykrył w trakcie prac: dangling reference (`std::minmax`), odczyt poza zakresem w `BspTree::load` (łatka 0003), odczyt poza zakresem w `Mesh::save` przy niespójnych indeksach cech (obejście: walidacja przed zapisem).
- Windows/MSVC (windows-2022) w CI: kompilacja i testy zielone dla poprzednich commitów; po każdym pushu sprawdzaj wynik CI (makra Windows `near`/`far` już raz zepsuły build).
- Wydajność, Release, syntetyczny świat 20 tys. VObów + 10 tys. wielokątów + 5 tys. waypointów: wyszukiwania i raycast w milisekundach, odcisk świata ~150 ms, cofnięcie 2000 przesunięć < 1 ms (po optymalizacji indeksowania: wcześniej 14 s). Pomiary są wypisywane przez test „performance on a synthetic large world”.

## 4. Zaimplementowane funkcje (potwierdzone na danych syntetycznych)

Zapytania i analiza: podsumowanie, wyszukiwanie z paginacją, hierarchia, szczegóły z właściwościami klas, materiały, geometria, analiza geometrii (pola, wielokąty błędne), `find_near`/`find_in_box`/`surroundings`, `raycast`, `find_overlaps` (bboxy z pliku), `placement_check`, walidacja VOb/WayNet/siatki.

Edycja (sesja edycji, undo/redo, atomowość, dry-run): `set_property` (pola wspólne + właściwości 30+ klas), `move/rotate_object`, `add_object` (44 klasy, `oCNpc` eksperymentalnie), `remove/duplicate_object`, `reparent_object`, `rename_object` z aktualizacją odwołań, `find_references`, `group_objects`, `rotate_group`, `replace_in_property`, zaznaczenia i operacje masowe, `place_on_ground`, prefaby (`export_prefab`/`import_prefab`), `copy_objects` między sesjami, `set_material`.

WayNet: pełna edycja punktów i krawędzi, `waynet_analysis` (duplikaty, błędne krawędzie, izolowane, składowe), `nearest_waypoints`, `waypoint_path`, `waypoint_reachable`, eksport/import JSON (`zenbridge-waynet-1`).

Zasoby: wielokrotne montowanie VDF/MOD z priorytetami, duplikaty i nadpisania, porównanie archiwów, `asset_info` (TEX, MRM, MDL, MDH, MDM, MAN), eksport TEX→TGA i MRM→OBJ, miniatury, zależności tekstur, `check_world_assets`, bezpieczna ekstrakcja (płaskie nazwy, brak nadpisywania), tworzenie archiwów VDF (eksperymentalne).

Interfejs: `batch` (atomic, dry_run, stop_on_error), `dry_run` pojedynczych poleceń, `journal`/`replay`, `describe_command` z przykładem, `backend_info`, wersja protokołu (`protocol` w żądaniu), identyfikator żądania `id`, strukturalne błędy.

Bezpieczeństwo: `open_world` sprawdza plik w procesie potomnym z limitem czasu; zapis przez plik tymczasowy `*.zbtmp`, weryfikacja odczytem w osobnym procesie, odcisk z właściwościami klas, rename dopiero po sukcesie, brak nadpisywania i brak zapisu do źródła; walidacja przed zapisem.

## 5. Ograniczenia i nierozwiązane problemy

- **Zapis jest eksperymentalny i domyślnie wyłączony** (`enabled=true`). Brak potwierdzenia na prawdziwych światach i w grze.
- Odcisk nie obejmuje `dataRaw`, `originalPose`, danych AI/menedżera zdarzeń, bajtowej zgodności ani chunków nieznanych ZenKit. Analiza statyczna kodu ZenKit: [docs/research/2026-12-11-zenkit-raw-fields.md](research/2026-12-11-zenkit-raw-fields.md); dowód wymaga prawdziwych światów.
- ZenKit: obcięte pliki ZEN potrafią zawiesić odczyt (potwierdzone dla pliku testowego) lub zostać odczytane bez błędu; `Texture::as_rgba8` dla P8 nie alokuje bufora (test statyczny — obejście własne); `Mesh::save` bez kontroli zakresu indeksów cech; `speed` movera bez klatek kluczowych nie jest zapisywany (zachowanie formatu, ostrzeżenie w API); `WayNet::load` dereferuje wskaźnik zerowy przy uszkodzonym wpisie waypointu (**potwierdzone** pod ASan na zmutowanym pliku testowym, `WayNet.cc:33`) — proces główny jest chroniony przez sprawdzenie w procesie potomnym (awaria, limit czasu lub kod wyjścia ≠ 0 daje `world_parse_failed`); łatki do ZenKit nie dodano, bo zmieniłaby sumę drzewa git sprawdzaną przez skrypt.
- **Nieznane klasy obiektów (test statyczny kodu `ReadArchive::read_object` + test syntetyczny):** ZenKit pomija obiekt nieznanej klasy (np. klasy modów) wraz z jego poddrzewem i tylko loguje błąd, więc przy zapisie taki obiekt znika, a odcisk tego nie wykrywa (obie strony go nie mają). Backend przechwytuje te komunikaty: `summary.unknown_classes` wymienia klasy, a `save_experimental` odmawia (`unknown_classes_would_be_lost`), dopóki nie podano `allow_class_loss=true`.
- `oCNpc`: tylko minimalny NPC (instancja, nazwa, pozycja); round-trip potwierdzony syntetycznie, zachowanie w grze nieznane, brak duplikacji NPC.
- Pozycje VOb są traktowane jako przestrzeń świata (**hipoteza**); `move_object` ma `with_children`, duplikacja/import przesuwają całe poddrzewo.
- Odwołania między obiektami wykrywane po tekstowych właściwościach klas równych nazwie (**hipoteza**).
- Analiza geometrii i `raycast` to matematyka na trójkątach siatki świata, z indeksem siatki XZ dla dużych siatek (≥4000 wielokątów; wynik zgodny z pełnym przeszukaniem na 300 losowych promieniach) i bez fizyki ZenGin; `find_overlaps` używa bboxów z pliku (obiekty dodane w sesji ich nie mają).
- Mapowanie wizualizacji na pliki (3DS→MRM, MDS→MDL, MMS→MMB, TGA→-C.TEX) to heurystyka.
- Brak: backendu natywnego, kamery, zrzutów, podglądu 3D, konwersji do 3DS/FBX (OBJ i TGA są wystarczające dla agentów), edycji geometrii, skompilowanych list freepointów.

## 6. Do sprawdzenia lokalnie z Gothikiem (procedura)

Automatyczny przebieg po prawdziwych światach: `python3 scripts/acceptance-real-worlds.py --exe <zenbridge-offline> --world-dir <katalog> [--vdf <Worlds.vdf>] [--save --out-dir <katalog>]` (raport JSON; pliki wejściowe nie są zmieniane).

Zawsze na kopii; oryginały tylko do odczytu.
1. `open_world` na kopii prawdziwego świata (np. `NEWWORLD.ZEN`); zapisz `world_summary`, `validate_world`, `waynet_analysis`, `freepoint_report`, `geometry_analysis`.
2. `begin_edit` → drobna zmiana → `commit_edit` → `save_experimental(enabled=true)` do nowego pliku. Sprawdź `verification.differences == 0`, następnie `compare_worlds` oryginał vs wynik oraz ponowny `save_experimental` z wyniku (powtarzalność).
3. Wczytaj zapisany świat w Spacer.NET/grze: czy się otwiera, czy VOby/WayNet/światło są nienaruszone.
4. `asset_mount` wszystkie VDF (`DATA/*.vdf`, `*.mod`) z priorytetami, `check_world_assets`, `asset_duplicates`, `asset_info` na kilku TEX/MRM/MDL/MAN, `asset_export` TEX→TGA (porównaj obraz z grą).
5. Potwierdź interpretację freepointów (`zCVobSpot` FP_* vs flaga WayNet), pozycje w przestrzeni świata dla dzieci VOb, zachowanie referencji po `rename_object`, hipotezę zwycięzcy przy konflikcie archiwów.
6. Dopiero po tych testach rozważ zmianę statusu zapisu z „eksperymentalny”.

## 7. Integracja z backendem natywnym

Kontrakt: [NATIVE_BACKEND_CONTRACT.md](NATIVE_BACKEND_CONTRACT.md). Backend natywny implementuje te same nazwy poleceń i kody błędów, formaty id (`vob:N`, `wp:<nazwa>`, `mat:<indeks>`), `backend_info` (z mapą `features`) i zwraca `unsupported_by_backend` dla niezaimplementowanych poleceń. Zarezerwowane: `camera_get`, `camera_set`, `screenshot`, `pick_object`, `select_in_view`, `live_world_attach`, `render_info`. Nie kopiuj kodu między `src/native/` a `src/offline/`; wspólny jest tylko kontrakt. Dodanie nowego polecenia: rejestracja w `command_api.cc` (`add(...)`), test, odświeżenie `COMMANDS_OFFLINE.md`.

## 8. Użyty kod i licencje

- ZenKit (MIT, © GothicKit Contributors) — rewizja `b2fb9e1`, łatki w `patches/zenkit/` (pochodne, MIT); libsquish i doctest z podmodułów ZenKit (MIT).
- nlohmann/json 3.11.3 (MIT).
- Phoenix Studio (MIT, rewizja `016bef0`) — przeanalizowany, **kodu nie skopiowano** (własna implementacja TEX→TGA/OBJ).
- Nie użyto kodu z projektów bez licencji (AST-World-Editor, UnionProject). SpacerNET_Union/Interface i Gothic API nie były adaptowane w tym etapie (wymagają silnika). Licencja ZenBridge nie została wybrana. Szczegóły: [../THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## 9. Zasady

- Nie modyfikuj `src/native/`, `main` ani gałęzi agenta lokalnego bez uzgodnienia.
- Nie nadpisuj światów źródłowych; zapisuj do nowych plików.
- Twierdzenia oznaczaj: hipoteza, test statyczny, potwierdzone.
- W metadanych commitów nie umieszczaj identyfikatorów modeli.
