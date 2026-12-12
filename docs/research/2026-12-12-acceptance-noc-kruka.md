# Wyniki testów akceptacyjnych backendu offline na kopiach światów Noc Kruka (2026-12-12)

Stan: **potwierdzone** tylko dla pól oznaczonych jako odczytane z wyjścia CLI; **test statyczny** dla analizy przyczyn. Dane gry nie są publikowane: raport zawiera wyłącznie zagregowane liczby, identyfikatory błędów i kody.

## Środowisko i procedura

- Gałąź testowana: `claude/project-thread-eq9gdp`, rewizja `7b27c0c`. Nie scalano.
- Kompilacja: `cmake -S . -B build -G "Visual Studio 17 2022" -A x64 -DCMAKE_BUILD_TYPE=Release -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded`, cel `zenbridge-offline`. Wykonano w `sandbox/eq9gdp-test/build/`. Pierwsza próba zakończyła się błędem linkera LNK1104 (plik obiektowy zablokowany przez procesy MSBuild z wcześniejszych, przerwanych prób); po zakończeniu pozostałych procesów plik wykonywalny powstał. Smoke test `backend_info` zwrócił `protocol: 1`, backend `offline`.
- Testy: skrypt PowerShell 7 `scripts/acceptance-ps7-fallback.ps1` (ten sam protokół JSON-lines co `scripts/acceptance-real-worlds.py`). **Odstępstwo:** brak Pythona. Próba uruchomienia przenośnego Pythona 3.12 z `sandbox/tools-python/` została dwukrotnie zablokowana przez zabezpieczenie środowiska; nie obchodzono blokady.
- Wejścia: trzy KOPIE plików `OLDWORLD.ZEN`, `ADDONWORLD.ZEN`, `NEWWORLD.ZEN` z katalogu roboczego w `sandbox/`. Oryginały w `game/` nietknięte. Sumy SHA-256 wejść przed i po testach są identyczne.
- Nie zamontowano archiwów VDF, więc nie wykonano sprawdzeń zasobów (`check_world_assets`).

## Wyniki zbiorcze

| Świat | Otwarcie | Obiekty VOb | Korzenie | Waypointy | Krawędzie WayNet | Materiały | Nieznane klasy | Błędy walidacji | Ostrzeżenia | WayNet | Freepointy | Geometria | Zapis round-trip |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OLDWORLD | tak | 7986 | 3 | 1391 | 1743 | 543 | 0 | ≥20 | 6389 | tak | tak | tak | **nie** (`invalid_world`) |
| ADDONWORLD | tak | 10134 | 13 | 1510 | 1712 | 898 | 0 | ≥20 | 9241 | tak | tak | tak | **nie** (`invalid_world`) |
| NEWWORLD | tak | 22124 | 21 | 2792 | 3202 | 1263 | 0 | ≥20 | 22304 | tak | tak | tak | **nie** (`invalid_world`) |

Uwaga: skrypt zapisuje pierwsze 20 błędów walidacji, więc ich łączna liczba nie jest znana.

## Główny problem: walidacja odrzuca oryginalne światy

Wszystkie błędy walidacji to jeden typ: `macierz obrotu nie jest poprawnym obrotem`. Przykład z OLDWORLD (obiekt `vob:54`, zwykły `zCVob`): wiersze macierzy obrotu mają normę² ok. 1,0025, czyli odchylenie ok. 2,5·10⁻³ od ortonormalności.

- Przyczyna (**test statyczny**): `validate_rotation` w `src/offline/world_session.cc` (linia ok. 130) sprawdza `R^T R = I` z tolerancją `kOrthoTolerance = 1.0e-3f` (linia 36). Dane w pliku mają odchylenie ok. 2,5·10⁻³, czyli 2,5 raza powyżej progu.
- Skutek (**potwierdzone**): `save_experimental` odmawia zapisu, bo walidacja świata wejściowego zwraca błędy. Zapis nie został więc przetestowany. Round-trip oryginału bez zmian jest zablokowany.
- Czy odchylenie pochodzi z pliku, czy z ZenKit: **hipoteza**. Wartość jest zbyt duża jak na błąd zmiennoprzecinkowy float32 (ok. 10⁻⁷), więc to prawdopodobnie właściwość danych zapisanych przez edytor świata. Do rozstrzygnięcia wymaga porównania z wartościami w grze lub z ZenKit.
- Proponowany kierunek (decyzja właściciela): osobna tolerancja dla walidacji danych wejściowych (np. ostrzeżenie zamiast błędu dla odchylenia do ok. 1e-2) oraz osobne, ostrzejsze sprawdzenie dla edycji. Nie zmieniono tego w tym przebiegu.

## Co zostało sprawdzone poprawnie

- Otwarcie trzech światów przez `open_world` i odczyt podsumowania (`world_summary`) bez błędów.
- Brak nieznanych klas obiektów (`unknown_classes` puste dla wszystkich trzech).
- Analiza WayNet, raport freepointów i analiza geometrii zwróciły `ok` dla wszystkich trzech.
- Wejścia nie zostały zmodyfikowane (SHA-256 przed i po).

## Czego nie sprawdzono

- Zapis świata bez zmian i ponowny odczyt: zablokowany przez walidację (patrz wyżej).
- Zapis po kontrolowanej edycji kilku obiektów: nie wykonano, bo zależy od zapisu.
- Odczyt archiwów VDF, materiałów i zasobów (`check_world_assets`): nie montowano archiwów.
- Otwarcie wynikowego świata w Spacerze lub Gothicu: brak wyniku zapisu.
- Instancje Daedalusa i pliki DAT: nie objęto tym przebiegiem.

## Procedura odtworzenia

1. `git worktree add --detach sandbox/eq9gdp-test origin/claude/project-thread-eq9gdp`
2. `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.autocrlf GIT_CONFIG_VALUE_0=false bash scripts/fetch-zenkit.sh`
3. `cmake -S . -B build -G "Visual Studio 17 2022" -A x64 -DCMAKE_BUILD_TYPE=Release` oraz `cmake --build build --config Release --target zenbridge-offline`
4. Skopiować trzy światy z katalogu roboczego gry do `sandbox/acceptance-in/` (tylko kopie).
5. `pwsh -File scripts/acceptance-ps7-fallback.ps1 -Exe build/src/offline/Release/zenbridge-offline.exe -World <kopie...>`

## Następne kroki

- Ustalić tolerancję walidacji dla danych wejściowych (decyzja właściciela) i ponowić zapis round-trip.
- Zebrać pełną listę błędów walidacji (bez ograniczenia do 20).
- Uruchomić skrypt Pythonem, gdy będzie dostępny w środowisku, aby potwierdzić wynik w wersji referencyjnej.

## Rozszerzony przebieg (2026-12-12, ten sam build, PowerShell 7)

Skrypt: `scripts/acceptance-ps7-extended.ps1`. Wejścia: kopie trzech światów; archiwa VDF (Textures, Meshes, Anims, Sounds, Worlds) montowane tylko do odczytu z katalogu gry; skrypt `GOTHIC.DAT` wczytany przez `script_load`. SHA-256 wejść bez zmian.

**Pełna walidacja (bez limitu 20), błędy / ostrzeżenia:**

| Świat | Błędy | Ostrzeżenia | Typy błędów |
|---|---|---|---|
| OLDWORLD | 58 | 6389 | obrót ×57 (**potwierdzone**), krawędź do samej siebie ×1 |
| ADDONWORLD | 235 | 9241 | obrót ×235 |
| NEWWORLD | 211 | 22304 | obrót ×211 |

Ostrzeżenia: puste nazwy obiektów, `show_visual` bez nazwy wizualizacji, zduplikowane krawędzie WayNet (tylko OLDWORLD).

**Zasoby (`check_world_assets`, mapowanie rozszerzeń to heurystyka, status hipoteza):**
- OLDWORLD: 275 wizualizacji, 252 znalezione, 3 brakujące (`*.3DS` bez odpowiednika `*.MRM`).
- ADDONWORLD: 337 wizualizacji, 200 znalezionych, 121 brakujących.
- NEWWORLD: 407 wizualizacji, 369 znalezionych, 14 brakujących.
Brakujące pozycje w ADDONWORLD wymagają sprawdzenia, czy należą do archiwów, których nie zamontowano (Meshes_Addon, Textures_Addon itp.), i nie były montowane w tym przebiegu.

**Skrypty (`check_world_scripts`):** OLDWORLD 1325, ADDONWORLD 2356, NEWWORLD 3113 odwołań sprawdzonych. Brakujące odwołania dotyczą głównie efektów `C_PARTICLEFX` (np. `FIRE_HOT`, `TORCH`) oraz funkcji wyzwalaczy. Przyczyna prawdopodobna: załadowano tylko `GOTHIC.DAT`, a efekty cząsteczek są w `PARTICLEFX.DAT`. **Hipoteza**, do potwierdzenia po wczytaniu pozostałych plików DAT (`script_load` z `PARTICLEFX.DAT`, `FIGHT.DAT`, `MENU.DAT`, `SFX.DAT`, `MUSIC.DAT`, `CAMERA.DAT`).

**Cykl zapisu i edycji:**
- Zapis bez zmian: odmowa, `invalid_world` (walidacja wejścia).
- Edycja: `begin_edit`, `move_object` na 3 obiektach (+1 jednostka na osi X), `commit_edit` — przechodzi (**potwierdzone** na poziomie CLI).
- Zapis po edycji: odmowa, `invalid_world` (ta sama walidacja).
- Porównanie `compare_worlds` i ponowny odczyt wyniku: **nie wykonano**, bo nie powstał plik wyjściowy.
- Otwarcie wyniku w Spacerze lub Gothicu: **nie wykonano**.

**Wniosek:** odblokowanie zapisu wymaga poprawy tolerancji walidacji obrotu (patrz wyżej). Bez tego nie da się przejść do kroków zapis → ponowny odczyt → porównanie → otwarcie w grze.

**Procedura odtworzenia rozszerzonego przebiegu:**
```
pwsh -File scripts/acceptance-ps7-extended.ps1 -Exe build/src/offline/Release/zenbridge-offline.exe -World <kopie OLD/ADDON/NEW> -DataDir <katalog gry>\Data -ScriptsDat <GOTHIC.DAT> -OutDir sandbox/acceptance-out/extended
```

## Przebieg po poprawce walidacji (`fc8ecbd`, build z `build3/`, PowerShell 7)

Build: `zenbridge-offline` z `fc8ecbd` w `sandbox/eq9gdp-fc8/build3` (nlohmann_json z lokalnej kopii przy przypięciu `9cca280`; zwykła konfiguracja wisiała na klonowaniu z GitHuba). Smoke test `backend_info` zwrócił `protocol: 1`.

Zamontowano 12 archiwów (wszystkie VDF z `Data` poza `Speech1/2` i `Sounds_bird`), wczytano 7 plików DAT (GOTHIC, PARTICLEFX, FIGHT, MENU, SFX, MUSIC, CAMERA). SHA-256 wejść bez zmian.

**Walidacja (wszystkie przypadki):**
- OLDWORLD: 1 błąd (`krawędź łączy punkt z samym sobą`, WayNet), 4 ostrzeżenia (zduplikowane krawędzie WayNet do CASTLE_13, CASTLE_14, OW_PATH_148, OW_PATH_195). Błędy obrotu z poprzedniej wersji zniknęły.
- ADDONWORLD: 0 błędów, 0 ostrzeżeń.
- NEWWORLD: 0 błędów, 0 ostrzeżeń.

**Zasoby (`check_world_assets`, heurystyka mapowania rozszerzeń):** OLDWORLD 252 znalezione / 3 brakujące; ADDONWORLD 309 / 12; NEWWORLD 369 / 14.

**Zapis (`save_experimental`):**
- OLDWORLD: zapis bez zmian i zapis po edycji odrzucone przez `invalid_world` (walidacja przed zapisem, zgłaszany jest błąd z walidacji nadal widoczny w pamięci).
- ADDONWORLD i NEWWORLD: walidacja przechodzi, ale **weryfikacja po zapisie nie przechodzi** (`verification_failed`: zapisany świat różni się od stanu w pamięci; plik wyjściowy usunięto zgodnie z procedurą). To nowy, konkretny błąd do naprawy w backendzie.
- Edycja 3 obiektów (`begin_edit`, `move_object`, `commit_edit`) przechodzi na wszystkich trzech światach.
- Ponowny odczyt wyniku, porównanie i otwarcie w Spacerze lub Gothicu: **nie wykonano**, bo żaden zapis nie przeszedł weryfikacji.

**Skrypty (`check_world_scripts`):** wynik jest błędny: wszystkie odwołania są raportowane jako brakujące (1325/1325, 2356/2356, 3113/3113), także te oczywiste, jak instancje przedmiotów `ITFO_BOOZE` czy `ITMI_COAL` z GOTHIC.DAT. Mimo wczytania DAT katalog symboli wydaje się pusty dla tego sprawdzenia. **Błąd do zbadania** w `script_load` lub w `check_world_scripts`.

**Stan celów:**
- Pełny cykl (odczyt, zapis bez zmian, edycja, ponowny zapis, porównanie, otwarcie w grze): zablokowany na weryfikacji zapisu (ADDON, NEW) i walidacji (OLD).
- Zapis z kopii: brak wyniku do otwarcia w Spacerze lub Gothicu.

**Otwarte problemy dla koordynatora:**
1. Weryfikacja po zapisie zwraca różnicę między zapisanym światem a stanem w pamięci (ADDONWORLD, NEWWORLD). Potrzebny raport różnic (np. `compare_worlds` wejścia z wynikiem) i ustalenie, który obiekt się różni.
2. `check_world_scripts` oznacza wszystkie odwołania jako brakujące po wczytaniu DAT.
3. Krawędź WayNet łącząca punkt z samym sobą w OLDWORLD. Identyfikatora punktu nie zapisano w raporcie, do uzupełnienia.
4. Zduplikowane krawędzie WayNet (4 ostrzeżenia w OLDWORLD).
