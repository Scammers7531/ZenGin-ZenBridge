# Backend offline ZenBridge (`src/offline/`)

> **Dokument historyczny.** Opisuje wcześniejszy etap projektu i nie jest aktualną instrukcją. Aktualny stan: [README](../README.md), [PROJECT_STATUS.md](PROJECT_STATUS.md), [APP.md](APP.md).

[English version](OFFLINE_BACKEND.en.md)

Stan na 2026-12-11. Opis tego, co faktycznie zbudowano, jak to zweryfikowano i czego nie wiadomo. Dla agenta przejmującego kod: [HANDOVER_PL.md](HANDOVER_PL.md) (nadrzędny; starszy [HANDOVER_OFFLINE_PL.md](HANDOVER_OFFLINE_PL.md) pozostaje jako historia).

## 1. Zakres

Komponent offline operuje na plikach `.ZEN` bez gry i bez silnika. Odczyt i struktura pochodzą z ZenKit (MIT, rewizja `b2fb9e19` z łatkami `patches/zenkit/`). Komponent dodaje:

- sesje światów z trwałymi identyfikatorami VObów (`vob:N`, numeracja DFS przy otwarciu; id nie są ponownie używane);
- zapytania: podsumowanie, wyszukiwanie VObów (nazwa, typ, wizualizacja), hierarchia, szczegóły obiektu z właściwościami klasy, WayNet i freepointy (`zCVobSpot`), materiały, geometria (liczności, bbox), walidacja niezmienników VOb i WayNet;
- wyszukiwanie przestrzenne i analiza: `find_near`, `find_in_box`, `surroundings`, `geometry_analysis` (pola powierzchni, wielokąty zdegenerowane i z błędnymi indeksami);
- zaznaczenia i operacje masowe (`select`, `bulk_set_property`, `bulk_move`, `bulk_remove`, `bulk_duplicate`) — atomowe: błąd cofa całe wywołanie;
- katalog zasobów VDF/MOD (`asset_mount`, `asset_list`, `asset_info`, `asset_resolve`, `check_world_assets`) na `zenkit::Vfs`; `asset_info` czyta TEX, MRM, MDL, MDH, MDM i MAN; `asset_export` zapisuje do nowego pliku TEX→TGA (własna konwersja P8, bo `Texture::as_rgba8` dla P8 nie alokuje bufora — test statyczny kodu ZenKit), MRM→OBJ lub surowe bajty;
- kolizje i rozmieszczanie: `raycast` (trójkąty siatki, pełne przeszukanie), `find_overlaps` (bboxy VObów z pliku), `placement_check`, `place_on_ground`;
- więcej klas z właściwościami (zCMover, oCTouchDamage, zCEarthquake, kontrolery, itd.); kontrola integralności zapisu wykryła, że `speed` movera bez klatek kluczowych nie trafia do pliku (ZenKit zapisuje je tylko z klatkami) — `add_object`/`set_property` zwracają wtedy `warnings`, a odcisk pomija tę właściwość;
- edycja materiałów siatki: `set_material` (nazwa, tekstura, kolor, `smooth_angle`, flagi) z undo/redo;
- odcisk świata (`world_fingerprint`, `compare_worlds`, weryfikacja zapisu) obejmuje właściwości specyficzne dla klas oraz kolor i `smooth_angle` materiałów;
- `open_world` sprawdza plik najpierw w procesie potomnym z limitem czasu (**potwierdzone:** ZenKit zawiesza się na niektórych obciętych plikach ZEN, np. 398 B pliku testowego; nieobcięte wejścia zgłaszają `world_parse_failed`). ZenKit akceptuje też część obciętych plików bez błędu — brak błędu nie dowodzi kompletności pliku;
- sesję edycji z raportem zmian: `begin_edit`, `commit_edit`, `rollback_edit`, `changes`, oraz `undo`/`redo` (wywołanie masowe = jeden krok; nowa operacja kasuje stos redo). `rollback_edit` cofa tylko operacje bieżącej sesji — wcześniej zatwierdzone zmiany zostają (test regresyjny). Zmiany poza sesją są odrzucane (`no_edit_session`);
- operacje: `set_property` (pola wspólne oraz właściwości klas: światła, dźwięki, przedmioty, wyzwalacze, MOBy, drzwi, strefy i in.; lista przez `list_properties`), `move_object` (opcja `with_children`), `rotate_object`, `add_object` (44 klasy VOb, z właściwościami; `oCNpc` eksperymentalnie jako minimalny NPC z ostrzeżeniem), `remove_object`, `duplicate_object` (zachowuje klasę, przesuwa całe poddrzewo), WayNet (`add/remove/set_waypoint`, `connect/disconnect_waypoints`), prefaby (`export_prefab` — eksperymentalny, `import_prefab`);
- `compare_worlds` (tylko odczyt dwóch plików);
- `save_experimental` (domyślnie wyłączony, opis w §4).

Etap 5 dodał: analizę WayNet (`waynet_analysis`, `waypoint_path`, `waypoint_reachable`, `nearest_waypoints`, `waynet_export/import`), relacje VOb (`reparent_object`, `find_references`, `rename_object`, `group_objects`, `rotate_group`, `replace_in_property`, `copy_objects_from`), `batch` (`atomic`, `dry_run`, `stop_on_error`), `journal`/`replay`, `describe_command`, stronicowanie (`offset`/`has_more`), pole `protocol` i `id` w żądaniach, katalog VDF z priorytetami (`duplicates`, `compare_archives`, `extract`, `dependencies`, `thumbnail`, `create_archive`), indeksowanie przyrostowe oraz zapis przez `<plik>.zbtmp` z weryfikacją w procesie potomnym i atomową zmianą nazwy. Pełny wykaz: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md). Wszystko to zweryfikowano wyłącznie na danych syntetycznych (test statyczny/jednostkowy), nie na prawdziwych światach.

Interfejs poleceń JSON: 126 poleceń (stan po etapie 11) (kontrakt: [NATIVE_BACKEND_CONTRACT.md](NATIVE_BACKEND_CONTRACT.md), `backend_info`), wykaz maszynowo czytelny przez `capabilities` lub `zenbridge-offline --catalog`.

## 2. Budowanie i testy

```sh
scripts/fetch-zenkit.sh                      # ZenKit b2fb9e19 + patches/zenkit (idempotentne, weryfikacja drzewa git)
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure   # testy offline
```

Zależności pobierane przez CMake (FetchContent, przypięte commity): nlohmann/json `9cca280a` (v3.11.3, MIT). Doctest pochodzi z podmodułu ZenKit (`vendor/doctest`).

Zweryfikowano (**potwierdzone** na danych syntetycznych): Linux x86_64, GCC 13.3.0, CMake 3.28.3, Ninja; `zenbridge_offline_tests` 29 przypadków, 375 asercji, wszystkie zaliczone, także w buildzie ASan+UBSan. GitHub Actions (`.github/workflows/offline-ci.yml`): `linux-gcc-release`, `linux-gcc-asan-ubsan` i `windows-msvc-release` (windows-2022, MSVC) zakończyły się sukcesem dla commitu `d976510`; nowsze commity zweryfikuje kolejny przebieg CI.

**Nie zweryfikowano:** pracy na prawdziwych światach i prawdziwych archiwach VDF/MOD (wszystko poniżej jest testowane wyłącznie na danych syntetycznych), działania procesu weryfikacji zapisu na Windows poza testami CI.

### Testy ZenKit (rewizja po łatkach)
`reference/ZenKit/build/test-zenkit`: 105 przypadków, 27 zaliczonych, 78 niezaliczonych. Wszystkie błędy to brak plików testowych (`./samples/...`, katalogi `samples/`), a nie błędy kodu. Dane testowe gry nie są dostępne w chmurze i nie mogą tu być pobierane.

## 3. Testy syntetyczne

Światy testowe są generowane w kodzie (`tests/offline/offline_tests.cc`) i zapisywane do katalogu tymczasowego. Nie korzystają z plików gry. Obejmują: liczności i hierarchię, deterministyczne identyfikatory, wyszukiwanie, wymóg sesji edycji, edycję z raportem, wycofanie, dodawanie/usuwanie/duplikację, odrzucanie błędnych danych (macierz nieortonormalna, odbicie z wyznacznikiem -1, nieznane pola, nieobsługiwane typy, pozycja poza zakresem), ścisłą walidację parametrów JSON, zapis eksperymentalny (odmowy) i porównanie światów.

Uwaga: test syntetyczny potwierdza logikę interfejsu, nie zgodność z grą.

## 4. Zapis eksperymentalny

`save_experimental` wymaga `enabled=true`, zapisuje tylko do **nowego** pliku, nie nadpisuje źródła i nie zapisuje, gdy sesja edycji jest aktywna.

Ustalenia z testów, dlaczego zapis jest ograniczony:
- **Potwierdzone:** awaria (SIGSEGV w `BspTree::load`) przy odczycie zapisanego świata bez geometrii była błędem ZenKit: pusty BSP był odczytywany jako jeden węzeł z losowym zakresem wielokątów (potwierdzone ASan). Naprawia to `patches/zenkit/0003-…`; po poprawce round-trip przechodzi także pod ASan/UBSan. Zabezpieczenie `geometry_required` usunięto.
- **Potwierdzone:** to nie utrata typu przez ZenKit — `VirtualObject::type` jest ustawiane tylko przy odczycie, a przy zapisie klasę wyznacza typ dynamiczny obiektu. ZenBridge tworzy obiekty jako właściwe podklasy ZenKit (fabryka w `vob_types.cc`); test przechodzi dla wszystkich 43 klas.
- **Weryfikacja w osobnym procesie (potwierdzone testami):** po zapisie plik jest odczytywany przez `zenbridge-offline --fingerprint` w procesie potomnym z limitem czasu. Awaria, przekroczenie czasu lub różnica odcisków (VOby, WayNet, siatka, BSP — kanonicznie, bez zależności od kolejności) usuwa plik wynikowy i zwraca błąd (`verification_crashed`, `verification_failed`).
- Odcisk nie obejmuje pól specyficznych dla klas, `dataRaw` ani zgodności bajtowej. **Pełnej zgodności ani round-trip na prawdziwych światach nie potwierdzono.**

## 5. Konwencje

- Identyfikatory: `vob:N` (VOby), `wp:N` (punkty WayNet, indeks w liście). `vob:N` nie zmienia się przy edycjach. Po `rollback_edit` świat wraca do pliku źródłowego, a identyfikatory są przypisywane ponownie w tej samej kolejności DFS.
- Pozycje w jednostkach ZenGin, współrzędne `[x, y, z]`, granica `|x| ≤ 1e7`.
- Macierz obrotu: 9 liczb, wierszami; `R^T R = I` i `det R = +1` (inaczej błąd `invalid_rotation`).
- `rotate_object`: obrót wokół osi świata (mnożenie z lewej), kąt w stopniach.
- `duplicate_object`: kopia w tym samym rodzicu z przesunięciem pozycji węzła głównego. Obiekty z danymi AI lub menedżerem zdarzeń są odrzucane (`duplicate_unsupported`), bo tych danych nie kopiujemy.
- Freepointy: **poprawiona interpretacja (hipoteza do potwierdzenia na danych)** — flaga `WayPoint::free_point` w ZenKit oznacza tylko „punkt z listy głównej WayNet”, a freepointy gry to obiekty `zCVobSpot` (FP_*). Raport: `freepoint_report`. WayNet zapisuje wyłącznie punkty z flagą w liście głównej oraz krawędzie; punkt bez flagi i bez krawędzi byłby po zapisie utracony, dlatego walidacja to wykrywa.
- Pozycje VObów są (hipoteza) w przestrzeni świata, więc przesunięcie rodzica nie przesuwa potomków automatycznie: używaj `with_children` albo duplikacji/importu poddrzewa (te przesuwają całe poddrzewo).
- Kody błędów: `invalid_json`, `invalid_request`, `unknown_command`, `unknown_param`, `invalid_params`, `unknown_session`, `unknown_object`, `file_not_found`, `world_parse_failed`, `no_edit_session`, `edit_already_active`, `edit_active`, `unsupported_type`, `unknown_field`, `invalid_rotation`, `object_has_children`, `duplicate_unsupported`, `experimental_disabled`, `output_exists`, `output_is_source`, `verification_failed`, `internal_error, `verifier_unavailable`, `invalid_world`, `write_failed`, `verification_crashed`, `waypoint_exists`, `waypoint_has_edges`, `edge_exists`, `edge_not_found`, `asset_not_found`, `catalog_empty`, `mount_failed`, `empty_prefab`.

## 6. Czego nie ma

- Backend natywny, podgląd 3D, kamera, zaznaczanie i zrzuty ekranu (wymagania fundamentalne wizji; wymagają backendu natywnego lub ZenGin).
- `oCNpc`: tworzony tylko jako minimalny NPC (instancja, nazwa, pozycja; reszta pól zerowa); round-trip potwierdzony wyłącznie syntetycznie, zachowanie w grze nieznane; brak duplikacji NPC. Edycja danych AI, animacji i wizualizacji innych niż mesh.
- Pola specyficzne dla klas poza zarejestrowanymi w `class_properties.cc`; edycja geometrii i materiałów.
- Informacje o modelach/teksturach z `asset_info` (TEX/MRM/MDL) przez ZenKit — niezweryfikowane na prawdziwych zasobach; ZenKit odczytuje je w tym samym procesie.
- Trwały zapis (poza eksperymentem).
- Zgodność z Windows: kompilacja MSVC w CI zakończona sukcesem, ale uruchomienie na prawdziwych danych nie było testowane.

## 7. Licencje i pochodzenie

- ZenKit (MIT, © GothicKit Contributors). Łatki w `patches/zenkit/` są pochodnymi pracami ZenKit i zachowują licencję (`LICENSE-ZenKit.md`). Kod ZenBridge w `src/offline/` i `tests/offline/` nie kopiuje kodu ZenKit.
- nlohmann/json (MIT). Doctest (MIT, przez ZenKit).
- Nie użyto kodu z projektów bez licencji (AST-World-Editor, UnionProject) ani z SpacerNET. Wykaz: [REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- Licencja ZenBridge nie została wybrana.
