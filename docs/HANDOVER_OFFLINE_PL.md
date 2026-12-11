# Instrukcja przejęcia backendu offline ZenBridge (dla agenta lokalnego)

Stan na 2026-12-11. Dotyczy gałęzi `claude/project-thread-eq9gdp` (utworzonej z `682f997`). Obowiązują [AGENTS.md](../AGENTS.md) i [CLOUD_HANDOFF.md](CLOUD_HANDOFF.md). Opis komponentu: [OFFLINE_BACKEND.md](OFFLINE_BACKEND.md).

## 1. Co jest w repozytorium

- `scripts/fetch-zenkit.sh` — pobiera ZenKit w rewizji `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89`, inicjalizuje podmoduły (`vendor/doctest`, `vendor/libsquish`) i nakłada `patches/zenkit/*.patch`. Na końcu sprawdza drzewo git (`704de1a0794ee6b08a283613e730a88d785389eb`, 3 łatki).
- `CMakeLists.txt`, `src/offline/CMakeLists.txt`, `tests/offline/CMakeLists.txt` — build (C++20).
- `src/offline/` — biblioteka `zenbridge_offline` i program `zenbridge-offline`:
  - `vob_types.*` — nazwy typów VObów;
  - `world_session.*` — sesja świata, zapytania, edycja, raport zmian, zapis eksperymentalny, porównanie;
  - `command_api.*` — interfejs poleceń JSON (rejestr poleceń, walidacja parametrów, odpowiedzi błędów);
  - `cli_main.cc` — wejście wiersz po wierszu na stdin albo pojedyncze żądanie w argumencie.
- `tests/offline/offline_tests.cc` — testy syntetyczne (doctest).

## 2. Wymagania

- CMake ≥ 3.20, Ninja (lub inny generator), kompilator C++20 (GCC 13 zweryfikowano; MSVC 2022 powinien działać, nie testowano).
- Git z dostępem do github.com (`scripts/fetch-zenkit.sh`, FetchContent dla nlohmann/json).
- Nie są potrzebne: pliki gry, Gothic, Spacer, Union, uprawnienia administratora.

## 3. Odtworzenie w swoim środowisku

```sh
git fetch origin && git checkout claude/project-thread-eq9gdp
scripts/fetch-zenkit.sh                                  # na Windows: użyj Git Bash lub odpowiedników poleceń
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure
```

Oczekiwany wynik: `zenbridge_offline_tests` — 38 przypadków, 469 asercji, bez błędów. Testy ZenKit (`reference/ZenKit/build/test-zenkit`) mają 78 niezaliczonych przypadków z powodu braku danych testowych; to nie jest regresja ZenBridge.

Na Windows przy `core.autocrlf=true` sklonuj ZenKit z `git -c core.autocrlf=false` (patrz `patches/zenkit/README.md`), w przeciwnym razie łatki nie nałożą się.

## 4. Zakres implementacji (co jest, a co nie)

Zrobione i przetestowane syntetycznie (potwierdzone testami na danych syntetycznych, nie na grze): odczyt świata, hierarchia, wyszukiwanie, szczegóły obiektu i właściwości klas, WayNet (odczyt i pełna edycja punktów oraz krawędzi), freepointy jako `zCVobSpot` (hipoteza), materiały i geometria (liczności, bbox, analiza powierzchni), walidacja, sesja edycji z raportem, undo/redo, `set_property`, `move_object`, `rotate_object`, `add_object` (43 klasy), `remove_object`, `duplicate_object`, zaznaczenia i operacje masowe, wyszukiwanie przestrzenne i otoczenie, prefaby (eksport/import), katalog zasobów VDF/MOD, `compare_worlds`, interfejs JSON (60 poleceń), raycast/kolizje/rozmieszczanie, edycja materiałów, eksport tekstur i siatek, `backend_info`.

Zrobione, ale **niezweryfikowane na grze**: wszystko powyżej dla prawdziwych plików `.ZEN`. Tego nie testowano w chmurze.

Eksperymentalne i domyślnie wyłączone: `save_experimental` i `export_prefab` (wymagają `enabled=true`, zapisują tylko do nowych plików). Zapis jest weryfikowany odczytem w osobnym procesie; mimo to **nie potwierdzono go na prawdziwych światach** — uruchamiaj wyłącznie na kopiach, z oryginałem w trybie tylko do odczytu.

Nie zrobione: backend natywny, podgląd 3D, kamera, zrzuty ekranu, edycja materiałów i geometrii, dane AI i animacje, zapis trwały, pełne tworzenie `oCNpc` (jest tylko minimalny, eksperymentalny NPC). Wymaga lokalnej gry: potwierdzenie interpretacji freepointów, round-trip prawdziwych światów, `asset_info` i `check_world_assets` na prawdziwych VDF (mapowanie rozszerzeń to hipoteza), model typów/pozycji w przestrzeni świata.

## 5. Jak podłączyć backend natywny

Kontrakt jest w `command_api.cc` (`build_commands`). Backend natywny powinien:

1. Implementować te same nazwy poleceń i kody błędów (`errors.hh`).
2. Zachować identyfikatory `vob:N` jako identyfikatory obiektów w sesji, albo przetłumaczyć je w warstwie API.
3. Dodać rozróżnienie backendów wewnątrz `CommandApi` (np. `open_world` z polem `backend`), bez zmiany formatu odpowiedzi.

Nie kopiuj kodu z `src/native/` do `src/offline/` i odwrotnie. Komponenty mają wspólny kontrakt, nie wspólną implementację.

## 6. Następne kroki (propozycje)

1. Uruchomić `zenbridge-offline` na prawdziwym świecie z kopii gry (tylko odczyt) i zapisać wynik `summary`, `validate_world`, `waynet_summary` w `docs/research/`.
   Dodatkowo: `freepoint_report`, `asset_mount` + `check_world_assets` i `export_prefab`/`import_prefab` na kopii świata.
2. Wykonać round-trip `save_experimental` na kopii prawdziwego świata z geometrią (awaria odczytu pustego BSP jest już naprawiona łatką 0003) i porównać wynik z oryginałem.
3. Rozszerzyć rejestr właściwości klas (`class_properties.cc`) o kolejne klasy po sprawdzeniu ich na prawdziwych danych.
4. Zdecydować licencję ZenBridge (M0 w raporcie) przed dołączeniem pochodnych ZenKit do dystrybucji.

## 7. Zasady

- Nie modyfikuj `src/native/` ani komponentów lokalnego agenta.
- Nie nadpisuj plików źródłowych światów. Zapis wykonuj tylko do nowych plików w katalogu roboczym.
- Każde twierdzenie w raportach oznaczaj: hipoteza, test statyczny, potwierdzone.
