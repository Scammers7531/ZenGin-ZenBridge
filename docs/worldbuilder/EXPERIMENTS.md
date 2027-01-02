# WorldBuilder: wyniki eksperymentów (etap 1)

[English version](EXPERIMENTS.en.md) · [Wykonalność](FEASIBILITY.md) · [Architektura](ARCHITECTURE.md) · [Kod](../../research/worldbuilder)

Data: 27–28 grudnia 2026. Komputer: dwa wątki, 3,8 GB RAM, Windows 10. Gra: kopia testowa Gothic II NK z wtyczką z tej gałęzi. Oryginalnej instalacji, `main` i RC1 nie zmieniano.

**Jak czytać:** „w grze” oznacza wynik z oryginalnego silnika. Surowe wyniki (`result.json`, klatki) leżą lokalnie w `build/worldbuilder/` i nie trafiają do repozytorium, bo klatki zawierają zasoby gry.

## Podsumowanie

| Próba | Pytanie | Odpowiedź |
|---|---|---|
| E1 | Czy światy gry dadzą liczbowe reguły? | **Tak**, wszystkie 6, w 15–108 s na świat |
| E2 | Czy cała wyspa z ziarna skompiluje się i da się po niej chodzić? | **Tak**: wszystkie sektory, a przejścia w tabeli niżej |
| E5 | Ile miejsca potrzebuje postać? | 60 cm szerokości, 180 cm wysokości, schody w górę do 30,5° |
| E6 | Czy własny model może być zwykłym obiektem? | **Tak**, silnik sam robi `.MRM` |
| E7 | Czy da się wyciąć okno w oryginalnym świecie? | **Tak**, 38/38 sektorów zachowanych |
| E8 | Czy da się przenieść budynek między światami? | **Tak** dla prostej chaty; zależności niesprawdzone |
| E9 | Czy warianty mogą pochodzić z jednego ziarna? | **Tak**, 4 stany, 16/16 sektorów |
| E10 | Jak rośnie czas kompilacji? | 38 s dla 18 tys., 219 s dla 100 tys. trójkątów |
| E11–E13 | WayNet, pędzle, historia | WayNet spójny; pędzel wymaga indeksu; różnice działają |

## E1. Biblioteka wiedzy

`e1_knowledge.py` czyta świat przez publiczne API, analizuje siatkę i zapisuje same statystyki.

| Świat | Wielokąty | Odczyt + eksport + analiza |
|---|---|---|
| OLDWORLD (NK) | 86 927 | 26 s |
| DRAGONISLAND (Irdorath) | 79 995 | 15 s |
| ADDONWORLD | 316 430 | 65 s |
| NEWWORLD (NK) | 461 283 | 97 s |

Pierwsza wersja czytała OLDWORLD przez 9 minut, bo `get_waypoint` eksportuje całą sieć przy każdym wywołaniu. `waynet_export` rozwiązał problem.

Najciekawsze ustalenia: „las” w NEWWORLD to w dużej części płaskie ściany z teksturą drzew w siatce świata (1,3 mln m² jednego materiału), a w pokojach stale współwystępują np. książki z kominkiem i dywan z fotelem.

## E2. Wyspa z jednego ziarna

`e2_island.py --seed N`: plan → import siatki → jedna transakcja obiektów i WayNet → kompilacja z oświetleniem `low` → zapis → ponowne otwarcie → 13 klatek → przejścia postaci z osady do każdego pomieszczenia.

Plan ma ok. 13,9 tys. ścian, 2300 obiektów i 115 waypointów. Powstaje w ok. 105–130 s, a kompilacja ze światłem trwa ok. 40–50 s.

| Przebieg | Sektory | Trasy | Uwagi |
|---|---|---|---|
| ziarno 11, commit `77f8bd8` | 24/24 | **24/24** | 0 ponowionych rozkazów |
| ziarno 12, ten sam kod | 22/22 | 19/22 | 3 zatrzymania 97–99 cm od punktu przy progu 95 cm; te same punkty przeszły w innych trasach |
| ziarno 12, próg 110 cm | 22/22 | 21/22 | postać blokuje się w pokoju domu 0 |
| ziarno 13, nowe | 20/20 | 14/19 | droga kończyła się w kaplicy; uskok dna w rozwidleniu jaskini |
| **kod końcowy `1d55edd`:** ziarno 11 | 24/24 | **24/24** | |
| ziarno 12 | 22/22 | 20/22 | ten sam pokój domu 0 |
| ziarno 13 | 20/20 | **20/20** | obie wady naprawione |
| ziarno 14, pierwszy raz | 24/24 | 23/24 | dojście do piwnicy domu 3 |

**Wynik końcowy: 90/90 sektorów i 87/90 tras na czterech ziarnach** (97%). Trzy pozostałe porażki to zatrzymania w umeblowanych pokojach. W ziarnie 12 te same miejsca raz są przechodnie, a raz nie, więc zapas między meblami jest na granicy tego, co toleruje silnik. Przyczyny nie ustalono do końca; próg akceptacji 1.5 (98%) nie jest jeszcze spełniony.

Ziarno 13 pokazało, dlaczego kryteria wymagają wielu ziaren: na dostrajanym ziarnie 11 obu wad nie było widać.

Wyspa nie powstała poprawnie za pierwszym razem. Kolejne pełne przebiegi ziarna 11 miały 0, 11, 11, 3, 13, 22, 3 i 24 udane trasy z 24. Oba wyniki „3” to wada pomiaru, a nie mapy: raz rozkaz ruchu zatrzymywał postać (E5), a raz próg 55 cm był ostrzejszy niż dokładność silnika. Poprawki wynikały z obserwacji w silniku:

| Wada | Jak wykryta | Naprawa |
|---|---|---|
| postać spadała pod teren w środku osady | przejścia | punkt leżał dokładnie na wierzchołku siatki; przesunięcie o 3 cm |
| otwór ok. 1 cm na skrzyżowaniu dróg | test szczelności | nie odrzucać skrawków po cięciu |
| droga prowadząca do środka kaplicy | przejścia, ziarno 13 | droga kończy się przed drzwiami i omija budynek |
| uskok w rozwidleniu jaskini | przejścia, ziarno 13 | poziom dna mieszany z sąsiednich tuneli |
| droga w poprzeczne pasy | klatka | UV wzdłuż drogi |
| nasyp zasypał wejście do jaskini | klatka | maska przed portalem |
| jasna szpara na progu jaskini | klatka | kontrola, czy prostokąt mieści się w przekroju |
| jaskinia ponad terenem | walidacja planu | teren dopasowuje się do podziemi |
| `save_world` odrzucił świat | weryfikacja zapisu | brak pola `on` dla świateł statycznych |
| schody nie do wejścia | przejścia, potem E5 | nachylenie 29° zamiast 36–45° |
| mebel na drodze do schodów | przejścia | mebel wchodzi tylko, gdy przejścia pozostają połączone |
| zakręt ścinany na podestach | przejścia | głębsze podesty; trasa liczona też z miejsca zatrzymania |
| zerowe bryły obiektów | E11 | plan podaje `bbox` |

## E5. Ile miejsca potrzebuje postać

Tor pomiarowy z 24 stanowisk, po dwie próby w każdą stronę. Wyniki były w pełni powtarzalne (2/2 albo 0/2).

| Stanowisko | Przechodzi | Nie przechodzi |
|---|---|---|
| szerokość 60–160 cm | wszystkie | – |
| wysokość | od 180 cm | 170 cm |
| schody w górę (stopień/głębokość) | 15/28, 20/34, 20/40 (do 30,5°) | 20/28, 20/24, 20/20, 25/28, 30/28, 40/28 (od 35,5°) |
| schody w dół | wszystkie | – |

**Uwaga o metodzie.** Pierwsze trzy przebiegi były bezwartościowe: udawała się dokładnie co druga próba, niezależnie od szerokości. Winny był rozkaz ruchu. Bez obrotu postać zatacza łuk ok. 1,5 m, a komunikaty `EV_TURNTOPOS` i `EV_SETWALKMODE` zatrzymywały ją w miejscu. Pomogło bezpośrednie ustawienie zwrotu (`turn_first`): 24/24 na pustej płaszczyźnie, odchylenie do 26 cm. Granica 30,5–35,5° dotyczy rozkazu `EV_GOTOPOS`; gracz sterujący klawiaturą może mieć inną.

## E6. Model proceduralny jako obiekt świata

Dokumentacja 1.0 stwierdzała, że zwykły obiekt potrzebuje `.MRM`, a program tworzy tylko `.MSH`. Próba: studnia z `props.py` (116 trójkątów) → `geometry_export_3ds` → plik w `_work/Data/Meshes`.

- Bez pliku obiekt jest pusty (kontrola).
- Z plikiem `.3DS` silnik sam utworzył `ZBWB_WELL.MRM` (9857 B), a obiekt jest widoczny i ma kolizję.
- Po usunięciu `.3DS` i ponownym uruchomieniu gry sam `.MRM` działa tak samo.

Wniosek: potok „generator → 3DS → MRM → paczka moda” nie wymaga własnego zapisu MRM.

## E7. Okno w istniejącym budynku

Algorytm przeszukał 86 927 ścian OLDWORLD i szukał pełnego muru między sektorem a zewnętrzem. Znalazł 2 miejsca, z czego 1 z wolną przestrzenią po obu stronach (sektor `HGN1`). Po wycięciu otworu 100 × 110 cm i kompilacji:

- 38/38 sektorów zachowanych, `HGN1` ma 4 ściany portalowe zamiast 2;
- promień z wnętrza sięga 1746 cm zamiast 50 cm; na klatkach widać dziedziniec z pokoju i pokój z dziedzińca;
- `undo` zamyka mur. Całość trwała 5,5 minuty.

Mała liczba miejsc to ograniczenie: warunek pełnego, płaskiego muru spełnia niewiele ścian. Do F7 potrzebny jest wariant dla murów nierównych.

## E8. Przeniesienie budynku

Chata z sektorem `NCLO01` (264 ściany, 3 obiekty) trafiła do nowego świata z materiałami i portalami; sektor powstał po kompilacji. Widać **szparę przy gruncie**, bo zszycia z terenem jeszcze nie ma. Fragment nie miał waypointów, triggerów ani obiektów interaktywnych, więc zależności **nie zostały sprawdzone**.

## E9. Warianty

Jeden dom w czterech stanach: cały, opuszczony (bez mebli, zarośnięty), ruina (bez dachu, wyszczerbione mury, piwnica nadal jako sektor) i zimowy. Wynik: 16/16 sektorów, 11/11 sprawdzeń, w tym zejście do piwnicy ruiny. Ruina i dom cały mają to samo ziarno, więc odbudowa to zmiana jednego parametru.

## E10. Skalowanie kompilacji

Sam teren, oświetlenie `low`, bez równoległego obciążenia.

| Trójkąty | Generowanie | Przygotowanie | Kompilacja w silniku | Światło | Węzły BSP |
|---|---|---|---|---|---|
| 18 432 | 11 s | 11 s | 23 s (z uruchomieniem gry) | 4 s | 3499 |
| 51 200 | 40 s | 47 s | 26 s | 9 s | 7445 |
| 100 352 | 90 s | 76 s | 127 s | 13 s | 8191 |

Połowę czasu przy średnim terenie zajmuje **nasz** Python (głównie zamykanie T-złączy), a nie silnik, więc jest co przyspieszać. Przy 100 tys. trójkątów drzewo zatrzymało się na 8191 węzłach, a kompilacja wydłużyła się pięciokrotnie. **Hipoteza:** silnik ogranicza głębokość drzewa, a większe liście kosztują więcej.

## E11–E13. WayNet, pędzle, historia

- **E11:** wygenerowany WayNet (114 punktów) jest jednym spójnym grafem. Istniejące `suggest_waypoints` proponuje 78 punktów dla obszaru 60 × 60 m w 0,3 s, a `navigation_analysis` trwa 0,2 s. `diagnose_world` nie zgłosił błędów.
- **E12:** jedno pociągnięcie pędzla przez obecne polecenia trwa **20 s**. Ta sama zmiana z indeksem wierzchołków: 2 ms dla 18 tys. i 6,5 ms dla 74 tys. ścian (`move_vertices`: 16 s i 414 s). Podglądu w silniku nie badano.
- **E13:** porównanie dwóch wersji terenu wskazało 5 zmienionych kafli z 256 w 3 s, a przywrócenie wybranych zostawiło resztę zmian bez naruszenia.

Próby E5–E9 wykonano na wcześniejszych commitach tej samej gałęzi. Po nich zmieniły się tylko generator wyspy i jaskini oraz próg testu przejść.

## E14. Przejścia materiałów w oryginalnych światach

Zmierzono granice materiałów w NEWWORLD, OLDWORLD i ADDONWORLD. Silnik nie miesza tekstur, a 22–41% długości granic zajmują **osobne tekstury przejściowe** z jednym materiałem na górnym brzegu i drugim na dolnym. V biegnie w poprzek pasa dokładnie raz, U wzdłuż granicy.

| Granica | Tekstura pasa | Szerokość pasa (V) | Powtórzenie wzdłuż (U) |
|---|---|---|---|
| trawa – piasek | `NW_NATURE_SEESTRAND_01` | ok. 900 | ok. 670 |
| trawa – ściółka | `NW_NATURE_WALDBODEN_TRANS_01` | ok. 360 (140–580) | ok. 430 |
| trawa – skała | `NW_NATURE_STEIN_02` | ok. 1100 | ok. 1020 |
| żwir – trawa | `NW_NATURE_TRANS_KIES_WALDBODEN_01` | ok. 960 | ok. 975 |
| piasek – dno | `NW_NATURE_SEESTRAND_TRANS_BODEN_01` | ok. 880 | ok. 610 |

Pierwszy generator wybierał materiał dla całego trójkąta, stąd ostre granice zgłoszone przez właściciela. Teraz granica jest gładką izolinią, trójkąty są cięte na obu brzegach pasa, a materiały bez wspólnej tekstury przejściowej rozdziela trawa. Test sprawdza, że trawa nie styka się wprost z piaskiem ani ze ściółką, a pole terenu się nie zmienia. Obejrzano w silniku na ziarnach 31 i 35.

## E15. Proporcje budynków

Pomiar 62 sektorów mieszkalnych NEWWORLD: 49 ma jedną kondygnację, typowe wnętrze to 7–9 × 9–11,5 m, drzwi 160 × 240, a otwartych okien jest w całym świecie 18 (reszta to modele i tekstury).

| Typ | Okap nad podłogą | Kalenica nad podłogą | Wzór |
|---|---|---|---|
| chata | 193 | 376 | `GRPWALDHUETTE01` |
| dom | 258 | 539 | `HAFEN02` |
| zagroda | 326 | 909–968 | `FARM01`, `GRPBAUER01` |

Generator `cottage` trzyma się tych przedziałów (test na 18 domach). Domy stoją przy placu i drogach, frontem do nich, a nie na okręgu.

## E16. Ściany gubione przez kompilator silnika

Na ziarnie 35 w plaży była dziura, choć siatka była kompletna. Przyczyna: kompilator Gothic II nie wpisał kilku ścian do **żadnego liścia drzewa BSP**, więc silnik ich nie rysuje.

| Świat | Ściany | Zgubione |
|---|---|---|
| NEWWORLD, ADDONWORLD | 461 283 i 316 430 | 0 |
| wyspy z ziaren 11–35 | 16–28 tys. | 0–35 |
| małe światy E8, E9 | 0,6–4 tys. | 0 |

Po kompilacji ZenBridge dopisuje takie ściany do liści, przez które przechodzą (`bsptree.py`). Regułę sprawdzono na co siódmej ścianie świata: w 3849 przypadkach wybrane liście zawsze obejmowały wszystkie wskazane przez silnik. Po naprawie dziura zniknęła w grze. Dotyczy to każdego `compile_geometry`, więc także **wydania 1.0.0-rc.1**, w którym tej naprawy nie ma. Nie sprawdzono osobno, czy na zgubionej ścianie działały kolizje.

## E17. Zwykła gra bez wtyczki i czas klatki

`scripts/app/scenario_plain_game.py` buduje mod, usuwa wtyczkę na czas próby i czyta stan gry z pamięci procesu.

- Ziarno 21: awaria gry przy starcie. Punkt startu leżał dokładnie na wierzchołku terenu, postać spadała pod teren. Generator odsuwa teraz start i waypointy od krawędzi.
- Ziarno 22: 5/5, świat działa bez ZenBridge. Kontrola OLDWORLD: 5/5.
- Ziarno 41, zbudowane w całości z panelu, już po zmianach z tabeli niżej: 5/5, klatka 38–46 ms.

Czas klatki na starcie wyspy 22 (OLDWORLD: ok. 33 ms):

| Wariant | Klatka |
|---|---|
| widoczność 22 000 | 100 ms |
| widoczność 11 500, jak w NEWWORLD | ok. 70 ms |
| widoczność 6000 | ok. 35 ms |
| bez traw i krzewów | ok. 45 ms |
| bez roślin | ok. 11 ms |

Koszt tworzą więc rośliny i ich zasięg, a nie siatka. Generator używa teraz widoczności 11 500, a trawy i krzewy znikają bliżej (`far_clip_scale` 0,35 i 0,55).

## E18. Pełny przebieg nowej wersji na nieużywanych ziarnach

- **Ziarno 36**, `scripts/app/scenario_worldbuilder.py`: 18/18. Ten sam plan w dwóch procesach, jedno `undo`, odzyskanie po zabiciu programu, zapis i ponowne otwarcie, 15/15 tras przejść postaci.
- **Ziarno 41**, panel w przeglądarce: pusty świat, plan z mapą, budowa, kontrola zgodności, zapis i podgląd. Bez błędów w konsoli.

## E19. Mosty, ruina, skalna jaskinia i kształt brzegu

- **Ziarno 37:** 21/23. Nowa skała nad wejściem do jaskini przecinała korytarz i postać nie weszła. Test generatorów sprawdza teraz drożność przejścia na 12 ziarnach.
- **Ziarno 40**, po poprawce: 24/24, wszystkie 16 tras bez ponawiania rozkazów, w tym 22 odcinki z osady przez most do piwnicy ruiny.
- **Plany ziaren 38, 39 i 40:** bez problemów, na każdym jeden most (13,7–14,8 m). Wcześniej rzeka uchodziła zawsze na północ i nie leżała na żadnej trasie.

## E20. Freepointy, zapis i wczytanie gry

Pomiar NEWWORLD: 1554 `FP_ROAM` (mediana 321 od waypointu), 225 `FP_STAND`, 138 `FP_SMALLTALK` w parach co ok. 170, punkty ok. 20 nad gruntem. Generator stawia według tego pary przy placu, miejsca przy drzwiach, zbieranie za domami i 4 obozowiska po 4 `FP_ROAM`.

Świat z ziarna 46, `scripts/app/scenario_world_life.py`: 9/9.

- **Potwory:** wilki wstawione w 3 obozowiskach przez 90 s chodziły między 2–3 `FP_ROAM` i nie oddalały się o więcej niż 310. Wcześniej stały w miejscu, bo freepointy miały bryłę w punkcie (0, 0, 0), a silnik szuka ich po bryle.
- **Zapis i wczytanie gry** (funkcje silnika wywołane przez wtyczkę): świat, gracz, 1250 obiektów, NPC, siatka i godzina zgodne.
- **Spawn po kompilacji:** kompilacja geometrii wyłączała w tym samym procesie gry wstawianie NPC. `engine_npc_spawn` teraz je włącza.
- NPC ludzkich z rutyną dnia nie sprawdzono: rutyna jest w skryptach gry i wskazuje waypointy oryginalnych światów.

## E21. Wyspa z ziarna 11 jako samodzielny mod

- **Zasypany dom.** Pierwsza wersja: 16/19 tras. Pagórek nad jaskinią powstawał po drogach i domach i je przykrył. Jego strefa jest teraz od nich wolna, a plan sam zgłasza zasypane drzwi i zbyt strome drogi (kontrola ujemna: wykryte).
- **Awaria backendu offline.** `changeset_apply` padał w 48 z 224 prób, gdy operacja `add` nie miała pól `parent` i `visual`. Plan już je podaje: 161 z 161 prób bez awarii. Poprawka w kodzie C++ jest napisana, ale jeszcze **niezbudowana**.
- **Wynik:** 19/20 tras; dwudziesta, do piwnicy ruiny, przeszła w powtórce 3 na 3 razy.
- **Paczka ZIP** rozpakowana do kopii gry, bez wtyczki: świat się wczytuje, klatka ok. 47 ms, menu startuje. Kliknięcia „Nowa gra” w menu i samego okna GothicStartera nie sprawdzono.

## E22. Drzwi i okna w istniejących budynkach

`wb_openings` szuka miejsc, `wb_cut_opening` wycina otwór w warsztacie, a `compile_geometry` zapisuje go jako jedną rewizję.

- **Zasięg w OLDWORLD:** miejsca na okno w 27 z 38 pomieszczeń, na drzwi w 16 (w tym między pomieszczeniami). Pierwsza próba (E7) znalazła 2 miejsca w całym świecie. Liczby pochodzą sprzed dodania dwóch warunków: niezastawionego przejścia i odrzucania ścian pod ziemią.
- **W grze** (`scripts/app/scenario_rebuild.py`): 14/14. Drzwi w pomieszczeniu `HH1` zamku i okno w `EG2`, wszystkie pomieszczenia zachowane, postać przeszła przez drzwi w obie strony, `undo` przywraca budynek.
- **Czego nauczyły próby:** sektora punktu nie wolno czytać z liścia BSP, bo myli zewnętrze z podziemiem pod nim; pierwsze drzwi zastawiał regał.
- Pięter, piwnic i rozbudowy jeszcze nie ma. NEWWORLD i ADDONWORLD nie były sprawdzane.

## E23. Godzina w silniku

`engine_set_time` od wersji 1.0 ustawiało zawsze okolice północy: podawało silnikowi liczbę godzin, a on liczy 250 000 jednostek na godzinę. Odczyt w tej samej błędnej jednostce potwierdzał sukces. Po poprawce 12:00 daje na obrazie dzień. **Wydanie 1.0.0-rc.1 ma ten błąd.**

## E24. Morze tylko tam, gdzie grunt schodzi do wody

Tafla morza leżała pod całą wyspą. Gdy przecinała piwnicę, kompilator przypisywał **całe morze** do sektora tej piwnicy (`S:H0K_ZB_SEA`). Z brzegu widać było samo dno, a woda pojawiała się w piwnicy. Generator 9 kładzie morze tylko na polach, na których grunt schodzi do jego poziomu, a rzekę między jej brzegami. `wb_check` zgłasza wodę należącą do pomieszczenia (`water_in_room`).

`scripts/app/scenario_sea.py` porównuje w grze świat starszego generatora z nowym, z tego samego ziarna:

| Ziarno | Morze przed | Morze po | Postać pod gruntem przed / po | Wynik |
|---|---|---|---|---|
| 11 (demo-1) | w piwnicy domu 0 | na zewnątrz | 0 / 0 na 150 punktów | 5/5 |
| 46 | na zewnątrz | na zewnątrz | 0 / 0 na 150 punktów | 5/5 |

- **Pełny przebieg na nieużywanym ziarnie 52** (`scenario_worldbuilder.py`): 18/18, w tym 19/19 tras i odzyskanie sesji po zabiciu programu z włączoną blokadą katalogu danych.
- **Potwierdzone:** na klatkach demo-1 z brzegu jest samo dno, po poprawce morze.
- **Niepowtórzone:** wcześniejsza, niezachowana próba wskazywała, że tafla pod lądem zatrzymuje postać pod gruntem (26 z 40 punktów). W obu starych światach powyżej nie zdarzyło się to ani razu, więc nie podajemy tego jako skutku tafli.
- **Dziury w świecie** zgłoszone przez właściciela: odsłonięte dno pasuje do opisu, ale to **hipoteza** do czasu ponownego spaceru.

## E25. Przenoszenie budynku jako polecenie

`wb_fragment` wycina z innego świata pomieszczenie z jego budynkiem, obiektami i WayNetem, a `wb_transplant` stawia je w otwartym świecie jako jedną rewizję i dopasowuje grunt. To rozwinięcie próby E8, w której przy gruncie zostawała szpara.

`scripts/app/scenario_transplant.py`, chaty z OLDWORLD (`NCLO01`) i NEWWORLD (`GRPWALDHUETTE01`), każda 13/13:

- pomieszczenie dochodzi, a pozostałe zostają; dziur w gruncie nie ma; postać wchodzi do środka;
- z chatą z NEWWORLD przechodzi 19 obiektów, w tym drzwi, 3 obiekty interaktywne i 5 świateł, oraz jej waypointy;
- zajęte miejsce i powtórne wstawienie tego samego pomieszczenia są odrzucane; jedno `undo` przywraca świat.

Nie sprawdzono NPC, triggerów, moverów ani budynków z wieloma pomieszczeniami.

## E26. Wiszące kawałki gór i trasa do ruiny

**Góry.** Na klatce demo-2 nad horyzontem wisiały oderwane kawałki gór, choć siatka jest kompletna. Silnik nie rysuje terenu za mgłą, a generator ustawiał jej zasięg na 14 000 przy wyspie o promieniu 15 500. Ten sam świat i kadr przy innym zasięgu:

| Zasięg mgły | Góry po drugiej stronie | Klatka na starcie, zwykła gra |
|---|---|---|
| 14 000 | wiszące kawałki | 37 ms |
| 20 000 | pojedyncze skrawki | – |
| 30 000 (generator 10) | całe | 36–37 ms |
| 45 000 | całe | 38–39 ms |

Przy 30 000 mgła kończy się przed krawędzią morza dla każdego dozwolonego promienia; na 8 kierunkach z brzegu krawędzi nie widać. NEWWORLD, OLDWORLD i ADDONWORLD mają 10 000–11 000, a otwarta wyspa Irdorath 80 000. Czas klatki zmierzono tylko w punkcie startu. To drugi, obok morza (E24), kandydat na „dziury w świecie” zgłoszone przez właściciela; potwierdzi to dopiero spacer.

**Ruina.** Zejście do piwnicy zawodziło w demo-1 i demo-3, a w powtórkach w 2 z 6 prób. Winny był test, nie schody: `wb_playtest` nie obracał postaci w miejscu na trasie do ruiny, więc zataczała łuk (E5) i wpadała na ścianę. Po poprawce **10/10 bez ponawiania rozkazów** na tym samym pliku demo-3.

**Paczka demo-3** (dokładnie ten ZIP, zwykła gra bez wtyczki): 5/5. Trasy: 19/20 przed poprawką testu, brakująca przeszła potem 10/10; pełnego zestawu 20 tras po poprawce nie powtarzano.

## E27. Próba niezależnego agenta: nieukończona

Agent bez znajomości kodu dostał próbny pakiet, jego dokumentację i zadanie „zbuduj nową wyspę”. Sam wybrał ziarno 7301 (`radius` 16 500, `peak` 6000, 9 domów).

| Etap | Wynik |
|---|---|
| `wb_plan` | 87 s, bez problemów; 7 z 9 domów, 1356 obiektów, 111 waypointów, 17 sektorów |
| `wb_apply` (`mid`) | 63 s, 36 638 poligonów, przywrócone 3 z 3 zgubionych ścian |
| `wb_check`, `refresh_preview` | bez problemów, podgląd aktualny |
| zapis, trasy, zrzuty, własna zmiana, mod | **nie wykonano** |

Sesję agenta przerwała awaria usługi AI, a ponownego startu programu nie dopuściły uprawnienia środowiska. Program nie zgłosił błędu. **Warunek akceptacji 1.5 nie jest spełniony**, a `recover_session` w tej próbie nie zostało sprawdzone.

Co próba wykazała:

- **Mapa bez rzeki.** `wb_plan_view` malowało wodę według wysokości gruntu, a rzeka płynie powyżej morza. Agent uznał, że wyspa jej nie ma. Rzeka (141 m) jest teraz na mapie i w `report.river`; pilnuje tego test.
- **Prosta rzeka.** Poprawiona mapa pokazała rzekę biegnącą prostą linią. Na 12 ziarnach proste odcinki miały 55–157 m. Generator 11 dodaje zakola: na 8 ziarnach (7301, 11, 46, 52, 62, 63, 64, 67) najdłuższy prosty odcinek ma 26–31 m.
- **Cele stłoczone przy osadzie.** Najmniejsza odległość między kryptą, ruiną i jaskinią wynosiła 31–61 m, teraz 70–99 m, a najdalszy cel leży 113–136 m od osady. Droga do celu: do 143 m. Osada nadal powstaje na południu, a góry i północ nie mają celów.

Generator 11: 8 planów bez problemów, a w grze nieużywane ziarno 68 przeszło `scenario_worldbuilder.py` 18/18, z 20/20 tras za pierwszym razem i odzyskaniem sesji po zabiciu programu. Demo-3 pochodzi z generatora 10.

- **Dokumentacja:** receptura nie kazała zapisać świata zaraz po `wb_check` i nie wyjaśniała `diagnose_findings`; liczby poleceń i ścieżka zapisu były nieaktualne, a w pakiecie były odnośniki do plików, których w nim nie ma. Poprawione.

### Druga próba: ukończona

Nowy agent, poprawiona paczka (generator 11), własne ziarno 2718. Trzy przerwy z winy połączenia z usługą AI; pracę wznawiano z zapisu.

| Etap | Wynik |
|---|---|
| plan, `wb_apply`, `wb_check` | bez problemów, 41 329 wielokątów, 17 sektorów |
| przejścia w grze | **21/21 tras**, dwa powtórzone rozkazy |
| własna zmiana | studnia, palenisko, ławki i latarnie na placu; po niej 6/6 tras |
| zapis końcowy i mod | `verified`, 0 różnic; `mod_build` gotowy |
| zwykła gra bez wtyczki (sprawdzone osobno, `scenario_plain_game.py`) | 5/5, klatka 38–40 ms |

**Techniczna część akceptacji jest spełniona.** W zwykłej grze nie sprawdzono głównej trasy ani zapisu i wczytania gry. Ocena wyglądu przez agenta: przekonujący szkielet, ale pusty i ciemny, wyraźnie poniżej Khorinis (porównanie z pamięci). Najpilniejsze: czarne kliny we wnętrzu (E29), ciemność, puste place, krypty i obozy, ucięte ścieżki, jednakowe bryły domów, góra bez grani.

## E28. Jak Piranha Bytes budowali domy

`research/worldbuilder/e28_architecture.py` zmierzył z zewnątrz 104 budynki NEWWORLD. Wynik to statystyki i nazwy materiałów, bez geometrii.

- **Tekstura ściany to gotowe przęsło**, a nie powtarzalny wzór: cokół lub mech na dole, belka u góry, czasem namalowane okno. Szerokość 200–300 (wiejska ok. 400), wysokość równa kondygnacji.
- **Domy należą do rodzin**, a materiałów się nie miesza. Typowy dom ma ich 8 (od 5 do 11).

| Rodzina | Ściany | Dach | Spadek | Okap |
|---|---|---|---|---|
| portowa | `HAFEN_HOLZWAND_01/02`, belki, szczyt `HAFEN_GIEBEL_01` | `CITY_ROOF_01` | 31° | 258 |
| wiejska | `BAUERNHAUS_01/03/04` | `MISC_ROOF_01` | 41–46° | 326 |
| mieszczańska | dół `FACHWERKBASEMENT_*`, góra `CITY_WALL_03`, `WINDOW_03` | `CITY_ROOF_01` | 28° | 514 |
| bogata | dół `STRONG_STONEWALL_*`, góra `RICH_WALL/WINDOW` | `CITY_ROOF_04` | 41° | 370 i więcej |

Dotychczasowy generator mieszał rodziny i kładł przęsła z przypadkowym przesunięciem. Generator 12 (`facade.py`) dzieli każdą ścianę na całkowitą liczbę przęseł, nie stawia namalowanego okna w miejscu drzwi i dodaje piętrowy dom mieszczański. Plaża jest teraz pasem przy wodzie; wcześniej każda niska łąka zamieniała się w piasek, także między domami. **Test siatki przechodzi, wyglądu w grze jeszcze nie oceniono.**

## E29. Czarne kliny na ścianach

W klatce schodowej domu były trójkątne, czarne „dziury”. Siatka była szczelna (0 otwartych krawędzi), a drzewo BSP kompletne. Przyczyna: przy oświetlaniu silnik nie nadał kilku wąskim ścianom **mapy światła** i rysuje je samym światłem wierzchołków, prawie czarno. W świecie z ziarna 2718 było ich 22.

`lightpatch.py` po każdym pełnym oświetleniu daje takiej ścianie mapę współpłaszczyznowego sąsiada z tym samym materiałem, jeśli mieści się w jej obszarze. Zmienia się tylko numer mapy; na zapisanym świecie naprawiono 22 z 22. Dotyczy każdego `compile_geometry`, więc także 1.0.0-rc.1, w którym naprawy nie ma. Pojedyncze małe ściany bez takiego sąsiada zostają ciemne.

## E31. Porównanie przebudowanej mapy z pierwowzorem

`library_remake` mówi, ile dawnej powierzchni zostało, a ile przemapowano, przemalowano, doszyto, dodano i usunięto. Audyt z 2026-12-29 (P2) wykazał, że pierwsza wersja się myliła: UV porównywała jako posortowany zbiór, a pociętą ścianę tylko w jej środku.

| Przypadek | Przed | Po |
|---|---|---|
| te same UV przypisane innym wierzchołkom | zachowane 100% | przemapowane 100% |
| trójkąt powiększony o 80% | zachowane 100% | zachowane 56%, doszyte 44% |
| ściana przesunięta o 30% szerokości | zachowane 100% | zachowane 70%, doszyte 30% |
| ściana odwrócona tyłem | zachowane 100% | doszyte 100% |
| morze inaczej pocięte | doszyte 100% | zachowane 100% |

Teraz powierzchnie są dopasowywane jeden do jednego przez przycinanie wielokątów, a UV sprawdzane w narożnikach części wspólnej. Oba bilanse, świata i pierwowzoru, sumują się do całości.

- **Kontrola ze znaną odpowiedzią** (`e31_remake.py`): OLDWORLD losowo pocięty na nowo, ze znanymi zmianami. Różnica najwyżej 0,1 m² na 4,2 mln m² (przed poprawką z 2026-12-30: 24,5 m²).
- **Velaya a NEWWORLD:** zachowane 99,85% (przed poprawką 94%), usunięte 6 658 m² (436 828), przemalowane 3 997 m², doszyte i nowe 6 726 m². Żaden z 1129 kafli 40 × 40 m nie jest przebudowany w ponad 60%, a 14 jest częściowo. Główne techniki to spalone wersje istniejących materiałów (grunt i mur pruski) oraz dostawione obozy, a nie nowy teren. Udziały liczą się od całej siatki razem z morzem.
- **Granice:** położenie z tolerancją 1 cm, UV 0,02 powtórzenia. Przesunięcie UV o całe powtórzenia uchodzi za to samo, bo obraz się nie zmienia.

**Kafle (audyt z 2026-12-30, P2).** Całe pole ściany trafiało do kafla jej pierwszego wierzchołka. Ta sama siatka z obróconymi wierzchołkami dawała więc inne skupiska zmian. Teraz pole każdej ściany i każdej jej zmienionej części jest cięte wzdłuż granic kafli w 3D, także na ścianach pionowych. Suma kafli równa się polu świata.

| Velaya a NEWWORLD | Przed | Po |
|---|---|---|
| kafle: liczba / nietknięte / częściowe / przebudowane | 914 / 900 / 14 / 0 | 1129 / 1115 / 14 / 0 |
| to samo po obróceniu wierzchołków Velayi | 906 / 891 / 15 / 0 | 1129 / 1115 / 14 / 0 |
| kafle, które obrót zmienił o ponad 1 m² | 928 z 941 | 0 z 1163 |
| pole w najpełniejszym kaflu | 67 446 m² | 32 715 m² |
| czas procesora | 163 s | 186 s (+14%) |
| największa pamięć | 177 MB | 177 MB |

Udziały i pola całego świata były poprawne i różnią się najwyżej o 6 m² na 7,4 mln m², więc wnioski o Velayi zostają. Zmieniła się liczba kafli, bo wielkie ściany morza trafiały w całości do jednego.

Przegląd innych statystyk znalazł ten sam rodzaj błędu w czterech miejscach. Wszystkie są poprawione:

- **doszyte i nowe:** nowa podłoga pocięta w wachlarz była w 25% „nowa”, bo jeden trójkąt nie dotykał dawnej siatki. Teraz liczy się cały płaski płat;
- **warstwy:** gdy w jednym miejscu leżały dwie dawne ściany, gorsze dopasowanie mogło zająć miejsce lepszego;
- **`library_build`, długość krawędzi terenu:** liczyła się pierwsza krawędź co siódmej ściany (Velaya: mediana 324, po obróceniu 342). Teraz liczą się wszystkie: 343;
- **`library_build`, wysokości terenu:** całe pole ściany trafiało do pasma jej średniego wierzchołka. Teraz jest dzielone między pasma po 10 m.

Wpisy biblioteki utworzone wcześniej mają stare wartości dwóch ostatnich miar; poprawia je ponowne `library_build`. Generator z nich nie korzysta.

Zostają dwa przybliżenia: dawny świat z dodatkowym wierzchołkiem na krawędzi może zmienić podział na doszyte i nowe, a ściany przy domu w `library_build` wybiera średnia ich wierzchołków, więc zależą od podziału na trójkąty. Kolejność wierzchołków nie wpływa na żadne z nich.

## E32. Używanie obiektów w grze

Pierwszy pomiar tego, czego gracz naprawdę dotyka. Wtyczka dostała polecenia `engine_hero_use`, `engine_hero_take`, `engine_hero_state` i `engine_mob_spots`: postać wykonuje te same rozkazy co w skryptach (`AI_UseMob`, `AI_TakeItem`), a wynik czytamy z silnika. Pusty świat próbny, `scenario_interactions.py`:

- **14 z 14 rodzajów obiektów działa:** łóżko, krzesło, ławka, tron, piec, kocioł, kuźnia, kowadło, szlifierka, stół alchemiczny, piła, fajka, kapliczka, drzwi.
- **Dźwignia i kamienna płytka** poruszają bramą (`mob_target` → `zCMover`), w obu klasach i z `rewind` oraz bez.
- **Skrzynia** otwarta się otwiera, zamknięta odmawia.

Reguły, które z tego wynikają:

| Reguła | Źródło |
|---|---|
| gracz użyje obiektu z odległości najwyżej 150 od wolnego punktu `ZS_POS`, do którego nic nie zasłania drogi | kod gry 0x71DF50 |
| ten sam model ma w oryginałach prawie zawsze tę samą klasę, funkcję i wymagany przedmiot; katalog jest w `interactive.py` | pomiar 3 światów |
| wysokość obiektu ściennego wynika z punktu `ZS_POS` (postać ma środek ok. 98 nad podłogą), nie z dolnej krawędzi modelu | dźwignia |
| przy dźwigni i płytce silnik czeka na klawisz „do przodu”; krzesło i łóżko przechodzą dalej same | kod gry 0x71F396 |

## E33. Łupy i dwa błędy, przez które meble były atrapami

Generator 16 rozkłada przedmioty (`loot.py`): jedzenie na stołach, zioła, grzyby i jagody w terenie, zawartość skrzyń zależną od miejsca, zamki i wytrychy. Podstawą jest pomiar oryginałów: ok. 80% przedmiotów to rośliny, OLDWORLD ma ich ok. 8 na hektar, skrzynia ma średnio 2,9 rodzaju rzeczy, a zamek zwykle 4–6 ruchów. Model i wartość przedmiotu pochodzą ze skryptów gry użytkownika.

Wyspa z ziarna 81 w grze (`scenario_loot.py`): **podniesione 66 z 66 przedmiotów, użyte 32 z 32 otwartych obiektów, odmowa przy 8 z 8 zamkniętych skrzyń.** Dojście do mebli sprawdza osobno `wb_playtest`; tu postać zaczyna przy obiekcie.

Zanim to zadziałało, próba wykazała, że **we wszystkich wcześniejszych wyspach, także demonstracyjnej, meble nie działały**:

1. **Zero stanów.** `add_object` uzupełnia pola domyślne klasy, a zestaw zmian nie, więc obiekty miały `state_count` 0: postać siadała i od razu wstawała. Pilnuje tego nowa reguła planu `interactive_without_states`; druga, `interactive_wrong_class`, pilnuje klas i pól z katalogu.
2. **Przód z tyłu.** Przy czytaniu punktów `ZS_POS` pomijany był obrót węzła nadrzędnego. Dla 34 z 50 modeli punkt wypadał po przeciwnej stronie, więc skrzynie, krzesła i piece stały przodem do ściany. Po poprawce zgodność z silnikiem: 50 z 50.

Świat zbudowany wcześniej trzeba wygenerować ponownie. Piec wymaga surowego mięsa, dlatego leży ono na najbliższym stole.

## E34. Drzwi, sekrety i most

Generator 17 stawia prawdziwe drzwi (`doors`, udział domów, domyślnie 0,6), reguluje liczbę mebli (`furnishing`, 0–2) i dodaje sekrety (`secrets`, 0–9, domyślnie 5) trzech rodzajów:

| Rodzaj | Na czym polega |
|---|---|
| ukryta komora | ściana w krypcie zjeżdża pod posadzkę po naciśnięciu płytki w bocznej komorze; w środku najcenniejsza skrzynia |
| szczyt | skrzynia na wzniesieniu, do którego da się dojść |
| schowek | przedmioty w terenie, w miejscu niewidocznym z drogi |

Drogi do sekretów liczy wyszukiwanie po terenie: bez wody, budynków, płotów i zboczy ponad 33°.

**W grze** (`scenario_secrets.py`): ziarno 82 z 5 sekretami 16 z 16 sprawdzeń, ziarno 83 z 7 sekretami 20 z 20. Na ziarnie 82: Ukryta ściana zamyka przejście, płytka ją opuszcza, postać wchodzi i otwiera skrzynię. Na szczyt i do 3 z 3 schowków dochodzi pieszo i zbiera całą zawartość schowków. `wb_playtest`: 20 z 20 tras, a drzwi postać otwiera sama. Skrzynia na szczycie jest zamknięta i odmawia; otwieranie zamków opisuje E35.

Czego nauczyły nieudane próby:

| Objaw | Przyczyna | Zabezpieczenie |
|---|---|---|
| ściana staje w poprzek wnęki po wczytaniu | klucz movera trzyma obrót **odwrotny** do macierzy obiektu (25 z 25 obróconych moverów NEWWORLD); ten sam błąd miało przenoszenie fragmentów światów | reguła `mover_first_key` |
| mover zgłasza ostatnią klatkę, a stoi | `cd_static` blokuje go o posadzkę; w oryginałach wyłączone w 150 z 150 | reguła `mover_stuck`; `engine_mover_state` podaje teraz rzeczywiste `position` |
| ściana rusza od dotknięcia | `react_to_on_touch`; w oryginałach 2 z 150 | reguła `mover_stuck` |
| zamknięta ściana jest czarna | mover nie ma mapy światła | światło dynamiczne przed nią |
| postać zawraca przed przejściem | pochodnia na ukrytej ścianie, na wysokości głowy | na tej ścianie nic nie wisi |
| pomost 74 nad drogą | oba przyczółki mają jeden poziom, a brzegi różne | stopnie aż do gruntu |
| postać schodzi z trasy | droga w poprzek stromego zbocza | limit nachylenia w każdym kierunku |

## E35. Wytrych i zawartość skrzyni

Nowe polecenie `engine_hero_press` wciska klawisz gracza (`left`, `right`, `up`, `down`, `action`) przy obiekcie, którego postać używa. Zamek, wytrychy i okno skrzyni obsługuje niezmieniony kod gry. `engine_hero_talent` nadaje postaci umiejętność w działającej grze, tylko do prób.

**Świat próbny** (`scenario_lock.py`): 11 z 11.

- Bez wytrycha i bez umiejętności skrzynia odmawia.
- Właściwy klawisz przesuwa zamek o krok, zły cofa go do początku i może złamać wytrych: gra losuje liczbę od 1 do 100, a wytrych pęka, gdy przekroczy ona zręczność.
- Kombinacja zapisana przez generator (`L` lewo, `R` prawo) otwiera zamek, pokrywa się podnosi, a wszystkie 28 sztuk trafia do ekwipunku.
- Klawisz wciśnięty, zanim postać uklęknie, gra pomija.

Próbę bram z E32 powtórzono z pomiarem rzeczywistego położenia zamiast klatki ruchu: 22 z 22, wniosek bez zmian.

**Cała wyspa z ziarna 84** (`scenario_treasure.py`): postać z początkową zręcznością opróżniła **15 z 15 skrzyń**, w tym 10 zamkniętych, także na szczycie i w ukrytej komorze. Kombinacji nie znała: próbowała w lewo, a po pomyłce w prawo. Pękło 19 z 27 wytrychów, a wszystkie pochodziły z otwartych skrzyń wyspy. Generator 18 liczy ich zapas z długości wszystkich zamków; wcześniej dawał 1,5 na zamek i pomijał skrzynie sekretne. Postać zaczynała przy każdej skrzyni, bo dojście sprawdzają inne próby. Umiejętność otwierania zamków nadało jej polecenie testowe; w grze gracz musi się jej nauczyć.

**Dziury w terenie.** Reguła `bad_face` zatrzymała plan ziarna 84: granica lasu 0,1 mm od wierzchołka zostawiała trójkąty, które kompilator gubi. Granica bliższa niż 1 jednostka przechodzi teraz dokładnie przez wierzchołek. Test pilnuje, żeby nie powstały szczeliny ani nakładki i żeby pole się zgadzało. Ziarna 84–89 mają czyste plany.

## E36. Kuźnia i pracownia alchemiczna

Generator 19 stawia w osadzie kuźnię (`smithy`) i stół alchemiczny w jednym z kamiennych domów (`alchemy`). Oba są domyślnie włączone w `features`.

**Kuźnia** to szopa na słupach z paleniskiem pod kalenicą (model ma 383 wysokości), kowadłem, wiadrem, szlifierką i stołem ze stalą. Kucie prowadzi sama gra: palenisko zamienia `ITMISWORDRAW` w `ITMISWORDRAWHOT`, a kowadło ją przyjmuje i otwiera menu kucia. Stół alchemiczny z butelką `ITMI_FLASK` otwiera menu warzenia. Wiadro chce rozgrzanej klingi, więc bez niej odmawia graczowi.

**Ziarno 85 w grze** (`scenario_loot.py`): 80 z 80 przedmiotów podniesionych, wszystkie otwarte obiekty użyte, zamknięte skrzynie i wiadro odmawiają. `wb_playtest`: w trzech przejściach jednej gry 21, 15 i 21 z 21 tras; sześć porażek to drzwi, które test sam zamknął.

| Objaw | Przyczyna | Poprawka |
|---|---|---|
| kocioł, palenisko i szlifierka odmawiają | chochla, stal i klinga były za długie na dowolny obrót na stole, więc generator pomijał je bez słowa | długie rzeczy leżą wzdłuż stołu, a brak narzędzia trafia do `notes` planu |
| postać utyka przed jaskinią | waypointy co 700 ścinały zakręt drogi przez skałę | odcinek nie odchodzi od osi drogi dalej niż 110 |
| postać nie wchodzi do domów w drugim przejściu | test użył otwartych drzwi, więc je zamknął | otwarte drzwi zostają |
| postać stoi po użyciu stołu alchemicznego | menu gry czeka na wybór | `engine_hero_press` obsługuje menu, a `engine_hero_state` podaje je w polu `menu` |

## E37. Klasa wizualizacji nowych obiektów 3DS

Zgłoszenie z GO3: świat z nowymi `zCVob` i modelami `.3DS` przechodził walidację ZenBridge, a Gothic II zatrzymywał się przy ok. 52% ładowania z błędem o `zCMesh` i `zCProgMeshProto`.

**Przyczyna.** Przy wczytywaniu VOba silnik sam tworzy wizualizację z nazwy modelu (dla `.3DS` jest to `zCProgMeshProto`), a potem czyta z pliku zapisany obiekt na jej miejsce. ZenBridge do 1.0.0-rc.2 zapisywał tam `zCMesh`. Silnik pomija wtedy fragment pliku i zgłasza `Fault: skipping object-chunk, class from file does not match class from 'objectUseThis', file: zCMesh, obj: zCProgMeshProto`. Reguła w kodzie była opisana jako hipoteza, a test utrwalił jej błędną wersję.

**Pomiar oryginałów.** W NEWWORLD i OLDWORLD wszystkie 15 987 modeli `.3DS` przy zwykłych obiektach ma `zCProgMeshProto`. `zCMesh` mają tylko obiekty `zCVobLevelCompo`. Tak samo jest w trzech światach modów (Kroniki Myrtany, SAMOA, Velaya).

**Reprodukcja:** mały świat z trzema stołami z `add_object`, zapisany przez 1.0.0-rc.2.

| Uruchomienie gry | Wynik |
|---|---|
| bez dziennika | wczytuje się, błąd znika bez śladu |
| `-zlog:0,s` | wczytuje się, 3 błędy w dzienniku |
| `-zlog:5,s` | staje na oknie błędu przy pierwszym obiekcie |

Dlatego podgląd ZenBridge, który uruchamia grę bez dziennika, niczego nie pokazywał. Co więcej, sam zamykał okna błędów gry i tylko je zliczał.

**Naprawa.** Klasa wynika teraz z rozszerzenia i z klasy obiektu, przy tworzeniu, zmianie wizualizacji, duplikowaniu i imporcie. Nowa niezgodność blokuje zapis, a zastana jest ostrzeżeniem `visual_class_mismatch`; naprawia ją `repair_world`. Nowe polecenie `engine_load_check` wczytuje świat w grze z dziennikiem i zwraca błędy silnika, a `refresh_preview` podaje treść zamkniętych okien w `engine_dialogs`.

**Potwierdzenie w grze** (`scenario_visual_class.py`): 7 z 7. Świat z obiektami nowymi, zmienionymi, zduplikowanymi i skopiowanymi z innego świata wczytuje się bez błędów. Stary świat jest wykrywany, a po naprawie wczytuje się czysto.

**Zapis bez zmian.** Porównanie OLDWORLD z kopią zapisaną przez 1.0.0-rc.2, własnym czytnikiem bez ZenKit: 16 649 z 16 707 obiektów ma identyczne dane, a siatka i numery pól są te same. W 58 obiektach ta sama wartość jest zapisana inaczej (prawda jako 1 zamiast -1, szary kolor trzema liczbami zamiast jedną). Poza tym różnią się data i użytkownik w nagłówku oraz kolejność tabeli nazw pól.

## E38. Drabiny i wieża strażnicza

**Oryginały.** W OLDWORLD i NEWWORLD nie ma ani jednej drabiny, a w ADDONWORLD są dwie (`oCMobLadder`, `LADDER_9.ASC`). Gra ma jednak modele `LADDER_2`–`LADDER_10` i animacje wspinania dla ludzi. Węzły modelu `LADDER_n` wyznaczają regułę: podest leży dokładnie 100·n nad podstawą, postać chwyta drabinę 48,6 przed jej płaszczyzną i schodzi 48,6 za nią.

**Trzymany klawisz.** Próba wysyłała najpierw pojedyncze naciśnięcia. Nałożone na siebie zaczynały przejście od nowa, a robione z przerwami sprawiały, że postać osuwała się na szczeblach i spadała przy schodzeniu na podest. Silnik czyta stan klawisza w każdej klatce, więc `engine_hero_press` ma teraz `hold`: klawisz jest trzymany podany czas, tak jak u gracza.

**Świat próbny** (`scenario_ladder.py`): 15 z 15 dla podestów 200, 500 i 900. Postać chwyta drabinę z dołu, wchodzi, przechodzi po podeście, chwyta ją z góry i schodzi bez utraty życia.

**Wieża** (`tower.py`, generator 20): platforma na czterech słupach z `LADDER_5`, balustradą, dachem, skrzynią i lampą, a przy ścieżce punkt `FP_GUARD`. Stoi w osadzie; miejsca dalej od placu i wyżej mają pierwszeństwo, a w promieniu 1000 nie rosną drzewa. `wb_playtest` wchodzi po każdej drabinie świata i z niej schodzi.

| Ziarno | Wynik w grze |
|---|---|
| 90 | 21 z 21 tras, wejście udane, zejście nie: rozkaz użycia prowadził postać łukiem 1,5 m aż do balustrady |
| 92, po poprawce próby | 22 z 22 tras, wejście i zejście udane, cały scenariusz 18 z 18 |

Plany ziaren 11, 84, 85, 90, 91 i 92 są bez problemów. Nie sprawdzono, czy NPC z rutyną sam wejdzie po drabinie, więc góra wieży nie ma waypointu.

## E39. Zamek z bramą na dźwignię

Generator 21 stawia zamek (`castle.py`, opcja `castle`): mur 30 × 30 m z chodnikiem, blankami i basztami, budynek bramny, schody na mur, dziedziniec ze studnią i wiatą oraz dwupiętrowy donżon z piwnicą. Komnaty mają osobne zestawy: sala, kuchnia, koszary, komnata pana. Gdy brakuje miejsca albo drogi, zamek nie powstaje, a raport planu mówi dlaczego.

**Wzór z oryginałów.** W OLDWORLD i NEWWORLD dźwignia `LEVER_1_OC.MDS` wskazuje przez `mob_target` kratę `OC_LOB_GATE_*`, która jedzie ok. 210–250 w górę z prędkością 0,05–0,1 i dźwiękami `GATE_*`. Zamek używa kraty `OC_LOB_GATE_SMALL3` z podnoszeniem o 372 i dwóch dźwigni, na zewnątrz i na dziedzińcu. Silnik zatrzymuje ruchomy element na kolizji ze światem (E34), więc nad przejściem jest prawdziwa szczelina.

`wb_playtest` otwiera teraz bramę dźwignią, tak jak gracz, a otwartej nie rusza.

| Ziarno | Wynik w grze |
|---|---|
| 92, pierwsza wersja | brama otwarta, 6 z 7 tras zamku; z chodnika o wolnej szerokości 120 postać spadła przy zakręcie |
| 85, chodnik 200 i gęstsze punkty | 29 z 29 tras całej wyspy, brama i drabina działają, `engine_load_check`: `passed` bez błędów |
| 91, pełny scenariusz | 18 z 18, 29 z 29 tras |

Test planu wykrył też obozowisko postawione w baszcie (ziarno 5): kwadratowy zamek był opisany jednym kołem, które nie obejmuje rogów. Na ziarnach 84 i 91 środek piwnicy wypadał w kieszeni zamkniętej beczkami, bez przejścia od schodów; generator wybiera teraz tylko miejsca osiągalne od drzwi i schodów, także w domach. Ziarno 104 zgłosiło zasypane drzwi domu: stał w pasie, w którym teren schodzi do poziomu zamku. Generator 22 trzyma domy poza całym wyrównywanym obszarem. Czyste plany mają ziarna 11, 13, 21, 84, 90, 91 i 101–106 (104 po poprawce) oraz 107 i 108.

## E40. Kopalnia

**Pomiar.** Dobrym wzorem jest kopalnia złota w Jarkendarze: 30 bloków rudy, mediana szerokości chodnika 4,6 m i wysokości 2,35 m, odstęp między blokami zwykle 2–4 m, pochodnia przy co drugim bloku, a wokół stemple, beczki, skrzynie i stoły. OLDWORLD ma 15 bloków `ORE_GROUND`, głównie w wysokich jaskiniach.

Generator 23 drąży kopalnię (`mine.py`, opcja `mine`) tym samym kodem co jaskinię: sztolnia w stoku, dwa boczne chodniki i trzy przodki, razem 12 bloków rudy. Blok działa tylko z kilofem `ITMW_2H_AXE_L_01`, więc kilof i bryłki rudy leżą przy każdym przodku. Bez stoku albo drogi kopalnia nie powstaje, a raport planu to mówi.

| Ziarno | Wynik w grze |
|---|---|
| 91 | 30 z 30 tras, w tym trzy przodki; `engine_load_check`: `passed` bez błędów |
| 92 | podniesione 103 z 103 przedmiotów, ruda użyta 12 z 12 razy, 32 z 32 tras |
| 101, pierwsza próba | trasy do kopalni zablokowane: skrzynia dostawiona przed wejściem stała na drodze |
| 101, po poprawce | 97 z 97 przedmiotów, 80 z 80 otwartych obiektów za pierwszym razem, 32 z 32 tras; `engine_load_check`: `passed` bez błędów |
Bez kilofa w ekwipunku ruda odmówiła.

**Błędy próby, nie świata.** `scenario_loot.py` oblewał najpierw drabinę, dźwignie i łóżka. Menu snu otwiera się z opóźnieniem i blokowało następny obiekt, a postać wstająca z łóżka gubiła rozkaz. Próba zamyka teraz menu i powtarza nieudane użycie najwyżej raz; powtórki są w wyniku. Kowadło odmawiało, bo gra oddaje rozgrzaną stal dopiero, gdy postać cofnie się od paleniska (stan 1 → 0); próba odchodziła za wcześnie.

**Zamek bliżej niż 82 m wypierał osadę.** Na ziarnie 91 przez szeroki pas bez zabudowy zniknęła kuźnia. Zamek wybiera teraz dalsze miejsca. Plany dziesięciu ziaren (5, 11, 84, 85, 91, 92, 101–104) są bez problemów, a każde ma kopalnię, kuźnię i wieżę. Osada nad brzegiem nie mieściła wszystkich domów przy placu (ziarna 5, 11, 85 i 102); gdy brakuje miejsca, rośnie teraz wzdłuż dróg, i ziarna 5, 11 oraz 85 mają komplet.

## Czego nie sprawdzono

- NPC z rutyną, walki, dialogów;
- podglądu pędzli w silniku;
- oceny wyglądu po zmianach E14–E15 przez człowieka (pierwsza ocena właściciela dotyczyła wcześniejszej wersji).
