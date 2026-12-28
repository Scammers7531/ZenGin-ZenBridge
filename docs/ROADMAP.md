# Backlog techniczny (ROADMAP)

> Stan 2026-12-13: kolejka zadań poniżej jest obowiązująca i zgodna z [GOAL.md](../GOAL.md) (etapy 1–5). Plan z 2026-12-11 zachowano w sekcji historycznej na końcu tego pliku. Wcześniejsze etapy backendu offline 4–11 (chmura, 2026-12-12): [QUEUE_PL.md](QUEUE_PL.md).

[English version](ROADMAP.en.md)

## Decyzje właściciela

- **2026-12-17, miejsce na dysku:** zgoda na usunięcie zduplikowanych kopii światów i odtwarzalnych wyników zakończonych testów, konwersję zrzutów TGA na PNG po weryfikacji oraz minimalną kopię testową gry. Poza zakresem: oryginalna instalacja, kod źródłowy, niezapisane zmiany, materiały badawcze, dowody testów, Codex, pliki systemowe, narzędzia kompilacyjne. Trwałe zasady: AGENTS.md, gospodarowanie dyskiem pkt 13.

## Stan integracji (2026-12-16)

Etap integracji zlecony przez właściciela 2026-12-16 (jeden program z GUI i interfejsem dla agentów) jest zrealizowany; opis w [APP.md](APP.md), dowody w [PROJECT_STATUS.md](PROJECT_STATUS.md). Kolejne etapy wskazane przez właściciela jako osobne zadania: kompilacja geometrii i portale, zachowywanie nieznanych pól, rozbudowany system analizy obrazu.

## Stan etapu API dla agentów (2026-12-16)

Etap zlecony przez właściciela 2026-12-16 (kompletne API, percepcja świata, synchronizacja bez pełnego przeładowania) jest zrealizowany w programie z [APP.md](APP.md). Obejmuje pozycje A1–A6 poniżej na poziomie programu (`observe`, `object_visibility`, `frame_view`, `preview_model`, `evaluate_placement`, mapowanie w trzech rozdzielczościach) oraz C1–C2. Wpisy A i C zachowują historię prac na samej wtyczce.

## Kolejka zadań (obowiązująca od 2026-12-13)

Kolejność zgodna z poleceniem właściciela z 2026-12-13. Numeracja etapów wg [GOAL.md](../GOAL.md) sekcja 6. Każde zadanie kończy się wpisem w [CHANGELOG.md](../CHANGELOG.md), aktualizacją [PROJECT_STATUS.md](PROJECT_STATUS.md) i dowodem zgodnym z [AGENTS.md](../AGENTS.md). Po zakończeniu zadania agent przechodzi do następnego.

> **Stan 2026-12-22.** Wpisy `[~]` w sekcjach A–D zachowują historię prac na samej wtyczce i słowo „Otwarte” z dnia wpisu. A1–A6, C1–C3 i D1–D3 są zrealizowane w programie; dowody: sekcja 4 [audytu](V1_AUDIT_2026-12-20.md) i [RC_REPORT.md](RC_REPORT.md). Nadal niewyjaśnione są szczegóły badawcze, które nie blokują 1.0: głębokie poddrzewa w silniku (B9), semantyka `range_center` mgły (B10) i promień dźwięku `OW_CROW` (B11).

### A. Podgląd świata dla agentów AI (etap 3) — dokończenie
- [~] A1. Polecenie `preview` zwraca klatkę i listę VObów z rzutem ekranowym, pozycją i bounding boxem (CHANGELOG 2026-12-14). Mapowanie zgodne w jednym punkcie (`pick`). Otwarte: skala rozdzielczości 1600×900 vs 1440×900 (A6), brak pola widoczności (A3), stabilne ID (A2).
- [~] A2. Stabilne identyfikatory obiektów niezależne od nazw. Decyzja właściciela (2026-12-14): **tabela pomocnicza obok świata** (`<świat>.zbids.json`), bez zmiany formatu ZEN. Zaimplementowano w backendzie offline i sprawdzono (CHANGELOG 2026-12-14): zmiana nazwy i pozycji zachowuje identyfikator; duplikaty nazw o różnych pozycjach zachowują swoje; dwa obiekty o tej samej nazwie i pozycji nie dostają starych identyfikatorów (23 276 z 23 294 obiektów NEWWORLD zachowuje identyfikator po zapisie i ponownym otwarciu). Hierarchia: dzieci o tej samej nazwie i pozycji pod różnymi rodzicami zachowują identyfikatory (test `Invoke-HierarchyIdTest.ps1`). Zmiana rodzica po zapisie i ponownym otwarciu: dziecko przeniesione z P1 do P2 zachowuje identyfikator, a rodzice zachowują swoje (test `Invoke-ReparentIdTest.ps1`, 2026-12-14). Nieotwarte: integracja z natywnym silnikiem (identyfikator VOba w wtyczce).
- [~] A3. Rozróżnienie widoczności od trafień raycastu: `preview` podaje `visible`/`occluder` (promień kamera → środek obiektu); zgodne z `pick` w 24/24 (CHANGELOG 2026-12-14). Widoczność z pikseli (2026-12-14, `scripts/native/Measure-PixelOwnership.ps1`, próg 200 px ponad szum): zgodność z raycastem 8/11. Rozbieżności: 2 duże obiekty (`tree_index 19757`, `19756`) są zasłonięte według raycastu, a odsłaniają 71 tys. i 54 tys. px (raycast trafia w geometrię kolizji niewidoczną na obrazie); 1 obiekt (`21026`) jest widoczny według raycastu, ale odsłania tylko 113 px przy szumie 1361. Zastrzeżenie: ukrycie dużego obiektu może zmienić oświetlenie i cienie, czego pomiar nie oddziela. Otwarte: rozstrzygnięcie widoczności z pikseli w `preview` (bez ręcznego ukrywania), stabilne mapowanie przez ID (A2), lampy bez wizualizacji.
- [~] A4. Automatyczne kadrowanie obiektu: `cam_pose <nazwa> <azymut> <elewacja> <odległość>` (wtyczka) ustawia kamerę wokół środka bounding boxa, przeliczonego przez orientację VOba. `scripts/native/Invoke-AutoFrame.ps1` próbuje 8 kierunków × 2 elewacje × 4 odległości, odrzuca ujęcia zablokowane geometrią, potwierdza pikselami i kontroluje zasłonięcie (15 próbek rzutowanych z kamery, odrzucenie przy >25%). Brak ujęcia = `no_unoccluded_view`. Sprawdzone obrazem: skrzynia (6/12), NPC w tunelu (12/12), stół w domu (5/12, `S3_FRAME.ZEN`) — dobre kadry. Obiekty obrócone (stół ok. 48° wokół pionu, kamień we wszystkich osiach): stół bez zmiany wyboru; kamień na zewnątrz: 0/12, `no_unoccluded_view` — ujemny przypadek działa. Otwarte: obiekt w pełni zasłonięty (nie znaleziono scenariusza), kadrowanie dużych obiektów w otwartym terenie (kamień wymaga ujęcia spoza zagracenia).
- [~] A5. Podgląd modelu przed umieszczeniem: `model_preview` (backend offline, tylko odczyt) zwraca bbox zasobu MRM po obrocie i przesunięciu, liczbę wierzchołków, brakujące tekstury, kolizje z VObami (tylko z włączoną detekcją kolizji) i wielokątami oraz podłoże. Zweryfikowane w silniku: miejsce (30232, 5191,4, −15023) w `S3_FRAME.ZEN` jest `ready=true`; stół dodany tam w kopii `S3_PLACE.ZEN` daje bbox zgodny z `vob_bbox` (≤ 0,01) i kadr bez przenikania w teren (`build/auto-frame/20261214-172302`). Otwarte: podgląd obrazu bez umieszczania obiektu, modele postaci (MDM/MDL) bez bboxa.
- [x] A6. Mapowanie obrazu sprawdzone w trzech rozdzielczościach i kilku pozach kamery (`scenario_agent.py`, 68/68 w grze). Wpis pierwotny: jedna poza, 1600×900. Nowe: viewport 1600×900 vs zrzut TGA 1440×900 — do ustalenia, czy współrzędne ekranowe skalować (CHANGELOG 2026-12-14).

### B. Testy funkcjonalne obiektów (etap 2)
- [x] B1. Efekt NIE WYKRYTY także z obiektem dynamicznym (oCItem `ITPO_HEALTH_01`, 8 zrzutów na zapis: różnica −0,21 ±0,45 poziomu jasności, CHANGELOG 2026-12-14); górna granica około 1 poziomu. Zamknięte z tym zastrzeżeniem. Światło: flaga `on` dociera do silnika (archiwum `vob:15741`). Efekt na obraz NIE WYKRYTY w trzech pozach (różnica 0,05–0,10 przy szumie ±0,3–0,4; CHANGELOG 2026-12-13). Hipoteza: światła dynamiczne nie zmieniają oświetlenia geometrii świata. Do sprawdzenia: obiekt dynamiczny w kadrze (wymaga zapisu, czyli miejsca na dysku).
- [x] B2. Aktywacja triggerów — potwierdzone w grze: licznik roboczy `countCanBeActivated` 1→0, blokada ponownej aktywacji (`next_time_triggerable` 2600), sygnał do celu (mover 2→1→0). Odczyt maksimum (`numCanBeActivated`) nie jest licznikiem (CHANGELOG 2026-12-13).
- [x] B3. Ruch moverów między klatkami — potwierdzone w grze (`mover_state`, `mover_trigger`; stan 2→1→0, klatka 0→1; CHANGELOG 2026-12-13).
- [x] B4. Odtwarzanie kamer fabularnych — start i odtwarzanie do końca potwierdzone (`TIMEDEMO`, 0–30 s): pozycja kamery to splajn Hermite przez klatki kluczowe w zegarze `act_time_cam`, błąd średni 0,04 j., maks. 0,11 j. (CHANGELOG 2026-12-13).
- [x] B5. Dźwięki i efekty cząsteczkowe (PFX) — emisja PFX po wyzwalaczu (35→545 cząsteczek w 6 s); dźwięk otoczenia gra w zasięgu gracza (`OW_WINDCAVE3`: `is_running` 1 w 8 próbkach); poza zasięgiem nie gra. Zatrzymanie efektu (`kill_when_done`) nie testowano (CHANGELOG 2026-12-13).
- [~] B6. Użycie obiektów przez NPC: oryginalne światy nie przechowują `oCNpc` w ZEN (filtr po typie: 0); NPC wstawia skrypt Daedalus (`Wld_InsertNpc`). Wcześniej `oCNpc` zapisany do ZEN kończył działanie silnika (`Invoke-NpcTest.ps1`); przyczyna (układ pól z zapisu gry) usunięta 2026-12-22, działa w grze (`scenario_npc_zen.py` 21/21). Działa przy zasięgach domyślnych (`Invoke-NpcSpawnTest.ps1`, 2 z 2): `hero_teleport` (`oCNpc::ResetPos`), wpis do kolejki (`InsertInList`), NPC `BAU_901_BAUER` na `TOT`. Trwałość (`Invoke-NpcListTest.ps1`, 2 otwarcia w osobnych procesach): lista spawnu `<świat>.zbnpc.json` obok ZEN wstawia NPC przy każdym otwarciu; plik ZEN się nie zmienia. Otwarte: zachowanie NPC w grze, ocena ciała i tekstur, wpis do kolejki zamiast `InsertInList`, lista spawnu dla wielu NPC.
- [x] B7. Ogólny odczyt właściwości przez mechanizm archiwizacji silnika — `vob_archive_at` (zCArchiverGeneric, ASCII_PROPS) zwraca właściwości zgodne z offline dla światła (zasięg 250 i 350, pozycja do 4·10⁻⁵ j.), dźwięku (promień 3000, głośność 80) i kamery fabularnej (totalTime 30). Pokrycie wszystkich klas: etap 5 (CHANGELOG 2026-12-13).
- [x] B8. Obracanie obiektu i orientacja w silniku (etap 2, punkt 1) — `rotate_object` offline (90° wokół Y) zgodne z `trafoOSToWSRot` z archiwum silnika (różnica 0; `Invoke-RotationFunctionalTest.ps1`; CHANGELOG 2026-12-13).
- [~] B9. Hierarchia VObów (etap 2, punkt 2) — w silniku potwierdzone: przepięcie jednego dziecka (rodzic i pozycja), kopia poddrzewa (korzeń), prefabrykat (korzeń i zasięg). Otwarte: pozycja dzieci w silniku, poddrzewa z wieloma dziećmi.
- [~] B10. Strefy (etap 2, punkt 3) — `zCZoneZFog` `range_center`: zapis offline i odczyt w silniku (`fogRangeCenter`); zmiana zasięgu zmienia jasność kadru o 4,7 poziomu (szum pomijalny), kierunek do wyjaśnienia. `oCZoneMusic` (vob:46) i `zCZoneVobFarPlane` (vob:1687): wartości zgodne offline i w silniku; efekt na obraz nieoceniany. Otwarte: semantyka `range_center`.
- [~] B11. Punkty 4–5 natywnie (2026-12-14): trigger i PFX zgodne z zapisem. Dźwięk: silnik nie wczytuje `sndRadius`/`sndVolume` z pliku dla `OW_CROW` (2500/100 w silniku, 3000/80 w pliku; archiwum silnika potwierdza). Otwarte: czy dotyczy wszystkich VObów dźwiękowych (CHANGELOG 2026-12-14).

### C. Praktyczny interfejs dla agentów (etap 5)
- [~] C1. Ujednolicenie obsługi backendu offline i natywnego za jednym interfejsem. Zrobione (2026-12-14): ponowne otwarcie świata w tym samym procesie gry bez restartu (`open S3_FRAME.ZEN` → `open S3_FURN.ZEN`: stary świat znika, nowy jest widoczny, silnik działa). Otwarte: stan NPC/bohatera po przeładowaniu, synchronizacja offline → natywny po każdej edycji, jeden interfejs dla obu backendów.
- [x] C2. Automatyczne uruchamianie, otwieranie świata i wykonywanie operacji: robi to program, a korzystają z tego wszystkie scenariusze w grze (`scenario_agent.py`, `scenario_modder.py`).
- [~] C3. Przykładowy kompletny cykl edycji lokacji na podstawie obrazu i danych strukturalnych, z weryfikacją po zapisie. Etap 1 (2026-12-14): stół, światło, dźwięk, punkt startowy, wyzwalacz i mover (`Prepare-FurnishTest.ps1`); `target` wyzwalacza = mover (offline po zapisie zgodne); po zapisie wszystkie pięć zachowuje identyfikator, typ i pozycję; w silniku (`Invoke-FurnishEngineCheck.ps1`) każdy znaleziony po pozycji z właściwą klasą; zrzut pokazuje stół. Etap 2 (2026-12-14): miejsce wybiera skrypt z danych (`scripts/offline/Find-PlacementSpot.ps1`: siatka wokół kotwicy, `model_preview` gotowość 1/49 kandydatów, najbliższe gotowe miejsce); wynik to to samo miejsce co ręczny wybór (rzadka siatka, krok 200, jedno trafienie). Otwarte: gęstsza siatka i ocena miejsca z obrazu, powiązanie wyzwalacza w silniku, zapis i ponowne otwarcie całej lokacji w silniku, nie tylko kopii testowej.

### D. Geometria i kompilacja (etap 4)
- [~] D1. Naprawa serializacji MeshAndBsp przy zmienionej siatce. Zapis bez zmiany geometrii jest zgodny z oryginałem co do długości wszystkich chunków i rozmiaru bloku, przechodzi BIN_SAFE i otwiera się w silniku (CHANGELOG 2026-12-14). Otwarte: edycja samej geometrii z ponowną serializacją; różnice padding w `Date` (0xB000) i kolejność tekstur lightmap (0xB026).
- [~] D2. Wyjaśnienie ostrzeżenia ZenKit `Mesh … b020` (chunk MATERIAL). Przyczyna znaleziona i załatana (łatki 0008 i 0010). Otwarte: potwierdzenie, że ostrzeżenie znika w zkprobe z aktualnym zestawem łatek.
- [~] D3. Kompilacja świata, BSP i oświetlenia przez oryginalne funkcje ZenGin. Oświetlenie statyczne w jakości `hi`: zapis z `save_world_compiled` ma blok `MeshAndBsp` 12 830 376 B wobec 12 848 028 B w oryginale (różnica 0,14%), przechodzi BIN_SAFE, otwiera się w oryginalnym silniku i renderuje się poprawnie. Geometria do OBJ: `export_mesh_obj` działa (48 332 wierzchołków, 86 927 ścian). Round trip geometrii poziomu: silnik nie wczytuje VObów `zCVobLevelCompo` ze świata skompilowanego. Świat nieskompilowany zapisany przez silnik (`save_world`) nie daje się otworzyć w backendzie offline (`world_parse_failed`), więc nie można na nim dodać VOba poziomu offline. Otwarte: czytanie nieskompilowanego świata w ZenKit (blok MeshAndBsp nieobecny) albo dodanie VOba poziomu w silniku; zgodność lightmap z oryginałem.

- [x] D4. G-10 kompilacja regionalna światła: potwierdzona w grze 2026-12-20 (poza regionem 0,0; wnętrze zgodne z pełną w granicach szumu; brak wycieku w 30 powtórzeniach; zapis i ponowne otwarcie). Nie jest szybsza od pełnej. Zob. CHANGELOG 2026-12-20.

### E. Domknięcie etapu 1 i przenośność (etap 1, 5)
- [x] E1. Ponowny pełny przebieg testów offline po zmianie domyślnego formatu na BIN_SAFE — 99/99, 43 060/43 060 asercji (test statyczny; CHANGELOG 2026-12-13).
- [x] E2. Pakiet przenośny (`scripts/package-portable-app.py`) zbudowany i sprawdzony w izolacji (22/22) oraz prawdziwą instalacją (20/20, z `-Recreate`), 2026-12-26 ([RC_REPORT.md](RC_REPORT.md)).
- [x] E3. Aktualizacja macierzy Spacer II (PL i EN) o wyniki z etapów 2–3.

### Zgody i decyzje właściciela (od 2026-12-14)
- Zgoda: regularny push zwykłym sposobem na gałąź `claude/project-thread-yuynq2` w ramach GOAL.md. Bez push na `main`, bez force push, bez tagów, wydań i PR bez osobnej zgody. Wypchnięto dotychczasowe commity (`b86011e..14ea57d`).
- Decyzja A2: tabela pomocnicza obok świata (patrz pozycja A2 powyżej).
- **Dysk (2026-12-20, stan po audycie):** wolne 5 563 MB na C: (minimum 5 GB z zadania osiągnięte; szczegóły w CHANGELOG). Cel 8–10 GB wymaga decyzji właściciela, jedno pytanie zbiorcze: (1) czy usuniesz ręcznie `DO_USUNIECIA\install-test-game-copy-20261220` (1,22 GB; zabezpieczenie blokuje usunięcie, agent go nie obchodzi); (2) czy zgadzasz się na `powercfg /h off` (hiberfil.sys 1,56 GB, wymaga administratora i wyłącza hibernację); (3) czy wolno wyczyścić cache Codex `.cache\codex-runtimes` (1,2 GB, regenerowalny, poza zakresem artefaktów ZenBridge). Pozostałe pozycje (`SoftwareDistribution` 1,2 GB, `Package Cache` 0,54 GB) wymagają administratora. Pytanie zadane raz.

### Poza kolejką (wymaga decyzji właściciela)
- Język, system budowania, licencja i instalator — patrz [DECISIONS.md](DECISIONS.md) (zgodnie z GOAL.md sekcja 5).

## Historia: plan kierunkowy z 2026-12-11

**Plan kierunkowy, nie harmonogram.** Kolejność i zakres wymagają zatwierdzenia przez właściciela i mogą się zmienić po badaniach. Kierunek nadrzędny: [PROJECT_VISION.md](PROJECT_VISION.md) (wizja z 2026-12-11) i [PROJECT.md](../PROJECT.md). Aktualny stan: [PROJECT_STATUS.md](PROJECT_STATUS.md).

**Cel pierwszej głównej wersji (1.0):** pełnoprawny edytor świata dla agentów AI z graficznym podglądem 3D (ZenGin), jednolitym interfejsem poleceń i integracją możliwie szerokiej funkcjonalności istniejących narzędzi. Etapy poniżej prowadzą do tego celu; **wcześniejsze wersje rozwojowe nie są zakresem 1.0**, a sam odczyt i analiza ZEN nie realizują celu projektu.

### Historia, etap 0 — przygotowanie środowiska (zakończony)

- [x] Struktura projektu, repozytorium, polityka językowa PL/EN.
- [x] Bajtowo zgodna kopia testowa Gothic II 2.6.
- [x] Lokalne kopie projektów referencyjnych i Gothic/Union API.
- [x] Współdzielony toolchain x86/x64 zweryfikowany (`scripts/verify-toolchain.ps1`).
- [x] Dokumentacja kierunkowa, zasady dla agentów, bezpieczeństwo, zależności, przenośność.
- [x] Pełne światy ZEN w `sandbox/worlds/` (GothicVDFS 2.6; SHA-256 i pochodzenie).
- [ ] ~~G2MDK w kopii testowej~~ — niepotrzebny do wypakowania światów; wróci przy testach w Spacerze.

### Historia, etap 1 — badania techniczne (plan z 2026-12-11)

Zrealizowane:

- [x] Spis wariantów ZEN: pełne światy BIN_SAFE, prefaby ASCII.
- [x] ZenKit: odczyt potwierdzony na 6 światach; zapis stratny (zob. [badanie](research/2026-12-11-zenkit-worlds.md)).
- [x] Niezależny czytnik BIN_SAFE (`research/zenkit-probe/bsdump`) i porównanie z ZenKit.
- [x] Porównanie ZenKit / Union API / Spacer.NET i rekomendacja ([ARCHITECTURE.md](ARCHITECTURE.md)).
- [x] Przyczyny różnic zapisu ZenKit, analiza natywnego zapisu w SpacerNET_Union, wariant hybrydowy ([badanie](research/2026-12-11-native-save-spacernet.md)).
- [x] Poprawki ZenKit w kopii badawczej i ponowny round-trip; macierz eksportów SpacerNET_Union ([badanie](research/2026-12-11-zenkit-fixes-and-matrix.md)).

Do wykonania (zgodnie z wizją z 2026-12-11):

- [ ] Otwarte różnice zapisu ZenKit: `dataRaw`, `originalPose`, chunki B020/C000.
- [ ] Weryfikacja wyników round-trip w Spacerze i grze na osobnej kopii (wymaga zgody).
- [ ] **Renderowanie i podgląd 3D przez ZenGin:** sposób uruchomienia natywnego środowiska (Spacer2.exe / Gothic2.exe + Union), programowa kamera, zrzuty ekranu, podświetlanie, granice obiektów, wizualizacja WayNetu i freepointów.
- [ ] Komunikacja programu głównego z procesem natywnym; doświadczenia DevBridge.
- [ ] Audyt SpacerNET_Interface, Phoenix Studio i Gothic API pod kątem integracji (zakres, licencja).
- [ ] Dane ustrukturyzowane dla agentów: kolizje, powierzchnia pod obiektem, odległości — źródło (ZenKit vs. silnik).
- [ ] Instalacja Union runtime w kopii testowej gry (wymaga zgody).
- [ ] Zapis ZenKit w ASCII/BINARY i światy z modów (opcjonalnie).

### Historia, etap 2 — decyzja właściciela (plan z 2026-12-11)

- [ ] Podział odpowiedzialności komponentów, sposób uruchamiania środowiska natywnego, język, system budowania i licencja — zapis w [DECISIONS.md](DECISIONS.md).
- [ ] Zatwierdzenie zależności i wpis do `THIRD_PARTY_NOTICES.md`.

### Historia, etap 3 — fundament programu i interfejsu (plan z 2026-12-11)

- [ ] Szkielet głównego programu ZenBridge i jednolitego interfejsu poleceń (schemat, wyjście ustrukturyzowane).
- [ ] Backend offline (ZenKit przypięty do rewizji): odczyt, zapytania, statystyki, walidacja, diff.
- [ ] Backend natywny: uruchomienie silnika z pluginem, wczytanie świata, podstawowy podgląd 3D, kamera i zrzut ekranu.
- [ ] Testy automatyczne na kopiach rzeczywistych światów.

### Historia, etap 4 — edycja i bezpieczny zapis (plan z 2026-12-11)

- [ ] Wymagania z [SAFETY.md](SAFETY.md): kopia, zapis do osobnego pliku, raport, weryfikacja, wycofanie.
- [ ] Operacje na VObach, dopasowanie do powierzchni, kolizje; podgląd zmian w 3D.
- [ ] Zapis przez poprawiony ZenKit i/lub natywnie; własna bezstratna warstwa zapisu tylko, jeśli oba okażą się niewystarczające.
- [ ] Sprawdzenie wyniku w Spacerze i w grze na kopii testowej (za zgodą).

### Historia, etap 5 — pełny zakres 1.0 (plan z 2026-12-11)

- [ ] WayNet i freepointy, klasy specjalne, kompilacja świata i światła, operacje masowe, import/eksport fragmentów.
- [ ] Pełny zestaw wizualizacji (podświetlenia, granice, WayNet, podgląd modeli), historia operacji, stan edytora.
- [ ] Scenariusz referencyjny z [AI_USAGE.md](AI_USAGE.md) wykonany end-to-end bez ręcznej obsługi.
- [ ] Dystrybucja bez kompilatora, dokumentacja użytkownika, testy zgodności, własne wersjonowanie.

## Po wersji 1.0

- **1.5 WorldBuilder:** osobna gałąź `development/1.5-worldbuilder`, [roadmapa](worldbuilder/ROADMAP.md).

- Autorskie możliwości ZenBridge.
- Opcjonalna współpraca z DevBridge.
