# WorldBuilder: roadmapa 1.5

[English version](ROADMAP.en.md) · [Wykonalność](FEASIBILITY.md) · [Architektura](ARCHITECTURE.md) · [Eksperymenty](EXPERIMENTS.md)

Kolejność wynika z zależności i ryzyka, a nie z atrakcyjności funkcji. Nie ma tu dat: etap kończy się po spełnieniu kryteriów. Numery funkcji (F1–F15) odpowiadają [zgłoszeniu i zakresowi 1.5](FEASIBILITY.md); F16–F20 dodano 2026-12-30.

## Etapy

| Etap | Wynik | Funkcje | Wymaga |
|---|---|---|---|
| **0. Badania** | wykonalność, architektura, eksperymenty | wszystkie | – |
| **1. Fundament** | specyfikacja → plan → `wb_apply` jako jedna rewizja, własność elementów, plik `.zbwb`, walidacja planu, reguły silnika z testami | podstawa F1–F14 | 0 |
| **2. Teren i podziemia** | wyspy, góry, rzeki z mostami, jeziora, drogi, przejścia materiałów, jaskinie, krypty | F1, część F3 | 1 |
| **3. Budynki i nawigacja** | domy różnych typów, wyposażenie, osady, porty, WayNet, freepointy | F3, F5, F6 | 1, 2 |
| **3a. Życie świata** | drzwi, zamki, mechanizmy, przedmioty, łupy, sekrety, dźwięk i muzyka; sterowane przez agenta | F16–F20, reszta F5 i F6 | 1, 3 |
| **4. Modele i przyroda** | generator obiektów do MRM, rozmieszczanie z biblioteki reguł | F2, F4 | 1 |
| **5. Praca na istniejących światach** | otwory, dobudówki, piwnice, przenoszenie fragmentów, warianty, diagnostyka | F7, F8, F9, F10 | 1, 3 |
| **6. Narzędzia autora** | pędzle, porównywanie i selektywne przywracanie, budżet i optymalizacja | F11, F12, F13 | 1, 5 |
| **7. Projektowanie i test** | cele rozgrywki, adapter DevBridge, pętla poprawek | F14, F15 | 3, opcjonalnie DevBridge |
| **8. Akceptacja 1.5** | wyspa od zera przez niezależnego agenta, ocena człowieka | wszystkie | 2–7 |

Etapy 2, 4 i część 5 można prowadzić równolegle po zakończeniu etapu 1. Etap 1 jest wąskim gardłem i nie warto go skracać: bez własności elementów przebudowa, warianty i historia musiałyby powstać dwa razy.

### Etap 1 — zadania w kolejności

1. Pakiet `worldbuilder` z typami planu i specyfikacji oraz testami determinizmu.
2. Rewizja złożona: siatka, obiekty i WayNet jako jeden `undo`; odtworzenie po awarii.
3. Przeniesienie `cells`, `mesh`, `noise`, `terrain`, `nav` z `research/` po przeglądzie kodu.
4. `wb_types`, `wb_layout`, `wb_plan`, `wb_apply`, `wb_check` w API, CLI i panelu.
5. Zapis i odczyt `.zbwb`, wykrywanie ręcznych zmian.
6. Moduł reguł silnika (tabela z [architektury](ARCHITECTURE.md), rozdz. 9), każda z testem.
7. Blokada `work_dir` przed drugim procesem.
8. `library_build` i `library_query`.

**Stan:** punkty 1–3 i 8 gotowe. Punkt 4 bez osobnego `wb_layout`. W punkcie 5 plik powstaje, jest czytany przy otwarciu i przechodzi do kolejnych zapisów, ale program tylko zaznacza, że świat zmieniono, nie wskazuje co. Punkt 7 gotowy: drugi program z tym samym katalogiem danych kończy się błędem `work_dir_in_use`. Punkt 6 gotowy dla reguł widocznych w planie (`rules.py`). Własność elementów przed nami. Z etapów 2 i 3 gotowe są przejścia materiałów, profil brzegu, drogi z mostami, trzy typy domów i ruina.

## Grywalny świat: wymagania właściciela z 2026-12-30

Celem 1.5 nie jest sam teren i architektura, lecz kompletny świat: gracz chodzi, otwiera skrzynie, zbiera przedmioty, odkrywa sekrety i używa wyposażenia. Agent może zlecić to generatorowi albo ustawić każdy element sam. Wszystko ma działać na mechanizmach ZenGin i zasobach gry, w zwykłym Gothic II bez ZenBridge.

**Pomiar odległości od celu** (liczby obiektów w plikach ZEN, wyspa z ziarna 76, generator 15):

| | Wyspa WorldBuildera | OLDWORLD | NEWWORLD | ADDONWORLD |
|---|---|---|---|---|
| przedmioty do podniesienia (`oCItem`) | **0** | 940 | 2331 | 1751 |
| skrzynie / zamknięte | 13 / **0** | 65 / 45 | 159 / 109 | 70 / 45 |
| rodzajów rzeczy w niepustej skrzyni, średnio | 1 (zawsze 12 złota) | 2,9 | 2,9 | 2,9 |
| dźwignie i koła | **0** | 6 | 22 | 13 |
| ruchome elementy (`zCMover`) | **0** | 9 | 56 | 85 |
| triggery wszystkich rodzajów | **0** | 4 | 62 | 85 |
| dźwięki | 22 | 273 | 540 | 424 |
| strefy muzyki | **0** | 6 | 37 | 19 |
| freepointy | 42 | 1175 | 2256 | 955 |

Wyspa jest dużo mniejsza niż te światy, więc celem nie są te same liczby, ale zera pokazują prawdziwe braki.

| Wymaganie | Stan | Co jest, a czego brakuje |
|---|---|---|
| Teren, roślinność, woda, drogi, jaskinie, różne obszary | w większości gotowe | w grze: wyspa, góry, rzeka z mostami, drogi, las, jaskinia; brak jezior i wodospadów (F1) |
| Wyposażone budynki, zamki, kopalnie, krypty, ruiny | częściowo | są domy trzech typów, ruina, krypta, wieża strażnicza, zamek ([E39](EXPERIMENTS.md)) i kopalnia ([E40](EXPERIMENTS.md)); brak karczmy i magazynu (F3) |
| WayNet i freepointy codziennych czynności | częściowo | spójny WayNet; freepointy chodzenia, rozmów, stania i zbierania; brak spania, siedzenia, pracy, straży (F6) |
| Łóżka, krzesła, ławki, stoły, paleniska, kowadła | w większości gotowe | meble w domach działają w grze (32 z 32, [E33](EXPERIMENTS.md)); kuźnia, kowadło, kocioł i stół alchemiczny działają na wyspie z ziarna 85 ([E36](EXPERIMENTS.md), F5, F16) |
| Drzwi, bramy, drabiny, dźwignie, mechanizmy | częściowo | drzwi w domach i ukryta ściana z płytką działają na wyspie ([E34](EXPERIMENTS.md)); drabina prowadzi na wieżę strażniczą ([E38](EXPERIMENTS.md)); dźwignia podnosi kratę w bramie zamku ([E39](EXPERIMENTS.md), F16) |
| Skrzynie z zawartością i zabezpieczeniami | gotowe | zawartość zależna od miejsca, zamki, wytrychy; na wyspie z ziarna 84 postać otworzyła i opróżniła 15 z 15 skrzyń znalezionymi wytrychami ([E35](EXPERIMENTS.md), F17) |
| Przedmioty do podniesienia | gotowe w pierwszej wersji | w grze podniesione 66 z 66; broń i mikstury tylko w skrzyniach (F17) |
| Skarby, sekretne pomieszczenia, nagrody za eksplorację | gotowe w pierwszej wersji | ukryta komora, szczyt i schowki; zdobyte w grze ([E34](EXPERIMENTS.md), F18) |
| Rozmieszczenie wynikające z przeznaczenia miejsca | częściowo | pokoje mają zestawy mebli; przedmiotów i warsztatów to nie obejmuje (F5, F17) |
| Światło, kolizje, portale, kompilacja | gotowe technicznie | sprawdzane w każdej próbie; wygląd światła wciąż poprawiany |
| Dźwięk | częściowo | dźwięki otoczenia są, stref muzyki brak (F19) |
| Triggery i kamery | zaplanowane | polecenia istnieją w 1.0, generator ich nie używa (F6, F16) |
| Zagęszczenie, wartość łupów i sekrety ustawiane przez agenta | częściowo | parametry `items`, `loot_value`, `locked_chests`, `secrets`, `furnishing`, `doors`; dokładnego ustawiania według znaczenia jeszcze nie (F20) |
| Precyzyjne ustawianie przez agenta | częściowo | pojedyncze polecenia edycji są; brak ustawiania według znaczenia, np. „miecz na stole w kuźni” (F20) |
| Działanie w zwykłym Gothic II | potwierdzone dla obecnej wyspy | trzeba powtórzyć po dodaniu mechanizmów i łupów |

**Warstwa skryptów.** NPC, dialogi, zadania i rutyny Daedalus są poza generatorem. WorldBuilder przygotowuje dla nich miejsce: nazwane waypointy i freepointy, puste punkty pojawiania się postaci, opis lokacji w pliku `.zbwb`. Przedmioty i mechanizmy korzystają z instancji i funkcji, które są już w skryptach gry. Nowy, unikalny klucz albo przedmiot fabularny wymaga skryptu, więc należy do tej warstwy; sekrety z F18 muszą działać bez niego.

## Priorytety i kryteria akceptacji

Priorytet: **P1** potrzebne do wyspy akceptacyjnej, **P2** pełny zakres 1.5, **P3** wartościowe, ale ostatnie. „W grze” oznacza dowód w Gothic II NK na kopii testowej. O ile nie napisano inaczej, kryterium obowiązuje dla 10 kolejnych ziaren, a nie dla jednego wybranego.

| F | Prio | Zależy od | Kryteria akceptacji |
|---|---|---|---|
| **1. Teren** | P1 | etap 1 | 0 otwartych krawędzi poza brzegiem; droga ma ≤ 18° na 95% długości; ≥ 90% lądu bez krawędzi „trawa–skała” bez materiału przejściowego; rzeka kończy się w morzu albo jeziorze; ten sam wynik bajt w bajt przy tym samym ziarnie; kompilacja w grze |
| **2. Rozmieszczanie** | P1 | F1, biblioteka | 0 obiektów na drodze, w wodzie i w budynku; odstępy i nachylenia w przedziale p5–p95 z biblioteki; 0 pni wiszących nad gruntem; 3000 obiektów jako jedna rewizja |
| **3. Budynki i podziemia** | P1 | F1 | 100% zaplanowanych sektorów powstaje w kompilatorze; każde pomieszczenie osiągalne postacią w grze; co najmniej: dom, karczma, magazyn, wieża, mur z bramą, zamek, port, jaskinia, kopalnia, krypta |
| **4. Modele** | P2 | – | 10 typów obiektów jako MRM widocznych w grze, z kolizją i bez pliku źródłowego; UV bez rozciągnięć > 2×; MRM w paczce z `mod_build` |
| **5. Wyposażenie** | P1 | F3, węzły `ZS_POS` w API | 100% obiektów interaktywnych z wolnym miejscem użycia; użycie potwierdzone w grze dla łóżka, skrzyni, ławki, pieca i drzwi; żaden mebel nie rozcina przejścia |
| **6. WayNet i logika** | P1 | F3, F5 | jeden spójny graf; ≥ 98% krawędzi przechodnich w grze; NPC z rutyną dociera do łóżka i pracy; naprawa usuwa wszystkie zgłoszenia o wadze błędu na kopii z celowymi uszkodzeniami; trigger i kamera z planu działają w grze |
| **7. Przebudowa** | P2 | etap 1 | okno, drzwi, piętro i piwnica dodane w 5 budynkach z każdego świata NK; pozostałe sektory bez zmian; `undo` przywraca stan |
| **8. Przenoszenie** | P2 | F7 | fragment z NPC, skrzynią, triggerem i moverem działa w nowym świecie; lista brakujących zależności jest kompletna; brak szpar na zszyciu |
| **9. Warianty** | P2 | etap 1, F2 | 4 stany z jednego ziarna; powrót do stanu pierwotnego daje identyczny plan; ruina i zima przechodnie w grze |
| **10. Diagnostyka** | P2 | F6 | zestaw 30 celowo zepsutych światów: ≥ 95% wykrytych, 0 fałszywych alarmów o wadze błędu w światach NK; naprawa nie psuje innych miejsc |
| **11. Optymalizacja** | P2 | F1, F3 | raport budżetu na region; scalanie i ukrywanie bez zmiany obrazu > 1% pikseli; pomiar czasu klatki przed i po (wymaga pomiaru w grze) |
| **12. Pędzle** | P2 | etap 1, polecenie wtyczki | podgląd pociągnięcia ≤ 100 ms; jedno `undo` na pociągnięcie; utrwalenie jedną kompilacją |
| **13. Historia** | P2 | własność elementów | różnica dwóch wersji świata po węzłach i kaflach; przywrócenie jednego fragmentu nie rusza reszty; działa też dla obiektów i WayNet |
| **14. Projektowanie** | P3 | F3, F6 | układ spełnia zadane cele (czas dojścia, liczba dróg do celu, miejsca zasadzki, punkty widokowe) mierzone w planie i potwierdzone przejściem w grze |
| **15. DevBridge** | P2 | F6 | ten sam zestaw tras wykonany przez oba wykonawcze; raport ze wskazaniem miejsca i węzła; co najmniej jedna automatyczna poprawka potwierdzona ponownym testem |
| **16. Interakcje i mechanizmy** | P1 | F3, F5 | drzwi w każdym domu, brama, drabina i dźwignia uruchamiająca ruchomy element działają w grze; użycie każdego rodzaju obiektu (łóżko, krzesło, ławka, piec, kowadło, kocioł, stół alchemiczny) potwierdzone w grze; 0 atrap: model interaktywny ma zawsze właściwą klasę |
| **17. Łupy** | P1 | F5, instancje ze skryptów gry | przedmioty leżą na podłożu lub meblu (0 wiszących i 0 w ścianie) i dają się podnieść w grze; zawartość skrzyń i półek wynika z rodzaju miejsca; udział zamkniętych skrzyń i wartość łupów w przedziale p5–p95 z biblioteki albo z ustawień agenta; zamek otwiera się podaną kombinacją; każda instancja istnieje w `GOTHIC.DAT` |
| **18. Sekrety i eksploracja** | P1 | F16, F17 | na wyspie co najmniej 5 sekretów z 3 rodzajów (ukryte pomieszczenie z mechanizmem, trudno dostępne miejsce, zakopany lub schowany skarb); każdy osiągalny w grze i niewidoczny z głównej drogi; wartość nagrody rośnie z trudnością dojścia |
| **19. Nastrój** | P2 | F1, F3 | strefy muzyki, dźwięki i ich pora dnia zgodne z rodzajem miejsca; bez ciszy dłuższej niż 60 s na trasie między lokacjami |
| **20. Sterowanie przez agenta** | P1 | F16–F18 | specyfikacja przyjmuje zagęszczenie wyposażenia, przedmiotów, wartość łupów i liczbę sekretów, a wynik mieści się w ±10% zadanych wartości; polecenie ustawiania według znaczenia (pokój, mebel, ściana); ręcznie ustawione elementy zostają po ponownym generowaniu |
| **Biblioteka** | P1 | – | indeks z 6 światów w ≤ 10 min na słabym komputerze; brak geometrii w wyniku (test); praca bez indeksu na wartościach domyślnych |

## Akceptacja 1.5

Stan 2026-12-29: druga próba ukończona, część techniczna spełniona ([E27](EXPERIMENTS.md)). Wygląd nie dorównuje jeszcze oryginałowi; od 2026-12-29 ocenia go zespół testujący (zrzuty obok oryginalnych lokacji i niezależni agenci), a nie właściciel.

Niezależny agent dostaje gotowy pakiet, dokumentację i jednozdaniowe zadanie. Warunki:

1. Powstaje nowa wyspa z portem, osadą, drogami, wnętrzami, lasem i podziemiami, bez ręcznego modelowania i bez kodu pisanego przez agenta poza poleceniami API.
2. Walidacja poziomów 1–3 bez błędów, ≥ 98% tras przechodnich w grze.
3. Świat działa w **zwykłej** instalacji Gothic II NK bez wtyczki ZenBridge: wczytanie, przejście głównej trasy, zapis i wczytanie gry.
4. Gracz może wyspę normalnie zwiedzać: otwiera skrzynie i zamki, zbiera przedmioty, przechodzi przez drzwi, uruchamia mechanizmy, używa mebli i warsztatów i znajduje co najmniej 5 sekretów (F16–F18). Każda z tych czynności jest sprawdzona w zwykłej grze.
5. Człowiek ocenia wygląd obok oryginalnych lokacji. Poprawna kompilacja nie zastępuje tej oceny.

## Świat demonstracyjny

[WorldBuilder Demo Island](DEMO_ISLAND.md) (ziarno 11) pozostaje główną wyspą demonstracyjną. Po ukończeniu roadmapy powstaje z niej jedna, ostateczna wersja ze wszystkimi możliwościami generatora, bez ręcznych poprawek; kolejnych wersji pośrednich nie przygotowujemy. Musi spełnić warunki akceptacji powyżej i [warunki wersji ostatecznej](DEMO_ISLAND.md#wersja-ostateczna). Wychodzi razem z 1.5 jako opcjonalny, samodzielny mod, a wcześniejsze wersje zostają do porównania. Morze tylko poza lądem jest gotowe w generatorze 9 (E24). Najbliższe zadania z oceny demo-1: dziury w świecie, bogatsza architektura i otoczenie.

## Szacowany czas

Szacunek z 2026-12-30, a nie termin. Podstawą jest tempo etapów 0–3 i to, że testy w grze idą po kolei na jednym komputerze, który pracuje prawie bez przerwy. Praca zaczyna się po wydaniu RC2.

| Zakres | Przed uzupełnieniem | Teraz |
|---|---|---|
| Grywalna wyspa (wszystkie P1) | ok. tygodnia | 2–3 tygodnie |
| Pełna roadmapa (P1–P3) | 2–4 tygodnie | 4–7 tygodni |

Najmniej pewne są wygląd, mechanizmy (łańcuchy trigger–mover) i sprawdzanie użycia obiektów w grze, na które nie ma jeszcze narzędzia. Najbliższa kolejność: własność elementów, F16, F17, F20, F18, a obok nich zamek i kopalnia.

## Ryzyka

| Ryzyko | Prawdopodobieństwo | Skutek | Postępowanie |
|---|---|---|---|
| Wynik poprawny, ale nudny lub „pudełkowy” | wysokie | nie przejdzie oceny człowieka | wcześnie pokazywać klatki właścicielowi; detale brył (belki, podmurówki, nieregularność) i materiały przejściowe przed kolejnymi typami budynków |
| Postać lub NPC blokuje się mimo wolnego planu | wysokie | niegrywalne wnętrza | tor pomiarowy E5 w regresji; stałe generatorów pochodzą z pomiaru, nie z założeń |
| Podgląd pędzli wymaga ingerencji w siatkę działającej gry | średnie | F12 bez podglądu na żywo | próba techniczna na początku etapu 6; wariant zapasowy: nakładka 2D |
| Kompilacja dużych światów trwa zbyt długo na iterację | wysokie | wolna praca | budowanie lokacji w małym świecie i dołączanie na końcu; `lighting=none` w iteracji |
| Własne elementy autora nadpisane przy ponownym generowaniu | średnie | utrata pracy | własność i odłączanie elementów od etapu 1 |
| Prawa do zasobów (indeks, mody, fragmenty) | średnie | problem z publikacją | tylko lokalny indeks, brak geometrii, ostrzeżenie przy przenoszeniu z cudzych światów |
| Rozrost zakresu | wysokie | brak wydania | P1 zamyka wyspę akceptacyjną; P2 i P3 nie blokują etapu 8, jeśli właściciel tak zdecyduje |
| Jedna kopia gry i jeden słaby komputer | pewne | kolejka testów | testy planu bez gry w CI, w grze tylko to, czego nie da się sprawdzić inaczej |

## Poza zakresem 1.5

- Trenowanie własnego modelu językowego i obowiązkowe usługi płatne.
- Generowanie skryptów fabularnych Daedalus poza tym, czego wymaga działanie obiektów.
- Zewnętrzne wtyczki generatorów z cudzym kodem.
- Gothic I.
