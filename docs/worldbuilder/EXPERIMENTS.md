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

## Czego nie sprawdzono

- uruchomienia świata w zwykłej grze bez wtyczki, zapisu i wczytania gry;
- NPC z rutyną, walki, dialogów, użycia mebli;
- podglądu pędzli w silniku i czasu klatki;
- oceny wyglądu przez człowieka.
