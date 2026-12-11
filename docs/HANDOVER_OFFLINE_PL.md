# Instrukcja przejęcia backendu offline ZenBridge (dla agenta lokalnego)

Stan na 2026-12-11. Dotyczy gałęzi `claude/project-thread-eq9gdp` (utworzonej z `682f997`). Obowiązują [AGENTS.md](../AGENTS.md) i [CLOUD_HANDOFF.md](CLOUD_HANDOFF.md). Opis komponentu: [OFFLINE_BACKEND.md](OFFLINE_BACKEND.md).

## 1. Co jest w repozytorium

- `scripts/fetch-zenkit.sh` — pobiera ZenKit w rewizji `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89`, inicjalizuje podmoduły (`vendor/doctest`, `vendor/libsquish`) i nakłada `patches/zenkit/*.patch`. Na końcu sprawdza drzewo git (`4920380078d4e39198e0085006792595e9e0bcd3`).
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

Oczekiwany wynik: `zenbridge_offline_tests` — 12 przypadków, 80 asercji, bez błędów. Testy ZenKit (`reference/ZenKit/build/test-zenkit`) mają 78 niezaliczonych przypadków z powodu braku danych testowych; to nie jest regresja ZenBridge.

Na Windows przy `core.autocrlf=true` sklonuj ZenKit z `git -c core.autocrlf=false` (patrz `patches/zenkit/README.md`), w przeciwnym razie łatki nie nałożą się.

## 4. Zakres implementacji (co jest, a co nie)

Zrobione i przetestowane syntetycznie: odczyt świata, hierarchia, wyszukiwanie, szczegóły obiektu, WayNet (odczyt), materiały i geometria (liczności, bbox), walidacja, sesja edycji z raportem, `set_property`, `move_object`, `rotate_object`, `add_object` (`zCVob`), `remove_object`, `duplicate_object`, `compare_worlds`, interfejs JSON.

Zrobione, ale **niezweryfikowane na grze**: wszystko powyżej dla prawdziwych plików `.ZEN`. Tego nie testowano w chmurze.

Eksperymentalne i domyślnie wyłączone: `save_experimental`. Odrzuca światy bez geometrii, bo ZenKit ulega awarii przy ponownym odczycie takiego pliku. Nie uruchamiaj go na prawdziwych światach bez kopii zapasowej i bez testu w grze.

Nie zrobione: backend natywny, podgląd 3D, kamera, zaznaczanie, zrzuty ekranu, edycja WayNet/materiałów/geometrii, dane AI i animacje, zapis trwały, typy VObów inne niż `zCVob` przy tworzeniu.

## 5. Jak podłączyć backend natywny

Kontrakt jest w `command_api.cc` (`build_commands`). Backend natywny powinien:

1. Implementować te same nazwy poleceń i kody błędów (`errors.hh`).
2. Zachować identyfikatory `vob:N` jako identyfikatory obiektów w sesji, albo przetłumaczyć je w warstwie API.
3. Dodać rozróżnienie backendów wewnątrz `CommandApi` (np. `open_world` z polem `backend`), bez zmiany formatu odpowiedzi.

Nie kopiuj kodu z `src/native/` do `src/offline/` i odwrotnie. Komponenty mają wspólny kontrakt, nie wspólną implementację.

## 6. Następne kroki (propozycje)

1. Uruchomić `zenbridge-offline` na prawdziwym świecie z kopii gry (tylko odczyt) i zapisać wynik `summary`, `validate_world`, `waynet_summary` w `docs/research/`.
2. Zbadać przyczynę awarii przy odczycie zapisu bez geometrii w ZenKit (patrz `research/`), potem odblokować `save_experimental` dla światów z geometrią i wykonać round-trip na kopii.
3. Ustalić z właścicielem, które typy VObów poza `zCVob` mają być tworzone i jak zachować ich dane.
4. Zdecydować licencję ZenBridge (M0 w raporcie) przed dołączeniem pochodnych ZenKit do dystrybucji.

## 7. Zasady

- Nie modyfikuj `src/native/` ani komponentów lokalnego agenta.
- Nie nadpisuj plików źródłowych światów. Zapis wykonuj tylko do nowych plików w katalogu roboczym.
- Każde twierdzenie w raportach oznaczaj: hipoteza, test statyczny, potwierdzone.
