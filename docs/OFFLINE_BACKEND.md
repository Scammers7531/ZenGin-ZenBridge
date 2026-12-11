# Backend offline ZenBridge (`src/offline/`)

[English version](OFFLINE_BACKEND.en.md)

Stan na 2026-12-11. Opis tego, co faktycznie zbudowano, jak to zweryfikowano i czego nie wiadomo. Dla agenta przejmującego kod: [HANDOVER_OFFLINE_PL.md](HANDOVER_OFFLINE_PL.md).

## 1. Zakres

Komponent offline operuje na plikach `.ZEN` bez gry i bez silnika. Odczyt i struktura pochodzą z ZenKit (MIT, rewizja `b2fb9e19` z łatkami `patches/zenkit/`). Komponent dodaje:

- sesje światów tylko do odczytu, z trwałymi identyfikatorami VObów (`vob:N`, numeracja w kolejności DFS przy otwarciu);
- zapytania: podsumowanie, wyszukiwanie VObów (nazwa, typ, wizualizacja), hierarchia, szczegóły obiektu, WayNet i freepointy, materiały, geometria (liczności i bounding box), walidacja niezmienników;
- sesję edycji z raportem zmian: `begin_edit`, `commit_edit`, `rollback_edit`, `changes`. Zmiany poza sesją są odrzucane (`no_edit_session`);
- operacje: `set_property` (name, preset_name, visual, show_visual, cd_static, cd_dynamic, vob_static, position, rotation), `move_object`, `rotate_object`, `add_object` (tylko `zCVob`), `remove_object` (z ochroną przed usunięciem poddrzewa), `duplicate_object`;
- `compare_worlds` (tylko odczyt dwóch plików);
- `save_experimental` (domyślnie wyłączony, opis w §4).

Interfejs poleceń JSON: 24 polecenia, wykaz maszynowo czytelny przez `capabilities` lub `zenbridge-offline --catalog`.

## 2. Budowanie i testy

```sh
scripts/fetch-zenkit.sh                      # ZenKit b2fb9e19 + patches/zenkit (idempotentne, weryfikacja drzewa git)
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure   # testy offline
```

Zależności pobierane przez CMake (FetchContent, przypięte commity): nlohmann/json `9cca280a` (v3.11.3, MIT). Doctest pochodzi z podmodułu ZenKit (`vendor/doctest`).

Zweryfikowano: Linux x86_64, GCC 13.3.0, CMake 3.28.3, Ninja. Wynik: biblioteka i CLI kompilują się bez ostrzeżeń w kodzie ZenBridge; `zenbridge_offline_tests` 12 przypadków, 80 asercji, wszystkie zaliczone.

**Nie zweryfikowano:** kompilacji na Windows/MSVC (kod jest pisany z myślą o MSVC, ale bez testu nie deklarujemy zgodności), kompilacji Debug z sanitizerami, pracy na prawdziwych światach.

### Testy ZenKit (rewizja po łatkach)
`reference/ZenKit/build/test-zenkit`: 105 przypadków, 27 zaliczonych, 78 niezaliczonych. Wszystkie błędy to brak plików testowych (`./samples/...`, katalogi `samples/`), a nie błędy kodu. Dane testowe gry nie są dostępne w chmurze i nie mogą tu być pobierane.

## 3. Testy syntetyczne

Światy testowe są generowane w kodzie (`tests/offline/offline_tests.cc`) i zapisywane do katalogu tymczasowego. Nie korzystają z plików gry. Obejmują: liczności i hierarchię, deterministyczne identyfikatory, wyszukiwanie, wymóg sesji edycji, edycję z raportem, wycofanie, dodawanie/usuwanie/duplikację, odrzucanie błędnych danych (macierz nieortonormalna, odbicie z wyznacznikiem -1, nieznane pola, nieobsługiwane typy, pozycja poza zakresem), ścisłą walidację parametrów JSON, zapis eksperymentalny (odmowy) i porównanie światów.

Uwaga: test syntetyczny potwierdza logikę interfejsu, nie zgodność z grą.

## 4. Zapis eksperymentalny

`save_experimental` wymaga `enabled=true`, zapisuje tylko do **nowego** pliku, nie nadpisuje źródła i nie zapisuje, gdy sesja edycji jest aktywna.

Ustalenia z testów, dlaczego zapis jest ograniczony:
- **Potwierdzone:** świat syntetyczny bez geometrii (brak siatki i BSP), zapisany przez `World::save` i ponownie odczytany, powoduje awarię procesu (SIGSEGV w `zenkit::BspTree::load`). Dlatego zapis jest odrzucany z kodem `geometry_required`. Nie rozwiązano tego w ZenKit ani w ZenBridge; patrz też nierozstrzygnięte punkty w [research/2026-12-11-zenkit-fixes-and-matrix.md](research/2026-12-11-zenkit-fixes-and-matrix.md).
- **Potwierdzone:** ZenKit nie zachowuje typów VOb innych niż `zCVob` po zapisie i odczycie (`zCVobLevelCompo` wraca jako `zCVob`). Dlatego tworzenie obiektów ograniczono do `zCVob`.
- **Ryzyko:** ponowny odczyt weryfikacyjny odbywa się w tym samym procesie. Awaria ZenKit przy odczycie zapisanego pliku zakończy proces. Zapis pozostaje wyłączony domyślnie.
- Weryfikacja po zapisie porównuje tylko liczbę VObów i punktów WayNet. **Pełnej zgodności bajtowej ani round-trip na prawdziwych światach nie sprawdzono.**

## 5. Konwencje

- Identyfikatory: `vob:N` (VOby), `wp:N` (punkty WayNet, indeks w liście). `vob:N` nie zmienia się przy edycjach. Po `rollback_edit` świat wraca do pliku źródłowego, a identyfikatory są przypisywane ponownie w tej samej kolejności DFS.
- Pozycje w jednostkach ZenGin, współrzędne `[x, y, z]`, granica `|x| ≤ 1e7`.
- Macierz obrotu: 9 liczb, wierszami; `R^T R = I` i `det R = +1` (inaczej błąd `invalid_rotation`).
- `rotate_object`: obrót wokół osi świata (mnożenie z lewej), kąt w stopniach.
- `duplicate_object`: kopia w tym samym rodzicu z przesunięciem pozycji węzła głównego. Obiekty z danymi AI lub menedżerem zdarzeń są odrzucane (`duplicate_unsupported`), bo tych danych nie kopiujemy.
- Freepointy: punkty WayNet z flagą `free_point` (pole `WayPoint::free_point` w ZenKit). Ta definicja pochodzi z nagłówka ZenKit i nie została potwierdzona na danych gry.
- Kody błędów: `invalid_json`, `invalid_request`, `unknown_command`, `unknown_param`, `invalid_params`, `unknown_session`, `unknown_object`, `file_not_found`, `world_parse_failed`, `no_edit_session`, `edit_already_active`, `edit_active`, `unsupported_type`, `unknown_field`, `invalid_rotation`, `object_has_children`, `duplicate_unsupported`, `experimental_disabled`, `geometry_required`, `output_exists`, `output_is_source`, `verification_failed`, `internal_error`.

## 6. Czego nie ma

- Backend natywny, podgląd 3D, kamera, zaznaczanie i zrzuty ekranu (wymagania fundamentalne wizji; wymagają backendu natywnego lub ZenGin).
- Dodawanie VObów innych typów niż `zCVob`, edycja danych AI, animacji i wizualizacji innych niż mesh.
- Edycja geometrii, materiałów i WayNet (tylko odczyt).
- Trwały zapis (poza eksperymentem).
- Zgodność z Windows bez testów.

## 7. Licencje i pochodzenie

- ZenKit (MIT, © GothicKit Contributors). Łatki w `patches/zenkit/` są pochodnymi pracami ZenKit i zachowują licencję (`LICENSE-ZenKit.md`). Kod ZenBridge w `src/offline/` i `tests/offline/` nie kopiuje kodu ZenKit.
- nlohmann/json (MIT). Doctest (MIT, przez ZenKit).
- Nie użyto kodu z projektów bez licencji (AST-World-Editor, UnionProject) ani z SpacerNET. Wykaz: [REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- Licencja ZenBridge nie została wybrana.
