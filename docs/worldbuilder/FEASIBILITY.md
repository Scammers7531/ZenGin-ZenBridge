# WorldBuilder: raport wykonalności (ZenBridge 1.5, etap 1)

[English version](FEASIBILITY.en.md) · [Architektura](ARCHITECTURE.md) · [Roadmapa](ROADMAP.md) · [Eksperymenty](EXPERIMENTS.md)

Data: 2026-12-28. Gałąź `development/1.5-worldbuilder`, podstawa `9d81d24` (po RC1). Zakres: [zgłoszenie #1](https://github.com/Scammers7531/ZenGin-ZenBridge/issues/1).

## Wniosek

**WorldBuilder jest wykonalny w całym zakresie wizji.** Żadna z 15 funkcji nie okazała się technicznie niemożliwa. Kod eksperymentalny z jednego ziarna wygenerował wyspę z osadą, portem, drogami, umeblowanymi domami, kryptą, jaskinią, lasem i WayNetem. Oryginalny silnik skompilował ją dla czterech ziaren (90/90 sektorów), a postać przeszła w grze 87 z 90 tras.

**To nie jest jeszcze gotowa funkcja.** Powstał prototyp w `research/worldbuilder`, a nie polecenia programu. Trzy rzeczy pozostają otwarte i mogą zmienić plan:

1. **Jakość artystyczna.** Lokacje są poprawne i mają klimat gry, ale bryły są proste, a przejścia między materiałami ostre. Oceny człowieka nie było.
2. **Podgląd pędzli na żywo** wymaga zmiany siatki w działającej grze. Tego nie sprawdzono.
3. **Zwykła gra bez wtyczki.** Świat uruchamiano tylko w kopii testowej z wtyczką ZenBridge. Plik ZEN nie zawiera niczego, co by jej wymagało, ale to **hipoteza**, a nie wynik.

**Stan po raporcie:** polecenia `wb_*` są już w programie, a świat z ziarna 22 działa w zwykłej grze bez wtyczki [E17]. Zapis i wczytanie gry sprawdzono przez wtyczkę [E20]. Po pierwszej ocenie właściciela poprawiono przejścia materiałów i proporcje budynków [E14, E15]. Reszta raportu opisuje stan z etapu 1.

**Co doszło od raportu (stan na 2026-12-29):**

| F | Doszło, z dowodem w grze | Nadal brakuje |
|---|---|---|
| 1 | pasy przejściowe, zatoki, mosty [E14, E19]; morze tylko poza lądem [E24] | jeziora, wodospady |
| 3 | domy w zmierzonych proporcjach, ruina z piwnicą [E15, E19] | zamki, kopalnie, mury z bramą, bogatsze bryły |
| 6 | freepointy i obozowiska; potwory z nich korzystają [E20] | rutyny NPC, triggery i kamery z planu |
| 7 | drzwi i okna jako polecenia [E22] | piętra, piwnice, rozbudowa |
| 8 | budynek z obiektami i WayNetem jako polecenie, grunt bez szpar [E25] | NPC, triggery, movery, wiele pomieszczeń |
| 10 | naprawa ścian zgubionych przez kompilator [E16] | naprawa istniejących światów, zestaw światów z błędami |
| 11 | pomiar czasu klatki i zasięg widoczności roślin [E17] | zasłony, LOD, raport budżetu |

Funkcje 2, 4, 5, 9, 12, 13, 14 i 15 są tam, gdzie w tabeli niżej.

## Skala ocen

- **potwierdzone**: działa w prototypie i zostało sprawdzone w grze lub na prawdziwych światach;
- **częściowo**: sprawdzono najtrudniejszy fragment, reszta to znana praca;
- **analiza**: ocena z kodu, dokumentacji i istniejących funkcji, bez własnej próby.

## Ocena funkcji

| F | Funkcja | Ocena | Co pokazano | Co zostało |
|---|---|---|---|---|
| 1 | Teren | **potwierdzone** | wyspa, góry, klif, plaże, koryto rzeki, drogi o dokładnej szerokości; do 100 tys. trójkątów skompilowanych w grze [E2, E10] | mosty, jeziora, wodospady, materiały przejściowe, naturalniejsze klify |
| 2 | Rozmieszczanie | **potwierdzone** | ok. 2200 roślin i kamieni z odstępem, nachyleniem, strefami i omijaniem dróg oraz budynków [E2] | kolizje na trójkątach zamiast brył; kompozycja (polany, skupiska, martwe drzewa) |
| 3 | Budynki, podziemia | **potwierdzone** | domy z piętrami, piwnicą, oknami i schodami, krypta, jaskinia z rozwidleniem, pomost; 90/90 sektorów na 4 ziarnach [E2] | więcej typów, krzywe ściany, zamki, kopalnie; bogatsze bryły |
| 4 | Modele 3D | **potwierdzone** | studnia z UV; silnik sam zamienia `.3DS` w `.MRM`, który działa bez źródła i ma kolizję [E6] | animowane i interaktywne obiekty (MDS/MDL) wymagają osobnego badania |
| 5 | Wyposażenie | **potwierdzone** | meble z wolnym punktem użycia `ZS_POS`; przejścia zachowane poza 3 trasami z 90 [E2] | większy zapas przy meblach; potwierdzenie użycia w grze; węzły `ZS_POS` w API; więcej stylów |
| 6 | WayNet, freepointy, logika | **częściowo** | jeden spójny graf, trasy w pokojach, przejścia w grze [E2, E11] | freepointy, rutyny NPC, triggery i kamery z planu; polecenia do nich już są w 1.0 |
| 7 | Przebudowa | **potwierdzone** dla okna | okno w murze OLDWORLD w miejscu znalezionym przez algorytm, z ościeżem i portalem; 38/38 sektorów zachowanych [E7] | drzwi, piętra, piwnice; mury nierówne: algorytm znalazł tylko 2 miejsca w całym świecie |
| 8 | Przenoszenie | **częściowo** | chata z OLDWORLD z sektorem, materiałami i obiektami w nowym świecie [E8] | zszycie z terenem (widoczna szpara), łańcuchy triggerów, NPC, WayNet fragmentu |
| 9 | Warianty | **potwierdzone** | cały, opuszczony, ruina i zima z jednego ziarna [E9] | stopniowe zniszczenie, zarastanie na ścianach, warianty całej osady |
| 10 | Diagnostyka | **częściowo** | walidacja planu wykryła 3 rodzaje realnych błędów; `diagnose_world` i `geometry_validate` istnieją | naprawa geometrii istniejących światów, zestaw światów z celowymi błędami |
| 11 | Optymalizacja | **częściowo** | scalanie dna zmniejszyło teren z 18,4 do 9,6 tys. trójkątów; zmierzony koszt kompilacji [E10] | pomiar czasu klatki, zasłony `GHOSTOCCLUDER`, LOD |
| 12 | Pędzle | **częściowo** | zmiana warsztatu w 2–7 ms z indeksem zamiast 16–414 s [E12]; `pick` istnieje | podgląd na żywo w silniku, interfejs |
| 13 | Historia | **częściowo** | różnica i przywracanie wybranych kafli siatki [E13]; dla obiektów istnieje `compare_with` | połączenie obu, widok w GUI |
| 14 | Projektowanie | **analiza** | układ wybiera miejsca wg funkcji oceny (odległość, nachylenie, morze) | cele walki, eksploracji i fabuły jako mierzalne warunki |
| 15 | DevBridge | **analiza** | v1.0.0 ma 85 poleceń, m.in. `player_navigate`, `vob_interact`, `waynet_check` | adapter i wspólny format wyników; osobna instalacja gry |
| – | Biblioteka wiedzy | **potwierdzone** | 6 światów, w tym Irdorath; ok. 15–108 s na świat [E1] | więcej reguł: dachy, detale fasad, układ osad |

**Dopisane 2026-12-30 (F16–F20, [wymagania i pomiar braków](ROADMAP.md)).** Interakcje, łupy i sekrety: **analiza**. Potrzebne klasy (`oCItem`, skrzynie z zamkiem, drzwi, dźwignie, drabiny, `zCMover`, triggery, strefy muzyki) program już tworzy i zapisuje, a ich pola sprawdzono w silniku. Nie sprawdzono, czy postać używa obiektów ustawionych przez generator, ani łańcucha dźwignia–mover w wygenerowanym świecie; to pierwsze eksperymenty nowego etapu.

## Biblioteka wiedzy

Analiza działa na wszystkich pełnych światach z instalacji: NEWWORLD, OLDWORLD i ADDONWORLD z Nocy Kruka oraz NEWWORLD, OLDWORLD i DRAGONISLAND (Irdorath) z klasycznego Gothic II. Przykłady reguł, których użyły generatory:

| Reguła | Wartość | Źródło |
|---|---|---|
| krawędź trójkąta terenu, mediana | 5,1 m (OLDWORLD), 3,1 m (NEWWORLD) | E1 |
| otwór drzwiowy, mediana | 140 × 220 cm (OLDWORLD), 172 × 240 cm (NEWWORLD) | E1 |
| wysokość pomieszczenia, mediana | ok. 500 cm | E1 |
| odstęp drzew, mediana | 6–8 m, na stokach do ok. 20° w 75% przypadków | E1 |
| zagłębienie pnia | 57–95 cm pod gruntem | E1 |
| powtórzenie tekstury: ściółka / skała | ok. 5 m / 14–20 m | E1 |
| długość krawędzi WayNet, mediana | 6,8–10 m | E1 |

Wynik to rozkłady i nazwy, 30–40 KB na świat, bez geometrii i układu map. **Nie redystrybuujemy** nawet tych plików: każdy użytkownik liczy indeks ze swojej instalacji. Celem jest styl, a nie kopia.

Światy użytkownika przechodzą tę samą analizę. Rozszerzenia o cudze mody w pakiecie nie planujemy bez zgody autorów.

## Co już jest w ZenBridge 1.0

To najważniejszy powód, dla którego 1.5 jest realne. WorldBuilder nie musi mieć własnych odpowiedników:

| Potrzeba | Gotowe |
|---|---|
| nowy świat, warsztat geometrii, import, UV, materiały | `new_world`, `geometry_*` |
| kompilacja BSP, sektorów i światła w oryginalnym silniku | `compile_geometry`, `compile_lighting` |
| transakcja z tysiącami zmian i jednym `undo` | `changeset_apply` |
| WayNet i dostępność terenu | `suggest_waypoints`, `navigation_analysis`, `waypoint_path` |
| wymiary i zależności modeli | `asset_info`, `asset_dependencies` |
| obraz i percepcja | `observe`, `pick`, `frame_view`, `object_visibility` |
| obiekty z innego świata | `copy_from_world`, `geometry_import_world` |
| paczka moda | `mod_build` |

**Braki znalezione podczas prób:**

1. siatka i obiekty planu to dwie rewizje zamiast jednej;
2. `changeset_apply` nie liczy brył otaczających, a `add_object` tak; plan musi je podać sam;
3. `changeset_apply` przyjmuje `on` dla światła statycznego, a odmawia dopiero zapis świata;
4. `asset_info` podaje nazwy węzłów modelu bez położenia, więc punkty `ZS_POS` trzeba czytać z pliku;
5. `get_waypoint` eksportuje całą sieć przy każdym wywołaniu; do masowego odczytu służy `waynet_export`;
6. `geometry_move_vertices` przegląda wszystkie ściany: 16 s dla 18 tys. ścian;
7. dwa programy z tym samym `work_dir` kasują sobie pliki sesji;
8. `engine_hero_walk` skręcał w biegu; dodano parametr `turn_first` (na tej gałęzi).

Punkty 2–7 dotyczą też wersji 1.0, ale **nie zmieniano jej**. Decyzja o przeniesieniu poprawek należy do właściciela.

## Biblioteki open source

Licencje i stan repozytoriów sprawdzono 2026-12-27 w API GitHuba. Żadna nie jest obecnie zależnością i nic z nich nie skopiowano.

| Projekt | Licencja | Do czego | Ocena |
|---|---|---|---|
| [Manifold](https://github.com/elalish/manifold) | Apache-2.0 | operacje boolowskie na bryłach | **kandydat** do F7 i F8, gdy cięcie wypukłe nie wystarczy |
| [Recast Navigation](https://github.com/recastnavigation/recastnavigation) | Zlib | siatka nawigacyjna | **kandydat** do F6 na dużych światach; nie znaleziono gotowego wiązania Pythona, które buduje siatkę |
| [meshoptimizer](https://github.com/zeux/meshoptimizer) | MIT | upraszczanie siatek | kandydat do F11 |
| [xatlas](https://github.com/jpcy/xatlas) | MIT | rozkład UV | kandydat do F4; ostatnia zmiana w 2024 |
| [FastNoiseLite](https://github.com/Auburn/FastNoiseLite) | MIT | szum | niepotrzebny: własny szum działa i jest powtarzalny |
| [earcut.hpp](https://github.com/mapbox/earcut.hpp), [Delaunator](https://github.com/mapbox/delaunator) | ISC | triangulacja | kandydaci pomocniczy |
| [Clipper2](https://github.com/PolyClipping/Clipper2) | BSL-1.0 (dawne repozytorium) | obrysy 2D | dawne repozytorium jest zarchiwizowane; rozwój przeniesiono pod podany adres |
| [WaveFunctionCollapse](https://github.com/mxgmn/WaveFunctionCollapse) | MIT | układ z klocków | pomysł do F14, nie do terenu |
| [Infinigen](https://github.com/princeton-vl/infinigen) | BSD-3-Clause | sceny proceduralne | tylko inspiracja: wymaga Blendera i daje zbyt gęste siatki |
| [CDT](https://github.com/artem-ogre/CDT) | MPL-2.0 | triangulacja z więzami | licencja wymaga uwagi przy łączeniu z MIT |
| [CGAL](https://github.com/cgal/cgal) | mieszana, w dużej części GPL (**niezweryfikowane dla konkretnych modułów**) | geometria | **odradzane** w projekcie MIT |

Z literatury najbliżej celu F3 i F14 są prace o generowaniu wiosek na dowolnym terenie, zwłaszcza [Emilien i in., 2012](https://hal.archives-ouvertes.fr/hal-00694525): sieć dróg, potem działki, potem budynki. Zapoznano się z opisem, a nie z pełnym tekstem.

**Zalecenie:** zacząć bez zależności. Czysty Python wystarczył do wszystkich prób, a jego koszt (ok. 105–130 s na plan wyspy na komputerze z dwoma rdzeniami 1,65 GHz) da się zmniejszyć lepszymi strukturami danych. Biblioteki natywne dodać dopiero tam, gdzie pomiar pokaże potrzebę.

## DevBridge

DevBridge 1.0.0 jest osobną wtyczką z protokołem plikowym JSON i działa w innej instalacji gry. Nadaje się do sprawdzania tego, czego ZenBridge nie potrafi: nawigacji z omijaniem przeszkód, użycia obiektów, dialogów i walki. Kod nie jest potrzebny do ponownego użycia, wystarczy adapter. Projektu DevBridge nie zmieniano ani nie uruchamiano.

## Ograniczenia tego badania

- Jeden komputer i jedna kopia gry. Czasy dotyczą słabego sprzętu.
- Wyspę kompilowano dla czterech ziaren (11–14). Trzy trasy w umeblowanych pokojach nadal zawodzą.
- Układ krypty, przebieg tuneli jaskini i style domów są zapisane w kodzie prototypu. Algorytm dobiera im miejsce.
- Przejścia wykonuje gracz sterowany rozkazem silnika. NPC z rutyną może zachowywać się inaczej.
- Nie sprawdzano zapisu i wczytania gry w wygenerowanym świecie, walki ani fabuły.
