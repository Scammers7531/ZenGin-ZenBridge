# Status projektu

**Cel nadrzędny: ukończenie ZenBridge 1.0 ([GOAL.md](../GOAL.md)). Stabilne wydanie 1.0 nie ogłoszone; opublikowany jest kandydat [1.0.0-rc.1](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1).** Etapy 1–5 wg GOAL.md; stan każdego poniżej. Znane błędy i plan: [HANDOVER_PL.md](HANDOVER_PL.md) oraz kolejka [ROADMAP.md](ROADMAP.md). Macierz zgodności: [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md).

## Stan na 2026-12-27 (kandydat 1.0.0-rc.1 po niezależnym audycie, opublikowany jako Pre-release)

Wyniki i ograniczenia: [RC_REPORT.md](RC_REPORT.md). Odpowiedź na każde znalezisko audytu: [AUDIT_RESPONSE_2026-12-25.md](AUDIT_RESPONSE_2026-12-25.md).

- **Audyt:** 8 znalezisk (A-01–A-08) sprawdzonych w kodzie i zamkniętych.
- **Zgodność ze Spacerem [gra]:** 25 z 25 obszarów z dowodem z gry; ze 143 funkcji 107 potwierdzonych w grze, 25 testem, 11 nie dotyczy pracy agenta ([SPACER_PARITY_AUDIT.md](SPACER_PARITY_AUDIT.md)).
- **Pełna regresja 2026-12-26/27 na commicie `4b93eab`:** 55 pozycji, wszystkie zaliczone za pierwszym razem, w tym kompilacja OLDWORLD, NEWWORLD i ADDONWORLD oraz 30 i 100 podmian światów.
- **Pakiet RC:** zbudowany z `4b93eab`, sprawdzony w izolacji (22/22) i w prawdziwej instalacji (20/20 [gra]), SHA-256 `28f135fb…`. Do publikacji przebudowano go z numerem wersji i dokumentacją 1.0.0-rc.1; program, silnik offline i wtyczka bez zmian. Suma opublikowanej paczki jest na stronie wydania.
- **Publiczna paczka RC1 sprawdzona 2026-12-27 [gra]:** pobrana anonimowo z wydania, SHA-256 `8adb7985…` zgodne, zainstalowana w wyczyszczonym środowisku poza repozytorium. Tryb `stdio`, HTTP i panel przeszły cykl otwarcie, edycja, podgląd, zapis, ponowne otwarcie; żaden proces nie wczytał modułu spoza paczki i Windows, a 435 plików oryginalnej gry się nie zmieniło. Znalezione dwie drobne wady panelu naprawiono po RC1 ([CHANGELOG.md](../CHANGELOG.md)).
- **Dowody poleceń:** 243 polecenia, każde ze sprawdzonym skutkiem; 61 operacji krytycznych ma komplet wymaganych poziomów ([API_TESTS.md](API_TESTS.md)).
- **Pozostaje przed wydaniem 1.0:** test odbiorczy na kopii GO3 i decyzja właściciela.

## Stan na 2026-12-25 (przed audytem, commit `1d578bc`)

Pełny raport gotowości z wynikami i instrukcją dla audytora: [RC_REPORT.md](RC_REPORT.md).

- **Zamknięte od 2026-12-21 [gra]:** A05 i A13 (`scenario_uncompiled_indoor.py` 25/25), F05 (`diag_light_sectors.py` 19/19), I06 (`oCNpc` w ZEN, `scenario_npc_zen.py` 21/21), zapis PFX do `.DAT` (`scenario_pfx_dat.py` 12/12), skutki poleceń API w silniku (`scenario_api_engine.py` 52/52), G-14 i G-18 powtórzone (15, 14, 13, 9 i 22 sprawdzenia).
- **Po pierwszej regresji naprawiono dwa błędy programu** (pola `anim_mode`, `bias`, `ambient`; podłoże liczone na liściach drzew, [CHANGELOG.md](../CHANGELOG.md)). Dlatego powtórzono ją w całości.
- **GUI:** audyt wszystkich zakładek dokończony ([GUI_AUDIT.md](GUI_AUDIT.md)), postęp długich operacji, otwarcie warsztatu NEWWORLD 46 s.
- **P1 materiałów naprawione [gra]:** kompilacja nie cofa już zmienionych właściwości materiałów; test z kontrolą negatywną `scenario_material_state.py` 49/49. Naprawione też trzy wycieki wtyczki i materiały bez tekstury ([CHANGELOG.md](../CHANGELOG.md)).
- **Pełna regresja 2026-12-24/25 na commicie `1d578bc`:** 46 testów, wszystkie zaliczone za pierwszym razem. Obejmuje kompilację OLDWORLD, NEWWORLD i ADDONWORLD w grze.
- **Pokrycie:** 214 poleceń API, każde ma dowód w grze (159) albo w pakiecie testów (55) (`scripts/app/command_coverage.py`). Każde edytowalne pole obiektów porównano z pamięcią gry (`scenario_engine_fields.py`: 383 z 386 zgodne, wyjątki w [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)). Opcjonalne parametry sprawdza `suite_params.py` (81); znalezione przez niego błędy programu są naprawione.
- **P1 naprawione:** instalator nie może już skasować gry ani cudzych danych ([INSTALLER_SAFETY.md](INSTALLER_SAFETY.md)), bramka w CI dla PowerShella 5.1 i 7.
- **G-10:** na granicy regionu może powstać widoczna krawędź; świat do wydania przeliczaj w całości ([KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)).
- **Pozostaje przed wydaniem 1.0:** niezależny audyt kodu, test praktyczny na kopii GO3, poprawki po nich i decyzja właściciela o wydaniu.

## Stan na 2026-12-21 (kandydat 1.0 w przygotowaniu; wydanie nie ogłoszone)

- **P2 z audytu commita `230afe7` zamknięte [gra]:** trwałość wyniku samej kompilacji regionalnej (zapis bez pełnej kompilacji i otwarcie z dysku) potwierdzona na domu (216/216) i na siatce płytek z granicami cech (291/291), z dowodem kolejności w wywołaniach i w logu wtyczki i kontrolą negatywną dowodu. Szczegóły: [CHANGELOG.md](../CHANGELOG.md) 2026-12-21.
- **Pakiet testów API [pakiet]:** sześć zestawów offline (queries 113, editing 243, assets 84, world 109, scripts 78, geometry 100 sprawdzeń) z niezależnymi wyrocznią; opis i granice: [API_TESTS.md](API_TESTS.md). Pokrycie poleceń: `scripts/app/command_coverage.py`. Polecenia symulacji silnika (`engine_*`) sprawdzono w grze 2026-12-22 (sekcja wyżej).
- **Nowe funkcje 1.0:** A05 (`save_world uncompiled`), I04 (zakładka Spawn, `spawnlist_spacernet.txt`), F05 (`STATIC_LIGHT_NO_PORTAL`), A13 (`bsp_summary.mode`), `script_patch_dat` (PFX/instancje bez kompilatora; zgodność w grze niepotwierdzona), postęp operacji w GUI, import 3DS/OBJ w GUI. A05, A13 i F05 wymagają jeszcze scenariusza w grze (`scenario_uncompiled_indoor.py` napisany, nieuruchomiony).
- **Regresja NEWWORLD i ADDONWORLD na nowej wtyczce [gra]:** 34/34.
- **Test statyczny:** `tests/app` (z `test_datpatch` 19, `test_region_persistence` 28, `test_region_compare` 67), `ctest` 2/2.
- **Otwarte w dniu 2026-12-21, zamknięte do 2026-12-22 (sekcja wyżej):** oCNpc i zapis PFX w grze (sonda `diag_npc_template.py` napisana, nieuruchomiona), G-14 i G-18 jako powtarzalne scenariusze, scenariusz API w grze dla poleceń `engine_*`, audyt zakładek GUI do końca, pomiar otwarcia warsztatu geometrii na NEWWORLD, pakiet RC i instalator.

## Stan na 2026-12-20 (G-10 zamknięte)

- **G-10 potwierdzone w grze:** kompilacja regionalna światła: poza regionem 0,0, wnętrze zgodne z pełną kompilacją w granicach szumu, brak wycieku map w 30 powtórzeniach, zapis i ponowne otwarcie bez zmian (po poprawce 2026-12-21 uszkodzenia pamięci cech po zapisie: dom `mid` 131/131, `vertex` 118/118, siatka płytek 180/180, pamięć z przeplatanymi regionami i zapisem 163/163, scenariusz 10/10, prawdziwy świat OLDWORLD w trybie `vertex` 65/65). Szczegóły i granice (region nie jest szybszy od pełnej kompilacji): [CHANGELOG.md](../CHANGELOG.md), [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md).
- **Test statyczny:** `tests/app` 283/283.

## Stan na 2026-12-20 (sesja 1.0: testy, miejsce na dysku)

- **Test statyczny:** `tests/app` 210/210 (przenośny Python `build/tools-python/python.exe`); audyt macierzy 25/25 (CHANGELOG 2026-12-20).
- **Miejsce na dysku (po audycie z 2026-12-20):** 5 563 MB wolne na C: (minimum 5 GB z zadania osiągnięte; próg 2 GB z AGENTS.md pkt 7 przekroczony). W tej części zweryfikowano i usunięto ok. 1,6 GB odtwarzalnych artefaktów (`20261220-batch-C/D/E`, manifesty w `build/cleanup/`). Nieustalona przyczyna: wzrost wolnego miejsca o ok. 3,7 GB około 12:11 (zob. CHANGELOG). Cel 8–10 GB wymaga decyzji właściciela, pytanie zbiorcze w [ROADMAP.md](ROADMAP.md), sekcja zgód.
- **Nie potwierdzone w tej części:** G-10 (oświetlenie w pudle i wycieki map), G-18 (powtarzalny test PFX), G-14 (pełna weryfikacja deszczu), audyt GUI w przeglądarce, regresje w grze, kandydat 1.0. Stan i dowody z poprzedniej części: sekcja niżej i [HANDOVER_2026-12-18.md](HANDOVER_2026-12-18.md).

## Stan na 2026-12-16 (etap geometrii i kompilacji, gałąź robocza)

- **Potwierdzone w grze** (`scripts/app/scenario_geometry.py`): agent przez API modyfikuje geometrię poziomu, kompiluje siatkę, BSP, portale i oświetlenie, zapisuje wynik i otwiera go ponownie w oryginalnym Gothic II — na kopii OLDWORLD, na domu zbudowanym od zera i na świecie nieskompilowanym. Zakres i granice: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
- **Potwierdzone w grze (2026-12-17):** każda operacja edycji (materiał, UV, przesuwanie, OBJ, usuwanie), właściwości materiałów przez rekompilację i zapis, `GHOSTOCCLUDER` w renderingu. Wspólny przebieg pięciu części bez OLDWORLD: 76/76.
- **Potwierdzone w grze (2026-12-17):** rekompilacja przez API także na największych światach: NEWWORLD (461 tys. poligonów, 154 sektory, 7880 lightmap) i ADDONWORLD (316 tys., 74 sektory, 5586 lightmap) — wszystkie sektory zachowane z nazwami, zapis zweryfikowany bez różnic, 23 288 / 10 134 obiektów i 2959 / 1510 waypointów nietknięte, nowa bryła widoczna z teksturą, trafiana promieniem i blokująca bohatera. Przebieg `--only newworld,addonworld`: 34/34, ok. 90 minut. Pierwsza próba znalazła błąd: jeden z 1400 materiałów NEWWORLD ma nazwę będącą 89-znakową ścieżką z dysku twórców, a warsztat dopuszczał 63 znaki (limit 255, test regresji).
- **Ograniczenia ujawnione przez te testy:** kompilator odrzuca zdegenerowane poligony (dwa materiały sektorowe NEWWORLD po jednym trójkącie znikają); oświetlenie liczone ponownie różni się od oryginału (ADDONWORLD jaśniejszy). Szczegóły: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
- **Test statyczny:** testy geometrii źródłowej w `tests/app/`, regresja łatki ZenKit 0016 w `tests/offline/`.
- **Otwarte na kolejne etapy:** zachowanie nieznanych klas i pól, dystrybucja, niezależny test modderski innym agentem.

## Stan na 2026-12-16 (Public Beta)

- Stan rewizji `1f65fc1` wraz z uporządkowaną dokumentacją jest publikowany na `main` jako **Public Beta**: wersja rozwojowa do wypróbowania. Bez taga i bez wydania; 1.0 nie jest ogłoszone.
- Instrukcja uruchomienia: [README.md](../README.md). Ograniczenia: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
- Dalsza praca (geometria poziomu i kompilacja) toczy się na gałęzi roboczej i nie jest częścią bety.

## Stan na 2026-12-16 (etap API dla agentów)

- **Potwierdzone w grze** (kopia Khorinis, `scripts/app/scenario_agent.py`): klatka z kamerą, rewizją i identyfikatorami obiektów; mapowanie piksel ↔ punkt przy czterech kamerach i rozdzielczościach 1600×900, 1280×720, 1024×768; rozróżnienie obiektu widocznego, zasłoniętego i poza kadrem; automatyczne kadrowanie; podgląd modelu; ocena miejsca i automatyczne postawienie pięciu obiektów na podłożu; synchronizacja prostych zmian bez przeładowania świata; polecenia symulacji. Pomiary w [CHANGELOG.md](../CHANGELOG.md).
- **Test statyczny:** każde polecenie backendu offline i wtyczki jest udostępnione albo wyłączone z powodem (`src/app/zenbridge/catalog.py`, testy w `tests/app/`, także w CI).
- **Otwarte na kolejne etapy:** kompilacja geometrii i portale, zachowanie nieznanych pól, dystrybucja, niezależny test modderski innym agentem.

## Stan na 2026-12-16 (etap integracji)

- **Potwierdzone:** ZenBridge działa jako jeden program ([APP.md](APP.md)). Pełny scenariusz agenta w Gothic II na kopii Khorinis (otwarcie, podgląd, edycja obiektów i WayNetu, undo/redo, zapis, ponowne otwarcie, awaria backendu i silnika, zamknięcie) przechodzi: `scripts/app/scenario.py`, 54/54. GUI sprawdzone ręcznie w przeglądarce, łącznie z zaznaczaniem obiektu kliknięciem w klatkę.
- **Test statyczny:** testy programu na atrapach (`tests/app/`) oraz z prawdziwym backendem na syntetycznym świecie.
- **Otwarte na kolejne etapy:** kompilacja geometrii i portale, zachowanie nieznanych pól, analiza obrazu dla agentów, odświeżanie podglądu bez ponownego wczytywania całego świata.

## Stan na 2026-12-16 (etap stabilizacji podstaw)

- **Potwierdzone:** pięć kolejnych cykli edycja–zapis–ponowne otwarcie w Gothic II po 19/19 (NEWWORLD ×3, OLDWORLD, ADDONWORLD, na kopiach); akceptacja offline 3/3 na oryginalnych światach; w silniku także undo/redo (`zCVob`, `zCMover`), prefab, reparent i `save_world` wtyczki (ZB-17, ZB-18).
- **Test statyczny:** zestaw offline 136/136 przypadków, 44 349 asercji (bez przypadku `stage 11: performance`).
- **Audyt ZB-01–ZB-30:** każde ustalenie ma poprawkę; szczegóły w [CHANGELOG.md](../CHANGELOG.md) z 2026-12-16, granice w [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
- **Otwarte na kolejne etapy:** zachowanie nieznanych klas i pól przy zapisie, kompilacja geometrii poziomu i portale, pełna integracja backendów, podgląd dla AI, środowisko przenośne, pozostałe obszary macierzy zgodności.

## Historia: stan na 2026-12-13 (etapy GOAL.md)

> Zapis historyczny. Część opisanych tu braków została od tego czasu usunięta.

Oznaczenia dowodów zgodnie z [AGENTS.md](../AGENTS.md): **potwierdzone** (działający silnik lub prawdziwe dane, z procedurą), **test statyczny** (kod, build, walidator), **hipoteza**.

**Etap 1 — stabilizacja backendu offline (w toku)**
- Backend `zenbridge-offline`: 126 poleceń. Zestaw testów offline: 99 przypadków, 99/99 PASS, 43 060/43 060 asercji — ponowny przebieg po zmianie domyślnego formatu na BIN_SAFE (**test statyczny**; zob. [CHANGELOG.md](../CHANGELOG.md) z 2026-12-13).
- Walidator BIN_SAFE `scripts/validate/binsafe_validate.py`: 15/15 testów (**test statyczny**).
- Domyślny format `save_experimental` to **BIN_SAFE** (zmiana 2026-12-13, zob. [DECISIONS.md](DECISIONS.md)). Format `binary` i `ascii` dostępne jawnie.
- Otwarte: ostrzeżenie ZenKit `Mesh: 1 bytes overflowed in section b020` (chunk MATERIAL) przy zapisie; różnice bajtowe BIN_SAFE względem oryginału (HANDOVER §8.16) — bool, `colorAniList`, wersja `zCCamTrj_KeyFrame`.

**Etap 2 — obiekty (w toku)**
- **Potwierdzone w grze — dźwięk otoczenia w zasięgu gracza** (`OW_WINDCAVE3`, NEWWORLD): `is_running` 1 w 8 próbkach. Wcześniejsze zero dotyczyło innego obiektu o tej samej nazwie (wybór po nazwie), nie błędu odczytu. **Potwierdzone:** archiwum silnika (`vob_archive_at`) daje wartości zgodne z offline dla światła, dźwięku i kamery (B7). Zob. [CHANGELOG.md](../CHANGELOG.md), 2026-12-13.
- **Potwierdzone w grze — odtwarzanie kamery fabularnej do końca** (`TIMEDEMO`, 0–30 s): pozycja kamery to splajn Hermite przez klatki w zegarze `act_time_cam`, błąd średni 0,04 j. Wcześniejsze rozbieżności wynikały z opóźnienia między dwoma odczytami. Zob. [CHANGELOG.md](../CHANGELOG.md), 2026-12-13.
- **Obrót obiektu (etap 2, punkt 1):** potwierdzony. Macierz po obrocie offline jest identyczna z odczytem z silnika (różnica 0).
- **Hierarchia (etap 2, punkt 2, częściowo):** w silniku potwierdzone: przepięcie jednego dziecka (rodzic i pozycja), kopia poddrzewa (korzeń), prefabrykat (korzeń i zasięg). Otwarte: pozycja dzieci w silniku, poddrzewa z wieloma dziećmi.
- **Strefy (etap 2, punkt 3, częściowo):** zapis `range_center` strefy `zCZoneZFog` potwierdzony w silniku (`fogRangeCenter`) i zmienia jasność kadru o 4,7 poziomu (szum pomijalny; kierunek do wyjaśnienia). `oCZoneMusic` i `zCZoneVobFarPlane`: wartości zgodne offline i w silniku (bez oceny efektu na obraz). Otwarte: semantyka `range_center`.
- **Światło (B1, nierozstrzygnięty):** flaga `on` dociera do silnika (`turnedOn` 1→0 w archiwum). Efekt na obraz nie wykryty w trzech pozach (różnica 0,05–0,10 przy szumie ±0,3–0,4). Hipoteza do sprawdzenia: światła dynamiczne nie zmieniają oświetlenia geometrii świata; test wymaga obiektu dynamicznego w kadrze.
- **Mover po zmianie stanu koła (B6):** ruch movera nie zależy od `on_state_change_function` (potwierdzone kopią z pustą funkcją). Otwarte: użycie przez NPC.
- **Wolne miejsce na C:** 2,44 GB (poniżej progu 5 GB, powyżej 2 GB). Nie uruchamiam przebiegów zapisujących światy, dopóki nie zwolni się miejsce.
- **Potwierdzone w grze — zmiana stanu obiektu interaktywnego** (koło `MOBNAME_WHEEL`, NEWWORLD): stan 0→1 ustawiony przez silnik i utrzymany; powiązany mover `EVT_VINOKELLEREI_MOVER` zmienił stan 2→1→0. **Nie potwierdzone:** czy ruch wynika z skryptu `on_state_change`, i użycie przez NPC. Zob. [CHANGELOG.md](../CHANGELOG.md), 2026-12-13.
- **Potwierdzone w grze — emisja efektu cząsteczkowego po wyzwalaczu** (`STARGATE_EDGES.PFX`, NEWWORLD): instancja istnieje przed wywołaniem, po `pfx_trigger` liczba cząsteczek rośnie 35→545 w 6 s. **Nie potwierdzone:** dźwięk otoczenia (`OW_CROW`: `soundIsRunning` 0 przy `start_on` 1) oraz rozbieżność promienia i głośności offline vs silnik. Zob. [CHANGELOG.md](../CHANGELOG.md), 2026-12-13.
- **Potwierdzone w grze** (kopia testowa, eksperyment `Invoke-Stage2Experiment.ps1`, 74 sprawdzenia PASS): konwencja orientacji, hierarchia, kopiowanie poddrzewa, odczyt zasięgu światła, dźwięku, triggera, `stay_open_time` moverów, kamery fabularnej i pól obiektu interaktywnego. To jest **odczyt** właściwości, nie test działania.
- **Potwierdzone w grze** (`Invoke-EditCycle.ps1`): pełny cykl edycji dla NEWWORLD, OLDWORLD i ADDONWORLD — przesunięcie, zmiana nazwy i pozycji, dodanie VOba z istniejącą wizualizacją, `show_visual`, dodanie i usunięcie obiektu, WayNet; zapis BIN_SAFE i odczyt w oryginalnym silniku. Otwarte: przesunięcie Y punktu WayNet (hipoteza: punkt pod podłożem).
- **Potwierdzone w grze — start odtwarzania kamery fabularnej** (`TIMEDEMO`, NEWWORLD): `started` 0→1, `csTime` rośnie monotonicznie (0,2→10,9 s w 12 s). Pozycja kamery idzie trasą klatek, ale z opóźnieniem czasowym (hipoteza: inny zegar odtwarzania). **Nie potwierdzone:** zgodność czasowa pozycji i odtworzenie do końca (30 s). Zob. [CHANGELOG.md](../CHANGELOG.md), 2026-12-13.
- **Potwierdzone w grze — sygnał triggera do celu** (`EVT_DOOR_PALSECRETCHAMBERTRIGGER` → mover `EVT_DOOR_PALSECRETCHAMBER`): cel przechodzi 2→1→0. Licznik roboczy `countCanBeActivated` 1→0 i blokada ponownej aktywacji potwierdzone w drugim przebiegu. Zob. [CHANGELOG.md](../CHANGELOG.md), 2026-12-13.
- **Potwierdzone w grze — ruch movera** (`EVT_XARDAS_SECRET_01`, kopia NEWWORLD; `Invoke-MoverFunctionalTest.ps1`): po `mover_trigger` stan 2→1 (otwieranie), klatka 0→1 w ok. 11 s, potem stan 0 (otwarty). Zob. [CHANGELOG.md](../CHANGELOG.md), 2026-12-13.
- Test działania światła (`scripts/native/Invoke-LightFunctionalTest.ps1`, `on=false` na VObie `MYLIGHT`): zapis potwierdzony w pliku, ale **wynik w obrazie nierozstrzygnięty** — szum między zrzutami bazowymi przewyższa różnicę po wyłączeniu światła (dwa przebiegi, zob. [CHANGELOG.md](../CHANGELOG.md), 2026-12-13). Do zbadania: stabilność zrzutów.
- **Nie wykonano** pozostałych testów działania w grze: aktywacja triggerów, ruch moverów między klatkami, odtwarzanie kamer fabularnych, dźwięk, efekty cząsteczkowe, interakcje.
- Brakujące deklaracje (fog, kontroler cząsteczek, kontroler moverów, klatki kamer, flagi statyczne światła): patrz [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

**Etap 3 — podgląd świata dla agentów AI (częściowo)**
- **Potwierdzone w grze** (kopia testowa, 1600×900; eksperyment etapu 3, 39/39 PASS, przebieg 194905): sterowanie kamerą własną, rzutowanie (`project`), wybór (`pick`), raycast, bounding box i jego rzut na ekran, widoczność w siatce `pick_grid`, czysty obraz po `screen_clear`. Mapowanie obrazu na rzut: skala poziomo 0,9 (bufor przechwytu 1440×900), błędy 3,36–5,95 px — **tylko w jednej pozie, bez zasłonięcia, przy jednej rozdzielczości**.
- **Nie zrobione**: jedno polecenie zwracające obraz, parametry kamery, listę obiektów z identyfikatorami i bbox; stabilne identyfikatory niezależne od nazw; rozróżnienie widoczności od trafień raycastu w pełnym zakresie; automatyczne ustawianie kamery przy obiekcie; podgląd modeli przed umieszczeniem; weryfikacja mapowania na wielu pozach i rozdzielczościach.

**Etap 4 — geometria i kompilacja (nierozpoczęty)**
- Potwierdzone: bez zmian siatka i BSP zachowują bajty w zapisie (łatka ZenKit `0007`, `mesh_preserved`); zmiany materiałów i UV zapisują się w `binsafe` (`scenario_mesh_edits.py` w grze), a zapis zmienionej siatki w `ascii` i `binary` jest odmawiany (`mesh_reserialization_blocked`).
- Nie zrobione: naprawa serializacji MeshAndBsp przy zmianie siatki, wyjaśnienie `b020`, kompilacja BSP i oświetlenia przez funkcje ZenGin.

**Etap 5 — praktyczne środowisko (nierozpoczęty, z elementami gotowymi)**
- Gotowe: 126 poleceń offline i 38 poleceń wtyczki natywnej (`zenbridge-plugin`); harness `scripts/native/` z obsługą okien modalnych.
- Nie zrobione: ujednolicony interfejs dla agentów nad backendem offline i natywnym, zasoby (TEX, MDS/MDL, MRM, PFX), mody i VDF, spawn i NPC, pakiet przenośny (`dist/` nie zbudowany), przykładowy cykl edycji lokacji z weryfikacją po zapisie.

**Miejsce na dysku:** ostatni pomiar 3,97 GB wolnego miejsca na C: (poniżej progu 5 GB z AGENTS.md; powyżej progu wstrzymania 2 GB). Do ponownego pomiaru przed dużymi operacjami.

## Historia: stan po etapie chmurowym (2026-12-12)
- Backend offline `zenbridge-offline`: 126 poleceń, testy syntetyczne (Debug 96 przypadków, ASan/LSan, CI Linux/Windows), pakiet Windows ze źródłami do odtworzenia kompilacji bez sieci.
- **Potwierdzone na prawdziwych światach (agent lokalny):** odczyt i walidacja OLDWORLD/ADDONWORLD/NEWWORLD, edycja 3 obiektów. **Niepotwierdzone:** zapis (`verification_failed` dla ADDONWORLD/NEWWORLD na buildzie `fc8ecbd`; diagnostyka dodana), otwarcie wyniku w Spacerze/Gothicu.
- Backend natywny (podgląd 3D): prace agenta lokalnego na osobnych gałęziach; integracja: [INTEGRACJA_GALEZI.md](INTEGRACJA_GALEZI.md).

## Historia: stan przygotowania (2026-12-11)

### Wykonano i zweryfikowano
- Przygotowano przekazanie do pracy w chmurze: [CLOUD_HANDOFF.md](CLOUD_HANDOFF.md) (stan, wyniki, referencje z rewizjami i licencjami w [REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json), zadania bez gry).
- Trzy próby testu natywnego w kopii gry: plugin się ładuje i instaluje hook, ale pętla gry nie jest obserwowana; OLDWORLD nie został wczytany. **Brak porównania natywnego z ZenKit** ([raport](research/2026-12-11-engine-test-attempt.md)).
- Historia Git zachowana; lokalny `main` zawiera prace przygotowawcze (fast-forward, bez push).
- Bajtowo zgodna kopia testowa Gothic II 2.6 (435 plików, 3 993 244 597 B; SHA-256).
- Współdzielony toolchain przeszedł `scripts/verify-toolchain.ps1` (VS Build Tools 17.14.46, MSVC 14.44.35207, SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1).
- **Światy testowe**: GothicVDFS 2.6 wypakował 10 plików ZEN (NK: NEWWORLD, OLDWORLD, ADDONWORLD; G2 klasyczny: NEWWORLD, OLDWORLD, DRAGONISLAND; 4 prefaby) do `sandbox/worlds/` z SHA-256 i pochodzeniem; `Worlds*.vdf` niezmienione.
- **Odczyt ZenKit 1.3.0** (MIT, x64) — 6/6 pełnych światów bez ostrzeżeń; liczby obiektów zgodne z niezależnym czytnikiem `bsdump`.
- **Zapis ZenKit** — sprawdzony round-trip: na Windows wymaga łatki (`strftime`), a po niej zmienia dane (klucze dźwięków/moverów, packed zCVob, `colorAniList`, wersje wizualizacji, indeksy wielokątów); uszkodzenia narastają z każdym zapisem. Szczegóły: [badanie](research/2026-12-11-zenkit-worlds.md).
- **Przyczyny różnic zapisu ZenKit** ustalone w kodzie (15 pozycji; rzeczywista utrata: indeksy wielokątów NK, bitpole zCVob, `colorAniList`, nieznane klasy, a dla silnika prawdopodobnie błędne klucze). Przeanalizowano natywny zapis i edycję w SpacerNET_Union oraz hybrydę ZenKit + ZenGin: [badanie](research/2026-12-11-native-save-spacernet.md).
- Rekomendacja architektury (hybryda, bez przesądzania o własnej warstwie zapisu): [ARCHITECTURE.md](ARCHITECTURE.md).
- Dokumentacja PL/EN, prototyp badawczy `research/zenkit-probe/`.

### Nie wykonano lub nie zweryfikowano (stan z 2026-12-11; patrz wyżej)
- Brak kodu produktu (CLI, parser, zapis ZEN).
- Wyniki zapisu nie były sprawdzane w Spacerze ani w grze (wymaga zgody; zakres w raporcie badania).
- Nie zbadano zapisu ZenKit w formacie ASCII/BINARY ani zachowania przy klasach spoza G2 (mody).
- Union runtime nie jest zainstalowany (wymagany dla natywnego backendu); brak wydania binarnego Spacer.NET.
- G2MDK nie jest zainstalowany (niepotrzebny do wypakowania światów).
- Architektura, język, system budowania i licencja czekają na decyzję właściciela.

### Ocena gotowości (2026-12-11)

Kierunek nadrzędny od 2026-12-11: [PROJECT_VISION.md](PROJECT_VISION.md) — edytor świata dla agentów AI z podglądem 3D przez ZenGin; sam odczyt i analiza ZEN nie realizują celu projektu. Badania renderowania i programowej kamery w ZenGin oraz sposobu uruchamiania środowiska natywnego są otwarte ([ROADMAP](ROADMAP.md), etap 1).

**GOTOWE** do rozpoczęcia prac nad backendem offline w zakresie tylko do odczytu (odczyt, zapytania, walidacja, diff) na ZenKit — jako element fundamentu, nie cel produktu. **WARUNKOWO GOTOWE** dla zapisu światów: wymaga decyzji o architekturze, poprawek zapisu ZenKit lub natywnego backendu ZenGin oraz testów w silniku. Szczegóły: [ROADMAP](ROADMAP.md).
