# Historia zmian

[English version](CHANGELOG.en.md)

Zmiany projektu zapisujemy tutaj. Numery wersji: [Semantic Versioning](https://semver.org/lang/pl/).

## 1.5 WorldBuilder (w badaniach, gałąź `development/1.5-worldbuilder`)

W budowie, bez wydania.

- **Polecenia:** `wb_types`, `wb_plan`, `wb_plan_view`, `wb_apply` (jedna rewizja), `wb_check`, `wb_playtest`, `library_build`, `library_query`; zakładka „WorldBuilder” w panelu i tryb `python -m zenbridge worldbuild --name NAZWA --seed N`. Jedyny typ planu to na razie `island`.
- **Wygląd:** pasy z teksturami przejściowymi zamiast ostrych granic, domy w proporcjach zmierzonych w NEWWORLD, osada przy placu i drogach, łagodne plaże, zatoki i przylądki, skalne wejście do jaskini.
- **Nowe miejsca:** most tam, gdzie droga przecina rzekę, oraz ruina strażnicy z piwnicą (`features: ruin`, domyślnie włączona).
- **Przebudowa:** `wb_openings` i `wb_cut_opening` znajdują w istniejących budynkach miejsce na okno lub drzwi i wycinają je z ościeżem i portalami.
- **Życie w świecie:** freepointy, obozowiska potworów; `engine_npc_list`, `engine_game_save`, `engine_game_load`.
- **`engine_set_time`:** ustawiało zawsze okolice północy, teraz podaną godzinę. Błąd jest też w 1.0.0-rc.1.
- **Woda (generator 9):** morze i rzeka leżą tylko tam, gdzie grunt schodzi do ich poziomu. Wcześniej tafla pod lądem przecinała piwnicę i całe morze znikało z brzegu ([E24](docs/worldbuilder/EXPERIMENTS.md)). `wb_check` zgłasza wodę w pomieszczeniu.
- **Mgła (generator 10):** zasięg 30 000 zamiast 14 000; góry po drugiej stronie wyspy nie rozpadają się na wiszące kawałki (E26).
- **`wb_playtest`:** postać obraca się w miejscu także na trasie do ruiny; wcześniej test dawał tam fałszywe porażki.
- **Rzeka i cele (generator 11):** rzeka ma zakola, a krypta, ruina i jaskinia leżą dalej od siebie. Sprawdzone w grze (E27).
- **Elewacje (generator 12):** ściany z całych przęseł i rodziny domów zmierzone w NEWWORLD, piętrowy dom mieszczański, plaża tylko przy wodzie (E28). Wygląd w grze jeszcze nieoceniony.
- **Łupy (generator 16):** przedmioty na stołach i w terenie, zawartość skrzyń zależna od miejsca, zamki i wytrychy; parametry `items`, `loot_value`, `locked_chests` (E33).
- **Drzwi, sekrety i most (generator 17):** prawdziwe drzwi w domach, ukryta komora otwierana płytką, skrzynia na szczycie, schowki niewidoczne z drogi, stopnie przy moście; parametry `doors`, `secrets`, `furnishing`. Przenoszone fragmenty światów zachowują poprawny obrót ruchomych elementów, a `engine_mover_state` podaje ich rzeczywiste położenie (E34).
- **Klawisze gracza w próbach:** `engine_hero_press` i `engine_hero_talent`; postać otwiera zamek wytrychem i opróżnia skrzynię (E35).
- **Generator 18:** wytrychów starcza na wszystkie zamki wyspy, a granice materiałów nie zostawiają już dziur w terenie (E35).
- **Meble działają:** wcześniej miały zero stanów, a część stała przodem do ściany, więc postać ich nie używała. Starsze światy trzeba wygenerować ponownie (E33).
- **Używanie świata w teście:** `engine_hero_use`, `engine_hero_take`, `engine_hero_state`, `engine_mob_spots` (E32).
- **Reguły silnika:** `wb_plan` sprawdza 12 reguł i odrzuca plan, który je łamie.
- **Warsztaty (generator 19):** kuźnia pod szopą i stół alchemiczny z potrzebnymi materiałami; otwierają menu gry. Opcje `smithy` i `alchemy` w `features` (E36).
- **Drabiny i wieża strażnicza (generator 20):** na skraju osady stoi wieża z drabiną, skrzynią i punktem straży; opcja `tower` w `features`. `wb_playtest` wchodzi po każdej drabinie i z niej schodzi (E38).
- **Zamek (generator 21):** mury z chodnikiem i blankami, brama z kratą podnoszoną dźwignią, dziedziniec i umeblowany donżon z piwnicą; opcja `castle` w `features`. `wb_playtest` sam otwiera bramę (E39).
- **Kopalnia (generator 23):** stemplowane chodniki i trzy przodki z rudą, którą wydobywa się leżącym tam kilofem; opcja `mine` w `features` (E40).
- **Trzymanie klawisza w próbach:** `engine_hero_press` ma parametr `hold` w sekundach (E38).
- **Nowe obiekty 3DS wczytują się w grze:** dostają klasę wizualizacji, której oczekuje silnik. Wcześniej gra uruchomiona z dziennikiem zatrzymywała się na oknie błędu (dotyczy też 1.0.0-rc.2). Starsze światy naprawia `repair_world`, a `engine_load_check` sprawdza świat w grze razem z błędami silnika (E37).
- **Biblioteka światów:** `library_build` mierzy też architekturę dowolnego świata ZEN, `library_compare` zestawia światy, a `library_remake` bada, jak przebudowano mapę. Algorytm tego ostatniego poprawiono po audycie: liczy rzeczywiste pokrycie powierzchni i UV w wierzchołkach, a skupiska zmian w kaflach nie zależą od kolejności wierzchołków ani podziału na trójkąty (E31).
- **Pochodzenie świata:** `open_world` podaje `worldbuilder.spec`, a kolejne zapisy go nie gubią.
- **Mapa planu:** `wb_plan_view` pokazuje rzekę, a raport planu ma `river`; `wb_check` podaje rodzaje ostrzeżeń w `diagnose_codes` (E27).
- **Pakiet przenośny:** odnośniki do dokumentów spoza pakietu prowadzą do repozytorium.
- **Instrukcja dla agentów:** receptura „nowy świat z ziarna” w [AGENT_GUIDE.md](docs/AGENT_GUIDE.md).
- **Katalog danych:** drugi program z tym samym `work_dir` kończy się błędem `work_dir_in_use`, zamiast skasować pierwszemu pliki sesji.
- **Świat demonstracyjny:** wyspa z ziarna 11 jako [WorldBuilder Demo Island](docs/worldbuilder/DEMO_ISLAND.md), do wydania razem z 1.5.
- **Kompilacja geometrii:** kompilator Gothic II gubił w większych światach po kilka ścian i w terenie powstawały dziury. Są teraz przywracane, a wynik jest w `compiled.bsp_repair`. Wydanie 1.0.0-rc.1 tej poprawki nie ma ([szczegóły](docs/worldbuilder/EXPERIMENTS.md), E16).

- **Raport:** [wykonalność](docs/worldbuilder/FEASIBILITY.md), [architektura](docs/worldbuilder/ARCHITECTURE.md), [roadmapa](docs/worldbuilder/ROADMAP.md), [eksperymenty](docs/worldbuilder/EXPERIMENTS.md).
- **Próby** w `research/worldbuilder`: z jednego ziarna powstaje wyspa z osadą, portem, wnętrzami, kryptą, jaskinią i WayNetem, skompilowana w Gothic II i sprawdzona przejściami postaci.
- **`engine_hero_walk turn_first`:** postać od razu zwraca się do celu. Bez tego skręca w biegu łukiem ok. 1,5 m i w pokoju wpada na ściany. Domyślne działanie się nie zmieniło. Wymaga wtyczki zbudowanej z tej gałęzi.

## 1.0.0-rc.3 — 2027-01-01

Trzeci publiczny kandydat do wydania 1.0. To nie jest stabilna wersja 1.0. Usuwa błąd RC1 i RC2, przez który gra mogła zatrzymać się przy wczytywaniu świata z nowymi obiektami. **Światy edytowane w RC1 lub RC2 sprawdź i napraw: [REPAIR_RC_WORLDS.md](docs/REPAIR_RC_WORLDS.md).** Wyniki: [RC3_REPORT.md](docs/RC3_REPORT.md).

- **Nowe obiekty `.3DS`:** dostają klasę wizualizacji `zCProgMeshProto`, której oczekuje silnik; `zCMesh` zostaje tylko przy `zCVobLevelCompo`. Wcześniej gra uruchomiona z dziennikiem zatrzymywała się na oknie błędu. Reguła pochodzi z pomiaru 10 oryginalnych światów.
- **Wykrywanie i naprawa:** `open_world` i `save_world` podają liczbę wadliwych obiektów (`visual_class_mismatches`), `diagnose_world` je wskazuje, a `repair_world` naprawia. Nowa niezgodność blokuje zapis.
- **`engine_load_check`:** nowe polecenie wczytuje zapisany plik ZEN w grze z dziennikiem silnika i zwraca jego błędy. Oryginalne światy nie zgłaszają żadnego. Wynik `ok: true` wymaga dowodów: dziennik musi odebrać znacznik wysłany przez silnik przed wczytaniem i po nim, suma SHA-256 wczytanego pliku musi zgadzać się z zapisanym, a gra musi widzieć co najmniej tyle obiektów, ile jest w pliku. Bez nich wynik to `status: unverified` (audyt 2027-01-01).
- **`save_world`:** podaje sumę SHA-256 zapisanego pliku.
- **Podgląd nie ukrywa błędów gry:** zamykał okna błędów i tylko je zliczał. Teraz `refresh_preview` podaje ich treść w `engine_dialogs`.
- **`zCPFXController` bez nazwy efektu:** walidacja ostrzega, bo silnik zgłasza wtedy błąd.
- **`engine_mover_state`:** podaje rzeczywiste położenie movera. Sama klatka ruchu rośnie także wtedy, gdy mover jest zablokowany.
- **Kanał poleceń wtyczki:** chwilowo zablokowany plik odpowiedzi nie przerywa już polecenia.
- **Kompilacja geometrii:** gra zgłaszała przy niej błąd `BSP leaf destroyed, but had still vob(s)`, a z włączonymi oknami błędów mogła się na nim zatrzymać. Przyczyną była kolejność czynności we wtyczce. Skompilowane wcześniej światy nie są uszkodzone: wynik przed poprawką i po niej jest taki sam.
- **Regresja:** każde uruchomienie gry ma włączony dziennik silnika, a każdy błąd, każde zamknięte okno i każdy niepotwierdzony dziennik oblewa pozycję.

## 1.0.0-rc.2 — 2026-12-30

Drugi publiczny kandydat do wydania 1.0. To nie jest stabilna wersja 1.0. Priorytetem jest bezpieczna praca na istniejących modach. **Test na oryginalnym świecie GO3 trzeba powtórzyć, więc zgodność z nim nie jest potwierdzona.** Wyniki: [RC2_REPORT.md](docs/RC2_REPORT.md), ograniczenia: [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

- **Zapis modów ze Spacera (test RC1 na GO3):** program zmieniał przy zapisie `visualCamAlign` -1 na 255 i wersję `oCWorld` 36865 na 64513, więc kontrola integralności słusznie blokowała zapis. Teraz obie wartości zostają takie jak w pliku; kontrola źródła jest bez zmian. Szczegóły i dowody: [RC1_GO3_REPORT.md](docs/RC1_GO3_REPORT.md).
- **Zamknięcie programu:** zwykłe zamknięcie z niezapisaną pracą kasowało skompilowaną siatkę potrzebną do `recover_session`.
- **Bardzo duże światy:** powyżej około 65 tysięcy obiektów zapis BIN_SAFE dawał uszkodzony plik mimo `verified: true`. Teraz kończy się błędem `format_limit`, a ASCII działa. Każdy zapis ASCII i BIN_SAFE sprawdza dodatkowo drugi czytnik.
- **Piksele a obraz:** gdy ekran nie obsługuje rozdzielczości z `Gothic.ini`, gra rysuje w innej, a program podawał i przyjmował piksele dla ustawionej. `observe`, `pick`, `project_points` i kadrowanie wskazywały wtedy obok. Teraz liczy się rozmiar prawdziwej klatki.
- **`changeset_apply`:** zestaw zmian z brakującym polem albo złym typem mógł przerwać program lub dać przypadkowy wynik. Teraz cały zestaw jest sprawdzany przed pierwszą zmianą, a zły daje błąd `invalid_changeset` z listą miejsc do poprawy. Konflikt w połowie operacji cofa ją w całości.
- **Historia po odmowie:** odrzucone polecenie nie kasuje już kroków `redo`.
- **Dziury po kompilacji:** kompilator Gothica gubi w niektórych światach po kilka ścian, przez które postać wpada pod teren. `compile_geometry` dopisuje je do drzewa BSP i podaje wynik w `compiled.bsp_repair`.
- **`engine_set_time`:** ustawiało zawsze okolice północy, choć odpowiedź potwierdzała podaną godzinę.
- **Panel, przycisk „Zakończ”:** decydował na podstawie stanu sprzed chwili. Tuż po zmianie wprowadzonej przez agenta mógł zamknąć program bez ostrzeżenia o niezapisanej pracy, a tuż po zapisie niepotrzebnie odmówić. Teraz najpierw pyta program o aktualny stan.
- **Panel, pasek stanu:** długa ścieżka zapisanego pliku rozpychała stronę i chowała pole zapisu poza ekranem.
- **Skrypty testowe (P3 z audytu 2026-12-27):** gdy serwer nie wystartował, 28 skryptów zostawiało w kopii testowej gry podmienioną wtyczkę. Teraz oryginał wraca także po awarii startu i sprzątania (`keep_original`), a pilnuje tego `tests/app/test_scenario_restore.py`. Oryginalnej gry i użytkowników paczki ten błąd nie dotyczył.

## 1.0.0-rc.1 — 2026-12-27

Pierwszy publiczny kandydat do wydania 1.0 ([wydanie na GitHubie](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1), oznaczone jako Pre-release). To nie jest stabilna wersja 1.0.

- Obejmuje wszystko od Public Beta: geometrię i kompilację w silniku, instalator, 243 polecenia i pozostałe zmiany opisane poniżej.
- Pełna regresja kodu `4b93eab`: 55 z 55 pozycji ([raport RC](https://github.com/Scammers7531/ZenGin-ZenBridge/blob/v1.0.0-rc.1/docs/RC_REPORT.md)). Od tego kodu zmieniły się tylko numer wersji, dokumentacja i jej lista w skrypcie pakietu; silnik offline i wtyczka to te same pliki.
- Niezależny audyt: wszystkie 8 znalezisk zamknięte ([odpowiedź](https://github.com/Scammers7531/ZenGin-ZenBridge/blob/v1.0.0-rc.1/docs/AUDIT_RESPONSE_2026-12-25.md)).
- Scalono zmiany z `main` z 2026-12-21: licencja MIT, zasady bezpieczeństwa i współtworzenia, angielskie wersje dokumentów. Dokumenty opisujące starą betę zaktualizowano.
- **Czeka:** praktyczny test na kopii moda GO3. Dopiero po nim zapadnie decyzja o stabilnym 1.0. Ograniczenia: [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Zmiany wchodzące w skład 1.0.0-rc.1

### 2026-12-25 — Domknięcie audytu RC: funkcje Spacera, światło regionalne, pamięć, panel, dowody (A-01, A-03–A-06)

**Nowe**

- Scalanie światów: `merge_world` (obiekty i WayNet), `geometry_import_world` (siatka).
- Kamery: `camera_path` (tor i kolizje), `camera_set_frame`, `camera_retime`, `camera_view`. Movery: `mover_edit_key`, `engine_mover_goto`, `keep_keyframes`. Triggery: `trigger_volume`, `trigger_test`, `trigger_chain`.
- `find_objects` ma 24 filtry Spacera, wyrażenia regularne, klasy pochodne i zawartość skrzyń. `pick` przyjmuje rodzaj obiektu i trafia także w niewidoczne.
- `geometry_map_uv` (8 trybów), eksport 3DS, wszystkie właściwości materiału, raport UV i brakujące reguły raportu błędów Spacera.
- Podgląd: `engine_fog`, `engine_vegetation`, `annotate_view`.
- Mody i zasoby: `mod_list`, `mod_build`, `world_asset_manifest`, `vob_catalog`; nowy efekt cząsteczkowy przez `script_patch_dat new_instance`.
- **11 klas, które Spacer umiał tworzyć, a ZenBridge nie** (m.in. teleport `zCTriggerTeleport`, strefa pogłosu `zCZoneReverb`, miejsce na przedmiot `oCMobItemSlot`): `add_engine_object`. Pola i wartości początkowe pochodzą z samego silnika, a w grze teleport przenosi bohatera. `unknown_objects`, `set_unknown_field` i `remove_unknown_object` pokazują, zmieniają i usuwają takie obiekty.
- `recover_session` odtwarza niezapisany świat z historią cofania po zabiciu programu.
- Panel: zakładka „Narzędzia”, 65 formularzy bez JSON.
- Naprawione 2026-12-26 w panelu: po usunięciu ostatniego obiektu silnika komunikat mówił „Nic się nie zmieniło”, a lista tych obiektów pokazywała tylko pięć pierwszych. Pole świata ma teraz ścieżkę otwartego świata zamiast ścieżki z repozytorium.
- **Kilku klientów naraz (2026-12-26):** dziennik zmian przypisywał edycję innego klienta zwykłemu odczytowi, jeśli trafiły na siebie. Teraz każda zmiana ma swoje polecenie. Rozłączenie się klienta nie jest już wypisywane jako błąd programu.
- **Awaria gry podczas liczenia światła (2026-12-26):** program miał sam ponowić przeliczenie, ale ponowienie zawsze zawodziło, bo gra zabierała plik świata przy pierwszej próbie. Teraz jedna awaria nie przerywa pracy, a po dwóch pod rząd jest czytelny błąd i niezmieniony świat.

**Światło regionalne (A-04)**

- Region ma pas przejściowy (`feather`), a na granicy nie ma szwu: 0 różnic na 170 krawędziach map świateł, wcześniej do 128 poziomów.
- Wynik jest oznaczony jako roboczy; `save_world final=true` i `mod_build` wymagają pełnego przeliczenia.
- **Naprawione 2026-12-26:** część map wewnątrz regionu (10 z 347 w pomiarze) miała stare albo zastępcze światło, bo silnik dostawał pudło ograniczające światła. Liczy teraz tak samo jak przy pełnym przeliczeniu. Test miał zbyt łagodny próg; teraz nie przepuszcza ani jednej takiej mapy.

**Naprawione**

- **Pamięć podglądu (A-03):** dwa wycieki silnika zwalniane po każdym wczytaniu; 100 podmian dużych światów bez wzrostu.
- **Movery:** nowy mover miał prędkość 0 i nigdy nie ruszał. Dostaje teraz wartości domyślne silnika.
- **Polskie znaki w polach klas** zapisywały się w innym kodowaniu niż nazwy, więc np. cel triggera nie pasował do obiektu.
- **Jedno cofnięcie po `repair_world`** wycofywało tylko część napraw.
- **Raport różnic** przy powtórzonych nazwach opisywał usunięcie pierwszego obiektu jako przesunięcie pierwszego i usunięcie drugiego.
- Mover bez kluczy po zapisie i otwarciu tracił prędkość, więc po dodaniu kluczy by nie ruszył.
- `replace_in_property` z nieistniejącym polem odpowiadało „ok”; teraz odmawia.
- Limity czasu rosną z wielkością świata, a po przekroczeniu jest osobny błąd zamiast ponowienia.

**Dowody (A-06)**

- `scenario_concurrency.py` (46 sprawdzeń w grze): czterech piszących klientów naraz, gra zabita w połowie wczytywania i kompilacji, dwie kompilacje zlecone jednocześnie, klient, który się rozłącza, serwer zabity w trakcie zapisów. Żadna potwierdzona zmiana nie zginęła.
- `world_asset_manifest` bez zamontowanych zasobów zgłaszał, że brakuje wszystkiego; teraz odmawia (`assets_not_mounted`).
- `suite_refusals.py`: każde z 243 poleceń odrzuca złe dane bez zmiany świata (1086 żądań). `scenario_acceptance.py`: ciągłe zadanie agenta w grze, z zabiciem programu w trakcie (22/22).
- `command_coverage.py` pokazuje osobno: wywołane, skutek, trwałość, cofnięcie, silnik, odmowa. `suite_effects.py` sprawdza 51 poleceń zmieniających świat niezależnym czytnikiem plików.

### 2026-12-25 — Poprawka do A-02: nieznane klasy znowu zapisują się bez zgody na straty (G-07)

- **Naprawiona regresja z poprzedniego wpisu:** świat z obiektem nieznanej klasy był odrzucany przy zapisie i w podglądzie, choć jego dane były zachowywane w całości. Kontrola pomijała liczniki dzieci tylko po jednej stronie porównania. Teraz porównuje liczbę zachowanych dzieci każdego obiektu, więc zmiana hierarchii nadal jest wykrywana.
- **Trzy osobne przypadki:** kompletny blok nieznanej klasy jest przenoszony bez pytania; błąd odczytu blokuje zapis także wtedy, gdy w pliku jest nieznana klasa (`allow_class_loss` go nie obejmuje); nieznane pole znanej klasy nadal blokuje zapis.
- **Zamknięta luka:** obecność dowolnej nieznanej klasy wyciszała komunikaty o nieodczytanym korzeniu i nierozwiązanym odwołaniu. W pliku BINARY nic innego by ich nie wykryło. Teraz komunikat jest pomijany tylko wtedy, gdy wynika z tej nieznanej klasy.
- **Dowód przy zapisie:** drugi, niezależny czytnik porównuje w źródle i wyniku każdy nieznany blok i odwołanie do niego (`unknown_objects.independent_check`).
- Zdrowy plik ma odcisk równy odciskowi świata w pamięci; `reader_issues` pojawia się tylko przy problemach. README podaje aktualną liczbę poleceń (138).

### 2026-12-25 — Audyt RC: zapis nie gubi już danych po cichu (A-02), kontrole macierzy i pakietu (A-07, A-08)

- **Naprawiona cicha utrata danych (A-02):** program zapisywał światy z nieznaną sekcją, z polem o innej nazwie albo zamienionymi polami oraz ucięte pliki BINARY, choć część danych nie została odczytana. Teraz każdy niewyjaśniony błąd i ostrzeżenie parsera blokuje zapis, podgląd, kompilację, kopiowanie i import prefabu.
- **Niezależna kontrola przy otwarciu:** plik jest od razu zapisywany w pamięci i porównywany z oryginałem pole po polu na surowych bajtach (`source_integrity`, wynik także w `open_world`). Dziesięć światów z gry: 0 różnic, NEWWORLD 180 965 pól w ok. 6 s.
- **Zgoda na stratę** dotyczy tylko pokazanej listy: `accept_source_losses` wymaga jej skrótu. `allow_class_loss` nie obejmuje już zgubionych pól.
- **Naprawione, zapis ASCII:** brakowało pustych sekcji `visual` i `ai`, więc plik odczytywał się z błędami (łatka ZenKit 0019). Weryfikacja po zapisie odrzuca teraz plik, który czyta się z błędem.
- **Naprawione, uszkodzone pliki:** siatka ze złym rozmiarem sekcji i ucięty plik wieszały odczyt do limitu 120 s; teraz od razu jest błąd (łatka 0020).
- **Zmiana zachowania, `save_world`:** zapis nie czyści już historii cofania.
- Nowy `tests/offline/test_damaged_worlds.py` (215 sprawdzeń) z własnym zapisem i odczytem ZEN, bez ZenKit; na silniku z poprzedniego RC nie przechodzi.
- **A-08:** pakiety nie mają już wyjątku dla `.ZEN` w `examples`. Zasoby gry są rozpoznawane także po treści, a gotowy ZIP jest sprawdzany osobno (`scripts/package_guard.py`).
- **A-07:** `check_spacer_matrix.py` daje ten sam wynik w świeżym klonie i jest częścią testów w CI.

### 2026-12-25 — Pełna regresja po naprawie materiałów

- 46 z 46 testów zaliczonych za pierwszym razem na commicie `1d578bc`, w tym kompilacja OLDWORLD, NEWWORLD i ADDONWORLD w grze. Wyniki i nieudane przebiegi z 24 grudnia: [docs/RC_REPORT.md](docs/RC_REPORT.md).

### 2026-12-24 — P1: kompilacja po cichu cofała zmiany właściwości materiałów

- **Naprawiony błąd (P1), utrata zmian:** po kompilacji geometrii zmieniona właściwość materiału (np. kąt wygładzania 12) wracała przy następnej kompilacji do starej wartości (60) i trafiała do świata bez ostrzeżenia. Silnik szuka materiału po nazwie i gdy znajdzie żywy obiekt, pomija dane z pliku, a po każdej kompilacji zostawał w pamięci komplet starych materiałów (`Load3DS` nie zwalnia jednego odwołania). Wtyczka zwalnia teraz to odwołanie, a przed wczytaniem świata usuwa stare materiały z wyszukiwania po nazwie. Wymaga nowej `ZenBridgeNative.dll`.
- **Zabezpieczenie:** wtyczka odmawia zapisu świata, którego siatka zawierałaby nazwę tymczasową `ZBSTALE_`.
- **Naprawione, `compile_geometry`:** materiały świata bez tekstury (w oryginałach `FELS`, `_NIXDRAUF`, `SUN_BLOCKER_2000`) dostawały nieistniejącą teksturę `<nazwa>.TGA` i inny kolor.
- **Naprawione, `geometry_set_material`:** `texture=""` naprawdę usuwa teksturę; wcześniej silnik po cichu zostawiał starą.
- **Naprawione wycieki wtyczki:** 1–3 lightmapy po kompilacji oświetlenia regionu, obiekt kamery po każdym otwarciu świata i bohater po każdej kompilacji.
- Nowy `scenario_material_state.py`: wszystkie 12 pól materiału po kompilacjach, podmianach świata, zapisie, otwarciu i restarcie; odwołania siatek, modeli, dekali i efektów; liczby obiektów wszystkich klas silnika; nazwy w zapisanym świecie. Wzorcem jest gra uruchomiona od nowa (OLDWORLD, NEWWORLD, mały świat). Kontrola negatywna odtwarza pierwotny błąd i test go wykrywa.
- Testy regionu (`diag_region_memory.py`, `diag_region_polygons.py`) wymagają teraz, żeby licznik każdej lightmapy był równy liczbie różnych wielokątów. Poprzedni warunek przepuszczał wyciek.

### 2026-12-24 — Materiały i UV skompilowanej siatki zapisują się i działają w grze

- **Zmiana zachowania:** `set_material`, `set_polygon_material`, `set_polygon_uv` i `transform_uv` można obejrzeć w podglądzie i zapisać w `binsafe` bez zgody `allow_mesh_reserialization`. Wcześniej program odmawiał, choć po łatkach ZenKit 0008–0011 gra poprawnie czyta taką siatkę. Zapis w `ascii` i `binary` nadal jest odmawiany.
- **Zabezpieczenie:** zmiana materiału portalu, sektora lub `GHOSTOCCLUDER` tymi poleceniami jest odmawiana (`structural_material`), bo wymaga nowego drzewa BSP.
- **Zabezpieczenie:** po takiej edycji otwarty wcześniej warsztat geometrii jest nieaktualny i nie nadpisze jej przy kompilacji.
- Nowy `scenario_mesh_edits.py`: te cztery polecenia na OLDWORLD i NEWWORLD, odczytane z gry po zmianie, cofnięciu, ponowieniu oraz po zapisie i otwarciu; pozostałe wielokąty i kolory wierzchołków bez zmian. Pierwsza wersja sprawdzała tylko liczbę lightmap; dodano niezależny odczyt ich pikseli (`scripts/app/lightmap_reader.py`) i kontrolę z jednym uszkodzonym pikselem. Wynik w grze: 71/71, lightmapy bez zmian, uszkodzony bit wykryty na obu światach.
- **Błąd środowiska testów (nie programu):** `engine_load_check.py` kopiował oryginalny świat razem z atrybutem „tylko do odczytu”, więc od 2026-12-18 trzy z czterech plików podglądu (`ZB_LIVE*.ZEN`) w testowej kopii gry były zablokowane i każde pełne wczytanie restartowało grę. Podmiana świata w działającym procesie była przez to prawie niesprawdzana, a `scenario.py` nie przechodził (50/54). Po odsunięciu plików i poprawce narzędzia 54/54; testy w grze powtarzane są od nowa.
- Nowy `scenario_generated_assets.py`: modele `.MSH` z `generate_model` i `import_obj_model` oraz archiwum z `asset_create_archive` wczytane przez grę. Zwykły obiekt świata potrzebuje `.MRM`; opisy poleceń to teraz mówią.
- Pole `destroyed` (9 klas) potwierdzone w grze: 383 z 386 pól zgodnych, 3 wyjątki po stronie silnika.

### 2026-12-23 — Skutki edycji sprawdzone pole po polu w grze; dwa błędy, których nie wykryła regresja

- **Naprawione, pola `anim_mode`, `bias` i `ambient`:** były czytane i zapisywane o jeden bit za nisko. Program pokazywał złe wartości, a zmienione trafiały do gry jako inne (`bias=3` jako 17). Światy, w których nikt tych pól nie zmieniał, zapisywały się poprawnie. Błąd był w ZenKit (łatka 0018); testy zapisu i odczytu go nie widziały, bo obie strony myliły się tak samo.
- **Naprawione, podłoże:** `suggest_waypoints`, `navigation_analysis`, `scatter_objects`, `populate_region`, `place_on_ground`, `placement_check` i diagnoza `check_ground` uznawały za grunt liście i trawę bez kolizji. Waypointy trafiały w korony drzew.
- **Zmiana zachowania, `suggest_waypoints`:** punkty mają wysokość podłoże + 50, tak jak ustawia je gra. Punkt położony dokładnie na podłożu gra potrafiła zrzucić na niższą powierzchnię.
- **Druga pełna regresja (40 testów, commit `63d5eb2`):** 39 zaliczonych. `scenario_cameras.py` nie przeszedł (21/22), bo brał liść drzewa za stok; wcześniej przechodził dlatego, że program też stawiał obiekt na liściu. Test poprawiony i rozszerzony (obiekt pod drzewem stoi na gruncie wskazanym przez silnik): 24/24, a na starym programie nie przechodzi.
- Nowy `scenario_engine_fields.py`: 386 pól w 40 klasach obiektów, każde ustawione i odczytane z pamięci gry; 374 zgodne, 12 opisanych w [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).
- Nowy `scenario_api_world_edits.py`: polecenia edycji, które miały dowód tylko bez gry (tablice, hierarchia, kamery, presety świateł, rozmieszczanie, kopiowanie, zestawy zmian, naprawa, WayNet), odczytane z silnika po zmianie, cofnięciu, ponowieniu oraz po zapisie i otwarciu.

### 2026-12-23 — Pełna regresja kandydata

- 38 z 38 testów zaliczonych na commicie `0265081` (wyniki: [docs/RC_REPORT.md](docs/RC_REPORT.md)). Raport wymienia też nieudane przebiegi z 22 grudnia z przyczynami i pokazuje, gdzie sprawdzane są Undo/Redo, WayNet, portale, kolizje, nieznane klasy, zapis i pamięć.
- Nowe znane ograniczenie: zapis dużego świata po oświetleniu bywa w silniku bardzo wolny (NEWWORLD raz 79 minut, wynik poprawny).

### 2026-12-22 — Parametry poleceń bez testu i błędy, które przez to umknęły

- Pokrycie testami liczyliśmy po nazwie polecenia, więc umykały opcjonalne parametry, których nikt nie używał. Sprawdza je nowy pakiet `suite_params.py` (81 sprawdzeń), a te, które wymagają podglądu, `scenario_cameras.py` (22/22 w grze).
- **Naprawione, `scatter_objects` i `populate_region` z `half_extents`:** na prawdziwej mapie odrzucane było każde miejsce, bo za przeszkodę uchodził obiekt poziomu z bryłą całego świata, a także dźwięki, światła i strefy. Teraz przeszkodą są obiekty z włączoną kolizją i przedmioty. W świecie bez obiektów kandydaci są sprawdzani względem siebie.
- **Naprawione, `placement_check`:** z tego samego powodu `free` nie bywało prawdziwe na prawdziwej mapie, a obiekt poziomu OLDWORLD liczył się jako kolizja.
- **Naprawione, `suggest_waypoints` z `levels` > 1:** punkt na górnym piętrze blokował punkty pod nim. Dla `levels=1` nic się nie zmienia.
- **Naprawione, `add_object at`:** tekst zamiast liczby daje `invalid_params`, a nie wyjątek.
- `scenario_g07_engine.py` sam odtwarza swój świat wejściowy; nieznane klasy sprawdzone ponownie w grze.
- Poprawione dokumenty, które podawały nieaktualny stan (m.in. nieznane klasy są zachowywane w BIN_SAFE, a nie tracone).

### 2026-12-22 — P1: instalator mógł skasować oryginalną grę

- **Naprawiony błąd krytyczny:** `Install-ZenBridge.ps1 -Recreate` z `-Target` wskazującym katalog nadrzędny gry kasował go w całości. Wcześniejszych paczek nie wolno używać z `-Recreate`. Teraz cel jest porównywany z grą w obie strony po rzeczywistych ścieżkach, a odtworzyć można tylko niezmienioną kopię z manifestem instalatora; nie ma już rekurencyjnego kasowania. Zasady, kody odmowy i wyniki: [INSTALLER_SAFETY.md](docs/INSTALLER_SAFETY.md).
- **Zmiana zachowania:** `-Recreate` odmawia, gdy w kopii jest cokolwiek nowego (także po użyciu podglądu). Podaj wtedy nowy katalog `-Target`.
- Ten sam rodzaj błędu usunięty z `New-NativeTestGame.ps1`, obu skryptów pakujących i skryptów czyszczących; `extract_worlds.py` zachowuje zmienione światy zamiast je nadpisywać.
- Nowa bramka CI: `tests/app/test_installer_safety.py` (PowerShell 5.1 i 7).
- **Odmowa nie dopisuje już nic do profilu użytkownika:** w PowerShell 7 instalator powodował utworzenie `ModuleAnalysisCache-…`. Test wykrywa teraz każdą zmianę treści, czasu zapisu i atrybutów pliku. Własny plik startowy PowerShella powstaje nadal, także bez ZenBridge.
- **G-10, pomiar granicy regionu na OLDWORLD [gra]:** na granicy może powstać widoczna krawędź (kontrast do 65 poziomów tam, gdzie oryginał i pełne przeliczenie mają 0). Region służy do prób, świat do wydania trzeba przeliczyć w całości. Liczby: [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).
- `diag_region_polygons.py`: kontrola negatywna wybiera region, w którym silnik naprawdę zmienił otoczenie. W układzie „dom” brała `room1`, gdzie nie ma czego wykryć (218/219).

### 2026-12-21 — RC: P2 (trwałość samej kompilacji regionalnej), pakiet testów API, A05/I04/F05/A13, `script_patch_dat`

- **P2 z audytu commita `230afe7` zamknięte dowodem [gra]:** `scripts/app/diag_region_polygons.py` ma nową fazę „P2”: (1) świat zapisany i otwarty z dysku jako stan wyjściowy, (2) zmiana koloru świateł, (3) **wyłącznie** `compile_lighting` z `region`, zrzut w procesie gry tuż przed zapisem, (4) `save_world` bez żadnej pełnej kompilacji, (5) `open_world` z dysku i odświeżenie podglądu, (6) zrzut i porównanie stanu sprzed zapisu ze stanem po otwarciu: struktura, kolory rogów, atrybuty rogów (normalne, UV), zawartość map światła, wnętrze i zewnętrze regionu, współdzielenie cech. Poprzedni test „zapis → otwarcie” porównywał ze stanem po **pełnej** kompilacji, więc nie dowodził trwałości wyniku samego regionu.
- **Dowód kolejności:** każde wywołanie API i polecenie surowe w oknie od kompilacji regionalnej do ponownego otwarcia jest rejestrowane, a wtyczka zostawia w `zenbridge-native.log` wpisy `compile_light_region enter/exit` (pełne ścieżki zostawiają `compile_light … enter`, `compile_world light enter`, `mesh_compile light enter`). `region_compare.window_violations`: dokładnie jedna kompilacja regionalna, zero pełnych (w wywołaniach i w logu), kolejność kompilacja → zapis → otwarcie → odświeżenie; brak dowodów (puste rejestry) to naruszenie, nie zaliczenie. **Kontrola negatywna dowodu:** ta sama sekwencja z celowo wstawioną pełną kompilacją jest wykrywana (w wywołaniach i w logu natywnym).
- **Wyniki [gra]:** dom, tryb `mid`, pięć regionów (z regionem pustym) — **216/216**, `20261221-164602-polygons`; siatka płytek (granice na liniach siatki, przez płytki, pas, podłoga, pojedyncza płytka, sufit, region pusty) z kontrolą negatywną ochrony — **291/291**, `20261221-173709-polygons`. We wszystkich regionach po zapisie i otwarciu z dysku: 845 (dom) / 1050 (siatka) rogów bez różnicy koloru, atrybuty rogów bez zmian, zawartość map bez różnic, poza regionem bez zmian, nikt nie scalił ani nie rozdzielił cech poza granicą. Wnętrze regionu otwartego z dysku równa się pełnej kompilacji w szumie silnika (kolory 0, mapy ≤ 6,0 przy tolerancji z pomiaru szumu). Region bez wielokątów niczego nie zmienia (sprawdzane jawnie, nie jako pusta zgodność).
- **Dwie poprawki mojej diagnostyki znalezione w trakcie:** (a) pierwsza wersja porównywała numery cech stanu w procesie ze stanem otwartym z dysku; silnik w procesie ma więcej cech (713) niż zapisany świat (535), bo `ShareFeatures` scala je przy zapisie, więc ten warunek zawsze padał (5/5 regionów) i został zamieniony na pomiar; układ współdzielenia oceniany jest w tej samej postaci (stan wyjściowy otwarty z dysku kontra stan po regionie otwarty z dysku); (b) porównanie „wnętrze = pełna kompilacja” brało ostatni region listy, a to region pusty (0 wielokątów), czyli zgodność pustą; teraz wybierany jest pierwszy region z wielokątami z mapami i wymagane jest `> 0` porównanych wielokątów.
- **Udokumentowane ograniczenie cech granicznych uwzględnione:** róg poza regionem związany z wnętrzem wspólną cechą (ten sam numer cechy albo ta sama pozycja i cechy równe wg `S_FeaturesAreEqual`) może mieć stary kolor albo kolor rogu wnętrza; każdy inny kolor jest błędem. W tych przebiegach 2–14 rogów granicznych na region, żaden nie przejął koloru wnętrza (domyślny wynik silnika dla tych układów).
- **Testy przeciw fałszywym zaliczeniom [test statyczny]:** `tests/app/test_region_persistence.py` (28 testów: każdy sposób, w jaki zapis mógłby zepsuć kolor, atrybut, mapę, strukturę, współdzielenie cech albo zmianę poza regionem, i każde naruszenie dowodu kolejności, w tym brak dowodów i zła kolejność); `tests/app/test_region_compare.py` 67/67.
- **Pakiet testów API (offline, prawdziwy backend, niezależne wyrocznie):** `scripts/app/suite_{queries,editing,assets,world,scripts,geometry}.py`; opis w `docs/API_TESTS.md`. Znalazły: `add_waypoint(connect_nearest)` w wielu krokach cofania, ciche ignorowanie nieznanych kluczy pozycji kontenera, `dry_run` rozsypywania z nieistniejącą klasą, zły `format` w `waynet_import`, 69 fałszywych zgłoszeń `.PFX` w `check_world_scripts`; wszystkie naprawione.
- **Nowe funkcje (1.0):** `save_world uncompiled` (SAVE_ZEN_UC, A05), zakładka **Spawn** i `spawnlist_spacernet.txt` (I04; `spawn_groups`, `spawn_group_set`, `spawn_group_delete`, `spawn_collect`), reguła `STATIC_LIGHT_NO_PORTAL` (F05), `bsp_summary.mode` (A13), `operation_progress` i postęp długich operacji w GUI, import 3DS/OBJ w zakładce Geometria, szybszy `read_obj`.
- **Licencja MIT** (decyzja właściciela): `LICENSE`, teksty licencji wszystkich dołączanych komponentów w `third_party/licenses` i w paczce, nowe [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Wcześniejsze paczki tych tekstów nie miały.
- **Biblioteki Visual C++:** instalator i `zenbridge.cmd` sprawdzają ich obecność (x64 i x86) i podają adres pobrania u Microsoftu.
- **Porównanie z menu oryginalnego Spacera II:** [SPACER2_MENU.md](docs/SPACER2_MENU.md). F09 nie jest brakiem; nowo znaleziony brak: przełącznik mgły w podglądzie.
- **Domknięte pozycje audytu, wcześniej odłożone do decyzji właściciela (H11, H13, B07, F09):**
  - `camera_frame_from_view`: klatka kamery fabularnej z bieżącego widoku (pozycja i obrót albo cel); w grze kamera staje dokładnie w tym miejscu.
  - `camera_presets_import`, `camera_presets_export`, `engine_dialog_cameras`: edycja kamer dialogowych z `DialogCams.zen`; silnik wczytuje wyeksportowany plik i widzi zmianę.
  - `place_on_ground(align_to_normal=true)`: wyrównanie obiektu do nachylenia podłoża, jeden krok cofnięcia.
  - F09 nie dotyczy pliku świata: silnik zapisuje kontroler nieba tylko w zapisach gry (0 wystąpień w sześciu światach). `SendNewKeyPreset` i `ResetKeysDefault` z wiersza H13 to skróty klawiaturowe, nie kamera.
  - **Naprawiony błąd:** `camera_add_frame` wpisywał `originalPose` bezwzględnie także przy `trajectory_for=1` (układ kamery). Teraz zgodnie z plikami gry: 16/16 klatek `DialogCams.zen` i 25/25 klatek światów.
  - Dowód: `scripts/app/scenario_cameras.py` 15/15 w grze, `suite_world.py` 109/109.
- **`oCNpc` w ZEN działa w grze (I06, dotąd „zablokowane przez silnik”).** Przyczyną była postać zapisu, a nie silnik: w świecie (poza zapisem gry) silnik zapisuje tylko `npcInstance`, a ZenKit pisał pełny układ z zapisu gry i gra kończyła działanie. Łatka ZenKit 0017, `add_object oCNpc` wymaga `npc_instance` (`npc_instance_required`), pola istniejące tylko w zapisie gry są odrzucane (`field_not_saved_in_world`), `duplicate_object` obsługuje NPC, a światy z NPC zapisane przez silnik dają się wczytać. Dowód: `scripts/app/scenario_npc_zen.py` 21/21 w grze (dwa NPC, ciało ze skryptu, pozycja, zapis i ponowne otwarcie).
- **Instalator:** Union nie uruchamia gry ze ścieżki z polskimi znakami albo tyldą; instalator odrzuca takie miejsce na kopię gry przed kopiowaniem (podaj `-Target`), a program zwraca `game_path_unsupported`. Nowy test prawdziwej instalacji `scripts/check-portable-install.py` 16/16. Raport gotowości: [RC_REPORT.md](docs/RC_REPORT.md).
- **GUI:** dokończony audyt zakładek ([GUI_AUDIT.md](docs/GUI_AUDIT.md)); `geometry_open` na NEWWORLD 46 s zamiast 87 s z podglądem postępu; świat z jednym liściem BSP jest odrzucany od razu (`geometry_too_simple`) zamiast awarii silnika po 4 minutach; pierwszy kadr małego świata nie pokazuje już menu gry.
- **`script_patch_dat` potwierdzone w grze** (`scenario_pfx_dat.py` 12/12) i **scenariusz skutków poleceń API w silniku** (`scenario_api_engine.py` 40/40 i 15/15).
- **F05 poprawiona i potwierdzona w grze:** `node_indices` sektora BSP to numery liści (tablica `leaf_node_indices`), nie indeksy węzłów; poprzednia interpretacja zgłaszała 2161 fałszywych świateł na NEWWORLD. Teraz reguła zgadza się z silnikiem dla wszystkich 2750 świateł statycznych NEWWORLD (13 poza sektorem), dom outdoor i indoor bez niewyjaśnionych rozbieżności (`scripts/app/diag_light_sectors.py` 19/19). Nowe: `bsp_summary locate=[[x,y,z(,zasięg)]]`, komendy diagnostyczne wtyczki `vob_sectors`, `sector_dump`; `scenario_uncompiled_indoor.py` 25/25 w grze.
- **`script_patch_dat` (zapis PFX/instancji bez kompilatora Daedalus):** zmienia liczby i teksty w konstruktorze instancji skryptu i zapisuje NOWY plik `.DAT` w `exports`; weryfikacja maszyną wirtualną ZenKit (nowy plik wczytany i odczytany, wszystkie pola poza zmienionymi równe, zmienione mają nowe wartości); odmawia pól nieprzypisanych w konstruktorze, prototypów, stałych używanych także gdzie indziej. [pakiet] + [test statyczny]; zgodność w grze (`engine_pfx_emitter` po podmianie pliku w kopii testowej) jeszcze niepotwierdzona.
- **Regresja NEWWORLD i ADDONWORLD na nowej wtyczce [gra]:** `scenario_geometry.py --only newworld,addonworld` 34/34 (6643 s), `Gothic.ini` i wtyczka przywrócone.

### 2026-12-21 — G-10: uszkodzenie pamięci cech po zapisie naprawione; region sprawdzony na prawdziwym świecie (tryb `vertex`)

- **Wykryty i naprawiony błąd [gra]:** poprzedni projekt rozdzielania wspólnych cech podmieniał w wielokącie wskaźniki cech na kopie z `new`. Zapis świata (`save_world_compiled`) sam rozdziela i łączy cechy (`UnshareFeatures`/`ShareFeatures`) i zwalnia bloki cech przez `feature[0]` (puli silnika; 3-rogowe wielokąty mają osobną pulę, dezasemblacja `Gothic2.exe`), więc zwalniał nasze kopie i oddawał ich pamięć innym wielokątom: po zapisie dwa wielokąty wskazywały ten sam blok, a cecha rogu `(242,2)` miała UV rogu `(227,0)`. Błąd wychodził tylko w układzie `grid` (14 kopii; region `ceiling`) i tylko po zapisie, nie w poprzednich zielonych przebiegach domu (136/136, 123/123); dlaczego dom go nie wykazał, nie ustalono (hipoteza: tam zamienione rogi nie leżały w rogu 0 wielokąta albo blok zwolniony nie został użyty ponownie). Namierzone zrzutem wskaźników cech (`light_dump`: pola `fp`, `pfp`) przed regionem, po regionie i po zapisie (`scripts/app/diag_ceiling_probe.py`).
- **Nowy projekt:** wtyczka nie podmienia wskaźników ani nie alokuje cech. Silnik łączy cechy tego samego wierzchołka, gdy normalne mają iloczyn skalarny > 0,7 i UV różnią się najwyżej o 0,03 (`S_FeaturesAreEqual`, kolor nie jest porównywany) i robi to przy każdym zapisie, a cecha ma jeden kolor. Rogi poza pudłem **bez** takiego odpowiednika w pudle wracają do starego koloru; rogi poza pudłem **z** takim odpowiednikiem dostają kolor wnętrza (wartość silnika) i nie są przywracane, bo zapis i tak by je scalił, a zwycięzca bywał przypadkowy (wnętrze dostawało stary kolor). To granica reprezentacji danych silnika, nie błąd: wierzchołek wspólny dla wnętrza i zewnętrza ma jedno oświetlenie.
- **Prawdziwy świat, tryb `vertex` [gra]:** w domu testowym (także z `disable_lightmap` na podłodze, suficie i ścianie) i w OLDWORLD kolory wierzchołków nie zależą od koloru, położenia ani zasięgu świateł (zmierzone: ani jeden róg), więc czułości wnętrza nie da się wywołać zmianą światła. Bodźcem jest różnica między przeliczeniem a oryginałem: pełne przeliczenie `vertex` zmienia 43 954 rogi OLDWORLD (155 640 wielokątów, 469 894 rogi). `scripts/app/diag_region_world.py` (`20261221-124500-worldregion`, **65/65** na końcowej wtyczce; wcześniejszy przebieg 58/59 miał jedyną porażkę w sumie kontrolnej `Gothic.ini`, patrz niżej): trzy regiony. Gęsty skupisko zmian: 2253 zmienione rogi wewnątrz odtworzone przez region co do wartości, 41 668 zmienionych poza pudłem zostało przy starym kolorze; skupisko przecięte granicą: 673 odtworzone, 43 226 zachowanych; obszar bez zmian: 43 954 zachowane. Rogi niezwiązane z granicą: wnętrze = pełne przeliczenie (0 różnic), poza pudłem = stan bazowy (0 różnic kolorów i atrybutów), także po zapisie i ponownym wczytaniu. Stan bazowy to ten sam świat zapisany przez silnik bez zmiany światła, bo sam zapis zmienia 26 rogów nietkniętego OLDWORLD (łączenie cech). Klasy graniczne (15 i 22 klasy, 105–106 rogów z 469 894): każda jednolita, wartość wybiera silnik. Dowód, że to niezmiennik silnika, a nie skutek regionu: ten sam świat zapisany przez silnik **bez żadnej zmiany światła** ma te same klasy jednolite (15/15 i 22/22, test `…baseline_engine_save_makes_mixed_classes_uniform`), a cecha ma jeden kolor, więc rogowi poza pudłem w takiej klasie nie da się zachować osobnej wartości. Wartość klasy bywa mieszanką, której nie ma u żadnego członka (przebieg dense_cluster: 43 z 106 rogów poza przedziałem członków); jej źródło w `ShareFeatures` nie jest ustalone, dlatego kryterium to jednolitość klasy i udział w świecie (0,02% rogów), a nie konkretna wartość. Wcześniejsza próba kryterium „wartość w przedziale członków” była mojego pomysłu, bez uzasadnienia w modelu danych, i padła; zastąpiłem ją kryterium wynikającym z danych, co zaznaczam jako zmianę kryterium. Czas regionu 80 s, pełnego 80 s: region nie jest szybszy.
- **Diagnostyka:** (1) tolerancja przesunięcia próbki o ułamek teksela (okno 3×3, miara ścisła zostaje w raporcie): siatka płytek ujawniła próbkę leżącą na granicy teksela; 6 nowych testów, `tests/app` 283/283; (2) kontrola negatywna: polecenie `compile_light_region … norestore` pomija ochronę, a diagnostyka musi to wykryć (wykrywa: 23 poziomy różnicy kolorów poza pudłem w trybie `vertex`); (3) układ `--layout grid` (podłoga, sufit i ściana pokoju 1 jako siatka płytek 4×4, 7 regionów na liniach siatki i przez płytki) oraz `--layout vertexlit`; (4) `diag_region_memory.py`: po każdym przeliczeniu zapis świata i zrzut wszystkich rogów, geometria, normalne i UV nie mogą się zmienić; opcja `ZB_MEM_ALT=1` przeplata trzy regiony w tym samym świecie bez ponownego wczytania.
- **Wyniki po zmianie wtyczki [gra]:** pamięć z przeplatanymi regionami i zapisem po każdej iteracji **163/163** (30 iteracji, cechy nietknięte po regionie i po zapisie); `scenario_region_light` **10/10**; siatka `mid` z kontrolą negatywną i ponownym otwarciem **180/180**; dom `vertex` **118/118**; dom `mid` 131/131.
- **Incydent środowiska:** dwa przerwane polecenia `find /` zostały w tle (jedno z 12 mln uchwytów) i zapchały pulę stronicowaną jądra (7,7 GB), limit pamięci wirtualnej i dysk (plik stronicowania), co objawiało się `bad allocation` w `zenbridge-offline` i `MemoryError`; po zakończeniu procesów wszystko wróciło (wolne 6,3 GB). Odzyskano też 1,8 GB przez usunięcie odtwarzalnych zapisów testowych (manifesty `build/cleanup/20261220-install-test.json`, `20261221-test-saves.json`).
- **`Gothic.ini`:** po przerwaniu gry przez moje polecenie `taskkill` licznik `gameAbnormalExit` w kopii testowej zostaje równy 1 (przyczyna porażki sumy kontrolnej w przebiegu 58/59: ten sam test uruchomiony od czystego stanu przeszedł 65/65 z sumą zgodną; diagnostyka wypisuje teraz różniące się linie).

### 2026-12-20 — przenośność w izolowanym środowisku; błąd ścieżek z polskimi literami naprawiony

- **Nowy test:** `scripts/check-portable-isolated.py <pakiet.zip>`: rozpakowanie poza repozytorium do katalogu ze spacją i znakami „ąę”, uruchomienie `zenbridge.cmd stdio` z oczyszczonym środowiskiem (bez PYTHONPATH, PATH tylko System32, przekierowany profil), sumy SHA-256, brak plików gry i danych prywatnych, `describe` (203 polecenia), nowy świat, dwa obiekty, zapis z weryfikacją, zamknięcie, brak zależności od repozytorium. Zastępuje wymóg osobnego komputera dla kryterium przenośności z GOAL.md (ocena własna: wiarygodna dla Pythona, backendu offline i ścieżek; **nie sprawdza** Gothica ani Union).
- **Wykryty błąd:** w katalogu z „ąę” `new_world` kończył się `file_not_found`, bo `zenbridge-offline.exe` odczytywał ścieżki UTF-8 (JSON, argumenty) przez stronę kodową ANSI. Profile użytkowników z polskimi literami są częste, więc pakiet nie działałby u części użytkowników. Naprawa: manifest `src/offline/zenbridge-utf8.manifest` (`activeCodePage` UTF-8, `longPathAware`) dołączony do `zenbridge-offline`. Po poprawce 13/13 także w „ąę”; ta sama próba w ścieżce ASCII ze spacją przechodziła także przed poprawką.
- **Granice:** Gothic II i Union są programami ANSI; instalacja gry w katalogu z polskimi literami nie jest sprawdzona i może nie działać niezależnie od ZenBridge. Wymaga Windows 10 1903 lub nowszego (strona kodowa UTF-8).

### 2026-12-20 — G-10 zamknięte w grze: kompilacja regionalna światła

- **Wynik [gra]:** `scripts/app/diag_region_polygons.py` (tryb `mid`, pięć regionów, z zapisem i ponownym otwarciem) 136/136, `20261220-190637-polygons`; tryb `vertex` 123/123, `20261220-182259-polygons`; `scripts/app/diag_region_memory.py` 72/72 (30 powtórzeń w jednym procesie), `20261220-190302-memory`; `scripts/app/scenario_region_light.py` 10/10, `20261220-185156` (wnętrze 0,02 wobec pełnej kompilacji, przed regionem 18,13). Poza regionem różnica 0,0 (mapy i kolory; w pamięci i po zapisie i ponownym otwarciu).
- **Dawne „4,53 przy progu 4,0” i „113 jednostek” nie były miarą usterki, lecz artefaktem ślepych pomiarów.** Wszystkie lightmapy jednej kompilacji leżą w jednym atlasie tekstury (dom 128×128, RGB565); `GetTextureBuffer(0, bufor, X)` przyjmuje pitch, więc stary odczyt czytał jeden wiersz; atlas jest przepakowywany przy każdej kompilacji, więc porównania bajtów nie mają sensu. Stare kontrole „mapa przywrócona” nie mogły niczego wykryć, a scenariusz zmieniał kolor jednego światła (pokój 2 zmienia się przy pełnej kompilacji o 0,44).
- **Wtyczka:** rozdzielanie cech wierzchołków współdzielonych na granicy regionu z przywracaniem przed `open`, `DisposeWorld`, `DisposeStaticWorld`; rejestr żywych `zCLightMap` (haki konstruktora 0x005F8EA0 i destruktora 0x005F8F60; konstruktor musi zwracać `this`); polecenie `memstat`; `light_dump` v3 (tekstury, mapy, wielokąty, rogi); **naprawa wycieku wykrytego przez test pamięci:** od drugiej kompilacji regionu w tej samej sesji ginęły po 3 mapy, bo sprzątano tylko mapy nowe; teraz mapa bez wskazań w całym świecie jest zwalniana (30 powtórzeń: żywych map stale 18, nieprzypisanych 0).
- **Diagnostyka (poprawka P2):** `scripts/app/region_compare.py` (kompletność danych, struktura, kolory po tożsamości rogu, próbki lightmap z tolerancją z szumu), przepisany `diag_region_polygons.py`, rozszerzony `diag_region_memory.py` (kontrola `ZB_MEM_CONTROL=full`), 67 testów w `tests/app/test_region_compare.py` dla każdego przypadku fałszywego zaliczenia (pusty wynik, brak rekordu, różna liczba wielokątów i rogów, zamiana kolorów między rogami, nieprawidłowy base64, atlas przepakowany). `tests/app` 277/277.
- **Szum i kalibracja:** dwie identyczne pełne kompilacje różnią się w 6–12 z 49 wielokątów z mapą (maks. 4,2–5,2 w skali 0–255); tolerancja = największa różnica z trzech kompilacji, nie mniej niż 5,0, plus 1,0. Jedna para dawała raz 2,0, raz 4,83, więc pomiar z jednej pary był niestabilny (porażki pierwszego przebiegu po zmianie wtyczki wynikały z tego, nie z regresji).
- **Granice:** (1) kompilacja regionalna nie jest szybsza od pełnej (silnik przelicza cały świat; dom ok. 0,4 s, 66 s przez ZenBridge razem z otwarciem i zapisem); (2) w trybie `vertex` kolory wierzchołków nie zależą od koloru świateł w tym świecie, więc czułość regionu sprawdza `mid`, a `vertex` potwierdza ochronę poza pudłem (silnik zmieniał 3–12 rogów poza pudłem, po przywróceniu 0); (3) wzrost pamięci prywatnej 6,5 MB w 30 powtórzeniach jest porównywalny ze zwykłą pełną kompilacją silnika (7,4 MB w kontroli).
- Zmiana: scenariusz `house` w `scenario_geometry.py` używa regionu obejmującego cały pokój 1 (stare pudło zostawiało ściany poza regionem, więc sprawdzenie „biały pokój” nie mogło przejść).
- **Duże światy po zmianach wtyczki [gra]:** ADDONWORLD (przebieg `20261220-205615`) wszystkie sprawdzenia świata zielone (zapis zweryfikowany, 10 134 obiekty i 1510 waypointów nietknięte, bryła widoczna i blokuje bohatera). NEWWORLD w tym samym przebiegu zawiódł na `refresh_preview` (`engine_move_failed`, brak pliku podglądu) w czasie, gdy równolegle budowałem i pakowałem w tym samym repozytorium; powtórka samego NEWWORLD z tym samym kodem: **19/19** (`20261220-213545`, 3605 s), także `gothic_ini_restored`. Przyczyna pierwszej porażki to hipoteza (kolizja z równoległymi czynnościami), nie ustalona. `ctest` po zmianie manifestu: 2/2 (offline 116 s, aplikacja 11 s).
- **Regresja geometrii po zmianach wtyczki [gra]:** `scenario_geometry.py --only house,uncompiled,edits,materials,occluder,oldworld` 96/97 (`20261220-193638`); jedyna porażka to dawny proxy „pokój po regionie jest biały”. Pokój 1 dostaje też żółte światło pokoju 2 (zasięg 1100 przechodzi przez ścianę), więc równowaga składowych nie jest miarą. Zastąpiony sprawdzeniami: zieleń znika i obraz po regionie równa się obrazowi po PEŁNEJ kompilacji (`house_room1_region_matches_full_compile`, 0,04 przy progu 4,0); `--only house` po zmianie 36/36 (`20261220-204122`).

### 2026-12-20 — audyt dysku C: (odczyt); wolne miejsce 5 563 MB (wzrost o 5,3 GB: 1,6 GB zweryfikowanych usunięć, ok. 3,7 GB bez przyczyny)

- **Audyt (tylko odczyt):** jeden wolumen NTFS (C:, 58,08 GB), brak innych wolumenów. Zajęte: `C:\Windows` 21,6 GB (w tym `SoftwareDistribution` 1,2 GB), `C:\Users` 16,4 GB (pulpit 12,3 GB: ZenBridge 11,06 GB i `DO_USUNIECIA` 1,24 GB; `.cache\codex-runtimes` 1,2 GB; `.codex` 0,53 GB; `.claude` 0,47 GB; `AppData` 2,3 GB), `Program Files (x86)` 9,3 GB, `ProgramData` 2,15 GB, `Program Files` 1,4 GB. Plik stronicowania `pagefile.sys`: 6 581 MB przydzielone, 1 916 MB w użyciu. `hiberfil.sys`: 1 558 MB. Kosz systemowy 1 MB, `C:\Windows\Temp` 0 MB. Kopie cieniowe VSS: niedostępne bez uprawnień administratora. Suma widocznych katalogów zgadza się z zajętością wolumenu (~58 GiB), więc nie ma ukrytej alokacji.
- **Dlaczego usuwanie nie dawało przyrostu:** pomiar kontrolny w `build/` (zapis i usunięcie 60 MB losowych danych, odczyt `df`): wolne miejsce spada o 60 MB i wraca po usunięciu. Partie D (732 MB) i E (170 MB) zwiększyły wolne miejsce dokładnie o usunięty rozmiar. Wcześniejsza rozbieżność (ok. 1,5 GB usunięte, przyrost ok. 60 MB) **nie jest w pełni wyjaśniona**: wolne miejsce wynosiło ok. 234 MB, a około 12:11 wzrosło do 3 906 MB bez zarejestrowanej przyczyny. Wykluczono: twarde dowiązania (0 plików z liczbą linków > 1), kopie cieniowe (brak dostępu), Storage Sense (ostatnia próba 09:36 zakończona niepowodzeniem), wzrost katalogów sesji (rzędu kilkudziesięciu MB). Pomiar PowerShell (`Win32_LogicalDisk`) przy zapisie 60 MB nie pokazał spadku, a `df` w Bash pokazał; przyczyna tej różnicy nie jest ustalona.
- **Usunięto (manifesty SHA-256 w `build/cleanup/`):**
  - partia C (`20261220-batch-C.json`): `build/dist-candidate-20261220b` (pakiet zawierał pliki światów gry, co narusza kryterium przenośności) oraz `build/dist/zenbridge-rc1` (stary pakiet), z wyjątkiem zablokowanego pliku `base.ZEN.e47da78a86624fe6.bak`; archiwum ZIP Blendera (rozpakowana kopia `blender.exe` zostaje).
  - **Korekta:** trzy pliki `ZB_LIVE*.ZEN` w `sandbox/native-regression/game/_work/Data/Worlds` były kopiami oryginalnych światów (SHA-256 zgodne z oryginałem, tylko do odczytu, daty 2002–2003). Zakwalifikowano je błędnie. Zostały przeniesione do kosza i natychmiast przywrócone na miejsce (SHA-256 zgodne). Nie usunięto ich.
  - partia D (`20261220-batch-D.json`): 426 plików, 732 MB: przebiegi scenariuszy nieopisane w dokumentacji i nienajnowsze (zrzuty PNG, zapisy `.ZEN`, kopie `.bak`). `result.json` i logi zostają.
  - partia E (`20261220-batch-E.json`): 27 plików, 170 MB: pośrednie pliki binarne (obiekty, zapisy, tekstury) w katalogach eksperymentów bez wpisu w dokumentacji (`roundtrip-d5`, `tex-san`, `roundtrip-tex`, `tex-subset-200/300`, `d5-unc`, `tex-small`, `oldworld-portal`). Logi i wyniki tekstowe zostają.
  - pusty szkielet `build/dist-candidate-20261220b`.
- **Zachowano celowo:** `build/zenkit-src` (103 pliki różnią się od `reference/ZenKit`, zawierają łatki badawcze), `save-tx-work-20261220` (dowód transakcyjnego zapisu), `oldworld-keep`, `bisect-P`, wszystkie cytowane przebiegi, `sandbox/worlds`, `game/`, pakiety `20261220` i `20261220c`.
- **Pakiety:** sprawdzono `build/dist/zenbridge-portable`, `dist-candidate-20261220` i `dist-candidate-20261220c` oraz wszystkie archiwa ZIP w `build/`. Nie zawierają plików `.ZEN`, `.VDF`, `.MOD`, `.MDS/.MDL/.MRM`, `.TGA`, dźwięków ani wideo.
- **Stan:** wolne 5 563 MB, stabilne przy bezczynności (60 s). Minimum 5 GB z zadania osiągnięte. Próg 2 GB (AGENTS.md pkt 7) przekroczony, więc operacje wymagające dużej przestrzeni są odblokowane. Osiągnięcie 8–10 GB wymaga decyzji właściciela (ROADMAP, sekcja zgód).
- **Poza zakresem zgody, nie ruszane:** `DO_USUNIECIA\install-test-game-copy-20261220` 1,22 GB (zablokowane przez zabezpieczenie); `C:\Windows\SoftwareDistribution` 1,2 GB i `ProgramData\Package Cache` 0,54 GB (wymagają uprawnień administratora); `hiberfil.sys` 1,56 GB (hibernacja, zgoda właściciela); `.cache\codex-runtimes` 1,2 GB i `.codex` 0,53 GB (cache Codex, nie artefakty ZenBridge); `.claude` 0,47 GB i `AppData\Local\Claude-Data` 0,44 GB (historia i stan aplikacji Claude); `Temp\claude` 0,43 GB (wyniki bieżącej sesji).

### 2026-12-20 — testy statyczne 210/210; zwolnienie miejsca na dysku (częściowe); blokada 2 GB

- **Test statyczny:** `tests/app` 210/210 po dopisaniu `light_dump` do katalogu poleceń (`src/app/zenbridge/catalog.py`, diagnostyka G-10, tylko odczyt). Wcześniej test `test_every_plugin_command_is_classified` nie przechodził od commita c91db85. Audyt macierzy `scripts/check_spacer_matrix.py`: 25/25 obszarów PL/EN, 22/22 cytowanych ścieżek istnieje.
- **Python:** testy uruchomiono przenośnym `build/tools-python/python.exe` (3.12.7). Systemowego Pythona brak w PATH.
- **Miejsce na dysku (AGENTS.md, pkt 14):** na starcie tej części wolne było 242 MB na C: (poniżej progu 2 GB, pkt 7). Usunięto po weryfikacji SHA-256 i z manifestami w `build/cleanup/`:
  - `DO_USUNIECIA\g07-engine-20261218` i `g07-scratch-20261218`: 870 MB zapisów testowych eksperymentów G-07 (33 pliki, `20261220-trash-g07-tests.json`; manifest `manifest.tsv` z pierwszej sesji skopiowany obok).
  - `build/dist-candidate` (stary pakiet, dublujący światy z `dist-candidate-20261220b`, nie cytowany w dokumentacji) oraz dwa starsze przebiegi `app-g07-engine-scenario` (zapisy i kopie `.bak`; `result.json` zostawione) i jedna kopia `.bak` z `save-tx-work-20261220`: 111 plików, 411 MB (`20261220-batch-A.json`).
  - `sandbox/g07-structure`: 282 MB zapisów testowych eksperymentu nieznanych klas, odtwarzalnych przez `scripts/offline/unknown_class_preservation_test.py` (`20261220-batch-B.json`).
- **Nie usunięto (blokada zabezpieczenia, nie obchodzona):** `DO_USUNIECIA\install-test-game-copy-20261220`, 1,22 GB; manifest `build/cleanup/20261220-install-test.json`. To największa pozycja do zwolnienia. Decyzja zapisana w `docs/ROADMAP.md`.
- **Nie usunięto:** `build/dist/zenbridge-rc1/work/backups/base.ZEN.e47da78a86624fe6.bak` (zablokowany już 2026-12-18; nie ponawiano).
- **Stan po porządkach:** wolne ok. 0,3 GB na C: (pomiar przed zamknięciem tej części). Pozostaje poniżej progu 2 GB: wstrzymane są zapisy światów, kompilacja DLL, pełne przebiegi w grze i pakiet kandydata (AGENTS.md, pkt 7). Zapis w `build/cleanup/` nie trafia do Gita (`/build/` w `.gitignore`).
- **Poza zakresem AGENTS.md:** dane aplikacji Claude w profilu użytkownika (`.claude`, `AppData\Local\Claude-Data`, `AppData\Local\Temp\claude`) zajmują po ok. 0,4–0,5 GB każdy. Agent ich nie czyści.
- **Nieukończone w tej części:** naprawa G-10 (mapy poza pudłem, wycieki), powtarzalne testy G-18, pełna weryfikacja G-14, audyt GUI w przeglądarce, regresje w grze, testy kompilacji regionalnej i zapisu/ponownego otwarcia, kandydat 1.0 — wymagają miejsca ponad 2 GB i uruchomień gry.

### 2026-12-20 — świeży pakiet kandydata; instalator częściowo; zwolniono miejsce na dysku

- Pakiet `build/dist-candidate-20261220/zenbridge-portable` (98 plików, 25,4 MB, ZIP 12,1 MB) zbudowany przez `scripts/package-portable-app.py --zip`. Test dymny z pakietu: 203 polecenia API, backend offline odpowiada; kontrola zasobów gry: brak Gothica w pakiecie.
- Instalator `Install-ZenBridge.ps1` (pakiet `20261220b`) z `-UnionFrom sandbox\union-overlay` (7 plików Union z kopii testowej, poza pakietem i poza oryginalną grą) **przeszedł pełną instalację** do `build\install-test-20261220b\game-copy`: kopia gry, wtyczka, Union, wypakowanie OLDWORLD/NEWWORLD/ADDONWORLD, `-Check` zielony, `describe` przez `zenbridge.cmd stdio`: 203 polecenia. Wcześniejsza blokada (brak Union w pakiecie i w grze) rozwiązana przez wskazanie istniejącej kopii testowej. Kopia testowa przeniesiona do `DO_USUNIECIA` z manifestem SHA-256 (336 plików, `build/cleanup/20261220-install-test.json`); trwałe usunięcie do wykonania ręcznie, bo narzędzie zablokowało usuwanie tej ścieżki.
- E3 (macierz Spacera II): macierz PL i EN zaktualizowana o wyniki etapów 2–3 (nagłówek 2026-12-20; wiersze 2, 14, 17, 21). Audyt: statusy PL/EN zgodne w 25 wierszach, 22 cytowane ścieżki istnieją. Wiersz 21 nie mówi już, że deszcz pośredni nie działa (potwierdzone w grze). E3 zaznaczony w ROADMAP PL i EN.
- Pakiet kandydata `20261220c` zbudowany po zmianach DLL (test dymny 203 polecenia). Wolne miejsce na C: 2,07 GB: kopia testowa instalatora w `DO_USUNIECIA` nadal nieusunięta (narzędzie blokuje usunięcie).
- G-10 (diagnostyka wierzchołków): nowe polecenie wtyczki `light_dump` (tylko odczyt, zapis do pliku) i `scripts/app/diag_region_polygons.py` (`20261220-085208-polygons`). Wynik: rogi poza pudłem ze współdzieloną cechą wierzchołka zmieniają się do 113 jednostek przy regionie (kontrole tego nie wykrywają); porównanie kolorów wierzchołków region–pełne nie jest miarą G-10 (pełne przeliczenie nie zmienia kolorów wierzchołków). Naprawa wymaga rozdzielenia cech na granicy (ryzyko pamięci). **Otwarte.**
- G-10 (diagnostyka, bez zmiany wyniku): kontrola bez przeliczenia (`scripts/app/diag_region_control.py`) pokazuje, że sama zmiana koloru światła nie zmienia obrazu (0,0). Granica 1014,5: wnętrze 4,52, pokój 2 0,5. Granica 1015: wnętrze 3,7, pokój 2 5,72. Pudło świateł +1500: wnętrze 4,53 (zasięgi świateł nie są przyczyną). Wniosek: wielokąty przecinające granicę są klasyfikowane jako wewnętrzne w całości; wymaga diagnostyki na poziomie wielokątów. Wynik nadal **otwarty** (4,53 przy progu 4,0), macierz zaktualizowana.
- Poprawki GUI i podglądu modeli: przycisk „Podgląd w silniku” jest odświeżany przy zmianie stanu podglądu (wcześniej zostawał nieaktywny); `preview_model` kadruje model na powierzchni, w którą patrzy kamera, zamiast nad kamerą, gdzie silnik nie rysował świata. Kontrole `scenario_agent` (`preview_model_*`) 4/4 i pełne 68/68; `zenbridge_app` przechodzi. Pakiet kandydata trzeba zbudować ponownie po tych zmianach.
- GUI (`docs/GUI_AUDIT.md`, sekcja 4): Zasoby częściowo (wyszukiwanie, metadane i podgląd modelu działają po poprawkach), Geometria częściowo (`no_geometry_workspace` poprawny; otwarcie warsztatu na NEWWORLD zmierzone na 87 s: eksport całego świata do OBJ i parsowanie w Pythonie; do rozstrzygnięcia postęp albo krótsza ścieżka). Zakończenie serwera przez GUI przywróciło `Gothic.ini`.
- Miejsce na dysku (AGENTS.md, pkt 1–9, 14–15): przed pakowaniem C: miał 3,16 GB. Przeniesiono `build/dist/zenbridge-modtest/work` (134 pliki, 563 MB: zapisy testowe, kopie zapasowe, zrzuty i sesja modera/agenta, odtwarzalne skryptami; dowody w `result.json` zostają) do `DO_USUNIECIA`, sprawdzono zawartość (134/134, rozmiary zgodne), potem trwale usunięto. Manifest z SHA-256 każdego pliku: `build/cleanup/20261220-disk.json`. Po operacji C: ma 4,00 GB wolnego miejsca (poniżej progu 5 GB, nad progiem wstrzymania 2 GB).
- Nie usunięto `build/dist/zenbridge-rc1/work` (0,49 GB): nie da się zweryfikować odtwarzalności z obecnego repozytorium (to stara paczka RC1).

### 2026-12-20 — partia regresji: wszystkie skrypty silnikowe zielone

- Partia `build/regression-batch-20261220/SUMMARY.txt` (sekwencyjnie, kopia testowa): modder 13/13, agent 68/68, g20 3DS 17/17, convert_object 15/15, NPC 13/13, material_group 6/6, render_view 13/13, compile_progress 18/18, g07_engine 14/14, view_range 9/9, rain_hold 14/14, stability 98/98.
- `check_save_transaction` 9/9 (prawdziwy backend offline, zapis transakcyjny, Undo po zapisie, odmowa nadpisania, Undo po odmowie).
- `ctest` w `build/integration-x64`: 2/2 (zenbridge_offline 117 s, zenbridge_app 11,6 s).
- Nadal otwarte: G-10 wnętrze (regresja geometrii 126/127, wymiar `house_room1_region_relit_white`) i wyciek przywróconych map; `scenario_region_light` 9/10 (przebieg `20261220-003539`, jedyna porażka `inside_region_matches_full_compile`).

### 2026-12-20 — regresja geometrii: 126/127

- Pełna regresja `scripts/app/scenario_geometry.py --only oldworld,house,uncompiled,edits,materials,occluder,newworld,addonworld` (`build/app-geometry-scenario/20261220-011910`, 10 769 s): 126/127 sprawdzeń. Jedyna porażka to `house_room1_region_relit_white` (23,8/41,6/18,1), czyli wymiar wnętrza G-10, znany od 2026-12-19. OLDWORLD, NEWWORLD i ADDONWORLD (zapis, geometria, BSP, portale, kolizje, WayNet, oświetlenie) przeszły.

### 2026-12-20 — G-18: efekt PFX widoczny; ciemność sceny nie zależy od zegara

- `scripts/app/scenario_pfx_preview.py` 22/22 (`20261220-010535`): widoczność mierzona zmianą pikseli względem kadru bazowego (6312), nie czerwienią. Zrzut obejrzany: świecące cząsteczki w kolorze z nadpisania testowego.
- Diagnostyka `scripts/app/diag_sky_refresh.py`: w plenerze 12:00 i północ dają tę samą jasność (3,73/5,12/9,84 i 3,76/5,15/9,91). Polecenie `sky_refresh` (UpdateWorldDependencies na niebie) nie zmienia wyniku. Wnętrza z pochodniami też nie zależą od zegara. Otwarte: dlaczego plenerowe oświetlenie podglądu nie reaguje na zegar.
- Wcześniejsza hipoteza „ustawienie zegara nie działa” jest błędna co do kadrów wnętrz (oświetlenie pochodniami) i niepotwierdzona co do plenerów (wynik jak wyżej).

### 2026-12-20 — G-10: pudło regionu obejmuje pokój 1; szum pomiaru

- Scenariusz `scenario_region_light.py` ma teraz pudło obejmujące cały pokój 1 (`x 0..1014`, `y 0..430`, `z 1000..1800`). Poprzednie pudło zostawiało ściany pokoju 1 (x = 30, z = 1770) poza regionem, więc porównanie całego obrazu mierzyło ich przywrócone, stare oświetlenie. Różnica wnętrza spadła z 8,65 do 4,53 (próg 4,0, bez zmiany progu).
- Pudło do x = 1030 (cała ściana działowa) dało 3,7, ale zmieniło pokój 2 (5,72 > 3,0), bo jego ściana trafia do pudła. Granica 1014 jest zgodna z pokojem 2.
- Szum metryki (`scripts/app/scenario_noise_floor.py`): dwa identyczne pełne przeliczenia różnią się o 0,02. Różnica 4,53 jest więc realna, nie szum.
- Otwarte: pozostała różnica wnętrza 4,53 (największa w górnym prawym rogu obrazu i przy drzwiach) oraz wyciek przywróconych map. Przebieg regionalny tworzy 25 map wewnątrz, pełne przeliczenie 17 map w całym świecie.

### 2026-12-20 — G-14: `smooth_seconds` w sekundach rzeczywistych

- `engine_set_rain(weight, smooth_seconds)` przyjmuje teraz sekundy rzeczywiste. Silnik liczy czas w ułamku doby gry i obcinał wartości do 1, więc wcześniej zanik 5 s trwał praktycznie całą dobę. Wtyczka przelicza sekundy przez dobę gry ok. 6000 s (`kGameDaySeconds` w `src/native/plugin/zenbridge_plugin.cc`).
- Pomiar w grze (`scripts/app/scenario_rain_units.py`): tempo `masterTime` 1/6000 na sekundę; zaniki 5 s i 20 s trwały 5,09 s i 20,08 s.
- Kształt zaniku nie jest liniowy (waga 1 do ok. 70 % okna, potem spadek do 0). Dokumentacja nie zakłada liniowości.
- `scripts/app/scenario_time_rain.py` 15/15: zanik zegar rusza w trakcie (poprzednio zanik był testowany przy zatrzymanym zegarze), po 4 s deszcz trwa, po 9,5 s wygaszony.
- Odkrycie przy pomiarze: włączenie deszczu z `smooth_seconds` 0 przy biegnącym zegarze gaśnie od razu, bo okno zerowej długości jest w przeszłości. Scenariusze włączają deszcz przy zatrzymanym zegarze.
- Macierz zgodności (PL/EN): pozycja `smooth_seconds` zamknięta.

### 2026-12-19 (cz. 4) — P2: nieudany zapis zachowuje Undo; G-10 przywracanie map poza pudłem

- **G-10 diagnoza wnętrza (2026-12-19 wieczór):** różnica wnętrza po przeliczeniu regionu spadła z 12,07 do 8,65 po poprawieniu definicji regionu w scenariuszu (sufit pokoju 1 leży na y = 420, a region kończył się na y = 400, więc sufit był traktowany jak poza regionem). Pomiar bez przywracania wskaźników daje różnicę 0,02, więc przywracanie wskaźników zmienia wnętrze przez współdzielone mapy: 7 map było wspólnych dla wielokątów wewnątrz i na zewnątrz. Silnik nie regeneruje map wielokątów wewnątrz, których mapy zostały zerowane w przebiegu regionalnym (11 z 15). Eksperymenty bez efektu: przestawienie `treePolyList`, szersze pudło świateł, `nullptr`, flaga `mustRelight`. Otwarte. Przywracanie oparte na licznikach referencji nie zwalnia nowych map (wyciek, do rozwiązania).
- **G-14 natychmiastowe wyłączenie deszczu:** `engine_set_rain` z wagą 0 i 0 s zeruje wagę i `raining` (wcześniej waga zostawała 1, bo zdegenerowane okno zaniku daje wagę 1 w `zCSkyControler_Outdoor`). Wtyczka przesuwa okno w przeszłość (`scripts/app/scenario_time_rain.py`, 14/14). Korekta: wcześniej podawane „wygaszenie w 5 s” było błędne (test startował z wyłączonym deszczem); parametr `smooth_seconds` silnik traktuje jako ułamek doby obcinany do 0..1, nie jako sekundy. Otwarte: jednostka parametru w API.
- **Regresja geometrii (OLDWORLD):** przebieg domyślny 93/97 (`build/app-geometry-scenario/20261219-173329`). Trzy sprawdzenia awarii dotyczyły scenariusza: test wysyłał SIGTERM do pid z `status`, który był nieaktualny (silnik startuje przy kompilacji), więc kompilacja nie została przerwana. Poprawiono wykrywanie procesu `Gothic2.exe` z kopii testowej. Izolowany przebieg OLDWORLD: 22/22 (`build/app-geometry-scenario/20261219-184222`), w tym awaria gry w trakcie kompilacji zgłoszona jako `compile_failed` i zachowana rewizja. Niezaliczone pozostaje sprawdzenie wnętrza pudła po regionie (G-10).
- **Zapis transakcyjny (P2):** `save_world` nie czyści już historii ZenBridge przed zapisem. Backend musi zatwierdzić sesję przed `save_experimental` (odrzuca otwartą sesję), więc po nieudanym zapisie (`verification_failed`, błąd zapisu, odmowa nadpisania po stronie backendu, utrata backendu w czasie zapisu) sesja edycji jest odtwarzana z dziennika poleceń razem ze stosem Undo/Redo. Bieżąca rewizja i `unsaved_changes` się nie zmieniają. Po udanym zapisie historia zaczyna się od zapisanej rewizji. Utrata backendu przy zatwierdzeniu odtwarza sesję do stanu sprzed zapisu. Odtworzenie po nieudanym zapisie nie zwiększa licznika `recoveries`.
- **Testy P2:** testy aplikacji 210/210. `test_failed_save_leaves_the_world_editable` wykonuje Undo po `verification_failed`; klasa `SaveHistory` (7 przypadków) obejmuje błąd zapisu, odmowę nadpisania przed zatwierdzeniem i po stronie backendu, utratę backendu przy zatwierdzeniu i zapisie, udany zapis oraz nieudany zapis po udanym. Na prawdziwym backendzie `scripts/app/check_save_transaction.py`: 9/9 (zapis, czyszczenie po zapisie, edycja po zapisie, Undo, odmowa nadpisania bez utraty stanu, Undo po odmowie).
- **G-10 (wtyczka, pomiar w grze):** mechanizm w `zCWorld::GenerateLightmaps` (Addon 0x0062F3A0): zwalnianie i zerowanie map wielokątów. Wtyczka przywraca oryginalne wskaźniki map poza pudłem z poprawną korektą liczników. Wynik 9/10 (`build/app-region-light-scenario/20261219-172251`): sprawdzenia poza pudłem 5/5. Niezaliczone wnętrze: 11 z 15 wielokątów w pudle nie ma mapy po przeliczeniu regionu (12,07 przy progu 4,0).
- **Otwarte:** wnętrze pudła po regionie (silnik nie odtwarza map wszystkich wielokątów w przebiegu regionalnym); wyciek nowych map bez wielokąta (liczniki referencji silnika bywają zaniżone); pełna regresja po zamknięciu zmian; pakiet kandydata; audyt E3 i GUI w przeglądarce.

### 2026-12-19 (cz. 3) — G-20 w grze, G-14 deszcz i zasięg, G-18 wizualnie, open_world

- **G-20 plik 3DS:** plik z Blendera 2.79 (eksporter 3DS wbudowany w Blendera, nie z repozytorium) importowany, skala, osie, UV, materiały, kompilacja, zapis i test w grze: 17/17 (`scripts/app/scenario_g20_external_3ds.py`). Ograniczenie: Blender 2.79 zapisuje wierzchołki w układzie świata i macierz obiektu, więc obiekty z przesunięciem lub obrotem trzeba zastosować przed eksportem.
- **G-18 PFX wizualnie:** w zrzucie z gry widać czerwone cząsteczki efektu (0 → 2583 pikseli w `scripts/app/scenario_pfx_preview.py`, 22/22).
- **G-14 pośrednia intensywność deszczu:** nowe polecenia `engine_rain_hold(weight)` i `engine_rain_hold_off`. Wtyczka utrzymuje wagę efektu w każdej klatce; silnik sam przełącza deszcz 0/1. W grze wagi 0, 0,3, 0,7 i 1 odczytywane w każdej klatce, niebo szarzeje monotonicznie (`scripts/app/scenario_rain_hold.py`, 14/14). Emisja kropel jest nieliniowa: przy 0,3 prawie ich nie widać.
- **G-14 zasięg widoku:** pole zony `vob_far_plane_z` ogranicza widoczność VObów; zapis i odczyt po przeładowaniu zgodne (`scripts/app/scenario_view_range.py`, 8/8). Zasięg nie zmienia geometrii BSP.
- **open_world:** ścieżki względne rozwiązują się względem katalogu projektu (nie bieżącego katalogu procesu); brak pliku zgłaszany jako `file_not_found` z ścieżką; uszkodzony świat zgłasza błąd odczytu z komunikatem procesu weryfikującego, zamiast ogólnego „plik prawdopodobnie uszkodzony” (commit 6a57ff2).
- **Polecenia GUI a API:** poprzednia liczba „75 poleceń w GUI” była błędna. Zweryfikowana liczba to 201 poleceń API (`describe`, 14 grup); zakładka Polecenia w GUI pokazuje je wszystkie. Dodane dwa polecenia deszczu: 203.
- **Testy:** `ctest` 2/2 (offline 116 s, aplikacja 10 s); testy aplikacji 201/201. Poprawiono test GUI, który nie uwzględniał poleceń silnika z `catalog.ENGINE`, i sklasyfikowano polecenia diagnostyczne deszczu z powodem.
- **Porządek na dysku:** usunięto `build/install-test-candidate` (504 pliki, manifest `build/cleanup/20261219-install-test.json`). Wolne miejsce na C: spadło poniżej progu 5 GB. Kopia gry `zenbridge-modtest/game-copy` (1,2 GB) była już usunięta 18.12 po weryfikacji (`build/cleanup/manifest-20261218-dup-gamecopy-permanent.json`); wpis w poprzedniej wersji tej sekcji był nieaktualny.
- **Otwarte:** G-10 (przywracanie map poza pudłem nie przechodzi sprawdzeń; wymaga przywrócenia wskaźników `zCLightMap` z liczeniem referencji), pełna regresja w grze po zmianach w wtyczce, audyt GUI względem API i Spacer II, audyt macierzy E3, pakiet kandydata po poprawkach.

### 2026-12-19 (cz. 2) — G-15 w grze, zakładka Efekty w GUI, instalator i pakiet kandydata 1.0
- **G-15 grupy materiałów:** w grze 6/6 (`scripts/app/scenario_material_group.py`): grupa WOOD ustawiona w warsztacie trafia do silnika przy kompilacji, przechodzi przez zapis i ponowne wczytanie (grupa 3); materiał bez zmiany zostaje na 0.
- **G-18 GUI PFX:** zakładka „Efekty" (podgląd, stan, pola emitera z nadpisaniami, zatrzymanie z przywróceniem presetu) sprawdzona w przeglądarce na OLDWORLD. Liczby cząsteczek w GUI nie potwierdzono wizualnie.
- **G-14 deszcz:** eksperyment zapisu pośredniej wagi (`scripts/app/scenario_rain_direct.py`) nieskuteczny: silnik wraca do 0 w kolejnej klatce; potrzebny hak na aktualizację nieba.
- **Instalator:** test pełnej instalacji kandydata wykrył błąd wypakowania światów (plik tylko do odczytu w kopii gry); naprawiony (commit b3ace05). Po poprawce instalacja kończy się bez uwag, trzy światy wypakowane.
- **Pakiet kandydata:** 98 plików, 25,3 MB, archiwum 12,1 MB, test dymny 201 poleceń API, brak zasobów gry. Sprawdzone: stdio (`describe`, `status`), HTTP (token, odmowa przy złym tokenie, zamknięcie), testy klienta agentów 7/7, przykład `01_inspect.py` na zainstalowanym OLDWORLD.
- **Otwarte:** G-14 (hak na aktualizację nieba), G-10 (mapy poza pudłem), G-20 (zablokowane: brak pliku 3DS), E3 (aktualizacja macierzy po pełnym audycie), pełna regresja w grze i audyt macierzy.

### 2026-12-19 — N24 zamknięte w grze; zakładka Polecenia w GUI
- **N24 (postęp i anulowanie kompilacji):** w grze potwierdzone: `compile_progress` odpowiada w ok. 0,1 s w trakcie kompilacji, `compile_cancel` przerywa kompilację oświetlenia bez zmiany świata i geometrii, silnik się zamyka, `Gothic.ini` wraca do stanu sprzed startu, ponowna kompilacja (vertex) przechodzi.
- **N24 duży świat:** pełny `compile_geometry` (lighting=low) NEWWORLD trwa ok. 61 min z etapami; zapis zweryfikowany (0 różnic), ponowne otwarcie zgodne (23288 obiektów, 2959 punktów WayNet). Wynik: 21/21.
- **Naprawiono:** `compile_progress` i `compile_cancel` czekały na koniec kompilacji, bo przechodziły przez dziennik zmian (blokada rdzenia). Wyłączone z dziennika (commit 19d6e7f).
- **Naprawiono:** przycisk „Stan" w warsztacie geometrii pokazywał liczności świata zamiast stanu warsztatu (commit 60fddef).
- **GUI:** zakładka „Polecenia" tworzy formularz z opisu parametrów dla każdego polecenia API; polecenia niszczące wymagają potwierdzenia. Sprawdzone w przeglądarce: otwarcie, pusty warsztat, stan, dodanie obiektu, cofnij, ponów.
- **Scenariusz:** długa kompilacja ma własnego klienta z limitem 6 h; pierwszy przebieg części 3 zakończył się na domyślnym limicie 600 s (commit 2c424db).
- **Stabilność Gothic.ini:** 20 cykli (`scripts/app/scenario_stability.py`, wynik 98/98 w `build/app-stability-scenario/20261219-014938/result.json`): restart serwera, otwarcie OLDWORLD, odświeżenie zwykłe i pełne, zamknięcie oraz tryby awaryjne (zabicie serwera, zabicie gry, zamknięcie zaraz po odświeżeniu). Po każdym zatrzymaniu `Gothic.ini` ma skrót sprzed przebiegu (sprawdzane w 0–20 s), nie zostaje proces gry ani offline.
- **Naprawiono:** po zabiciu serwera w trakcie pracy `Gothic.ini` kopii testowej zostawał zmieniony do następnego startu silnika. Backend przywraca go teraz przy tworzeniu (commit 7c71338). Błędy zgłoszone wcześniej (jeden przebieg NPC i jeden region) nie wystąpiły w 20 cyklach; ich przyczyna nie jest potwierdzona.
- **G-15 grupy materiałów:** w grze 6/6 (`scripts/app/scenario_material_group.py`): grupa WOOD ustawiona w warsztacie trafia do silnika przy kompilacji, przechodzi przez zapis i ponowne wczytanie (grupa 3); materiał bez zmiany zostaje na 0.
- **Otwarte:** G-14 (pośrednia intensywność deszczu, hak na aktualizację nieba), G-18, G-20 (zablokowane: brak pliku 3DS), G-10 (mapy poza pudłem), E3 i pakiet 1.0 nie są jeszcze wykonane.
- **Znane, do naprawy:** `open_world` ze ścieżką względną zgłasza `world_parse_failed` („plik prawdopodobnie uszkodzony"), choć plik jest poprawny; trzeba podawać ścieżkę bezwzględną.

### 2026-12-18 (cz. 5) — G-10 w grze: rozszerzone pudło świateł; mapy poza pudłem nadal niezachowane
- **Naprawiono:** wnętrze pudła po regionie zgadza się z pełnym przeliczeniem (2,0 przy 18,1 przed regionem, próg 4,0). Przyczyną była lista świateł: silnik bierze tylko światła, których zasięg mieści się w pudle, więc pudło świateł jest teraz rozszerzone o zasięg każdego światła dotykającego regionu (`compile_light_region` przyjmuje 12 liczb, a nie 6).
- **Wierzchołki poza pudłem:** po przywróceniu zmian jest 0 (wcześniej silnik zmieniał 62 wierzchołki poza pudłem).
- **Nierozwiązane:** silnik podmienia mapy świateł wielokątów poza pudłem na nowe obiekty o innym rozmiarze bufora (64 zamiast 256 bajtów, także przy `mid`). Dane tych map nie dają się przywrócić bez oryginalnego obiektu, a trzymanie referencji do oryginału zmienia wynik we wnętrzu pudła (sprawdzone dwukrotnie). Pokój poza pudłem różni się po regionie o 2,07 (pełne przeliczenie 0,44). Scenariusz `scenario_region_light.py` zgłasza to jako niezaliczone sprawdzenia; kryteria nie zostały obniżone.
- **Wtyczka:** naprawiono wcześniejsze błędy w tym przebiegu: zapis wskaźników map z referencją mógł zwalniać obiekty używane przez wnętrze. Obecna wersja nie zmienia liczników referencji map.
- **Narzędzie:** `scripts/app/scenario_region_light.py` (buduje dom, porównuje stan wyjściowy, region i pełne przeliczenie; podmienia i przywraca wtyczkę w kopii testowej).

### 2026-12-18 (cz. 4) — G-11 w grze po pełnym odświeżeniu; światy odtwarzane z gry
- **G-11:** NPC wstawione przez `engine_npc_spawn` są zapamiętywane w sesji i po pełnym wczytaniu podglądu (`refresh_preview full=true`) wstawiane ponownie w nowym procesie gry. Potwierdzone w grze: 1 z 1 wstawiony, NPC znajduje się po odświeżeniu (scenariusz 13/13, `scripts/app/scenario_npc.py`). Lista jest czyszczona przy zmianie świata.
- **Błąd znaleziony w grze:** gdy wszystkie cztery pliki podglądu (`ZB_LIVE*.ZEN`) były zajęte przez działający proces gry, odświeżenie kończyło się `engine_file_busy`. Teraz backend zatrzymuje grę i ponawia wczytanie raz. Przyczyny blokady nie ustalono w 100%; przebieg wywołujący blokadę nie powtórzył się po poprawce.
- **Gothic.ini:** pierwszy przebieg scenariusza NPC zakończył się niezgodnością `gothic_ini_restored`. Przy powtórzeniu (13/13) plik wrócił identyczny z kopią sprzed przebiegu (dowody: `Gothic.ini.before` i `.after` w katalogu wyniku). Pierwszej niezgodności nie udało się odtworzyć ani wyjaśnić.
- **Światy z gry zamiast kopii:** `scripts/ensure_worlds.py` odtwarza OLDWORLD, NEWWORLD i ADDONWORLD z `game/` (wypakowanie przez `scripts/portable/extract_worlds.py`, z jawnie podaną ścieżką do `zenbridge-offline.exe`). Odtworzone pliki są identyczne (SHA-256) z kopiami w `sandbox/worlds/extracted-gothicvdfs`. Usunięto zbędne kopie w `build/dist/zenbridge-modtest/worlds` (130 MB; manifest `build/cleanup/manifest-20261218-modtest-worlds.json`) oraz kopię gry w `DO_USUNIECIA/zenbridge-duplicates-20261218` (1222 MB; manifest `build/cleanup/manifest-20261218-dup-gamecopy-permanent.json`).
- Testy aplikacji: 199/199.

### 2026-12-18 (cz. 3) — pakiet przenośny i GUI
- **Pakiet przenośny** (`scripts/package-portable-app.py --zip`): 98 plików, 25,3 MB, archiwum 12,1 MB, 201 poleceń API w teście dymnym. Sumy SHA-256 z `SHA256SUMS.txt` zgadzają się z zawartością archiwum; w archiwum nie ma zasobów gry.
- **GUI:** w panelu zaznaczonego obiektu można zmienić klasę (`convert_object`). Gdy nowa klasa nie ma pól, GUI pyta o zgodę z listą pól; odmowa zostawia klasę bez zmian. Sprawdzone w przeglądarce wbudowanej.
- **Sprzątanie dysku:** usunięto 137 zweryfikowanych klatek PNG z przestarzałych przebiegów scenariuszy (327 MB; wyniki `result.json` zostają; manifest `build/cleanup/manifest-20261218-scenario-frames.json`) oraz pakiet kontrolny (25 MB, odtwarzalny).
- **Do decyzji właściciela (nie usuwano):** `build/dist/zenbridge-modtest/worlds` (kopie oryginalnych światów, identyczne z wypakowanymi w sandboksie) oraz kopia gry w `DO_USUNIECIA/zenbridge-duplicates-20261218` (1,2 GB).
- Testy offline: 158/158 (48 028 asercji). Testy aplikacji: OK.

### 2026-12-18 (cz. 2) — paczka bez zasobów Gothica; convert_object w API; G-10 błąd wtyczki
- **Paczka 1.0:** z `build/dist/zenbridge-rc1/game-copy` usunięto kopię gry (342 pliki, 1222 MB). 327 plików było identycznych z instalacją `game/` (SHA-256), reszta to pliki Union, konfiguracja testowa, wtyczka i światy robocze. Manifest: `build/cleanup/manifest-20261218-rc1-game-copy.json`. `scripts/package-portable-app.py` odmawia zbudowania pakietu z plikami gry (`check_no_game_data`); gra jest kopiowana z instalacji użytkownika przez `Install-ZenBridge.ps1`.
- **G-17 w API programu:** `convert_object` (`api.py`, `core.py`, klasyfikacja w `catalog.py`); w silniku `scripts/app/scenario_convert_object.py` 15/15 (klasa zmieniona, pozycja i dziecko zachowane, cofnięcie przywraca klasę).
- **Rozliczenie liczby obiektów (G-07):** NEWWORLD: backend 23 288, silnik 23 415, różnica 127 w całości wyjaśniona przez `scripts/app/reconcile_counts.py` (efekty `oCVisualFX` tworzone przez silnik, obiekty kompilacji poziomu poza drzewem VOb-ów, nazwa `zCPFXControler`, kilka świateł, VObów i NPC dodanych przy wczytaniu). Dwa wczytania dają tę samą liczbę; zmieniają się tylko pozycje animowanych obiektów. Testy `ReconcileCounts`.
- **G-07 regresja:** weryfikacja nazw liczników (`childs0..N-1`) zwraca `counters_checked`; testy `G-07: adding ...` i `G-07: removing ...` wymagają `counters_checked > 0`.
- **G-10 błąd wtyczki (naprawiony):** polecenie `compile_light_region` było obsługiwane przez gałąź `compile_light` (prefiks), więc pudło było ignorowane i liczyło się cały świat. Wcześniejsze wnioski o „ograniczeniu API silnika" były błędne. Po naprawie kolory wierzchołków poza pudłem są przywracane (pokój poza pudłem zostaje bez zmian). Pozostaje: mapy świateł w pudle liczą się tylko dla świateł o zasięgu w pudle; pokój 1 jest słabiej oświetlony niż przy pełnym przeliczeniu (`house` 34/35). Próba przywracania wskaźników map poza pudłem psuje pokój poza pudłem, więc potrzebna jest kopia danych tekstur.

### 2026-12-18 — G-17 konwersja klasy w backendzie; G-10 przyczyna w API silnika
- **G-17 `convert_object` (backend):** zmienia klasę VOba, zachowując identyfikator, pozycję i poddrzewo (dzieci są przenoszone do nowego obiektu). Pola wspólne kopiuje `copy_vob_base` (`src/offline/vob_types.cc`). Pola, których nowa klasa nie ma, wymagają `allow_loss` (błąd `conversion_would_lose_fields` z listą pól). Cofnięcie i ponowienie działają w sesji edycji (test `G-17: convert_object ...`). Program jeszcze nie wystawia tej operacji (`OFFLINE_EXCLUDED` z uzasadnieniem).
- **Ograniczenie przy cofaniu:** `commit_edit` czyści stos cofania, więc konwersja jest cofalna tylko w tej samej sesji edycji. To zachowanie jest istniejącym modelem sesji, nie zmianą G-17.
- **G-10 (przyczyna, bez zmiany wyniku):** `scripts/app/scenario_geometry.py --only house` nadal 33/35. Silnik ma w `zCWorld::GenerateStaticWorldLighting` tylko tryby VERTLIGHT (`reference/apis/.../zWorld.h`). Oświetlenie wierzchołków przelicza cały świat, a pudło ogranicza tylko mapy świateł. Dlatego pokój poza pudłem się zmienia. Nie obniżono kryterium; dalszy krok to ograniczenie wierzchołków poza pudłem albo przelicznik własny.
- Testy offline: 158/158 (48 025 asercji). Testy aplikacji: 195 OK.

### 2026-12-18 — G-07 w grze: przyczyna znaleziona i naprawiona, Gothic.ini po zakończeniu gry
- **Przyczyna (udowodniona w silniku):** zapis z jednostkami nieznanej klasy (`splice_units`) zapisywał nazwę licznika `childs0` dwa razy (korzeń VobTree i pierwszy węzeł), więc wszystkie kolejne nazwy liczników były przesunięte o jeden. Silnik wczytywał wtedy tylko część świata (15 892 z 22 237 obiektów). Ten sam świat bez jednostek wczytuje się w całości (22 238). Naprawiono w `src/offline/binsafe_raw.cc`; weryfikacja zapisu sprawdza teraz, że nazwy liczników są kolejne.
- **Gothic.ini:** zatrzymanie gry zabijało tylko proces główny, a procesy potomne mogły przepisać plik po przywróceniu. `stop()` kończy teraz całe zadanie (`ActiveProcesses = 0`), dopiero potem przywraca `Gothic.ini` i sprawdza zgodność z kopią (`src/app/zenbridge/engine_backend.py`). Sprawdzone: `processes_left = 0`, plik wrócił co do bajtu, kopia zapasowa usunięta.
- **G-07 w grze po zmianie struktury:** `scripts/app/scenario_g07_engine.py --structure`: 17/17. Silnik widzi dodany obiekt (1), usunięty liść zmniejsza liczbę o jeden (177 → 176), liczby zgadzają się z backendem offline.
- **Narzędzia:** `scripts/offline/binsafe_tree_inspect.py` (drzewo i nazwy liczników BIN_SAFE), `scripts/app/engine_load_check.py` (wczytanie w silniku z sumami SHA-256 i kontrolą `Gothic.ini`).
- **Sprzątanie (AGENTS.md pkt 14–15):** usunięto 13 odtwarzalnych plików diagnostycznych i zapisów testowych G-07 (735 MB), przez `DO_USUNIECIA` z manifestem `build/cleanup/manifest-20261218-g07-diag.json` (lokalny, poza git).
- **Otwarte:** kopia gry w `build/dist/zenbridge-rc1/game-copy` (pliki `Data/*.vdf`) nie może wejść do paczki 1.0 (AGENTS.md pkt 3). Usunięcie wymaga decyzji właściciela, bo to kopia instalacji.
- Testy offline: 157/157 (47 624 asercji).

### 2026-12-18 — G-07 w grze: poprawka kolejności identyfikatorów, scenariusz ze zmianą struktury (częściowo)
- Sesja: identyfikatory znanych VOb-ów w kolejności pliku liczone są po zastosowaniu tabeli `.zbids.json`, a nie przed nią (`src/offline/world_session.cc`). Bez tego ścieżka aplikacji (`refresh_preview`) odrzucała świat z nieznanymi klasami jako `unknown_classes_would_be_lost`. Po poprawce scenariusz `scripts/app/scenario_g07_engine.py` przechodzi wczytanie źródła i kopii zapisanej.
- Scenariusz: opcja `--structure` dodaje znany VOb i usuwa nazwany liść przed zapisem. Zapis offline przechodzi (`structure: spliced`, różnice 0), ale w silniku dodany obiekt nie jest widoczny (`engine_find` = 0), a liczba `ITPL_BLUEPLANT` w kopii wynosi 176 zamiast oczekiwanych 169. Przyczyna nieznana; G-07 w grze po zmianie struktury jest **nadal otwarte**.
- Sprawdzenie `gothic_ini_restored` w tym przebiegu nie przeszło: gra zapisuje `Gothic.ini` kopii testowej przy wyjściu. Zgłoszone, nie ukrywane.
- Konwersja klasy VOba (G-17 `convert_object`) nie jest zrobiona: wycofano niedokończoną próbę, bo kopiowanie części bazowej wymaga osobnej pracy (operator przypisania `VirtualObject` jest usunięty).
- Testy offline: 157/157 (47 624 asercji).

### 2026-12-18 — P1 (limity odczytu przed uwierzytelnieniem), G-07 przy zmianie struktury, G-03 dekal, N15 bbox
- Serwer HTTP (`src/app/zenbridge/server.py`): żądanie ma limit czasu 10 s (`request_timeout`), połączeń jest najwyżej 32 jednocześnie (nadmiar zamykany od razu), a treść POST jest ograniczona do 1 MiB. Treść jest czytana przed odpowiedzią 401, więc klient nie dostaje resetu połączenia. Test: klient, który zapowiada treść i jej nie wysyła, zostaje rozłączony po limicie, a kolejne żądanie przechodzi; 33. połączenie jest odrzucane. To nie zastępuje weryfikacji paczki Windows na CI.
- G-07: jednostki nieznanych klas w `VobTree` przechodzą przez zapis także po dodaniu lub usunięciu znanych VOb-ów. Znane VOby są dopasowywane po identyfikatorze sesji, jednostka trafia po poprzednim zachowanym rodzeństwie, liczniki `childsN` są numerowane w kolejności strumienia. Zapis jest odrzucany (`unit_parent_removed`), gdy znika rodzic jednostki, chyba że podano `allow_class_loss`. Testy offline: 3 przypadki G-07 (dodanie, usunięcie, rodzic). Na kopii NEWWORLD z jednym nieznanym obiektem: dodanie i usunięcie znanego liścia, zapis `spliced`, 0 różnic weryfikacji, klasa zachowana po ponownym otwarciu.
- G-03: pola dekalu (`decal_dimension`, `decal_offset`, `decal_two_sided`, `decal_ignore_daylight`, `decal_alpha_weight`, `decal_alpha_func`, `decal_tex_ani_fps`) dla VOba z wizualizacją zCDecal. Test: zapis i ponowny odczyt przez zapis z weryfikacją. Pamięć podręczna zgodności właściwości uwzględnia teraz obecność dekalu.
- N15 (MODDER_TEST_1): nowy obiekt z wizualizacją i bez jawnego `bbox` dostaje bbox z modelu. Sprawdzone na zasobie gry (`OW_MISC_WALL_TORCH_01.3DS`: około ±8 × ±38 × ±22); obiekt bez wizualizacji ma nadal zerowy bbox.
- Otwarte: G-17 `convert_object`, G-10 (pokój poza pudłem zmienia się w grze, zob. macierz), G-14 zasięg widoku, G-07 weryfikacja w silniku po zmianie struktury.

### 2026-12-18 — G-14 i G-17 (część) oraz naprawa testu HTTP w CI
- Naprawa P1 dla paczki Windows (`15a3749`): serwer czytał treść POST dopiero po sprawdzeniu tokenu. Odpowiedź 401 przy niezczytanej treści zrywała połączenie (WinError 10053 zamiast kodu HTTP), a test w `ctest` zatrzymywał krok `Package`. Treść jest teraz czytana przed każdą odpowiedzią; test `test_wrong_token_with_large_body_gets_an_answer` strzela dużą treścią. Lokalnie błąd nie odtwarzał się ani przed, ani po zmianie, więc test to zabezpieczenie wyścigu, nie dowód z CI.
- G-17: polecenia offline `bulk_reparent` (zmiana rodzica wielu obiektów, atomowo) i `bulk_rename` (nazwy według wzorca `{n}` / `{n:0W}`, numeracja w kolejności celów, kolizje z obiektami spoza celów są odrzucane, atomowo). Testy `G-17*` (2) przechodzą, `ZB-26` zaktualizowany (134 polecenia, `docs/COMMANDS_OFFLINE.md` z generatora). Nie zrobione: konwersja klasy (`convert_object`).
- G-14: wtyczka `render_mode` (`zRenderer::SetPolyDrawMode`) i `class_visibility` (`showVisual` VObów wybranej klasy). Scenariusz `scripts/app/scenario_render_view.py` na kopii testowej: 13/13. Tryb `wire` zmienia 1,44 mln pikseli, ukrycie `zCVob` (13 482 obiekty) zmienia 152 tys. pikseli. Przywracanie sprawdzono progiem wynikającym z szumu sceny (dwa zrzuty bez zmian różnią się o ok. 12,7 tys. pikseli), więc to sprawdzenie jest słabsze niż same zmiany. Nie zrobione: zasięg widoku (płaszczyzna daleka nie ma potwierdzonego punktu zapisu) i intensywność deszczu (silnik nie respektuje wagi pośredniej).
- G-18: sprawdzenie wizualne w scenariuszu PFX zrobione na otwartym terenie (`sa.Site`): 1554 czerwone piksele z efektem wobec 0 bez niego, scenariusz 22/22. Pomocnik `scripts/app/png_stats.py` liczy piksele w PNG bez bibliotek zewnętrznych. Nie zrobione: GUI podglądu.

### 2026-12-18 — G-07: sprawdzenie w oryginalnym silniku (część)
- `scripts/app/scenario_g07_engine.py` na kopii testowej: klasyczny NEWWORLD, w którym osiem obiektów `zCPFXControler` przepisano na `zCTouchAnimate` (ta sama długość nazwy; ZenKit tej klasy nie zna, silnik Gothica zna). Zapis G-07 z weryfikacją bez różnic (8 jednostek, 16 obiektów), ponowne otwarcie zachowuje klasę. Silnik Gothic II wczytuje źródło i wynik: nazwany obiekt `EVT_TROLL_GRAVE_PFXCONTROLER_01` jest obecny w obu wersjach i w oryginale. Wynik 14/14.
- Zakres: silnik wyszukuje obiekty po nazwie, a tylko jeden z ośmiu kontrolerów ma nazwę; pozostałe siedem sprawdzono wyłącznie offline. Zapis po dodaniu lub usunięciu znanych obiektów nadal wymaga zgody.
- Błąd testu wykryty po drodze: pierwsze przebiegi brały nazwy z Addonu, a kopia powstała z klasycznego NEWWORLD. Naprawione przez jedną ścieżkę świata źródłowego.

### 2026-12-18 — G-18: podgląd efektów PFX w silniku (część)
- Nowe polecenia wtyczki: `pfx_preview <emiter> <x> <y> <z> [nadpisania|-]`, `pfx_preview_stop`, `pfx_preview_state`, `pfx_emitter <emiter>` (`src/native/plugin/zenbridge_plugin.cc`). Podgląd tworzy obiekt z efektem presetu z PARTICLEFX.DAT w punkcie świata.
- Nadpisania dotyczą 23 pól emitera z białej listy (`catalog.PFX_FIELDS` i `pfx_preview::kFields`; test pilnuje zgodności). Zmiany są tylko w podglądzie: poprzednie bajty pól są zapamiętywane i przywracane przy zatrzymaniu, przy nowym podglądzie i przy zmianie świata. Błędne nadpisania (nieznane pole, zła liczba składowych, wartość poza zakresem, nie-liczba) są odrzucane przed wywołaniem silnika.
- API: `engine_pfx_preview`, `engine_pfx_preview_stop`, `engine_pfx_preview_state`, `engine_pfx_emitter` (`src/app/zenbridge/catalog.py`, `core.py`).
- Dowód w grze: `scripts/app/scenario_pfx_preview.py` na kopii testowej, 21/21 (efekt SNOW): zero cząsteczek przy ppsValue=0, emisja przy nadpisaniu, przegląd 40 → 0 i 500 → 9 cząsteczek po 12 s (w innym przebiegu 500 → 11), odczyt nadpisań z presetu, odrzucenie błędnych nadpisań, przywrócenie wszystkich 23 pól przy zatrzymaniu. Testy aplikacji: 189 OK (6 nowych).
- Nie zrobione: wizualne potwierdzenie cząsteczek na zrzucie (zrzut zapisany, lecz efektu na nim nie widać), GUI podglądu, zapis do PARTICLEFX.DAT (wymaga kompilatora Daedalus). Drugi argument `SetAndStartEmitter` ustawiony na 0 (emiter nie jest własnością efektu); potwierdzone skutkiem w grze, nie opisem silnika.

### 2026-12-18 — G-03: pola podstawowe VOb
- Dodane do rejestru właściwości (`src/offline/class_properties.cc`) pola wspólne dla każdego VOba: `far_clip_scale`, `bias`, `ambient`, `anim_strength`, `sprite_camera_facing_mode`, `anim_mode`, `dynamic_shadows`. Wartości spoza zakresu enumów są odrzucane (`invalid_params`).
- Test `G-03: base VOb properties are stored, validated and survive a verified binsafe save`: wartości są zapisywane, ponownie odczytane z pliku i zapisane z weryfikacją bez różnic.
- Otwarte: pola dekalu (`visual_decal` w ZenKit) oraz sprawdzenie w grze.

### 2026-12-18 — G-07: bezstratne zachowanie obiektów nieznanych klas
- Zapis BIN_SAFE przenosi obiekty klas, których ZenKit nie zna, bajt w bajt z pliku źródłowego (`src/offline/binsafe_raw.cc`). Jednostką jest obiekt wraz z potomkami; w spłaszczonym `VobTree` także dzieci, które ZenKit pomija. Referencje (`§`) do przeniesionych obiektów są odtwarzane z oryginału, a liczniki `childsN` znanych rodziców wracają do wartości z oryginału.
- Dla BIN_SAFE nie trzeba już `allow_class_loss`, o ile znane obiekty nie zmieniły struktury w sesji. Dodanie lub usunięcie obiektu blokuje zapis (`unknown_classes_would_be_lost`, powód `structure_changed`); dopiero `allow_class_loss` zapisuje bez tych obiektów, a wynik to oznacza (`unknown_objects.lost`). Formaty ASCII i BINARY oraz świat bez pliku źródłowego nadal wymagają zgody.
- Złożony plik jest sprawdzany przed weryfikacją: sekwencja znaczników i kluczy, bajty przeniesionych wpisów, indeksy i liczba obiektów. Błąd oznacza brak zapisu; weryfikator w procesie potomnym sprawdza wynik jak dotąd.
- Podgląd silnika (`export_preview`) przenosi te obiekty tak samo. Blokada częściowych odczytów liczy tylko klasy, których ZenKit nie pominął (ZenKit zapisuje „Object not fully loaded” także dla pominiętych klas).
- Testy: 4 nowe przypadki `G-07*` w `tests/offline/offline_tests.cc`; pełny zestaw offline 151/151 (46 923 asercji); testy aplikacji 183 OK. Na prawdziwych światach (`scripts/offline/unknown_class_preservation_test.py`, klasa VOb zmieniona w kopii): OLDWORLD 8 923 obiekty w jednostkach, NEWWORLD 13 050 obiektów w jednostkach; weryfikacja bez różnic; pełna sekwencja elementów identyczna z kopią źródłową (sprawdzona niezależnym prototypem w Pythonie: 88 055 i 253 856 elementów). Wyniki lokalnie w `build/g07/`.
- Nie sprawdzono w grze ani zapisu po zmianie struktury znanych obiektów bez zgody (wymaga dopasowania obiektów po identyfikatorach).

### 2026-12-17 — Reguły Spacera i poprawki po teście modderskim
- `light_presets_import_engine` i `light_presets_export_engine`: presety świateł z `LIGHTPRESETS.ZEN` silnika (11 oryginalnych) do biblioteki sesji i z powrotem do archiwum ASCII w `exports` (parser sprawdzony na oryginalnym pliku, zapis i ponowny odczyt bez strat); pliki gry nie są zmieniane.
- `compile_progress` i `compile_cancel`: postęp (etap, czas, pliki pośrednie, ogon dziennika silnika) i przerwanie trwającej kompilacji z drugiego połączenia HTTP, bez zmiany świata (kompilacja NEWWORLD trwa ok. 90 minut). Przez stdio polecenia idą po kolei, więc tam nie da się ich użyć w trakcie kompilacji.
- `check_world_textures`: czy tekstury materiałów świata (i detali) istnieją w zamontowanych zasobach; OLDWORLD: 287 tekstur, 0 brakujących.
- Potwierdzone w prawdziwym Gothic II (`scripts/app/scenario_modder.py`, `scenario_geometry.py --only house`): `asset_mount_game` z domyślnymi opcjami nie blokuje już podglądu i kompilacji; nowy `zCTrigger` i `zCMover` zapisują się z weryfikacją i mover rusza po wyzwoleniu; światła z wartościami domyślnymi oświetlają pokoje; silnik wczytuje 43 z 44 klas z `add_object` (poza `oCNpc`).
- `compile_lighting` po błędzie silnika jest ponawiane raz (w teście na NEWWORLD identyczne ponowienie przechodziło). `observe` ostrzega, gdy obraz jest starszy od świata. `rotate_object` movera ostrzega o obrocie klatek kluczowych.
- Poprawka audytu P2 (`engine_backend`): slot podglądu aktywny (potwierdzony przez silnik) jest oddzielony od docelowego; nieudane przeniesienie pliku, wczytanie i konfiguracja nie przesuwają go ani nie narażają pliku używanego przez silnik.
- `check_spacer_rules`: ok. 40 reguł raportu błędów Spacera (nazwy, strefy domyślne, skrzynie i klucze, dźwięki, wyzwalacze, światła, WayNet); reguły zależne od skryptów po `script_load_dir`. Nie obejmuje reguł materiałów ani sektorów BSP. Świat oryginalny też dostaje zgłoszenia (np. OLDWORLD: 23 krytyczne).
- Nowe: `mover_key`, `container_set_items`, `add_object(at)`, `add_waypoint` z automatyczną nazwą i `connect_nearest`.
- `asset_mount_game` nie montuje `_work/Data/Worlds` ani `Meshes` (zmapowane pliki blokowały podgląd i kompilację); `add_object` przyjmuje pola bazowe i `bbox`, a bbox nowego obiektu liczy z modelu (także animowanego); `raycast` zwraca `normal` ku promieniowi; `list_classes` podaje etykiety wartości wyliczeniowych.

### 2026-12-17 — Domyślne wartości silnika, nowe polecenia, flagi wyzwalaczy
- `add_object` nadaje nowym obiektom domyślne wartości silnika (światło statyczne białe, wyzwalacz reaguje i odpowiada na wszystkich, dźwięk 100/1200, mover odblokowany, strefy muzyki i dalekiej płaszczyzny) oraz ostrzega o martwych obiektach (zasięg światła 0, brak nazwy dźwięku, efektu albo celu wyzwalacza). Wyłączane parametrem `defaults=false`.
- Nowe polecenia: `new_world` (pusty świat), `list_classes` (klasy możliwe do utworzenia i ich pola z wartościami początkowymi). `find_objects` przyjmuje `category`, `types` i `where` (warunki na polach). `save_world` przyjmuje `format` (binsafe, binary, ascii) i `allow_class_loss`.
- Poprawka: flagi wyzwalacza (`start_enabled`, `react_to_*`, `respond_to_*`, `send_untrigger`) są zapisywane w surowych bajtach ZEN; wcześniej ustawienie ich na `true` znikało przy zapisie i weryfikacja zapisu zgłaszała różnicę. Test regresji w `offline_tests`.
- Poprawka: podgląd w silniku używa czterech plików na przemian zamiast dwóch i pomija zajęty plik (uwaga testera: `engine_file_busy` po wczytaniu dużego świata, potem innego).
- Mapa „zadanie → polecenie” w `AGENT_GUIDE`.

### 2026-12-17 — GUI i dziennik zmian
- `history_log`: wspólny dziennik zmian sesji (kto: `gui`, `stdio`, `api`; polecenie, rewizja, błąd). Serwer HTTP oznacza klienta nagłówkiem `X-ZenBridge-Client`. GUI ma panele **Zmiany** (na żywo także zmiany agenta, z odświeżeniem zaznaczenia i drzewa), **Zasoby** (wyszukiwanie w archiwach gry, `asset_info`, podgląd modelu w silniku, wpisanie modelu do „Nowy obiekt”) i **Geometria** (warsztat, kompilacja, oświetlenie), a właściwości zaznaczonego obiektu są edytowalne (`list_properties`, `set_property`). `/view.png?name=` serwuje zrzut o podanej nazwie z katalogu `screens`. Testy: dziennik, zgodność poleceń GUI z katalogiem.
- Przenośne środowisko w jednym folderze: `scripts/package-portable-app.py`, `Install-ZenBridge.ps1` (kopia gry, Union, wtyczka, światy z archiwów, konfiguracja), dokumentacja `USER_GUIDE` i `AGENT_GUIDE` (PL/EN).

### 2026-12-17 — NEWWORLD
- Pierwsza próba geometrii NEWWORLD znalazła błąd: jeden z 1400 materiałów ma w oryginale nazwę będącą pełną ścieżką z dysku twórców (89 znaków), a warsztat dopuszczał 63. Limit podniesiono do 255 (test regresji w `tests/app`). Plik właściwości materiałów rozdziela teraz nazwę tabulatorem, bo nazwy mogą zawierać spacje.
- NEWWORLD (478 698 trójkątów) i ADDONWORLD przekompilowane przez API w oryginalnym Gothic II: 34/34 sprawdzeń (sektory 154/154 i 74/74, zapis bez różnic, obiekty i waypointy nietknięte, bryła widoczna i blokująca). Kompilacja BSP liczy na jednym rdzeniu bez wzrostu pamięci (dwurdzeniowy AMD GX-217GA 1,65 GHz, 3,8 GB RAM): NEWWORLD ok. 40–50 minut, ADDONWORLD ok. 25. Części `newworld` i `addonworld` scenariusza uruchamiane osobno (`--only newworld,addonworld`, limit w `ZB_NEWWORLD_TIMEOUT`).
- Test utraty materiałów dopuszcza tylko utratę materiałów ze zdegenerowanych poligonów (kompilator je odrzuca); test widoczności bryły używa korelacji struktury luminancji, bo przeliczone oświetlenie zmienia jasność całej sceny.

### 2026-12-17 — miejsce na dysku
- Po audycie dysku i za zgodą właściciela usunięto zduplikowane kopie światów i wyniki zakończonych testów (3,7 GB, każdy plik z hashem w manifeście), zamieniono 304 zrzuty TGA na PNG po weryfikacji piksel po pikselu (1,55 GB → 0,61 GB) i odchudzono kopię testową gry (2,65 GB). Wolne miejsce: z 2,1 do 9,0 GB. Logi, raporty i oryginalna instalacja gry bez zmian.
- `New-NativeTestGame.ps1` tworzy kopię minimalną, z `-With` i `-Restore` dla dialogów, filmów i modów.
- Skrypty testów natywnych kończą z PNG zamiast TGA (`Convert-Shots.ps1`, `scripts/tools/shots_to_png.py`); program usuwa TGA z wtyczki zaraz po odczycie.

### 2026-12-16 — geometria poziomu i kompilacja
- **API:** grupa `geometry` (18 poleceń) i `engine_hero_walk`; razem 176 poleceń. Geometrię edytuje się w warsztacie ścian, a `compile_geometry` kompiluje siatkę, BSP, portale i oświetlenie oryginalnym silnikiem i podmienia w sesji tylko sekcję MeshAndBsp. `compile_lighting` przelicza samo oświetlenie. Opis: [docs/APP.md](docs/APP.md).
- **Backend offline:** `replace_world_geometry` (z undo/redo, surowe bajty sekcji zachowane w zapisie), `export_mesh_obj` z postacią źródłową, lightmapa i flagi w `get_polygon`. 130 poleceń.
- **Wtyczka:** `mesh_compile`, `hero_walk`.
- **ZenKit, łatka 0016:** czytnik nagłówka archiwum binarnego pomijał wszystkie znaki nowej linii po `END`, więc świat z siatką o 10, 266 albo 522 materiałach był nieczytelny. Test regresji w `tests/offline`.
- **Weryfikacja w Gothic II** (`scripts/app/scenario_geometry.py`): kopia OLDWORLD z dodaną bryłą (86 927 ścian, 38/38 sektorów, 7971 VObów i 1408 waypointów bez zmian, kolizja, klatki z tych samych kamer, zabicie gry w trakcie kompilacji), dom od zera (2 sektory, portale, czerwone i niebieskie światło, przejście postaci przez drzwi, przeliczenie światła na zielone), świat nieskompilowany z `P:`, `PN:`, `PI:` i `GHOSTOCCLUDER`. Osobna część (2026-12-17, 26/26) kompiluje po każdej operacji: zmianie materiału, UV, przesunięciu wierzchołków i bryły, imporcie OBJ i usunięciu.
- **Właściwości materiałów przy kompilacji:** `geometry_set_material(properties=...)`. Wcześniej po `set_material` na siatce poziomu nie dało się skompilować świata; teraz odmowa podaje właściwą drogę. W grze: materiał bez kolizji przepuszcza postać, właściwości przeżywają rekompilację i zapis (13/13).
- **`GHOSTOCCLUDER` potwierdzony w renderingu:** płyta jest niewidzialna, a bryła stojąca za nią nie jest rysowana (7/7).
### 2026-12-21 — Licencja MIT
- Decyzja właściciela: własny kod ZenBridge jest dostępny na MIT, również do modyfikacji, forków, zmiany przeznaczenia i zastosowań komercyjnych. Zależności i cudze zasoby zachowują własne licencje. Zaktualizowano README PL/EN oraz informacje licencyjne.

### 2026-12-16 — Public Beta
- Stan rewizji `1f65fc1` opublikowany na `main` jako wersja rozwojowa do wypróbowania. Bez taga i bez wydania.
- Nowe README (PL i EN) z instrukcją uruchomienia i podłączenia agenta, zrzutami ekranu, wynikami testów i ograniczeniami; macierz zgodności ze Spacerem II i lista ograniczeń przepisane do aktualnego stanu; starsze dokumenty przekazania oznaczone jako historyczne.
- CI uruchamia się także na `main`.

### 2026-12-16 — API dla agentów: kompletny katalog poleceń, percepcja świata, synchronizacja na żywo
- **API:** 157 poleceń za jednym interfejsem, odkrywanych przez `describe` (grupy, grupa, pojedyncze polecenie). Każde polecenie `zenbridge-offline` i wtyczki jest udostępnione albo wyłączone z powodem (`src/app/zenbridge/catalog.py`); pilnują tego testy. Eksporty są ograniczone do katalogu roboczego programu, operacje złożone są jedną rewizją i jednym krokiem `undo`.
- **Percepcja:** `observe` (klatka + kamera + rewizja + obiekty z identyfikatorami), `pick` i `project_points`, `object_visibility` (z pikseli), `frame_view`, `preview_model`, `evaluate_placement`, `measure_object`, `set_resolution`. Nowe polecenia wtyczki: `scan`, `vob_sync`.
- **Synchronizacja:** przesunięcia, obroty, usunięcia i dodanie `zCVob` trafiają do działającego świata bez przeładowania ZEN, z kontrolą odczytem z silnika; pozostałe zmiany nadal idą pełną drogą.
- **Zapis:** odcisk świata do weryfikacji nie dekoduje już lightmap (haszuje ich surowe bajty) i liczy się równolegle z weryfikacją w procesie potomnym. Zakres weryfikacji bez zmian.
- **Pomiary** (`scripts/app/benchmark.py`, Khorinis, ten sam komputer, pojedyncze przebiegi, baza: `5680206`):

| Operacja | Przed | Po |
|---|---|---|
| Odświeżenie podglądu po przesunięciu obiektu (średnia z 3) | 24,2 s | 0,21 s |
| Zapis na dysk przy takim odświeżeniu | pełny eksport ZEN (ta sama droga co pełne wczytanie: 83 MB) | 0 MB |
| Pełne wczytanie podglądu | 24,2 s | 22,3 s |
| Zapis świata z weryfikacją | 79,6 s | 30,3 s |
| Pierwszy podgląd (z uruchomieniem gry) | 43,3 s | 42,2 s |
| Szczytowa pamięć backendu offline (praca / po zapisie) | 258 / 334 MB | 258 / 334 MB |
| Uruchomienia gry w całym cyklu | 1 | 1 |

- **Weryfikacja w Gothic II** (kopia Khorinis, `scripts/app/scenario_agent.py`): 68/68 sprawdzeń. Mapowanie piksel → punkt → piksel: mediana 0,00 px w 1600×900 (48 punktów, 4 kamery, p95 0,01 px), 1280×720 i 1024×768 (po 24 punkty, 2 kamery). Obiekt za przeszkodą: 0 widocznych pikseli (`occluded`), bez niej 5372. Pięć beczek postawionych automatycznie: bez przecięć, odstęp od podłoża 0,0.

### 2026-12-16 — integracja: jeden program ZenBridge
- Nowy program `zenbridge.cmd` (`src/app/zenbridge/`, Python 3, tylko biblioteka standardowa): GUI w przeglądarce oraz ten sam interfejs poleceń po HTTP i stdio. Sam uruchamia i zamyka `zenbridge-offline` oraz Gothic II z wtyczką. Opis: [docs/APP.md](docs/APP.md).
- Podgląd: bieżąca rewizja jest eksportowana (`export_preview`, nowe polecenie backendu offline) i wczytywana do działającej gry bez restartu. `status` mówi, czy podgląd jest aktualny.
- Powiązanie trwałych ID z obiektami w silniku przez nowe polecenie wtyczki `vob_dump`; na Khorinis 99,7% obiektów jednoznacznie. `pick` wtyczki zwraca też klasę i pozycję trafionego VOba.
- Naprawiony use-after-free we wtyczce: po drugim `open` w tym samym procesie `cam_own` podpinał zwolniony VOb poprzedniego świata i gra kończyła się naruszeniem pamięci.
- Weryfikacja: `scripts/app/scenario.py` w Gothic II na kopii Khorinis, 54/54 sprawdzeń, w tym zabicie backendu offline i gry w trakcie sesji. Testy programu na atrapach i z prawdziwym backendem w CI.

### 2026-12-16 — domknięcie stabilizacji (audyt ZB-06, ZB-11, ZB-13, ZB-17, ZB-18, ZB-21, ZB-24; movery, wydajność)
- **ZB-06:** `wp_remove` w zestawie zmian porównuje wszystkie właściwości i połączenia usuwanego waypointa ze stanem bazowym. Konflikt zachowuje punkt z krawędziami; w trybie `abort` wycofywany jest cały zestaw.
- **ZB-17:** poprawka z `01d53d7` nie działała w silniku (ścieżka `DIR_WORLD` jest względna do katalogu gry) i wtyczka nadpisywała istniejące pliki. Naprawione, także dla `save_world_nohero`. ZB-17 i ZB-18 sprawdzone w Gothic II klientem Pythona: `scripts/native/Invoke-NativeClientTest.ps1`, 12/12.
- **Movery:** klatki kluczowe `zCMover` podążają za przesunięciem, obrotem, duplikacją, prefabem i kopiowaniem. Wcześniej przesunięty mover wracał w grze na stare miejsce.
- **Wydajność (NEWWORLD):** otwarcie 33–47 s → 3,2 s (wstępna kontrola nie liczy już odcisku świata), 2500 × `add_object` 31–36 s → 1,8 s (nadzorca nie śpi do taktu zegara Windows). Ponowne otwarcie z dopasowaniem 23288 ID: 8 s. Zapis z weryfikacją bez zmian, ok. 60 s.
- **Pamięć:** `rollback_edit` zwalnia utworzone obiekty i usuwa cofnięte polecenia z dziennika. Dziesięć wsadów po 2500 obiektów z cofnięciem: ok. 200 MB bez trendu (wcześniej +4,4 MB na wsad).
- **ZB-11:** test na kopii prawdziwego świata z nieznaną klasą: zapis odmówiony, plik nie powstaje. **ZB-13:** zapis ASCII OLDWORLD, 0 różnic. **ZB-21:** test regresji w zielonym jobie ASan/UBSan. **ZB-24:** akceptacja 3/3 na oryginalnych światach; źródła geometrii poziomu raportowane osobno.
- **Weryfikacja końcowa:** testy offline lokalnie (Windows, MSVC, Release) 136/136 przypadków, 44 349 asercji; test wydajności `stage 11: performance on a large world` był w tym przebiegu **pominięty** (`-tce="stage 11: performance*"`) i nie jest wliczony w ten wynik. W Gothic II pięć kolejnych cykli edycja–zapis–ponowne otwarcie po 19/19 (NEWWORLD ×3, OLDWORLD, ADDONWORLD).

### 2026-12-16 — stabilizacja podstaw (audyt ZB-10, ZB-11, ZB-15, ZB-22 i ZB-25–ZB-30; częściowo)
- **Stabilne ID obiektów (ZB-15):** tablica ID wiązana z rewizją pliku przez SHA-256 (`zenbridge-ids` v2). Ten sam plik: dopasowanie strukturalne po pozycji w hierarchii. Zmieniony plik: dopasowanie wielokryterialne z indeksem; konflikt raportowany, bez zgadywania. ID zachowane przy edycji, zapisie i zmianie nazwy, pozycji i rotacji (`src/offline/world_session.cc`, testy w `tests/offline`).
- **Liczniki po wycofaniu (ZB-22):** obiekty utworzone w cofniętym wsadzie nie zostają w sesji, a ich ID wraca do puli. Test mierzy liczbę zachowanych obiektów; pamięci procesu nie mierzono.
- **Dziennik (ZB-10):** polecenia sterujące (`begin_edit`, `commit_edit`, `rollback_edit`, `undo`, `redo`) nie trafiają do dziennika; po cofnięciu odpowiedź ma `replayable: false`.
- **Ochrona przed utratą danych (ZB-11, częściowo):** zapis odrzucany, gdy ZenKit pominął nieznane klasy lub obiekty tylko częściowo; komunikaty ERROR z odczytu świata trafiają do `reader_errors` w `open_world`; MSH odczytany z błędem ZenKit jest odrzucany przy imporcie (`msh_read_errors`). Otwarte: test regresji na świecie i zachowanie nieznanych pól (wymaga zmiany w ZenKit).
- **Cykl w silniku dla waypointów (regresja harnessu):** wysokość i współrzędne XZ sprawdzane osobno; punkty na płaskim podłożu + 50 (wzorzec `tests/native/waypoint-height-baseline.json`). Wynik: OLDWORLD, NEWWORLD, ADDONWORLD po 19/19 w silniku na kopii.
- **Ostrzeżenie `Mesh … b020`:** ustalone jako błąd zapisu ZenKit (brak bajtu `alpha_test`), naprawiony łatką 0010. Szczegóły w `docs/HANDOVER_PL.md`.
- **Zakres nie objęty tym wpisem:** prefaby, hierarchia i cofanie/ponawianie w grze; stabilność wielu cykli; ZB-13, ZB-17, ZB-18, ZB-21, ZB-24.

### 2026-12-14 — D3: oświetlenie statyczne w jakości hi, zapis zgodny z oryginałem co do rozmiaru (w toku)
- `compile_light [lightmaps|vertex] [mid|hi]` (`src/native/plugin/zenbridge_plugin.cc`) przelicza oświetlenie statyczne na zachowanej siatce i BSP (`GenerateStaticWorldLighting`, jak `DoCompileLight` w SpacerNET). Test `scripts/native/Invoke-CompileWorldTest.ps1 -LightOnly` domyślnie używa jakości `hi`.
- Wynik zapisu względem oryginału OLDWORLD (`0xB000`–`0xB060`): wszystkie chunki poza `0xB026` (tekstury lightmap) i `0xB040` (cechy wierzchołków) mają tę samą długość. Jakość `low` dawała 13 tekstur i blok 10,16 MB; jakość `hi` daje 31 tekstur wobec 30 w oryginale i blok 12 830 376 B wobec 12 848 028 B. Różnica `0xB040` (864 B) pozostaje w obu przebiegach.
- Walidacja: BIN_SAFE POPRAWNY (10310 obiektów). Oryginalny silnik otwiera zapis bez błędów w logu wtyczki, podgląd zwraca 1100 obiektów, zrzut z silnika pokazuje poprawnie oświetlony świat z bohaterem.
- Kompilacja BSP i geometrii z VObów poziomu (`compile_world`) nadal nie działa na świecie skompilowanym: daje BSP z jednym węzłem i zerem sektorów, bo źródła geometrii poziomu (3DS/ASC) nie są w grze. Wymaga importu geometrii (sekcja 5).
- Awarie renderu po pełnej kompilacji (`zCAIPlayer::CheckFloorSliding`, `zCAICamera::CheckUnderWaterFX`) rozwiązane wyjęciem bohatera i kamery na czas przebudowy oraz `SetAI(0)` kamery, jak w `WorldAfterLoad`. Lokalizacja z offsetów wyjątków i `G2A_Names.hpp` (logger wyjątków w wtyczce).
- Geometria: `export_mesh_obj` (backend offline, bez silnika, źródło tylko do odczytu) zapisuje siatkę OLDWORLD: 48 332 wierzchołków, 141 902 UV/normalnych, 86 927 ścian, zero złych indeksów (`scripts/offline/Invoke-MeshObjExportTest.ps1`). Eksport 3DS z silnika (`export_bsp_3ds`) nie działa na świecie skompilowanym: `cbspTree` jest pusty i `SaveBspTreeMesh3DS` ulega awarii; komenda teraz odrzuca to wywołanie z komunikatem `cbsp_tree_empty`.
- Test round-trip geometrii poziomu (`scripts/offline/Invoke-LevelCompoRoundTrip.ps1`): `export_mesh_obj` → `import_obj_model` (MSH 8,3 MB) → `add_object zCVobLevelCompo` z tym MSH → `save_experimental` (BIN_SAFE, weryfikacja po ponownym odczycie, źródło bez zmian). W silniku `compile_world` nadal daje 1 węzeł BSP. Diagnostyka w `compile_world` (przejście po `globalVobTree`, log `class ... xN`) pokazuje, że silnik nie wczytuje żadnego VOba `zCVobLevelCompo` ze świata skompilowanego: oryginalny OLDWORLD ma 8125 VObów w klasach zCVob, zCVobSpot, oCItem, zCVobLight, zCVobSound itd., bez level compo; round trip też bez level compo. Poprzednia uwaga, że diagnostyka jest niewiarygodna, była błędna. Następny krok: świat nieskompilowany (zapis edytorski z silnika bez MeshAndBsp) z VObem level compo, albo wczytanie geometrii innym sposobem. Eksport OBJ nie niesie lightmap ani flag wielokątów.
- Świat nieskompilowany: `save_world` w silniku (`Invoke-CompileWorldTest.ps1 -ViaUncompiled -SkipSave`) zapisuje ok. 6 MB ASCII bez bloku MeshAndBsp; silnik go otwiera. Backend offline nie otwiera tego pliku (`world_parse_failed`, proces potomny ZenKit zawodzi), więc VOb poziomu nie da się dodać offline. `Invoke-LevelCompoRoundTrip.ps1` ma teraz parametr `-MeshSource` (siatka z oryginału, VOb do innego świata).
- Nie zrobione: porównanie wartości lightmap z oryginałem, wyjaśnienie różnicy `0xB040` (864 B).

### 2026-12-14 — D1: serializacja MeshAndBsp zgodna z oryginałem (łatki ZenKit 0008–0011)
- Przyczyny różnic w zapisie ZenKit, każda w osobnej łatce w `patches/zenkit/`:
  - 0008: nagłówki `date` i `user` były zapisywane także w archiwach świata (`saveGame 0`), a pole `objects` miało o jeden znak za dużo. Zmieniało to długość chunka MATERIAL (0xB020).
  - 0009: pola tekstowe `texScale` i `texAniMapDir` w formacie oryginału (8 cyfr znaczących, wykładnik z trzema cyframi, np. `9.9999997e-005`).
  - 0010: dla G2 po podarchiwum MATERIAL czytelnik oczekuje bajtu `alpha_test`, którego writer nie zapisywał. To była przyczyna ostrzeżenia `Mesh … b020` (D2).
  - 0011: pole nagłówka HEADER drzewa BSP (ushort, nieopisane w ZenKit) było zawsze zapisywane jako 2, a w oryginale ma wartość 3. Silnik nie otwierał świata z wartością 2. Teraz wartość z pliku jest zachowywana.
- Test `scripts/offline/Invoke-MeshSaveTest.ps1 -KeepOutput` (OLDWORLD, bez zmiany geometrii, z `allow_mesh_reserialization`): różnica zapisu 0, walidacja BIN_SAFE POPRAWNY. Długości wszystkich chunków MeshAndBsp i rozmiar bloku (12 848 028 B) są zgodne z oryginałem. Chunk MATERIAL (0xB020) jest identyczny bajt w bajt. Część BSP po siatce jest identyczna, poza nagłówkiem tree, który jest już zachowywany.
- Pozostałe różnice bajtów nie zmieniają długości i nie blokują wczytania: padding pola daty w 0xB000 (oryginał zawiera wartość z pamięci, ZenKit zapisuje zero) oraz kolejność tekstur lightmap w 0xB026 (ZenKit zapisuje je z `unordered_map`). Próba zapisu w kolejności pierwszego użycia nie zgadzała się z oryginałem, więc ją wycofano.
- Silnik: `scripts/native/Invoke-EngineOpenCheck.ps1`. Oryginał się otwiera. Zapis ZenKit otwiera się bez błędów w logu wtyczki i daje podgląd z 1101 obiektami. Liczba obiektów w podglądzie zmienia się między przebiegami nawet dla oryginału (1100 i 1101), więc zależy od kadru. Przed poprawką 0011 silnik nie otwierał zapisu, co potwierdził test z hybrydą (oryginał z podmienionym blokiem MeshAndBsp).
- Uwaga do rozważenia: zewnętrzny nagłówek zapisu offline zawiera datę i nazwę użytkownika systemu (tak jak oryginalny zapis save). Pliki są tylko lokalne, ale przy udostępnianiu świata warto to ograniczyć.
- Nie zrobione: edycja geometrii z ponowną serializacją, potwierdzenie zniknięcia ostrzeżenia w zkprobe z aktualnym zestawem łatek, kompilacja BSP i lightmap przez natywne funkcje ZenGin (D3).

### 2026-12-14 — A2: analiza stabilnych identyfikatorów (odczyt z nagłówków, bez zapisu)
- `zCVob::vobID` jest licznikiem w czasie działania: `ResetIDCtr()` i `GetNextFreeVobID()` (`reference/.../zVob.h`). Nie jest częścią zapisu świata, więc nie może być stabilnym ID przez zapis i ponowne otwarcie (potwierdza to zmiana ID między zapisami w CHANGELOG 2026-12-13).
- Wniosek: stabilne ID wymaga trwałego pola zapisu. Kandydaci: `presetName` (zapisywany w .ZEN, ale ma znaczenie w silniku, więc ryzyko zmiany zachowania) albo tabela pomocnicza powiązana z obiektem. Decyzja projektowa przed implementacją; bez niej A2 pozostaje otwarte.

### 2026-12-14 — audyt dysku C: i sprzątanie (zgoda właściciela)
- Stan przed: 3,77 GB wolnego z 58,08 GB. Stan po: **6,38 GB** wolnego (zajęte 51,70 GB). Odzyskano 2,6 GB, cel 10–15 GB nieosiągalny bez ruszania systemu, programów lub danych niejednoznacznych (patrz niżej).
- Przeniesiono do `DO_USUNIECIA` i trwale usunięto po sprawdzeniu (manifest `build/cleanup/manifest-audit-20261214-004343.tsv`, 240 pozycji, 2334 MB):
  - duplikaty bajt w bajt (SHA-256, `build/cleanup/plan-duplicates.json`): 14 kopii zapasowych `.bak` (661 MB) i 10 kopii roboczych w `_work` (489 MB). Każda ma zachowany odpowiednik (oryginał w `sandbox/worlds` albo zapis w `save-test`); w manifeście jest ścieżka zachowanej kopii;
  - zrzuty i logi (`.tga`, `.png`, `.log`) w `build/light-test`, `build/fog-test`, `build/light-avg`, `build/native-regression` (683 MB); wyniki (`result.json`/`summary.json`) zostały w tych katalogach;
  - katalogi wynikowe kompilacji w `sandbox/eq9gdp-test` (`build`, `build2`, 502 MB), nieśledzone przez git, odtwarzalne z kodu (worktree i jego zmiany zostały nietknięte).
- Przejściowe przebiegi `preview-test` (5 pozycji, 28 MB) usunięte trwale; ostatni przebieg z wynikami został w `build/preview-test/20261214-001233`.
- Nie ruszano: Windows (21,7 GB), pagefile i hiberfil (4,9 GB), programy i Visual Studio (`Program Files (x86)` 9,4 GB, `ProgramData` 2,06 GB), oryginalne światy i instalacja Gothica (`game/`, `sandbox/worlds`), kopia testowa Gothica (4,57 GB), wyniki badań (`build/research`, `build/stage3-control`), toolchainy i zależności aktywnych kompilacji.
- Do decyzji właściciela (nie wykonano): (a) `SoftwareDistribution` Windows Update 1,21 GB i ewentualne wyłączenie hibernacji (1,52 GB) to zmiany konfiguracji systemu; (b) `ProgramData\Package Cache` 0,53 GB to cache instalatora Visual Studio (usunięcie uniemożliwi naprawę komponentów); (c) `AppData\Local\OpenAI` 0,67 GB, `AppData\Local\Claude-Data` 0,46 GB, `.cache\codex-runtimes` 1,14 GB i `.codex` 0,50 GB to dane innych aplikacji, których nie klasyfikuję jako zbędne; (d) `sandbox/native-regression/_archive_engine-test` 0,23 GB, niesklasyfikowany.
- Wolne miejsce wystarcza do dalszego rozwoju ZenBridge (testy zapisu światów wymagają ok. 0,1–0,3 GB na przebieg), ale przy obecnym tempie zapisów próg 2 GB z AGENTS.md wróci w ciągu kilku przebiegów. Zalecam ograniczanie kopii roboczych (pkt 12 AGENTS.md).

### 2026-12-14 — punkty 4–5 w silniku (trigger, dźwięk, PFX)
- `scripts/native/Invoke-Points45NativeTest.ps1`: jeden zapis NEWWORLD (trigger `EVT_ADDON_TROLLPORTAL_MASTER_01` fire_delay_sec 2,75 i retrigger 4,5; dźwięk `OW_CROW` radius 1234,5 i volume 0,37; PFX `..._EDGES_01` kill_when_done 0→1). Wynik: `build/points45/20261214-010658`.
- Trigger: silnik odczytuje 2,75 i 4,5 (zgodnie z zapisem). Źródło (`build/points45/20261214-011218`) daje 0 i 0, więc zmiana przeszła przez silnik. Zgodne.
- PFX: kill_when_done 1 w silniku po zapisie, 0 w źródle. Zgodne.
- Dźwięk: `sound_state` pokazuje radius 2500 i volume 100 zarówno dla zapisu z 1234,5 i 0,37, jak i dla niezmienionego źródła (3000 i 80 w pliku, offline). Komenda nie zwraca więc wartości z archiwum. Nie można tego uznać za weryfikację zapisu. Otwarte: sprawdzić, które pole czyta `sound_state` w pluginie i czy silnik nadpisuje promień przy tworzeniu VObu.
- Mover (`EVT_XARDAS_SECRET_01`): tylko odczyt stanu (keyframes 2, move_speed 0,05). Brak pola w list_properties, więc bez werdyktu.


### 2026-12-14 — etap 3: cykl edycji (dodanie, przesunięcie, waypoint, usunięcie, zapis, ponowne otwarcie)
- `scripts/native/Invoke-Stage3CycleTest.ps1`, wynik `build/stage3-cycle/20261214-014317`: jeden zapis offline (differences 0, mesh_preserved true). Dodany `ZB_CYC_ADD` przesunięty na (30120, 5260, −15620), po ponownym otwarciu w nowym procesie silnika `vob_info` zgadza się z zapisem. Usunięty `ITPO_HEALTH_01` (vob:1086): liczba obiektów o tej nazwie spada z 28 do 27, brak obiektu na jego pozycji. Waypoint `ZB_WP_CYC` obecny w silniku.
- Błąd w pierwszych próbach: ID obiektu z sesji edycji nie przeżywa zapisu (`unknown_object` przy ponownym odczycie offline). Potwierdza problem A2. Odczyt po nazwie działa.
- Obserwacja: `waypoint_info` w silniku podaje wysokość 5198,2 dla waypointu zapisanego na 5260 (offline odczytuje 5260). Silnik prawdopodobnie przesuwa waypoint na podłoże przy wczytaniu. Do sprawdzenia w kontekście eksperymentu waypoint-height.
- Nie sprawdzono w silniku: usunięcie przez `vob_info` (nazwa nie jest unikalna), model wizualny, połączenia WayNetu.


### 2026-12-14 — etap 3: model wizualny przy tworzeniu VOba
- `scripts/native/Invoke-VisualChangeTest.ps1`, wynik `build/visual-change/20261214-014907`: VOb dodany z `visual = ITPO_HEALTH_01.3DS`, zapis offline (differences 0), ponowne otwarcie w nowym procesie silnika: `vob_info` zgłasza ten sam model i `show_visual` true. Zgodne.
- Nie sprawdzono: zmiany modelu istniejącego obiektu (brak komendy w API). Katalog zasobów (`asset_resolve`) zwraca kandydatów `.MRM`, ale `found` jest puste, więc nazwa pliku nie jest potwierdzona w katalogu.


### 2026-12-14 — etap 3: połączenie WayNetu (connect_waypoints)
- `scripts/native/Invoke-WayNetTest.ps1`, wynik `build/waynet/20261214-015248`: dwa nowe waypointy `ZB_WP_A` i `ZB_WP_B` połączone offline (krawędź po obu stronach, offline edges 1/1), zapis (differences 0), ponowne otwarcie w nowym procesie silnika: `waypoint_info` zgłasza `edge_count` 1 i sąsiada po obu stronach. Zgodne.
- Obserwacja: wysokość obu waypointów w silniku wynosi 5198,2 przy zapisanych 5260 (jak w cyklu edycji). Potwierdza, że silnik przesuwa waypointy na podłoże przy wczytaniu. Do wyjaśnienia w kontekście waypoint-height.
- Nie sprawdzono: rozłączanie krawędzi, waypoint z więcej niż jedną krawędzią, WayNet w innym świecie.


### 2026-12-14 — wysokość waypointów: oryginalne a dodane
- `scripts/native/Invoke-WaypointLoadCheck.ps1`, wynik `build/waynet/load-check-20261214-015739`: oryginalny waypoint `TOT` z NEWWORLD ma w silniku dokładnie tę samą pozycję co w pliku (37896,812 / 5489,539 / 33678,422). Wczytanie świata nie przesuwa więc istniejących waypointów.
- Zmiana wysokości (5260 → 5198,2) dotyczy tylko waypointów dodanych offline przez `add_waypoint`: zapis offline ma 5260, silnik podaje 5198,2. Przyczyna nieustalona (przesunięcie przy dodawaniu w silniku albo przy zapisie offline). Do sprawdzenia: zmiana pozycji istniejącego waypointu i odczyt w silniku.


### 2026-12-14 — wysokość waypointów: korekta poprzedniego wniosku
- **Korekta:** wpis z 2026-12-14 (commit `48da96b`) twierdził, że oryginalne waypointy zachowują pozycję w silniku. To prawda tylko dla niezmienionego `TOT` i nie oznacza, że silnik czyta zapisaną wysokość. Test przesunięcia (`scripts/native/Invoke-WaypointMoveTest.ps1`) to pokazał.
- Przesunięcie `TOT` w górę o 50 (X bez zmian), zapis offline 5539,539; silnik po wczytaniu podaje Y 5489,539 (wysokość oryginalna). Wynik: `build/waynet/move-*` (przebieg Y).
- Przesunięcie `TOT` o 200 w X (Y bez zmian): zapis offline X 38096,812 / Y 5489,539; silnik X 38096,812 (zgodne), Y 5466,385 (zmienione). Silnik czyta X i Z z pliku, a Y jest przeliczane przy wczytaniu.
- Sprawdzenie podłoża (promień w dół z Y 5600): pod `TOT` podłoże na 5439,539, pod `ZB_WP_A` na 4253,002. Prosta reguła „podłoże + stała" nie tłumaczy obu punktów; mechanizm nieustalony.
- Wniosek operacyjny: ZenBridge nie może zakładać, że wysokość waypointu z zapisu offline zostanie zachowana w silniku. Do dokumentacji i przyszłego sprawdzenia (zmiana wysokości przy wczytaniu).


### 2026-12-14 — etap 3, punkt 3 celu: urządzanie lokacji w Khorinis (pierwszy krok)
- `scripts/native/Invoke-FurnishTest.ps1`, wynik `build/furnish/20261214-021114`: w NEWWORLD dodano skrzynię z realnym modelem `CHESTBIG_NW_RICH_LOCKED.MDS` (model z `NW_GOLEMCHEST`) i światło `zCVobLight`. Zapis offline (differences 0), ponowne otwarcie w nowym procesie silnika: klasa, model, pozycja i dane światła zgodne. Pozycja Y skrzyni nie została zmieniona przez silnik (różnica zachowania względem waypointów).
- Nie sprawdzono wizualnie (zrzut ekranu). Brak: wzrokowa weryfikacja lokacji, oświetlenia i wyboru miejsca na podstawie obrazu.


### 2026-12-14 — urządzanie lokacji: weryfikacja wizualna (zrzut z silnika)
- `scripts/native/Invoke-FurnishShot.ps1`, wynik `build/furnish/shot-20261214-021918`: po otwarciu `S3_FURN.ZEN` w silniku (po `screen_clear` i `freeze_world on`, bez menu) ujęcie od południowego zachodu pokazuje skrzynię z modelem `CHESTBIG_NW_RICH_LOCKED.MDS` stojącą na podłożu. Zgodne z zapisem.
- Ujęcie od północnego wschodu pokazuje niebo: skrzyni nie widać, mimo że `project` podaje ją w kadrze. Projekcja nie uwzględnia zasłaniania, co potwierdza otwarty problem widoczności (A3). Zrzut tego ujęcia nie dowodzi obecności skrzyni.
- Poprzednie przebiegi (`shot-20261214-021522`, `shot-20261214-021736`) pokazywały menu główne lub kamerę nieustawioną; nie są dowodem. Brak `cam_own` i `screen_clear` w pierwszych wersjach skryptu.
- Ciemna skrzynia po lewej na zrzucie prawdopodobnie to oryginalny `NW_GOLEMCHEST` w pobliżu, nie dodany obiekt. Nie zweryfikowano tego (brak identyfikatora w kadrze).


### 2026-12-14 — A2: trwałe identyfikatory VObów (tabela pomocnicza obok świata)
- Decyzja właściciela: tabela `<świat>.zbids.json` obok pliku ZEN, format ZEN bez zmian. Zapis tabeli powstaje razem z zapisem świata (przed zatwierdzeniem); przy otwarciu tabela jest wczytywana i dopasowywana.
- Dopasowanie: dokładne (nazwa, typ, pozycja, tolerancja 0,01) i tylko przy jednym kandydacie; przy zerze dokładnych trafień jednoznaczne po (nazwa, typ) wśród nieprzypisanych; w pozostałych przypadkach brak przypisania (raport `ambiguous`, `unmatched`).
- Test `scripts/offline/Invoke-StableIdTest.ps1` (wynik `build/stable-ids/20261214-*`): zmiana nazwy (A → ZB_ID_A_RENAMED) i pozycji zachowuje identyfikator; dwa duplikaty nazwy w różnych pozycjach zachowują swoje; dwa obiekty o tej samej nazwie i pozycji dostają nowe identyfikatory, nie stare; identyfikatory unikalne po ponownym otwarciu; zapis z 0 różnic.
- Cały świat NEWWORLD: 23 276 z 23 294 obiektów zachowuje identyfikator; 18 nie ma jednoznacznego dopasowania (16 × LEVEL-VOB o tej samej nazwie i pozycji, 2 testowe).
- Nie sprawdzono: hierarchia i zmiana rodzica po ponownym otwarciu; zgodność z natywnym silnikiem (tabela jest tylko po stronie offline).
- Źródło pozostaje bez zmian: świat bez tabeli działa jak dotąd (brak tabeli = brak dopasowania).

### 2026-12-14 — zmiana modelu istniejącego obiektu (korekta)
- **Korekta:** wcześniejsze wpisy mówiły, że zmiana modelu istniejącego obiektu nie jest możliwa („brak komendy w API"). To był błąd: `set_property` z polem `visual` już istnieje (`world_session.cc`, obsługa `visual`).
- Test `scripts/native/Invoke-VisualSetTest.ps1` (wynik `build/visual-change/20261214-110249`): obiekt dodany z `ITPO_HEALTH_01.3DS`, potem `set_property visual` na `CHESTBIG_NW_RICH_LOCKED.MDS`, zapis (differences 0), ponowne otwarcie w nowym procesie silnika: `vob_info` zgłasza nowy model, `show_visual` true. Zgodne offline i w silniku.
- Nie sprawdzono: zmiany modelu obiektu oryginalnego świata (nie dodanego w sesji) i kolizji po zmianie modelu.

### 2026-12-14 — A2: hierarchia w tabeli identyfikatorów
- Dopasowanie uwzględnia rodzica: wpisy są przetwarzane od korzeni w dół; dziecko musi leżeć pod rodzicem, którego identyfikator został już jednoznacznie dopasowany. Gdy rodzic nie jest rozstrzygnięty, warunku rodzica nie stosuje się, bo nierozstrzygnięty rodzic (np. jeden z 16 × `LEVEL-VOB`) odcinałby całe poddrzewo. Zasada jednoznaczności obowiązuje nadal.
- Pierwsza wersja tej poprawki odcinała poddrzewa (21 dopasowań zamiast 23 276); wykryto to w raporcie i poprawiono.
- Test `scripts/offline/Invoke-HierarchyIdTest.ps1` (wynik `build/stable-ids/hier-20261214-*`): dwaj rodzice i pod każdym dziecko `ZB_H_C` o tej samej pozycji. Oba dzieci zachowują identyfikatory swoich rodziców. Zapis z 0 różnic.
- Ponowny test `Invoke-StableIdTest.ps1` (wynik `build/stable-ids/20261214-112312`): 23 276 dopasowanych, 18 niejednoznacznych (16 × `LEVEL-VOB`, 2 testowe), 0 nieodnalezionych; wszystkie sprawdzenia zgodne.
- Nie sprawdzono: zmiana rodzica po ponownym otwarciu (przepięcie obiektu).

### 2026-12-14 — A3: zasłanianie w projekcji (ograniczenie, nie rozwiązanie)
- `project x y z [vob]` zwraca teraz `visible`, `occluder` i `hit`. Opcjonalna nazwa VOba: trafienie w jego własną powierzchnię nie liczy się jako zasłonięcie (bez tego punkt skrzyni był „zasłonięty" przez samą skrzynię).
- Test `scripts/native/Invoke-FurnishShot.ps1` (wynik `build/furnish/shot-20261214-114035`), dwa ujęcia skrzyni `ZB_FURN_CHEST` w Khorinis:
  - SW: zrzut pokazuje skrzynię; ray z flagą 0 mówi widoczna. Zgodne.
  - NE: zrzut pokazuje niebo; ray z flagą 0 mówi widoczna. **Niezgodne** — promień nie trafia w przeszkodę.
  - Flaga 164 (statyczne poligony): SW i NE zasłonięte, trafienie ok. 100–130 jednostek od kamery, w geometrii kolizji niewidocznej na obrazie. **Niezgodne** z SW.
- Wniosek: widoczność z promieni nie odwzorowuje obrazu dla świata. Flaga 0 zostaje (jak w `preview`); flaga 164 nie nadaje się do widoczności. Potrzebna widoczność z bufora renderu (piksele), nie z fizyki.
- `project` działa bez zmian dla dotychczasowych wywołań (argumenty opcjonalne).

### 2026-12-14 — A3: widoczność z pikseli (weryfikacja)
- Nowa komenda natywna `vob_show <nazwa> <0|1>` (pole `showVisual`, poprzednia wartość w odpowiedzi). Test `scripts/native/Invoke-VisibilityPixelTest.ps1`: dla każdego ujęcia zrzut z obiektem i zrzut bez niego; `scripts/native/Compare-TgaRegion.py` liczy zmienione piksele w obszarze obiektu.
- Wynik `build/visibility-pixel/20261214-*`: SW — obszar skrzyni zmienia się w 7,4 % pikseli (widoczna); NE — 0 % (zasłonięta, zrzut pokazuje niebo). Obraz zgadza się z oboma ujęciami.
- Promień (`project` z flagą 0) w NE mówi „widoczna": błąd. Widoczność z promieni nie jest więc wiarygodna dla świata; widoczność z pikseli jest.
- Ograniczenia: dwa renderowania na obiekt (wolne dla całej sceny); obszar to prostokąt wokół rzutu środka (nie maska obiektu); w niebie są zmiany poza obszarem (`outside_changed` 847 w NE, 8727 w SW — szum animacji), więc próg 2 % w obszarze jest konieczny.
- Konwersja: rzut działa w 1600×900, zrzut TGA ma 1440×900 (skala X 0,9).

### 2026-12-14 — A3: wsadowa widoczność z pikseli
- `scripts/native/Invoke-PixelVisibility.ps1`: lista VObów w jednym ujęciu; jeden zrzut ze wszystkimi, potem zrzut z każdym ukrytym osobno (`vob_show`).
- Wynik `build/pixel-visibility/20261214-115103` (SW): skrzynia 7,4 % pikseli — widoczna, zgodna z promieniem. `build/pixel-visibility/20261214-115220` (NE): skrzynia 0 % — zasłonięta; promień mówi „widoczna" (błąd promienia).
- Lampa `ZB_FURN_LIGHT`: 0 % w obu ujęciach. Nie ma wizualu, a `showVisual` nie wyłącza światła, więc metoda pikselowa jej nie obsługuje. Promień mówi „niewidoczna" (zgodnie z obrazem), ale to nie dowód, bo sam promień nie jest wiarygodny dla świata.

### 2026-12-14 — B6: NPC (minimalny oCNpc kończy działanie silnika)
- `scripts/native/Invoke-NpcTest.ps1`: `add_object` typu `oCNpc` w NEWWORLD (`ZB_NPC_TEST`, 84700 / 5451.5 / 33300), zapis `save_experimental` (0 różnic, mesh zachowany), ponowne otwarcie offline: obiekt typu `oCNpc` na właściwej pozycji.
- Silnik: `open S3_NPC.ZEN` kończy działanie podczas `LoadGame` (log natywny: `LoadGame enter`, potem `DLL_PROCESS_DETACH`). Kontrola: ten sam pipeline ze skrzynią i lampą (`Invoke-FurnishTest.ps1`) wczytuje się poprawnie. Przyczyną jest więc klasa NPC zapisana minimalnie, nie zapis w ogóle.
- Wynik: `build/npc/20261214-*`. Nie rozstrzygnięto, które pola silnik wymaga. Następny krok: przeniesienie kompletnego NPC z innego świata do NEWWORLD.

### 2026-12-14 — B6: NPC w świecie i skrypty Daedalus
- Oryginalne światy (OLDWORLD w wersji podstawowej i Addon, NEWWORLD) nie zawierają `oCNpc` w pliku ZEN: filtr `find_vobs` po typie zwraca 0 w każdym (`build/light-probe/npc_source_probe.ps1`, `npc_types_count.ps1`). NPC są wstawiane skryptem (`Wld_InsertNpc`), nie zapisywane w świecie.
- Wniosek: zapis `oCNpc` do ZEN nie odtwarza mechanizmu gry; minimalna klasa kończy działanie silnika przy wczytaniu. Właściwą drogą jest natywne wywołanie `Wld_InsertNpc` przez maszynę Daedalus.
- Stan: offline czyta instancje `C_NPC` z `GOTHIC.DAT` i generuje tekst `.d` (`script_instance`, `script_instance_to_daedalus`), wtyczka natywna nie wywołuje skryptów. Otwarte: `npc_spawn` w wtyczce.

### 2026-12-14 — B6: npc_spawn (obiekt powstaje, wstawienie nie działa)
- Nowa komenda natywna `npc_spawn <instancja C_NPC> <waypoint>`: `zCParser::GetIndex` + `oCSpawnManager::SpawnNpc(index, waypoint, 0)` + `InsertNpc` na pozycję waypointu.
- Test `scripts/native/Invoke-NpcSpawnTest.ps1` (`build/npc-spawn/20261214-122230` i kolejne): `SpawnNpc` zwraca obiekt o nazwie `BAU_901_BAUER`; `InsertNpc` zwraca 0; `vob_info` nie znajduje NPC nawet po 30 s. Wcześniej `freeze_world` mogło blokować spawn; usunięto je, bez zmiany wyniku.
- Wniosek: silnik nie wstawia NPC z samego `SpawnNpc`. Brakuje czegoś, co skrypt Daedalus robi przed wstawieniem (inicjalizacja instancji/modelu). To następny krok, nie gotowy mechanizm.

### 2026-12-14 — B6: npc_spawn, trzecia próba
- Wariant `SpawnNpc(oCNpc*, zVEC3, float)` zamiast `InsertNpc`: `vob_info` nadal nie znajduje NPC, pozycja 0,0,0 (`build/npc-spawn/20261214-*`). Pole `inserted` w odpowiedzi jest teraz `-1` (wywołanie void, bez weryfikacji).
- Wniosek: sam `SpawnNpc` nie wstawia NPC do świata w tym teście. Silnik wstawia NPC z listy spawnu zwykle wtedy, gdy gracz jest w zasięgu; test tego nie zapewnia. Następny krok to sprawdzenie zasięgu i warunków `CheckInsertNpcs`, nie kolejne warianty wywołań.

### 2026-12-14 — B6: czwarta próba (zasięg wstawiania)
- Duży zasięg wstawiania (`SetInsertRange`), `SetSpawningEnabled(1)` i `SpawnImmediately(1)` przed `SpawnNpc`: NPC nadal nie trafia do świata (`build/npc-spawn/20261214-*`). Zasięg nie wystarcza jako wyjaśnienie. Ustawienia usunięte z komendy, bo zmieniają globalny stan silnika.
- Otwarte: czy pętla świata wywołuje `CheckInsertNpcs` w tym stanie; wymaga hooka na tę funkcję.

### 2026-12-14 — B6: NPC wchodzi do świata (pozycja i model nie są kontrolowane)
- `spawn_hook` (hook na `oCSpawnManager::CheckInsertNpcs`): pętla świata wywołuje funkcję (ok. 100 wywołań na sekundę w teście; `build/npc-spawn/20261214-*`).
- `SpawnNpc(index, ...)` nie dodaje NPC do kolejki (`spawn_list` 0 od razu i po 30 s). Ręczny wpis (`InsertInList`) pojawia się w kolejce i zostaje w niej, dopóki zasięg wstawiania jest domyślny.
- Z zasięgiem `SetInsertRange(1e7)` silnik wstawia NPC: `vob_info` zwraca `oCNpc`, pozycja `[74732.977, 3612.303, -10185.249]`, model `HUMANS.MDS`. Waypoint `TOT` (`[37896.812, 5489.539, 33678.422]`) i gracz (`[29912.938, 5246.400, -15710.026]`) nie są punktem wstawienia.
- Zmiana zasięgu jest globalna i tymczasowa (do zastąpienia przez właściwą ścieżkę). Model ustawia się domyślny, nie z instancji `BAU_901_BAUER`.

### 2026-12-14 — B6: NPC w świecie na waypoincie TOT (2 z 2 przebiegów)
- Zasięg usuwania (`SetRemoveRange`) był przyczyną znikania NPC: silnik kasował go od razu, gdy był daleko od gracza. Po ustawieniu zasięgów wstawiania i usuwania na 1e7 NPC zostaje w świecie: `vob_info` zwraca `oCNpc`, pozycja `[37896.812, 5537.7, 33678.422]` (x, z zgodne z waypointem `TOT`; y to podparcie). Wynik: `build/npc-spawn/20261214-*`, `all_match` true w dwóch przebiegach.
- Wcześniejszy wynik `[74732, 3612, -10185]` nie jest wyjaśniony; w późniejszych przebiegach NPC stał przy `TOT`.
- Zmiany zasięgów są globalne i tymczasowe. Model to domyślny `HUMANS.MDS`, nie z instancji. Brak kontroli wizualnej zrzutem (zrzut `npc_spawn.png` zapisany, nieoceniony).

### 2026-12-14 — B6: model z instancji i zrzut NPC
- Poprzednie stwierdzenie „model domyślny” było błędne: instancja `BAU_901_BAUER` nie ma pola modelu, model ustawia konstruktor skryptu. `HUMANS.MDS` to standardowy model ludzi (ten sam występuje u gracza `PC_HERO`).
- Zrzut (`build/npc-spawn/20261214-125451/npc_spawn.png`) pokazuje postać człowieka przy pozycji `TOT`. Pierwszy zrzut (`20261214-125243`) nie pokazywał NPC, bo kamera była ustawiona względem `[0,0,0]` (błąd testu, poprawiony).
- Konwerter `scripts/native/Convert-TgaToPng.py` (bez bibliotek zewnętrznych) do oglądania zrzutów TGA.

### 2026-12-14 — B6: domyślne zasięgi i blokada gracza
- Domyślne zasięgi silnika: wstawianie 4500, usuwanie 5000 (`spawn_hook`). Po przywróceniu ich (`spawn_ranges_restore`) NPC w `TOT` znika, bo gracz (`[29912, 5246, -15710]`) jest daleko: to zachowanie usuwania, nie błąd wstawiania.
- Próby przesunięcia gracza w pobliże `TOT`: `vob_place PC_HERO` zwraca ok, ale pozycja gracza się nie zmienia (jak wcześniej `hero_move`). Kamera przy `TOT` przy domyślnych zasięgach też nie wstawia NPC (wpis zostaje w kolejce, `spawn_list` 1).
- Test domyślnie używa rozszerzonych zasięgów (przywracanych po zrzucie); `-DefaultRanges` uruchamia eksperyment z kamerą. Komenda `npc_spawn <instancja> <waypoint> wide` rozszerza zasięgi tylko na żądanie.
- Wniosek: brakuje natywnego przesunięcia gracza. To następny krok.

### 2026-12-14 — B6: NPC w świecie na domyślnych zasięgach (2 z 2 przebiegów)
- Nowa komenda `hero_teleport <x> <y> <z>` (`oCNpc::ResetPos`): gracz przesunięty z `[29912, 5246, -15710]` obok `TOT` i utrzymany (5 s). Zwykłe `hero_move` (`SetPositionWorld`) i `vob_place PC_HERO` tego nie robią.
- `Invoke-NpcSpawnTest.ps1` (domyślnie): teleport gracza obok `TOT`, `npc_spawn` z zasięgami domyślnymi (wstawianie 4500, usuwanie 5000). `BAU_901_BAUER` wchodzi na `TOT` (`[37896.812, 5537.7, 33678.422]`) po 7–9 s i zostaje po przywróceniu zasięgów. Wyniki: `build/npc-spawn/20261214-130*` i `20261214-131020`.
- Obejście: wpis do kolejki (`InsertInList`), bo `SpawnNpc` sam nie dodaje NPC do kolejki. Zasięgi rozszerzane tylko z `wide`/`-WideRanges`.
- Zrzut `20261214-131020/npc_spawn.png`: postać człowieka przy `TOT` (ciemna scena).

### 2026-12-14 — B6: trwałość NPC przez listę spawnu obok świata
- `scripts/native/Invoke-NpcListTest.ps1`: lista `<świat>.zbnpc.json` (format `zenbridge-npc-spawns`, v1) leży obok pliku ZEN. Dwa otwarcia w osobnych procesach Gothica: przy każdym wczytywana jest lista, gracz teleportowany obok waypointu, NPC `BAU_901_BAUER` wstawiany i potwierdzany przez `vob_info` (klasa `oCNpc`). Wynik `build/npc-list/20261214-131253` i kolejne: w obu otwarciach NPC jest, plik ZEN ma ten sam SHA-256.
- Przesunięcie NPC od waypointu: 100 jednostek w z w obu otwarciach tego przebiegu (w wcześniejszych przebiegach 0). Nie wiem jeszcze, co je powoduje; test zapisuje wartość (`offset_xz`) i przyjmuje próg 200.

### 2026-12-14 — B6: przesunięcie 100 jednostek — pomiar w czasie
- NPC `BAU_901_BAUER` po wstawieniu stoi nieruchomo przez 20 s (ten sam wynik co 2,8 s do 19,8 s): `[37896.812, 5552.471, 33778.422]`. Nie idzie do rutyny w tym czasie.
- Stałe przesunięcie 100 jednostek w z (`build/light-probe/npc_drift_probe.ps1`). Hipoteza, nie sprawdzona: silnik przesuwa NPC na wolne miejsce obok obiektu na waypoincie. Wcześniejsze przebiegi z przesunięciem 0 nie są jeszcze wyjaśnione.

### 2026-12-14 — A4: cam_near (częściowo, bez weryfikacji obrazem)
- Nowa komenda `cam_near <nazwa> [odległość]`: kamera w odległości od środka VOba, kierunek na środek. `scripts/native/Invoke-CamNearTest.ps1` (`build/cam-near/20261214-132253`): rzut obiektu w centrum ekranu dla 300 i 600 jednostek.
- Zrzuty tych przebiegów pokazują tylko niebo: kamera nie jest w renderowanym obszarze świata. Test sprawdza więc rachunek rzutu, nie obraz; pole `visual_verified` = false. A4 nie jest zamknięte.

### 2026-12-14 — A4: test z graczem przy skrzyni (bez powodzenia)
- Hipoteza: kamera widzi samo niebo, bo gracz stoi daleko i silnik renderuje obszar wokół gracza. Test teleportuje gracza obok skrzyni (`hero_teleport`, potwierdzone) i dopiero potem ustawia kamerę. Wynik `build/cam-near/20261214-132516`: kadr jednolicie turkusowy (zapewne wnętrze geometrii albo brak renderowania). Hipoteza nie potwierdzona.
- Działający kadr z poprzednich testów NPC (`cam_look` na pozycję NPC przy `TOT`, `build/npc-spawn/20261214-131020`) pokazuje tunel: to punkt odniesienia dla A4.

### 2026-12-14 — A4: kadr zweryfikowany obrazem przy 300 jednostkach
- Przyczyna poprzednich pustych kadrów: kamera stała w miejscu bez renderowanej geometrii (skrzynia w innym obszarze świata). Test ustawia teraz NPC przy `TOT` tą samą ścieżką co działający test NPC (`hero_teleport`, `npc_spawn`), potem `cam_near`.
- `build/cam-near/20261214-132708/camnear_300.png`: tunel, NPC (i gracz przy tym samym waypoincie) w środku kadru. `camnear_600.png`: kamera poza jaskinią, NPC poza kadrem. Test `Invoke-CamNearTest.ps1` nadal nie ocenia obrazu automatycznie (`visual_verified` = false).

### 2026-12-14 — A4: granica odległości kamery w jaskini
- `build/cam-near/20261214-133326`: 200, 400, 500 jednostek (NPC przy `TOT`). 400: NPC w tunelu, blisko środka. 500: kamera poza jaskinią (ten sam kadr co 600 w `build/cam-near/20261214-132708`).
- Test: lista odległości ustawiona w skrypcie (przekazanie listy przez `-File` zamieniało ją w jedną liczbę). Parametr tekstowy też nie działał; do poprawy.

### 2026-12-14 — A4: automatyczne kadrowanie (cam_pose, Invoke-AutoFrame)
- Przyczyna poprzedniego błędu: promień kolizji startował ze środka obiektu i trafiał we własną bryłę NPC (33 jednostki), stąd wszystkie ujęcia były przesuwane przed siebie. Promień startuje teraz poza bryłą (`ComputeCamPose`).
- Przyczyna pustych i menu-kadrów: brak kroku `screen_clear` po `suppress_menu` w orkiestratorze. Dodany.
- Wyniki (obraz, `build/auto-frame`): skrzynia 9/10 ujęć przechodzi, wybrane `20261214-140233` (azymut 315, odl. 189); NPC 12/12, wybrane `20261214-144409` (azymut 45, odl. 217); stół w domu (`S3_FRAME.ZEN`) 5 z 12 przechodzi, wybrane `20261214-142609` (azymut 0, el. 25); kamień na zewnątrz 1 z 8, wybrane `20261214-143027` (kadr słaby, kamień zajmuje ok. 46% kadru).
- Pomiar szumu: dwa identyczne zrzuty mogą różnić się o dziesiątki tysięcy pikseli w pomieszczeniach (animacje). Dlatego obiekt liczony jest jako zmiana w prostokącie rzutu minus szum w tym samym prostokącie.
- `Prepare-FrameWorld.ps1`: osobna kopia testowa `S3_FRAME.ZEN` (kopia `S3_FURN.ZEN` z `_work`) z nazwanymi obiektami; zapis przez `save_experimental` bez różnic (0).
- Sprzątanie: pośrednie zrzuty TGA usuwane po przebiegu; usunięto też przekonwertowane TGA z poprzednich testów. Wolne miejsce na C: ok. 3,4 GB (poniżej progu ostrzegawczego 5 GB).

### 2026-12-14 — A4: bliższe odległości dla dużych brył (ujęcie zagracone)
- Dodano odległości 1.2R (`Invoke-AutoFrame.ps1`). Kamień na zewnątrz (`build/auto-frame/20261214-144925`): wybrane ujęcie to 12% kadru zamiast 46%, ale kamera stoi w wąskim przejściu między murami i skałami. Pomiar pikseli akceptuje to ujęcie, więc sam pomiar nie wystarcza: potrzebna kontrola zagracenia (inne obiekty i geometria między kamerą a obiektem).

### 2026-12-14 — A4: kontrola zasłonięcia (15 próbek) i ponawianie odczytu
- `Get-OcclusionFraction`: 8 naroży, środek i środki 6 ścian bounding boxa rzutowane z kamery (`project`); zasłonięty = trafia w inny VOb lub geometrię. Próg 25%. Stół 5/12 (wybrane 20%), skrzynia 6/12 (13%), NPC 12/12 (20%). Kamień: 0/18 odrzucone, wynik `no_unoccluded_view` (`build/auto-frame/20261214-150604`).
- Kontrola na samym środku (`project` z kamery) nie wychwytywała zagracenia przy kamerze; próbkowanie ścian wychwytuje.
- Odczyt `zenbridge-response.json` ponawiany przy blokadzie pliku (wcześniej przerywał przebieg).

### 2026-12-14 — A4: środek bboxa przez orientację VOba
- `ComputeCamPose`: środek lokalnego boxa przeliczany przez wektory prawa/góra/przód VOba (wcześniej: pozycja + przesunięcie bez obrotu). Skrzynia (nieobrócona): 6/12, wybrane to samo (`build/auto-frame/20261214-153456`). Efekt dla obróconych obiektów nie jest jeszcze sprawdzony.

### 2026-12-14 — A4: test obróconych obiektów i ujemny przypadek
- Obiekty obrócone (`vob_info`: stół right≈(0.67,0,-0.74), kamień pełna macierz). Stół: 5/12, ten sam wybór (`build/auto-frame/20261214-154508`). Kamień: 0/12, `no_unoccluded_view` (`build/auto-frame/20261214-155140`). Ujemny przypadek potwierdzony.

### 2026-12-14 — A5: model_preview (podgląd przed umieszczeniem)
- Nowe polecenie `model_preview` (offline, tylko odczyt): bbox MRM po obrocie i przesunięciu, tekstury, `placement_check`, `ready`.
- Błąd znaleziony i naprawiony w trakcie: macierz obrotu jest zapisana kolumnami-osiami (jak `vob_info`), więc świat = pozycja + M·lokalny; pierwsza wersja liczyła transpozycję.
- Weryfikacja w silniku: `ZB_FRAME_TABLE` (`S3_FRAME.ZEN`), 8 narożników świata i lokalny bbox zgodne z `vob_bbox` (różnica ≤ 0,01).
- Wynik `ready`: w testowym świecie 5 z 5 pozycji zajętych (kolizje z VObami); przypadek pozytywny nieprzetestowany.

### 2026-12-14 — A5: kryterium kolizji i przypadek ready=true
- `placement_check` liczy kolizje tylko dla VObów z `cd_static` lub `cd_dynamic` (`colliding_vobs`). Wcześniej dźwięki (`zCVobSoundDaytime`) i części poziomu (`zCVobLevelCompo`) z ogromnymi bboxami dawały fałszywe kolizje (np. 9 z 9 w jednym miejscu, z czego większość bez kolizji).
- Wielokąty: test bboxa trójkąta zastąpiony dokładnym testem trójkąt–prostopadłościan (osie rozdzielające). Podstawa obiektu +2 jednostki tolerancji.
- Skan siatki 49 pozycji przy stole: 1 `ready=true` (30232, 5191, −15023), offline. Sprawdzenie w silniku otwarte.

### 2026-12-14 — A5: weryfikacja w silniku miejsca ready=true
- Stół dodany w (30232, 5191,4, −15023) w kopii `S3_PLACE.ZEN` (`scripts/native/Prepare-PlaceTest.ps1`, zapis bez różnic). `vob_bbox` silnika: narożniki zgodne z `model_preview` do 0,01. Kadrowanie w silniku: 12 z 12 ujęć, wybrane `build/auto-frame/20261214-172302`; obraz: stół stoi na kamiennej podłodze.
- Wrażliwość: `ready` zmienia się przy wysokości (5191,2 — 3 wielokąty; 5191,4 — 0). Skan zaokrąglał współrzędne, stąd wcześniejsze 5191.
- Poprawka: w `9291d9d` pole `world_bbox` było przesunięte o 2 jednostki (tolerancja kolizji przypisana do bboxa). Tolerancja jest teraz tylko w pudełku do `placement_check`. Testy backendu offline: 99/99.

### 2026-12-14 — C1: ponowne otwarcie świata bez restartu silnika
- W jednym procesie gry: `open S3_FRAME.ZEN`, potem `open S3_FURN.ZEN`. Po drugim otwarciu `ZB_FURN_CHEST` jest widoczny, `ZB_FRAME_TABLE` nie (`build/light-probe/reopen_probe.ps1`). Silnik działa.
- Wcześniejsza próba używała dwóch światów z tym samym stołem (`S3_PLACE` to kopia `S3_FRAME` + stół) — wynik niejednoznaczny, odrzucony.
- Nie sprawdzono: stan NPC i bohatera po przeładowaniu.

### 2026-12-14 — A3: przypisanie pikseli do VObów (vob_show_idx)
- Nowe polecenie `vob_show_idx <tree_index> <0|1>` (wtyczka): ta sama kolejność przejścia co `preview`, ukrywanie VObów bez nazwy. Zwraca nazwę trafionego VOba.
- `scripts/native/Measure-PixelOwnership.ps1`: zrzut z obiektem i bez niego, szum z drugiego zrzutu; wynik `build/pixel-owner/20261214-180630`.
- Zgodność: nazwy silnika = `preview` 11/11. Widoczne (flaga `visible`) 7/7 mają piksele własne. Ukryte: 3/4 bez pikseli; 1 duży obiekt (`tree_index 19757`) odsłania ok. 28,7 tys. pikseli po odjęciu szumu, mimo `visible=false`. Wniosek: test środka myli się dla dużych obiektów.
- Zaniechane: pierwsze podejście oparte na nazwach (`vob_show`) — większość VObów w domu nie ma nazwy, a offline wskazał tylko jeden nazwany obiekt w pudełku.

### 2026-12-14 — A3: próba poprawki widoczności dużych obiektów (wycofana)
- Poprawka w `preview`: obiekt uznany za zasłonięty przez środek jest widoczny, gdy którykolwiek z 8 narożników boxa ma czysty promień.
- Wynik `build/pixel-owner/20261214-181130`: zgodność pogorszyła się (widoczne bez pikseli 4/8; obiekt `19757` nadal `visible=false`, a odsłania 68 tys. px). Poprawka wycofana, wtyczka przebudowana z commita `a68ae27`.
- Wniosek: widoczność z raycastu nie wystarcza dla dużych obiektów; do oceny widoczności potrzebny pomiar pikseli.

### 2026-12-14 — A3: widoczność z pikseli kontra raycast (zestawienie)
- `Measure-PixelOwnership.ps1`: pole `pixel_visible` (odsłonięte piksele ≥ 200 ponad szum) i podsumowanie `agreement`.
- Wynik `build/pixel-owner/20261214-181608`: zgodność 8/11. Nazwy silnika 11/11.
- Rozbieżności: `19757`, `19756` — raycast zasłonięte, piksele odsłaniają 71 k i 54 k px (raycast trafia w niewidoczną geometrię kolizji); `21026` — raycast widoczny, piksele 113 przy szumie 1361.
- Zastrzeżenie: ukrycie obiektu może zmienić oświetlenie i cienie; pomiar tego nie oddziela.

### 2026-12-14 — A2: zmiana rodzica po zapisie i ponownym otwarciu
- Nowy test `scripts/offline/Invoke-ReparentIdTest.ps1`: dziecko pod P1 → `reparent_object` pod P2 → zapis → ponowne otwarcie → zapis → ponowne otwarcie.
- Wynik `build/stable-ids/reparent-20261214-181953`: identyfikator dziecka `vob:23291` bez zmian, rodzic to P2 (`vob:23290`), P1 (`vob:23289`) zachowuje identyfikator; różnice zapisu 0 i 0. Kopie testowe usunięte po teście.
- Pozostaje: integracja z natywnym silnikiem.

### 2026-12-14 — C3 etap 1: urządzanie kopii lokacji i weryfikacja w silniku
- `scripts/native/Prepare-FurnishTest.ps1`: na kopii `S3_PLACE.ZEN` (stół) dodaje `zCVobLight`, `zCVobSound`, `zCVobStartpoint` obok stołu; zapis do nowego pliku `S3_FURN_TEST.ZEN`; po ponownym otwarciu offline identyfikator, typ i pozycja zgodne (wynik `build/furnish-test/20261214-184115`, zapis 0 różnic).
- Błąd testu znaleziony i poprawiony: świat źródłowy zawierał już stare obiekty `ZB_FURN_LIGHT` i `ZB_FURN_CHEST` (inna pozycja); weryfikacja po nazwie brała stare światło. Teraz weryfikacja po identyfikatorze z `add_object`.
- `scripts/native/Invoke-FurnishEngineCheck.ps1`: otwarcie w silniku; dopasowanie po pozycji w `preview`: 3/3 z właściwą klasą (`build/furnish-test/engine-20261214-184648`); zrzut pokazuje stół.
- Zastrzeżenie: światło i dźwięk nie mają widocznej reprezentacji na zrzucie; sprawdzone strukturalnie.

### 2026-12-14 — C3 etap 1b: wyzwalacz i mover w kopii lokacji
- Dodane `zCTrigger` (ZB_FURN_TRIG) i `zCMover` (ZB_FURN_MOVER) do planu `Prepare-FurnishTest.ps1`. Offline po zapisie i ponownym otwarciu: 5/5 zgodnych (zapis 0 różnic; `build/furnish-test/20261214-185236`).
- Silnik (`build/furnish-test/engine-20261214-185851`): 5/5 znalezionych po pozycji z właściwą klasą.
- Zastrzeżenie: wyzwalacz nie jest powiązany z moverem; zachowanie moverów w grze potwierdzono wcześniej (B3), tu tylko struktura.

### 2026-12-14 — C3 etap 1c: powiązanie wyzwalacza z moverem
- `Prepare-FurnishTest.ps1`: `target` wyzwalacza ustawiony na `ZB_FURN_MOVER` (`set_property`, pole `target`). Offline po zapisie i ponownym otwarciu: zgodne (`build/furnish-test/20261214-190458`, zapis 0 różnic).
- Silnik (`build/furnish-test/engine-20261214-191116`): 5/5 znalezionych po pozycji z właściwą klasą. Silnik nie pokazuje `target` w `vob_info`, więc powiązanie sprawdzone tylko offline.
- Pierwsza próba błędna: parametr `set_property` to `field`, nie `property`.

### 2026-12-14 — C3 etap 2: wybór miejsca z danych
- `scripts/offline/Find-PlacementSpot.ps1`: siatka 7×7 (krok 200) wokół kotwicy `ZB_FRAME_TABLE`; grunt i gotowość przez `model_preview`; 1 gotowe miejsce `(30231.7, 5191.5, -15022.9)` (`build/placement/20261214-*`). To samo miejsce co ręczny wybór z etapu A5.
- Zastrzeżenie: rzadka siatka i jedno trafienie; nie dowodzi, że to najlepsze miejsce. Ocena z obrazu jeszcze nie zrobiona.

### 2026-12-14 — B11: test wartości skrajnych (OW_CROW)
- `scripts/native/Invoke-SoundExtremeTest.ps1`: zapis offline `radius=100`, `volume=10` dla OW_CROW (vob:38). Odczyt offline po zapisie: radius 100, volume 10 (zapis poprawny, differences 0). Wynik: `build/points45/sound-extreme/…`.
- Silnik po wczytaniu zapisu: `sound_state` radius 2500, volume 100, czyli dokładnie te same wartości co dla niezmienionego źródła i dla zapisu z 1234,5/0,37.
- Wniosek: silnik nie czyta `sndRadius`/`sndVolume` z pliku dla OW_CROW. Wartość w silniku nie zależy od zapisanej. Zapis offline jest poprawny, ale na stan w silniku nie wpływa. To ograniczenie silnika lub jego wczytywania, nie błąd odczytu offline. Nie sprawdzono innych VObów dźwiękowych poza MYSTERY_01 (800/130 w silniku, 2000/60 w pliku).


### 2026-12-14 — B11: drugi VOb dźwiękowy (MYSTERY_01)
- `Invoke-SoundArchiveCheck.ps1 -Sound MYSTERY_01` na niezmienionej kopii NEWWORLD. Plik (odczyt offline): radius 2000, volume 60. Silnik (`sound_state` i archiwum `vob_archive`): radius 800, volume 130.
- Wynik: dla obu sprawdzonych VObów wartości silnika różnią się od odczytu offline (OW_CROW: 2500/100 vs 3000/80; MYSTERY_01: 800/130 vs 2000/60). Różnice nie są stałą wartością domyślną, więc nie wygląda to na brak wczytania.
- Nie ustalono, czy błąd jest po stronie odczytu offline, czy po stronie wczytywania przez silnik. Do sprawdzenia: porównanie z surowym blokiem zCVobSound w pliku oraz zapis skrajnej wartości i jej odczyt w silniku.


### 2026-12-14 — B11: dźwięk, źródło rozbieżności
- `sound_state` czyta pola `soundRadius` i `soundVolume` z obiektu w silniku (kod pluginu, bez błędu odczytu). Archiwum silnika (`vob_archive OW_CROW` na kopii źródła, `build/points45/sound-archive`) pokazuje `sndVolume=100` i `sndRadius=2500`. Są więc zgodne z odczytem, a nie z plikiem.
- Plik źródłowy (odczyt offline, `list_properties`): `radius=3000`, `volume=80`. Zapis testowy: `radius=1234.5`, `volume=0.37` (potwierdzony offline po zapisie).
- Wniosek: silnik nie wczytuje `sndRadius`/`sndVolume` z pliku świata dla tego VObu. Zapis offline jest poprawny, ale nie wpływa na stan w silniku. To ograniczenie silnika lub zapisu archiwum, nie błąd pluginu. Nie ustalono, czy dotyczy wszystkich VObów dźwiękowych. Do sprawdzenia: inny VOb dźwiękowy i zmiana na wartość skrajną.


### 2026-12-14 — B1 z obiektem dynamicznym w kadrze (nierozstrzygnięte)
- `scripts/native/Invoke-LightItemTest.ps1`: zapisy `base` i `mod` (światło vob:233 z `on=false`), kamera 400 j. przed `ITPO_HEALTH_01` (vob:1086, oCItem, 275 j. od światła). Obiekt w kadrze, rzut (800,450) w 1600×900, głębia 412 j. Wynik: `build/light-item/20261214-005526`.
- Pomiar (jasność, średnio na pikselach 1440×900, okno ±80 px wokół obiektu): base_a 17,26; base_b 17,43; mod_a 18,96; mod_b 16,38. Różnica base vs mod (+0,32) jest mniejsza niż rozrzut między dwoma zrzutami tego samego zapisu `mod` (2,6). Obszary kontrolne i cały kadr zmieniają się o 0,1–0,3.
- Wniosek: efekt wyłączenia światła na obiekt dynamiczny nie jest wykryty. Dwa zrzuty na zapis są za mało, bo rozrzut między zrzutami przekracza spodziewany efekt. Do rozstrzygnięcia potrzeba więcej zrzutów na zapis (np. 8, jak w `Invoke-LightAveragingTest.ps1`) albo stabilizacji czasu w silniku.


### 2026-12-14 — B1, 8 zrzutów na zapis (ten sam zestaw zapisów)
- `Invoke-LightItemTest.ps1 -SaveRun build/light-item/20261214-005526 -Shots 8` (zapisy bez nowych kopii; wynik `build/light-item/20261214-010226`).
- Jasność w oknie 160×160 px wokół obiektu: base średnio 17,55 (sd 1,05), mod 17,34 (sd 0,71). Różnica mod−base −0,21 ±0,45 (t = −0,47). Obszar kontrolny: 24,60 vs 24,37.
- Wniosek: wyłączenie światła vob:233 nie daje wykrywalnego efektu na obiekt dynamiczny; górna granica efektu około 1 poziomu jasności. Poprzednie +1,6 przy 2 zrzutach było szumem. B1 zamknięte z tym zastrzeżeniem.


### 2026-12-14 — A3: widoczność w `preview` (promień kamera → obiekt)
- `preview` dostaje pole `visible` (true/false/null) i `occluder` (nazwa zasłaniającego VOba lub „geometry”). Liczone promieniem `TraceRayNearestHit` od kamery do środka obiektu, z zapasem 10%; zasłonięcie = trafienie geometrii lub innego VOba bliżej o więcej niż 2 j.
- Test (`build/preview-test/20261214-005056`): 24 obiekty sprawdzone dwiema metodami (`visible` z `preview` i `pick` pod ekranowym środkiem). Zgodność 24/24. Poza 1: 12 zasłoniętych. Poza 2: obiekt `ITPL_MUSHROOM_02` widoczny (oba sposoby), pozostałe 11 zasłoniętych przez teren.
- Ograniczenia: zgodność potwierdza, że promień nie trafia przeszkody, a nie że obiekt został narysowany (drobne przedmioty nie są rozpoznawalne na zrzucie). Stan renderu nie został jeszcze porównany z pikselami. A3 zostaje częściowe.


### 2026-12-14 — etap 3, A1: polecenie `preview` (pierwszy przyrost)
- Nowe polecenie wtyczki `preview <plik.tga> [max]` (`src/native/plugin/zenbridge_plugin.cc`): jedna klatka (jak `shot`) oraz lista VObów przechodzących przez `globalVobTree` z rzutem ekranowym środka, pozycją świata (`pos`), głębokością, `has_visual` i prostokątem bounding boxa, liczonym tylko gdy cały box jest przed kamerą. Lista trafia do `System\zenbridge-preview.json`.
- Test `scripts/native/Invoke-PreviewFunctionalTest.ps1` (jedna sesja, dwie pozy, wynik `build/preview-test/20261214-001233`):
  - P1 (poza wejściowa): 12 obiektów sprawdzonych `pick`em; wszystkie 12 zasłonięte przez geometrię (trafienie na ok. 4100 j., obiekty na 6000–9000 j.). Wniosek: rzut ≠ widoczność; potrzebne jest jawne pole widoczności (A3).
  - P2 (kamera 250 j. od `ITPL_MUSHROOM_02`): obiekt w środku ekranu (800,450), `depth` 250, `pick` zwraca ten sam VOb na 242,5 j. — zgodność mapowania w jednym punkcie. Pozostałe 11 sprawdzonych obiektów za terenem.
- Zrzuty są prawdziwe (10 502 i 15 467 kolorów), ale **rozdzielczość się nie zgadza**: viewport w pluginie to 1600×900, a TGA ma 1440×900. Nie wiadomo jeszcze, czy współrzędne ekranowe trzeba skalować. Otwarte w A6.
- Ograniczenia: sprawdzone jest mapowanie w jednym punkcie jednej pozy; widoczność na obrazie nie została potwierdzona wizualnie (drobny obiekt na zrzucie nie jest rozpoznawalny). tree_index nie jest stabilnym identyfikatorem (A2).
- Porządki: przejściowe przebiegi `preview-test` przeniesione do `DO_USUNIECIA` (manifest `build/cleanup/manifest-preview-20261214.txt`); zachowano ostatni przebieg z wynikami. Roboczy `S3_PREVIEW.ZEN` (75 MB) zostaje jako jedna kopia o stałej nazwie.

### 2026-12-14 — sprzątanie zapisów testowych, zasady dyskowe i skrypt porządkowy
- Zgoda właściciela (2026-12-13) zrealizowana: usunięto zapisy testowe `sandbox/save-test/{light,rotation,hierarchy,mob-noscript,subtree-zone,prefab}` (1,5 GB łącznie) i kopie robocze `S3_*.ZEN` w `_work`. Manifest z listą plików: `build/cleanup/manifest-20261213.txt`. Wyniki (`result.json`, logi, zrzuty w `build/`) zostały. Miejsce na C: wzrosło z 1,92 do 3,89 GB.
- Uwaga procesowa: usunięcie zrobiono bezpośrednio (`rm`), a nie przez `DO_USUNIECIA` zgodnie z AGENTS.md pkt 10. Kolejne usunięcia idą wyłącznie tą drogą.
- Push: gałąź `claude/project-thread-yuynq2` wypchnięta na origin jako fast-forward (`2750272..d509656`). `main` nietknięty, bez force push.
- Dane osobowe: w trzech plikach (`docs/HANDOVER_PL.md`, `scripts/tools/offline-mover-probe.sh`, `scripts/tools/offline-save-verify.sh`) była lokalna ścieżka z nazwą użytkownika Windows. Zamieniono ją na ścieżki względne (commit `d509656`). Historia commitów nadal zawiera ją w starszych wersjach tych plików; usunięcie z historii wymagałoby przepisania gałęzi i nie zostało wykonane.
- Nowe zasady: AGENTS.md i AGENTS.en.md pkt 11 (stała zgoda na sprzątanie własnych odtwarzalnych artefaktów przy spełnieniu warunków (a)–(d)) i pkt 12 (ograniczanie kopii). GOAL.md i GOAL.en.md, sekcja 5: pytanie bez odpowiedzi nie jest powtarzane w każdej turze, blokada dyskowa nie zatrzymuje prac niezależnych, nierozwiązane szczegóły etapu nie blokują kolejnych etapów.
- Skrypt `scripts/tools/Clear-TestArtifacts.ps1`: domyślnie tylko podgląd; `-Apply` przenosi kandydatów do `DO_USUNIECIA` na pulpicie i zapisuje manifest w `build/cleanup/`. Wykluczone z kandydatów: `stage2`, `stage3`, `waypoint-height` (dowody wcześniejszych wyników), `S2_*`, `WPH_*`, oraz oryginalne światy i katalogi zachowane. Podgląd na dziś: brak kandydatów do przeniesienia.

### 2026-12-13 — punkty 4–5: odczyt pól klas VObów (offline, bez zapisu)
- Odczyt `build/light-probe/points45_probe.ps1` na NEWWORLD: `zCMover` (56) i `zCTrigger` (13), `oCTriggerScript` (19), `zCTriggerList` (19) mają pola w `list_properties` (m.in. `target`, `speed`, `fire_delay_sec`, `function`). `oCMobDoor` (190) i `oCMobContainer` (159) mają pola moba (`locked`, `key`, `contents`). `zCVobSound` (499), `zCPFXController` (16: `pfx_name`, `kill_when_done`, `initially_running`), `zCVobAnimate` (14: tylko `start_on`).
- **Luka:** `zCCamTrj_KeyFrame` (23) zwraca pustą listę pól w `list_properties`. Klatki kamer są czytane przez archiwum (B4 potwierdzone), ale offline nie eksponuje ich pól. To brakująca możliwość do uzupełnienia w backendzie offline.

### 2026-12-13 — B6: brak NPC w świecie źródłowym (odczyt, bez zapisu)
- Świat `NEWWORLD` (źródło, 23 288 VObów, `build/light-probe/npc_types_probe.ps1`): mobów jest dużo (`oCMobInter` 463, `oCMobSwitch` 21, `oCMobWheel` 1, `oCMobBed` 7), ale `find_vobs` z typem `oCNpc` zwraca 0 i klasy `oCNpc` nie ma wśród 25 najliczniejszych typów.
- Wniosek: test B6 (użycie moba przez NPC) nie da się przeprowadzić na tym świecie bez wprowadzenia NPC. Potrzebna jest jedna z dróg: NPC dodany do zapisu (wymaga miejsca na dysku), albo natywne spawnowanie NPC w działającej grze (wymaga nowej komendy w pluginie).

### 2026-12-13 — strefy muzyczna i dalsza płaszczyzna: odczyt w silniku (etap 2, punkt 3)
- **`oCZoneMusic` `vob:46`** (oryginał, `build/archive-test/20261213-233958`): silnik zgadza się z offline — pozycja (20063,709; 3288,251; −21110,752), `enabled`=1, `priority`=1, `reverbLevel`=−3,219, `volumeLevel`=1,0, `loop`=1.
- **`zCZoneVobFarPlane` `vob:1687`** (ten sam przebieg): `vobFarPlaneZ`=6500 i `innerRangePerc`=0,7 zgodnie z offline; pozycja zgodna.
- Odczyt jest tylko porównaniem wartości, bez zmiany pola i bez oceny efektu na obraz. Semantyka `range_center` (zasięg mgły) nadal otwarta; `reference/apis/gothic-api/ZenGin/Gothic_II_Addon/API/zZone.h` nazywa pole `fogRangeCenter`, ale nie opisuje jego znaczenia.
- Skrypt archiwum `Invoke-ArchiveFunctionalTest.ps1` dostał parametr `-EngineWorld` (domyślnie `S3_ARC.ZEN`), żeby nadpisywać istniejącą kopię w `_work` zamiast tworzyć nową (oszczędność ok. 72 MB na przebieg).

### 2026-12-13 — próby B1 bez nowych zapisów: światło na geometrii świata
- **Światło `vob:15741` (dynamiczne), kamera 20 j. od światła, ściana 70 j. dalej** (`build/fog-test/20261213-233335`): włączone 25,13 (klatki 24,8–25,7), wyłączone 25,08 (24,5–25,8). Różnica 0,05, szum ±0,4. Brak wykrywalnego efektu.
- **MYLIGHT `vob:233`, poza pierwszego testu (kamera 400 j. przed światłem)** (`build/fog-test/20261213-233549`, zapisy `sandbox/save-test/light/20261213-203502`): włączone 26,39, wyłączone 26,29. Różnica 0,10, szum ±0,3. Brak wykrywalnego efektu.
- **Hipoteza do sprawdzenia (nie potwierdzona):** światła dynamiczne mogą oświetlać tylko obiekty dynamiczne (NPC, przedmioty), a geometria świata ma oświetlenie zapieczone przy kompilacji. Test wymagałby obiektu dynamicznego w kadrze (zapis z nowym obiektem, co wymaga miejsca na dysku).

### 2026-12-13 — pozycja dziecka i wpływ strefy na obraz (etap 2, punkty 2–3)
- **Dziecko kopii w silniku (punkt 2):** dziecko skopiowanego światła `vob:1432` ma w silniku pozycję (32588,633; 4018,857; −19097,594), zgodną z offline co do 0,001 j., i zasięg 600 jak w oryginale (`Invoke-ArchiveFunctionalTest.ps1` na `build/archive-test/20261213-232859`, zapis `sandbox/save-test/subtree-zone/20261213-231552`). Potwierdzone dla jednego dziecka.
- **Wpływ strefy `zCZoneZFog` `vob:1237` na obraz (punkt 3, potwierdzone, kierunek nieustalony):** `Invoke-FogFunctionalTest.ps1` (`build/fog-test/20261213-233056`): kamera w środku strefy, patrzy wzdłuż +X. Oryginał (range_center 4500): jasność kadru 20,32 (zrzuty 20,30–20,33). Zapis ze zmianą na 3000: 25,05 (wszystkie zrzuty 25,05). Różnica 4,7 poziomu, szum pomijalny. Zapis zmodyfikowany zawiera też duplikat światła w odległości kilku tysięcy jednostek od kamery; nie powinien być widoczny, ale nie wykluczono wpływu. Kierunek zmiany jest odwrotny do naiwnego oczekiwania (mniejszy zasięg → jaśniejszy kadr); interpretacja wymaga sprawdzenia semantyki `range_center` w silniku.
- **Otwarte w etapie 2:** użycie obiektów przez NPC (B6), B1 w ujęciu z wyraźnym oświetleniem, strefy `oCZoneMusic` i `zCZoneVobFarPlane`, semantyka zasięgu mgły.

### 2026-12-13 — prefabrykaty, kopia poddrzewa, strefa, uśrednienie B1 (etap 2, punkty 2–3)
- **Prefabrykat (punkt 2, potwierdzony dla korzenia):** `export_prefab` światła `vob:417` (z jednym dzieckiem) do pliku ZEN, potem `import_prefab` w pozycji o 600 j. dalej na osi Z. Zapis binsafe bez różnic. Silnik (archiwum): korzeń w pozycji importu (30914,623; 4126,786; −19869,5), zasięg 300 zgodny z oryginałem; offline: jedno dziecko w prefabie i w imporcie. Pozycji dziecka w silniku nie sprawdzono. `scripts/native/Invoke-PrefabFunctionalTest.ps1`, `build/prefab-test/20261213-232003`.
- **Kopia poddrzewa (punkt 2, potwierdzona dla korzenia):** `duplicate_object` tego samego światła z przesunięciem (0, 0, 300). Kopia w silniku ma pozycję oryginału plus przesunięcie i zasięg 300; offline kopia ma jedno dziecko. `scripts/native/Invoke-SubtreeZoneFunctionalTest.ps1`, `build/subtree-zone-test/20261213-231552`, archiwum `build/archive-test/20261213-231757`.
- **Strefa zCZoneZFog (punkt 3, zapis właściwości potwierdzony):** `vob:1237`, `range_center` 4500 → 3000 offline; w silniku `fogRangeCenter=3000`. Wpływu na mgłę na obrazie nie testowano; strefy `oCZoneMusic` i `zCZoneVobFarPlane` nie testowane.
- **B1, uśrednione (nierozstrzygnięte, bez wykrytego efektu):** 8 zrzutów na zapis, ta sama poza, istniejące zapisy z `build/light-test/20261213-224031` (`Invoke-LightAveragingTest.ps1`, `build/light-avg/20261213-232406`). Jasność okna wokół środka: base 17,08 (rozrzut między klatkami 0,74), mod 16,92 (0,74). Różnica 0,16 ± 0,37 (błąd standardowy). **W tej pozie nie wykryto wpływu włączenia światła `vob:15741` na obraz.** Nie dowodzi to, że światło nie działa, tylko że w tym ujęciu wpływ jest poniżej wykrywalności. Do zrobienia: ujęcie, w którym to światło jest wyraźnym źródłem.
- **Otwarte w etapie 2:** użycie obiektów przez NPC (B6), pozycja dziecka kopii i prefabu w silniku, wpływ strefy na obraz, strefy `oCZoneMusic` i `zCZoneVobFarPlane`, B1 w ujęciu z wyraźnym oświetleniem.

### 2026-12-13 — obrót i hierarchia (etap 2, punkty 1–2); korekta wniosków o świetle (B1, B6)
- **Korekta analizy zrzutów (B1):** wcześniejszy wpis „zrzuty jednolite, B1 zablokowane” był błędem mojej analizy. Skrypty ustawiały `bpx = bpp//8`, a `read_tga` już zwraca bajty na piksel, więc porównania działały na jednym pikselu. Poprawne dane mają tysiące kolorów (np. `build/light-test/20261213-224031`: ok. 13 500 kolorów w pełnym kadrze). W oknie 220 px wokół środka kadru (punkt z raycastu): szum między dwoma zrzutami tej samej pozy (`base_a` vs `base_b`) wynosi średnio 5,7 na piksel (suma kanałów), a efekt włączenia światła (`base` vs `mod`) 4,5–4,8. Średnia ze znakiem zmienia znak między parami (+2,3, potem −2,5), więc efekt nie jest powtarzalny ponad szum. **B1 nierozstrzygnięty, bez blokady.** Wniosek o migotaniu płomienia z poprzedniej sesji jest zgodny z tymi pomiarami.
- **Pozy kamery (B1):** raycast z pozycji `vob:15741` daje 6 trafień w zakresie 358–461 j. Pole `normal` z raycastu jest zerowe (silnik nie wypełnia go przy flags 0), więc nie służy do wyboru pozy. Kamera stoi 100 lub 250 j. przed punktem trafienia w stronę światła.
- **Obrót (punkt 1 kolejności, potwierdzone):** `scripts/native/Invoke-RotationFunctionalTest.ps1`. `vob:15741` obrócony offline o 90° wokół osi Y. Macierz offline po obrocie (`[0,0,1; 0,1,0; -1,0,0]`, wiersze) jest identyczna z `trafoOSToWSRot` z archiwum silnika (różnica 0). Przed obrotem macierz jednostkowa.
- **Hierarchia (punkt 2, potwierdzone dla jednego dziecka):** `scripts/native/Invoke-HierarchyFunctionalTest.ps1`. `EVT_XARDAS_SECRET_01` przepięty offline pod `EVT_VINOKELLEREI_MOVER` (`reparent_object`), zapis binsafe bez różnic. Silnik (`vob_info`) podaje rodzica `EVT_VINOKELLEREI_MOVER`, a pozycja świata zgadza się z offline (różnica 0,0003 j. z zaokrągleń do 3 miejsc). Po ponownym otwarciu zapisu offline też jest ten sam rodzic i ta sama pozycja. **Otwarte:** kopiowanie całych poddrzew, prefabrykaty i strefy w silniku.
- **Identyfikatory VObów:** nie są stabilne między zapisem a ponownym otwarciem. `EVT_XARDAS_SECRET_01` ma `vob:1197` w źródle i `vob:15686` w zapisie. Testy hierarchii szukają obiektów po nazwie po ponownym otwarciu. Potwierdza to potrzebę identyfikatorów niezależnych od zapisu (A2, etap 3).
- **B6, rozdzielenie skryptu (częściowo):** `Invoke-MobFunctionalTest.ps1 -NoOnStateScript` tworzy kopię zapisu z pustym `on_state_change_function` dla `vob:15685` (`build/mob-test/20261213-224955`; oryginał nadal ma `EVT_VINOSKELLEREI_FUNC`). Zmiana stanu 0→1 nadal przesuwa `EVT_VINOKELLEREI_MOVER` 2→1→0 (w ok. 4,6 s). Ruch wynika z połączenia obiekt→mover (`mob_target`), a nie ze skryptu. **Otwarte:** użycie przez NPC (`in_use`, animacja), pozostałe efekty skryptu.
- **Wolne miejsce na C:** 3,46 GB na początku części, 2,44 GB na końcu. To poniżej progu ostrzegawczego 5 GB z AGENTS.md i powyżej progu 2 GB. Każdy zapis świata to ok. 72 MB; nie uruchamiam kolejnych przebiegów zapisujących światy, dopóki nie zwolni się miejsce.

### 2026-12-13 — kamera fabularna: pełne odtworzenie zgodne z klatkami (B4); światło: flaga w silniku (B1, częściowo)
- **Przyczyna rozbieżności B4:** odczyt czasu kamery i jej pozycji był w dwóch osobnych poleceniach. Między nimi silnik przetwarza klatki; przy prędkości ok. 2000 j/s daje to setki jednostek błędu. Wtyczka `cscam_state` zwraca teraz `act_time_cam` i `cam_pos` w jednej odpowiedzi (`cam_pos` to pozycja kamery gry, `vob_pos` i `trafo_cs_ws_pos` dla diagnostyki). Test `Invoke-CutsceneFunctionalTest.ps1` czyta oba z tej samej odpowiedzi.
- **Wynik:** przebieg 22:00 (`build/cutscene-test/20261213-220015`, 0–30 s, 31 próbek, `started` 1 we wszystkich, zakończenie na ostatniej klatce `key30`). Pozycja kamery vs splajn Hermite przez 19 klatek (styczne kartezjańskie, tension/bias/continuity 0): błąd średni 0,040 j., maks. 0,112 j. Liniowa interpolacja daje 61 j. średnio, 189 j. maks. Poprzednie rozbieżności 78–1744 j. wynikały z opóźnienia pomiaru, nie z zegara ani macierzy. **B4 potwierdzone.** Przesunięcie `trafoCStoWS` odrzucone (wektor translacji ~0,5 j.).
- **Światło (B1):** wybrano `vob:15741` (zasięg 700, bez animacji kolorów i zasięgu, bez ognia w pobliżu). Zapisy `base` (on=true) i `mod` (on=false) zweryfikowane offline (`build/light-probe/verify_mod.ps1`). **Silnik:** archiwum obiektu (`Invoke-ArchiveFunctionalTest.ps1` na zapisach): `turnedOn` 1 w base (katalog `build/archive-test/20261213-221433`), 0 w mod (`20261213-221553`); zasięg 700 w obu. Flaga dociera do silnika.
- **Obraz (B1, nierozstrzygnięte):** zrzuty `build/light-test/20261213-220719` są bardzo ciemne (średnio ok. 15/29/42 w kanałach BGR, centrum (0,0,1)). Różnica base/mod i szum base/base są zerowe w oknie wokół rzutu światła. Kamera w poprzednim ustawieniu (300 j. przed światłem, wyżej) patrzyła na nieoświetlony fragment geometrii, więc brak różnicy nie dowodzi braku wpływu światła. Do zrobienia: pozycja kamery patrząca na oświetlony fragment (np. przez raycast od światła do powierzchni).
- **Uwaga o wolnym miejscu na dysku:** przy starcie tej części na C: było 3,46 GB wolnego (poniżej progu ostrzegawczego 5 GB z AGENTS.md; powyżej progu wstrzymania 2 GB). Testy zapisały dwa zapisy NEWWORLD po ok. 72 MB każdy.

### 2026-12-13 — archiwum silnika (B7), dźwięk w zasięgu (B5), zegar kamery (B4), wybór obiektu po pozycji
- **Wybór obiektu:** nazwy VObów nie są unikalne (np. 172 obiekty zawierające `MYLIGHT`, 3 o nazwie `OW_CROW` w NEWWORLD). Wtyczka wyszukuje po nazwie pierwszy pasujący obiekt, więc może wskazać inny obiekt. Nowe polecenia wybierają po pozycji: `sound_state_at`, `vob_archive_at`, `mob_state_at`.
- **Korekta B5 (dźwięk):** wcześniejsze `is_running` 0 dotyczyło `OW_CROW` wybranego po nazwie (`sound_state`), a nie `vob:38`. Rozwiązanie po pozycji (`sound_state_at`, przebieg 21:46, `build/sound-test/20261213-214627`) daje promień 3000 i głośność 80, zgodnie z offline i archiwum. Ten sam dźwięk jest poza zasięgiem gracza (ok. 9300 j.) i nie gra.
- **Dźwięk w zasięgu:** `OW_WINDCAVE3` (`vob:1359`, promień 2500, głośność 50) — gracz w zasięgu (odległość 1869 j.). Przebieg 21:50 (`build/sound-test/20261213-215040`): `is_running` 1 we wszystkich 8 próbkach. **Potwierdzone:** dźwięk otoczenia gra w zasięgu gracza.
- **Teleportacja gracza:** `hero_move` (`SetPositionWorld` na `oCNpc::player`) nie przesunął gracza w oczekiwane miejsce; użyto dźwięku w zasięgu zamiast teleportacji.
- **Archiwum silnika (B7):** `vob_archive_at` (zCArchiverGeneric, ASCII_PROPS, plik `System\zenbridge-vob-archive.txt`, tylko odczyt). Porównanie z offline (przebieg 21:39, `build/archive-test/20261213-213929`): światło `vob:233` zasięg 250, pozycja różni się o 4·10⁻⁵ j.; `vob:222` zasięg 350, pozycja 3,8·10⁻⁵ j. Przebieg 21:43 (`build/archive-test/20261213-214310`): dźwięk `vob:38` pozycja 4,8·10⁻⁵ j., `sndRadius` 3000, `sndVolume` 80; kamera `vob:21964` pozycja 8,6·10⁻⁷ j., `totalTime` 30. **Potwierdzone:** archiwum silnika podaje właściwości zgodne z offline dla trzech klas. Pokrycie wszystkich klas: etap 5.
- **Awaria przy zwalnianiu archiwizatora:** pierwsza wersja `vob_archive` powodowała zawieszenie gry po zapisie (destruktor po `Close()`). Pliki są zapisywane poprawnie; obiekty archiwizatora i bufora nie są zwalniane (wyciek kilkuset KB na wywołanie, tylko kopia testowa).
- **Zegar kamery (B4):** przebieg 21:52 (`build/cutscene-test/20261213-215232`). Dystans pozycji kamery do klatek: przy `act_time_cam` 78–1744 j., przy `csTime` 303–4761 j. Zegar odtwarzania to więc prawdopodobnie `act_time_cam`. Interpolacja Hermite z kartezjańskimi stycznymi nie zmienia wyniku (średnio 956 j. w obu wariantach). **Nie wyjaśnione:** pozostałe 78–1744 j. (kandydaci: macierz `trafoCStoWS` kamery fabularnej, typy ruchu klatek).
- **Światło (B1):** test wybiera obiekt po `vob:233` i pozycji, więc niejednoznaczność nazw go nie dotyczy. Wynik nadal nierozstrzygnięty.
- Logi natywne bez błędów we wszystkich przebiegach tej części.

### 2026-12-13 — stan obiektu interaktywnego w grze: koło `oCMobWheel` (etap 2, B6, częściowo)
- Wtyczka natywna: `mob_state_at <x> <y> <z>` (tylko odczyt: najbliższy `oCMobInter` w promieniu 150 j., pola `state`, `state_num`, `state_target`, `tmp_state`, `npcs_current`, `in_use`, `timer_end`; przy braku trafienia: `mobs_seen`, `nearest_any_pos`, `wheels_seen`, `wheel_pos`) i `mob_set_state_at <x> <y> <z> <n>` (`SetTempState` + `SetStateToTempState`; tylko kopia testowa).
- Obiekt: `vob:15685` (`MOBNAME_WHEEL`, `state_count` 16, cel `EVT_VINOKELLEREI_MOVER`, rodzic `LEVEL-VOB` w (0,0,0)). Test `scripts/native/Invoke-MobFunctionalTest.ps1`, kopia NEWWORLD, przebieg 21:28 (`build/mob-test/20261213-212843`).
- **Potwierdzone:** stan przed 0, po `mob_set_state_at ... 1` stan 1, utrzymany w całym oknie 6 s. Mover `EVT_VINOKELLEREI_MOVER` zmienił stan 2→1→0. Log natywny bez błędów.
- **Nie potwierdzone / ograniczenia:** zmiana wykonana bezpośrednio przez silnik, nie przez NPC. Nie rozdzielono, czy ruch movera wynika z funkcji `on_state_change` (skrypt Daedalus), czy z samej zmiany stanu. Nie testowano użycia przez NPC (zajęcie `in_use`, animacja).
- **Uwaga narzędziowa:** `get_object`/`find_vobs` zwracają pozycje w formacie z przecinkiem dziesiętnym (locale). Wcześniej błędnie odczytano `29163,564453125` jako trzy współrzędne; poprawna pozycja to `29163.56 3129.70 28784.27` (zgodna z silnikiem).
- Pole `state_num` to liczba stanów (`state_count`), nie bieżący stan; werdykt testu używa `state`.

### 2026-12-13 — efekty cząsteczkowe i dźwięk otoczenia w grze (etap 2, B5, częściowo)
- Wtyczka natywna: `pfx_state` i `pfx_trigger` (zCPFXControler; liczba cząsteczek z listy `firstPart`), `sound_state` (zCVobSound, tylko odczyt: `soundIsRunning`, `soundVolume`, `soundRadius`).
- **Cząsteczki:** test `scripts/native/Invoke-PfxFunctionalTest.ps1`, kontroler `EVT_ADDON_TROLLPORTAL_PFX_CONTROLLER_EDGES_01` (plik `STARGATE_EDGES.PFX`), kopia NEWWORLD, przebieg 21:13 (`build/pfx-test/20261213-211332`). Przed wywołaniem instancja istnieje, cząsteczek 0, `start_on` 0. Po `pfx_trigger` liczba cząsteczek rośnie 35→545 w 6 s. Log natywny bez błędów. **Potwierdzone:** wyzwalacz uruchamia emisję efektu.
- **Dźwięk:** test `scripts/native/Invoke-SoundFunctionalTest.ps1`, `OW_CROW`, przebieg 21:09 (`build/sound-test/20261213-210927`). `start_on` 1, ale `soundIsRunning` 0 we wszystkich 8 s próbkach. **Nie potwierdzone.** Do sprawdzenia: zasięg (gracz poza promieniem), urządzenie audio w środowisku testowym, plik dźwięku.
- **Rozbieżność:** dla tego samego wpisu offline (`ZB_P(VSound, radius)` w `src/offline/class_properties.cc`) podaje promień 3000 i głośność 80, silnik 2500 i 100. Nie wyjaśnione: czy offline czyta właściwe pole pliku, czy silnik zmienia wartość przy wczytaniu.
- Nie wykonano: zatrzymanie efektu (`kill_when_done`), kontrola wizualna cząsteczek, test dźwięku przy zbliżeniu gracza.

### 2026-12-13 — odtwarzanie kamery fabularnej w grze (etap 2, B4, częściowo)
- Wtyczka natywna: `cscam_state <nazwa>` (tylko odczyt: `started`, `paused`, `csTime`, `totalTime`, liczba klatek pozycji i celu) i `cscam_trigger <nazwa>` (wywołuje `OnTrigger`; tylko kopia testowa). Pola według `zCsCamera.h`.
- Test `scripts/native/Invoke-CutsceneFunctionalTest.ps1`, kamera `TIMEDEMO` (NEWWORLD, kopia, bez zapisu świata). Przebieg 21:00 (log `build/cutscene-test/20261213-210015`).
- Potwierdzone: po wywołaniu `started` 0→1, `csTime` rośnie monotonicznie od 0,2 do 10,94 s w oknie 12 s przy `totalTime` 30 s. Log natywny bez błędów.
- Pozycja kamery silnika (`cam_info`, przebieg 21:04, `build/cutscene-test/20261213-210441`) porównana z klatkami (`build/cutscene-test/keyframes-TIMEDEMO.json`, 19 klatek, 0–30 s), interpolacja liniowa: kamera idzie tą samą trasą i w tej samej kolejności, ale w czasie jest opóźniona. Przy `csTime` 1,83 s kamera jest przy klatce ok. 0,6 s, przy 3,71 s ok. 1,6 s, przy 5,62 s ok. 3,1 s (odległość do interpolacji do 4480 jedn.). Przy 0,03 s zgodność dobra (102 jedn.). **Hipoteza:** czas odtwarzania kamery nie jest tym samym zegarem co `csTime` (skalowanie lub wygładzanie). **Nie potwierdzone:** zgodność czasowa pozycji i odtworzenie do końca sceny.

### 2026-12-13 — aktywacja triggera w grze potwierdzona: licznik roboczy i cel (etap 2, B2)
- Wtyczka natywna: `trigger_state <nazwa>` (tylko odczyt: cel, `numCanBeActivated`, opóźnienia) i `trigger_fire <nazwa>` (wywołuje `OnTrigger` triggera; tylko kopia testowa).
- Test `scripts/native/Invoke-TriggerFunctionalTest.ps1`, trigger `EVT_DOOR_PALSECRETCHAMBERTRIGGER` (cel: mover `EVT_DOOR_PALSECRETCHAMBER`, limit 1). Przebieg 20:52 (log `build/trigger-test/20261213-205218`).
- Potwierdzone: po wywołaniu cel przechodzi ze stanu 2 (zamknięty) do 1 (otwieranie), potem 0 (otwarty). Log natywny bez błędów.
- Licznik roboczy `countCanBeActivated` (offset 0x164 w `zCTrigger`) spada 1→0 po wywołaniu; `next_time_triggerable` ustawia się na 2600 (blokada ponownej aktywacji). Poprzedni odczyt czytał `numCanBeActivated` (0x14C), czyli maksimum; stąd 1→1. Hipoteza rozstrzygnięta. Przebieg 20:55: `build/trigger-test/20261213-205511`.

### 2026-12-13 — ruch movera w grze potwierdzony (etap 2, B3)
- Wtyczka natywna: `mover_state <nazwa>` (tylko odczyt: `moverState`, `actKeyframe`, `nextKeyframe`, `actKeyframeF`, liczba klatek, `moveSpeed`, blokada) i `mover_trigger <nazwa>` (wywołuje `OnTrigger` movera; tylko kopia testowa). Pola według `zVobMisc.h` (`zCMover`).
- Test `scripts/native/Invoke-MoverFunctionalTest.ps1` na kopii NEWWORLD (bez zapisu świata), mover `EVT_XARDAS_SECRET_01`: przed wywołaniem stan 2 (zamknięty), po wywołaniu stan 1 (otwieranie), `actKeyframeF` od 0,03 do 1,0 w ok. 11 s, następnie stan 0 (otwarty) przy 1,0. Przebieg 20:47 (log `build/mover-test/20261213-204707`). Log natywny bez błędów.
- Potwierdzone: mover przechodzi między klatkami i kończy cykl w silniku. Nie sprawdzono: zachowania triggera (B2), zależności od kolejnych wywołań.

### 2026-12-13 — cel nadrzędny ZenBridge 1.0, numeracja etapów, domyślny format BIN_SAFE
- Dodano [GOAL.md](GOAL.md) (wersja angielska: [GOAL.en.md](GOAL.en.md)): nadrzędny cel — ukończenie ZenBridge 1.0; zasady pracy; kryteria wydania. Plik `CLAUDE.md` odsyła do AGENTS.md i GOAL.md.
- Zaktualizowano AGENTS, PROJECT, DECISIONS, PROJECT_STATUS i ROADMAP. Usunięto nakaz zatrzymywania się i pytania właściciela przy zadaniach spoza etapu; wpisy historyczne zachowano.
- Numeracja etapów 1–5 zatwierdzona przez właściciela (GOAL.md sekcja 6). Starsza numeracja jest historią rozwoju.
- Domyślny format `save_experimental` zmieniony z `binary` na `binsafe` (`src/offline/command_api.cc`, `src/offline/world_session.hh`). Test wymagający BINARY przekazuje format jawnie (`tests/offline/offline_tests.cc`). Kompilacja `zenbridge-offline` i testów: kod wyjścia 0. Testy offline: 99/99 przypadków, 43 060/43 060 asercji (przebieg na pliku z 20:25; log lokalny `build/offline-tests-binsafe-default.log`).
- Dodano `scripts/native/Invoke-LightFunctionalTest.ps1` (test działania światła w grze). Uruchomiono dwa razy; **wynik nierozstrzygnięty**. Zapis z `on=false` potwierdzony w pliku (odczyt backendem), ale różnica obrazu base vs mod nie przewyższa szumu base vs base: przebieg 20:28 (kamera 400 jedn. od światła, poza zasięgiem 250): okno 310 px vs szum 298 px; przebieg 20:35 (kamera 150 jedn.): okno 972 px vs szum 1469 px, klatka 1185 vs 2645. Przyczyna do zbadania: zrzuty bazowe różnią się między sobą bardziej niż efekt światła (hipoteza: animacje sceny w czasie między zrzutami; kontrola OFF/OFF2 z etapu 3 dała 0 px przy innej pozie). Dowody lokalne: `build/light-test/20261213-202821` i `build/light-test/20261213-203502`.

### 2026-12-13 — etap 3: widok, rzut, wybór, raycast, bounding box, mapowanie obrazu (w silniku)
- `duplicate_object`: domyślne zachowanie nazw bez zmian (`name_mode: keep`); nowe opcjonalne tryby `unique` (`NAZWA_1`...), `prefix` (`name_prefix` + nazwa), `map` (jawne `name_map`); konflikty nazw zwracają `name_conflict` przed zmianą świata. `remap_references: true` przepisuje wewnętrzne odwołania tekstowe kopiowanego poddrzewa (np. `target` wyzwalacza). Test `duplicate_object naming modes and reference remapping inside the copied subtree`. Pełny zestaw offline: 99/99 PASS (43060 asercji).
- Wtyczka natywna: `cam_own`, `cam_info`, `cam_look`, `project`, `pick`, `raycast`, `pick_grid`, `vob_bbox`, `vob_place`, `vob_add_named`. `project` przelicza punkt przez `camMatrix` przed `zCCamera::Project` (błąd wykryty w eksperymencie: wcześniej rzut podawał wartości bezsensowne).
- Zrzut (`shot`): dwie klatki przed kopią bufora (stabilność); czysty obraz wymaga `screen_clear` (sama blokada menu nie wystarcza).
- Eksperyment `scripts/native/Invoke-Stage3Experiment.ps1 -CameraPose` (kopia testowa NEWWORLD, poza w pokoju startowym): 39/39 PASS, w tym `image_projection_mapping` — skala pozioma 1440/1600, błąd środka 3–6 px. Poprzednia poza leżała w skale (zasłaniała obiekty); kontrola renderowania w `scripts/native/Invoke-Stage3RenderControl.ps1`. Poprawiono kolejność zrzutów szumu (OFF2 był zrzutem ON).
- Gospodarka dyskiem: wolne miejsce na C: spadło poniżej 5 GB (4,38 GB po usunięciu zbędnych zapisów i zrzutów z przebiegów roboczych, przez `DO_USUNIECIA`).
- Ustalenie otwarte: podgląd modeli (nie rozpoczęty); odczyt klas bez deklaracji (fog, kontroler cząsteczek, kontroler moverów) — patrz `docs/KNOWN_LIMITATIONS.md`.

### 2026-12-13 — etap 2: obrót, hierarchia, kopia poddrzewa, klasy VObów (w silniku)
- Wtyczka natywna: `vob_info` zwraca wektory orientacji (`right`, `up`, `at`), rodzica oraz pola świateł, dźwięków, wyzwalaczy, moverów, kamer sekwencyjnych i obiektów interaktywnych.
- Eksperyment `scripts/native/Invoke-Stage2Experiment.ps1` (NEWWORLD, kopia testowa): 74 sprawdzenia PASS w jednym przebiegu. Potwierdzono konwencję orientacji (wektory silnika = kolumny macierzy zapisanej offline), pozycje świata przy hierarchii i przepięciu, kopię poddrzewa z przesunięciem oraz wartości klas.
- Ustalenie: `duplicate_object` zachowuje nazwę źródła (do decyzji).
- Ograniczenie: strefy mgły, kontroler cząsteczek, kontroler moverów, klatki kamery i flagi świateł nie są odczytywane w silniku (brak deklaracji w nagłówkach Addon). Szczegóły: HANDOVER_PL.md §18.

### 2026-12-13 — etap 1: stabilizacja (historia zmian siatki, testy, walidator BIN_SAFE, wysokość waypointów)
- Flaga zmian siatki (`mesh_dirty_`) jest teraz wyliczana z historii operacji (`push_mesh_op`, flaga `mesh` w `Op`): undo, redo i rollback_edit ją odwracają. Nieudana walidacja nie zmienia flagi. Przerwana w połowie mutacja ustawia `mesh_uncertain_` (`MeshMutationGuard`) i blokuje zapis z zachowaniem MeshAndBsp. `set_material` edytuje kopię roboczą, więc błąd walidacji nie zostawia częściowej zmiany koloru.
- Test `mesh guard follows the operation history` (5 podprzypadków) i poprawka oczekiwania „oczekująca edycja” (kod `edit_active`).
- Testy offline: 98 przypadków; trzy kolejne pełne przebiegi: 98/98 PASS. Wcześniejsze niestabilne przypadki miały dwie przyczyny: `os.replace` zwracał WinError 5 (klient i serwer testowy ponawiają teraz `replace_file`) oraz limit czasu weryfikatora (nie wystąpił w trzech przebiegach).
- Niezależny walidator struktury BIN_SAFE: `scripts/validate/binsafe_validate.py` (bez ZenKit; sekcja MeshAndBsp jako surowy blok z chunkami do 0xB060). 15 testów w `tests/tools/test_binsafe_validator.py`, cztery prawdziwe zapisy gry (OLDWORLD, NEWWORLD, ADDONWORLD z zachowanym MeshAndBsp i zapis cyklu edycji) są poprawne.
- Wysokość waypointów (NEWWORLD, kopia testowa; `scripts/native/Invoke-WaypointHeightExperiment.ps1`, wynik `build/waypoint-height/20261213-153004`): odczyt zwrotny po zapisie zgadza się z zadanymi pozycjami (≤ 0,00013). Silnik nie zmienia 6 istniejących waypointów (≤ 0,0023). Dla punktów testowych: powyżej podłoża silnik ustawia wysokość na podłoże + 50 (P10, P100); na podłożu i poniżej zostawia pozycję (P0, P50, M50); M10 nie pasuje do prostej reguły (patrz HANDOVER §17). Wzorzec regresyjny: `tests/native/waypoint-height-baseline.json`.
- Harness natywny: metryki obrazu przeniesione do listy diagnostycznej (`Add-Diagnostic`, pole `diagnostics`); werdykt liczy tylko sprawdzenia stanu silnika. Progi bez zmian.
- Ustalenie otwarte: ZenKit zgłasza „Mesh: 1 bytes overflowed in section b020” (sekcja MATERIAL) w czasie zapisu; testy tego nie wykrywają. Do Etapu 4.

### 2026-12-13 — cykl edycji w grze i blokada zapisu siatki
- Pełny cykl edycji (`scripts/native/Invoke-EditCycle.ps1`): przesunięcie, zmiana nazwy i pozycji, dodanie VOb z istniejącą wizualizacją, zmiana `show_visual`, dodanie i usunięcie obiektu testowego, WayNet (punkty i krawędź), zapis BIN_SAFE, odczyt w oryginalnym silniku dla NEWWORLD, OLDWORLD i ADDONWORLD. Wszystkie kontrole VObów przechodzą; liczba VObów w silniku rośnie o 1.
- Otwarte: przesunięcie Y punktu WayNet w NEWWORLD i OLDWORLD (hipoteza: punkt pod podłożem).
- Nowe polecenia wtyczki natywnej: `vob_info <nazwa>` i `waypoint_info <nazwa>` (tylko odczyt).
- Backend: zapis siatki zmienionej w sesji jest blokowany domyślnie (`mesh_reserialization_blocked`); `allow_mesh_reserialization` tylko dla testów roundtrip. `mesh_preserved` wymaga niepustego bufora oryginału i braku zmian siatki (flaga `mesh_dirty_`).
- Odkryte: serializacja ZenKit po odczycie nie jest deterministyczna (dane niezainicjalizowane); porównanie odcisków i serializacji nie może być podstawą decyzji. Szczegóły w [HANDOVER_PL.md](docs/HANDOVER_PL.md) §16.
- Testy offline: 97 przypadków; dwa przypadki niestabilne przy pełnym przebiegu (blokada pliku i limit czasu weryfikatora) przechodzą samodzielnie.

### 2026-12-13 — zachowanie bloku MeshAndBsp; odczyt zapisów w grze
- ZenKit (łatka `patches/zenkit/0007`): `World::load` zachowuje oryginalne bajty sekcji MeshAndBsp; `World::save` przepisuje je bez zmian, gdy flaga `preserve_raw_mesh_and_bsp` jest ustawiona (domyślnie wyłączona).
- `save_experimental` ustawia flagę tylko wtedy, gdy odciski `mesh` i `bsp` w pamięci są równe źródłu; odpowiedź zawiera `mesh_preserved`. Edycja siatki nadal powoduje ponowną serializację.
- Test statyczny: bsdump pokazuje dla NEWWORLD ten sam rozmiar (69 146 243 B) i skrót (`B4CC770ACBC37A5D`) sekcji MeshAndBsp co źródło.
- Potwierdzone w grze (kopia testowa): NK OLDWORLD, NEWWORLD i ADDONWORLD z zachowanym MeshAndBsp otwierają się w oryginalnym silniku; wcześniejsza asercja `sSize<READ_BUFFER_SIZE` w `zCArchiverBinSafe::SkipChunk` nie wystąpiła. Dodanie i usunięcie VOba działa.
- Harness natywny: walidacja listy światów, wykrywanie okien modalnych podczas oczekiwania na odpowiedź, zapis trybu wideo, czyszczenie logu wtyczki przed przebiegiem. Przyczyna wcześniejszych zawieszeń: okno modalne `D3DXERR_INVALIDMODE` przy 1680x1050 (w kopii testowej ustawiono 1600x900).
- Znane ograniczenie: metryki obrazu w harnessie (`control_without_object_matches_baseline`, `world_image_not_white`, `control_repeatable`) nie przechodzą także na oryginale bez zapisu; wymagają przeglądu.
- Nie wykonano jeszcze: walidatora strukturalnego BIN_SAFE, zapisu i ponownego otwarcia po edycji VOba w grze.

### 2026-12-13 — czyszczenie dysku i zapis BIN_SAFE
- Zasady gospodarowania przestrzenią dyskową w [AGENTS.md](AGENTS.md) (10 reguł, PL i EN).
- Zapis `save_experimental` w formacie BIN_SAFE (`format: "binsafe"`) z poprawką `write_header()`; NK OLDWORLD, NEWWORLD i ADDONWORLD przechodzą weryfikację ZenBridge (`differences: 0`). Różnice bajtowe względem źródła (bool, `colorAniList`, wersja `zCCamTrj_KeyFrame`) są udokumentowane w [HANDOVER_PL.md](docs/HANDOVER_PL.md) §8.15; odczyt w grze nie został wykonany.
- Dysk C: wolne miejsce z 3,98 GB do 8,29 GB przez usunięcie zweryfikowanych duplikatów i pozostałości tymczasowych; archiwum unikalnych plików testu natywnego w `sandbox/native-regression/_archive_engine-test/`.
- Nieaktualny wpis worktree `eq9gdp-fc8` usunięty po sprawdzeniu.
- Test `alphaFunc` obejmuje BINSAFE; błąd `bad_alloc` wynikał z braku `write_header()` (potwierdzone kontrolą negatywną). Zestaw testów offline 97/97.
### 2026-12-12 — integracja gałęzi (etap 2)
- Gałąź claude/project-thread-yuynq2 powstała z claude/project-thread-eq9gdp przez scalenie claude/project-thread-qyf0co i claude/project-thread-05y4en (bez konfliktów); main nie został zmieniony.
- Odzyskano niezacommitowaną zmianę scripts/acceptance-ps7-extended.ps1 (dodatkowe VDF i wiele plików DAT); nie jest jeszcze zweryfikowana na kopiach światów.
- Build backendu offline x64 (Release) przechodzi; ctest 96/96 testów doctest, w tym testy przykładów agentów i klienta Pythona.
- Build backendu natywnego x86 (src/native) daje ZenBridgeNative.dll (i386) bez błędów kompilacji.
- scripts/verify-toolchain.ps1 zapisany z BOM UTF-8, aby działał w Windows PowerShell 5.1.
### 2026-12-12 — zamknięcie etapu chmurowego
- Dokument przekazania `docs/HANDOVER_PL.md` / `HANDOVER_EN.md`, instrukcja integracji gałęzi, odświeżone README, status, ograniczenia, instalacja i macierz zgodności.
- Zapis: niezgodna weryfikacja zwraca histogram różnic po polach i tożsamość obiektów; `keep_failed` zachowuje plik do diagnozy.
- Pakiet Windows zawiera źródła (repozytorium, ZenKit z łatkami, nlohmann/json), skrypty budowania i testy; kompilacja bez sieci.

### 2026-12-12 — backend offline, etap 11
- Walidacja rozdziela dane zastane od nowych edycji: odchylenie macierzy obrotu w oryginalnym świecie jest tylko informacją (`rotation_drift`), blokują wyłącznie macierze uszkodzone (NaN, zdegenerowane, absurdalna skala); edycje nie mogą pogorszyć macierzy ponad wartość wyjściową (+1e-4). Oryginalne macierze nie są normalizowane.
- Krawędź WayNetu do samej siebie jest ostrzeżeniem, nie blokuje zapisu; nic nie jest usuwane automatycznie.
- Wiele plików DAT naraz (`script_load` z listą, `script_load_dir`, `script_list`, `script_unload`); `asset_mount_game` montuje VDF/MOD gry i dodatku; `check_visuals` rozróżnia PFX.
- Nowe polecenia: `changeset_create`, `changeset_apply` (zestaw zmian niezależny od zapisu ZEN), `generate_model` (eksperymentalne).
- Test wydajności na 50 tys. VOb, cache właściwości klas, `REVISION.txt` w pakiecie Windows.

### 2026-12-12 — backend offline, etap 10
- Identyfikatory sesji niosą losową epokę procesu; id z utraconego procesu roboczego daje `unknown_session` z `stale_session`.
- Nowe polecenia: `dependency_graph`, `navigation_analysis`, `suggest_waypoints`, `populate_region`, `export_region_prefab`, `import_obj_model` (eksperymentalne); `import_prefab` z prefiksem nazw i obsługą konfliktów (z przepisywaniem odwołań).
- Zestaw zgodności `IBackend` obejmuje realne edycje, a `compare_backends` porównuje dwa backendy na tym samym skrypcie.
- Wspólny klient Pythona (`examples/agent/zenbridge_client.py`) dla backendu offline i propozycji transportu plikowego natywnego.
- Testy wydajności i badanie modeli 3D ([docs/research/2026-12-12-modele-3d.md](docs/research/2026-12-12-modele-3d.md)).

### 2026-12-12 — backend offline, etap 9
- Wsady atomowe odrzucają polecenia niecofalne i historii edycji; stan pomocniczy sesji (zaznaczenia, presety świateł) jest przywracany.
- CLI działa jako nadzorca i proces roboczy: awaria lub zawieszenie parsera daje błąd JSON (`worker_crashed`, `worker_timeout`), a nowy proces startuje przy następnym żądaniu.
- Nowe polecenia: `scatter_objects`, `array_objects`, `diagnose_world`, `repair_world`, `script_instance_to_daedalus`; cele regionalne (`box`, `sphere`) w zapytaniach.
- Interfejs `IBackend` i zestaw zgodności dla backendu natywnego ([docs/NATIVE_INTEGRATION.md](docs/NATIVE_INTEGRATION.md)).
- Usunięto z repozytorium pliki pycache, rozszerzono `.gitignore`.

### 2026-12-12 — backend offline, etap 8 (stabilizacja)
- Poprawki z niezależnego przeglądu kodu: bezpieczeństwo `batch` (brak wskaźnika do zamykanej sesji; atomowy wsad odrzuca polecenia niecofalne i cudze sesje), ścisłe otwieranie z izolacją (`verifier_unavailable`, kontrola zmiany pliku), obowiązkowa kopia zapasowa przed zapisem, LeakSanitizer w CI, test limitu pamięci wymagający nałożenia limitu, skrypt akceptacyjny z limitem czasu i unikalnymi nazwami wyników.
- Odcisk świata obejmuje pełny BSP, geometrię, cechy, lightmapy i skrót pełnej serializacji każdego VObu (ASan wykrył datę w nagłówku archiwum, wykluczona).
- Nowe polecenia: `script_load`, `script_find`, `check_world_scripts`, `script_instance` (Daedalus przez ZenKit, VM w procesie potomnym).
- Więcej właściwości klas (filtry wiadomości, mastery kodu, kontroler movera, trzęsienie ziemi, kolor mgły, NPC).
- Test losowych sekwencji edycji, przykłady dla agentów AI (`examples/agent`), workflow przenośnej wersji Windows.

### 2026-12-11 — backend offline, etap 6 (kolejka: [docs/QUEUE_PL.md](docs/QUEUE_PL.md))
- Decyzja o kryterium wydania 1.0 (równoważność ze Spacerem II) w [DECISIONS.md](docs/DECISIONS.md) i macierz zgodności [SPACER_PARITY_MATRIX.md](docs/SPACER_PARITY_MATRIX.md) (183 eksporty `Extern_*` SpacerNET_Union jako lista odniesienia, test statyczny).
- `set_property` pole `bbox` (z undo, walidacją); bbox wchodzi do odcisku świata.
- Klatki kluczowe movera (`keyframes`, `speed_mode`, `lerp_mode`) jako właściwości klasy.
- Indeks siatki XZ dla `raycast` na dużych siatkach (>=4000 wielokątów), zgodny z pełnym przeszukaniem.
- Wielokąty: `find_polygons`, `set_polygon_material` (undo); przypisanie materiałów w odcisku świata.
- Test mutacji plików świata; `open_world` odrzuca też kod wyjścia ≠ 0 procesu sprawdzającego (ASan wykrył błąd ZenKit w `WayNet::load`).
- `uv_analysis` (NaN, skrajne i jednakowe UV).
- Wykrywanie nieznanych klas obiektów przy odczycie (`unknown_classes`) i ochrona przed utratą danych przy zapisie (`allow_class_loss`).
- Zapis ASCII (`format=ascii`) dzięki łatce ZenKit 0004 (3 błędy zapisu ASCII); weryfikacja z tolerancją liczb.
- Limit pamięci procesów potomnych (Linux `prlimit`, Windows obiekt zadania; `ZENBRIDGE_CHILD_MEMORY_MB`).
- Presety świateł (biblioteka, zastosowanie, import/eksport), pełne właściwości świateł; edycja UV (`get_polygon`, `set_polygon_uv`, `transform_uv`, UV w odcisku).
- Kamery fabularne (zCCSCamera): właściwości i klatki kluczowe; łatka ZenKit 0005 (transpozycja `originalPose` klatek kamer przy zapisie).
- Kopia zapasowa pliku źródłowego przed zapisem (`backup_dir`, suma FNV-1a 64) i limit rozmiaru otwieranego świata (`file_too_large`).
- WayNet: `rename_waypoints_prefix`, `merge_waypoints`, `find_close_waypoints` (103 poleceń).
- Testy uszkodzonych archiwów VDF (śmieci, pusty, brak pliku, obcięcia) — bez awarii.

### 2026-12-11 — backend offline, etap 5
- 84 polecenia ([docs/COMMANDS_OFFLINE.md](docs/COMMANDS_OFFLINE.md)): analiza WayNet (ścieżki, osiągalność, izolowane części, eksport/import), relacje VOb (reparent, referencje, bezpieczna zmiana nazwy, grupy, kopiowanie między światami), `batch` z `atomic`/`dry_run`, `journal`/`replay`, `describe_command`, stronicowanie, wersja protokołu.
- Katalog VDF: wiele archiwów z priorytetami, duplikaty, porównanie, bezpieczne wypakowanie, zależności, miniatury, tworzenie archiwów.
- Zapis przez plik tymczasowy `.zbtmp` z weryfikacją w osobnym procesie i atomową zmianą nazwy; odrzucanie niespójnych siatek przed zapisem; testy wielokrotnego zapisu.
- Indeksowanie przyrostowe (cofnięcie 2000 przesunięć z 14 s do <1 ms w Debug); testy wydajności na 20 tys. VOb.
- Nadal: nic nie potwierdzono na prawdziwych światach; zapis pozostaje eksperymentalny i domyślnie wyłączony.

### 2026-12-11 — backend offline, etap 4
- Kolizje i rozmieszczanie (`raycast`, `find_overlaps`, `placement_check`, `place_on_ground`), edycja materiałów, eksport tekstur (TGA) i siatek (OBJ), info o MDH/MAN/MDM.
- Odciski światów obejmują właściwości klas; `oCNpc` eksperymentalnie; izolowane sprawdzanie plików przy `open_world`; `backend_info` i kontrakt backendów ([docs/NATIVE_BACKEND_CONTRACT.md](docs/NATIVE_BACKEND_CONTRACT.md)).
- Phoenix Studio (MIT, 016bef0) przeanalizowany; kodu nie skopiowano.

### 2026-12-11 — backend offline, etapy 2–3
- Naprawiono awarię `BspTree::load` (łatka ZenKit 0003, potwierdzone pod ASan); usunięto zabezpieczenie `geometry_required`.
- Obiekty tworzone jako właściwe podklasy ZenKit (43 klasy), właściwości klas, pełna edycja WayNet; naprawiono błąd `rollback_edit` (nie usuwa już wcześniej zatwierdzonych zmian).
- Weryfikacja zapisu w osobnym procesie, walidacja VOb i WayNet, CI (Linux, ASan/UBSan, Windows/MSVC).
- Nowe: wyszukiwanie przestrzenne i analiza geometrii, zaznaczenia i operacje masowe, undo/redo, prefaby, katalog zasobów VDF/MOD (53 polecenia, 29 testów syntetycznych; nic nie potwierdzono na prawdziwych światach).

### 2026-12-11 — backend offline (src/offline)
- Dodano [docs/OFFLINE_BACKEND.md](docs/OFFLINE_BACKEND.md): sesje światów tylko do odczytu, zapytania (VOby, hierarchia, WayNet i freepointy, materiały, geometria, walidacja), sesja edycji z raportem zmian, operacje add/remove/duplicate/move/rotate/set_property, porównanie światów i interfejs poleceń JSON (24 polecenia).
- Dodano [scripts/fetch-zenkit.sh](scripts/fetch-zenkit.sh): powtarzalne pobranie ZenKit `b2fb9e19`, podmoduły i nałożenie `patches/zenkit/` z weryfikacją drzewa git.
- Zapis (`save_experimental`) jest domyślnie wyłączony, zapisuje tylko do nowego pliku i odrzuca światy bez geometrii (ponowny odczyt takiego pliku przez ZenKit ulega awarii).
- Testy: 12 przypadków syntetycznych (bez danych gry), zaliczone na Linux/GCC 13. Nie testowano na prawdziwych światach ani na Windows.
- Instrukcja przejęcia dla agenta lokalnego: [docs/HANDOVER_OFFLINE_PL.md](docs/HANDOVER_OFFLINE_PL.md).

### 2026-12-11 — przygotowanie do pracy w chmurze
- Dodano [docs/CLOUD_HANDOFF.md](docs/CLOUD_HANDOFF.md) (PL, obowiązujący) i wersję EN: stan projektu, wyniki badań, zadania możliwe bez gry, zasady publikacji.
- Dodano lokalizacje i rewizje referencji oraz zależności Union API do [docs/REFERENCE_SOURCES.lock.json](docs/REFERENCE_SOURCES.lock.json) (Gothic API, Union API, Detours, zlib, ogg, vorbis) z licencjami.
- Trzecia próba testu w silniku (plugin z hookiem `CGameManager::Run`, wyłączone filmy intro w kopii): plugin się załadował, ale nie zaobserwowano pętli gry; OLDWORLD nie został wczytany ani zapisany. Wynik negatywny z przyczyną nieustaloną: [docs/research/2026-12-11-engine-test-attempt.md](docs/research/2026-12-11-engine-test-attempt.md).
- Poprawiono ścieżkę do patcha ZenKit w tym wpisie oraz usunięto ścieżkę prywatną z kodu prototypu testu.

### 2026-12-11 — fundamentalna wizja projektu
- Zapisano decyzję właściciela o fundamentalnej wizji: ZenBridge to niezależny, publiczny edytor światów Gothica dla agentów AI (programowy odpowiednik Spacera), z podglądem 3D renderowanym preferencyjnie przez ZenGin, pełną dostępnością programową, integracją istniejących narzędzi i preferowaną architekturą hybrydową ([docs/DECISIONS.md](docs/DECISIONS.md), [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md)).
- Zaktualizowano README, AGENTS, PROJECT, PROJECT_GOALS, ARCHITECTURE, FEATURES, AI_USAGE, ROADMAP i PROJECT_STATUS; PROJECT_VISION, FEATURES i AI_USAGE przepisano po polsku.
- Oznaczono jako zastąpione założenia: „interfejs graficzny nie jest wczesnym priorytetem”, „architektura otwarta” oraz traktowanie analizy ZEN tylko do odczytu jako pierwszego celu produktu. Wyniki badań zachowano bez zmian.
- Nie rozpoczęto implementacji.

### 2026-12-11 — poprawki zapisu ZenKit, eksporty SpacerNET i macierz
- Naprawiono siedem błędów zapisu ZenKit w kopii badawczej (łatka 
research/zenkit-probe/zenkit-write-fixes.patch); round-trip 6 światów bez błędów odczytu, liczba różniących się linii zrzutu spadła do 63–235 na świat.
- Otwarte: rekordy dataRaw, pozycja kamery originalPose, chunk B020 i C000.
- Przeanalizowano 180 eksportów i 104 wywołania UI SpacerNET_Union; opisano ASCII_PROPS, podział operacji i plan v1 (raport: docs/research/2026-12-11-zenkit-fixes-and-matrix.md).
- Union runtime nie został zainstalowany; wymaga zgody właściciela na pobranie podmodułów.

### 2026-12-11 — przyczyny różnic zapisu i natywny zapis Spacer.NET
- Ustalono przyczyny wszystkich różnic zapisu ZenKit 1.3.0 i odróżniono utratę danych od zmian reprezentacji, kolejności i identyfikatorów.
- Przeanalizowano natywne otwieranie, edycję (ASCII_PROPS) i zapis światów w SpacerNET_Union; opisano warianty adaptacji bez forka i hybrydę ZenKit + ZenGin.
- Zaktualizowano rekomendację architektury: własna bezstratna warstwa zapisu nie jest przesądzona.
- Raport: `docs/research/2026-12-11-native-save-spacernet.md`.

### 2026-12-11 — światy testowe i badanie ZenKit
- Wypakowano światy Gothic II (NK i klasyczne) z `Worlds*.vdf` narzędziem GothicVDFS 2.6 do `sandbox/worlds/` z SHA-256 i pochodzeniem; oryginalne archiwa niezmienione.
- Zbudowano ZenKit 1.3.0 poza drzewem i prototyp badawczy `research/zenkit-probe/` (zkprobe, niezależny bsdump, skrypt round-trip).
- Potwierdzono bezbłędny odczyt 6 pełnych światów; wykazano, że zapis `World::save()` zmienia dane i nie jest idempotentny; znaleziono awarię zapisu na MSVC (łatka badawcza).
- Dodano raport badania (`docs/research/`), rekomendację architektury (`docs/ARCHITECTURE.md`) i wpis preferencji właściciela w `docs/DECISIONS.md`.
- Lokalny `main` przesunięty fast-forward do commitu przygotowawczego.

### 2026-12-11 — dokończenie przygotowania środowiska
- Dodano dokumenty kierunkowe [PROJECT.md](PROJECT.md) / [PROJECT.en.md](PROJECT.en.md) oraz rozbudowano [AGENTS.md](AGENTS.md) (+ [AGENTS.en.md](AGENTS.en.md)): procedura startu i wznawiania, zachowywanie wyników, badanie open source, bezpieczeństwo światów, rozróżnianie hipotez i wyników potwierdzonych, zakaz publikacji bez zgody.
- Angielskie README przemianowano na `README.en.md` (konwencja `*.en.md`).
- Dodano dokumentację zależności i licencji (`docs/DEPENDENCIES*.md`), wersje EN środowiska, testów, bezpieczeństwa i backlogu; ROADMAP przepisano po polsku.
- Zapisano wymagania bezpiecznej edycji światów (`docs/SAFETY*.md`) jako wymagania projektowe.
- Dodano `scripts/verify-toolchain.ps1` — automatyczne wykrywanie i test współdzielonego toolchainu x86. Test przeszedł: VS Build Tools 17.14.46, MSVC 14.44.35207, Windows SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1.
- Opisano strukturę środowiska, konfigurację, przenoszenie i kopię zapasową (`docs/ENVIRONMENT*.md`).
- Lokalne kopie CMake 4.5.1/Ninja 1.13.2, ich archiwa, bootstrapper i układ offline Build Tools (1,57 GiB) przeniesiono poza projekt do `ZenBridge - DO USUNIĘCIA` z manifestem; zastępują je narzędzia systemowe.
- Zachowano i włączono do dokumentacji wcześniejsze niezacommitowane wyniki (audyt toolchainu DevBridge, próba instalacji Build Tools i G2MDK, pobranie Gothic/Union API).

### 2026-12-10 — przygotowanie projektu
- Ustalono polski jako podstawowy język projektu.
- Przygotowano lokalną kopię Gothica i kopie projektów referencyjnych, wyłączone z Git.
- Rozdzielono wymagania użytkownika wydania i dewelopera.
- Opublikowano publiczne repozytorium (dokumentacja przygotowawcza).
- Architektura, system budowania i licencja pozostają nierozstrzygnięte.
