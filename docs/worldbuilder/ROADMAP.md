# WorldBuilder: roadmapa 1.5

[English version](ROADMAP.en.md) · [Wykonalność](FEASIBILITY.md) · [Architektura](ARCHITECTURE.md) · [Eksperymenty](EXPERIMENTS.md)

Kolejność wynika z zależności i ryzyka, a nie z atrakcyjności funkcji. Nie ma tu dat: etap kończy się po spełnieniu kryteriów. Numery funkcji (F1–F15) odpowiadają [zgłoszeniu i zakresowi 1.5](FEASIBILITY.md).

## Etapy

| Etap | Wynik | Funkcje | Wymaga |
|---|---|---|---|
| **0. Badania** | wykonalność, architektura, eksperymenty | wszystkie | – |
| **1. Fundament** | specyfikacja → plan → `wb_apply` jako jedna rewizja, własność elementów, plik `.zbwb`, walidacja planu, reguły silnika z testami | podstawa F1–F14 | 0 |
| **2. Teren i podziemia** | wyspy, góry, rzeki z mostami, jeziora, drogi, przejścia materiałów, jaskinie, krypty | F1, część F3 | 1 |
| **3. Budynki i nawigacja** | domy różnych typów, wyposażenie, osady, porty, WayNet, freepointy | F3, F5, F6 | 1, 2 |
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

## Priorytety i kryteria akceptacji

Priorytet: **P1** potrzebne do wyspy akceptacyjnej, **P2** pełny zakres 1.5, **P3** wartościowe, ale ostatnie. „W grze” oznacza dowód w Gothic II NK na kopii testowej. O ile nie napisano inaczej, kryterium obowiązuje dla 10 kolejnych ziaren, a nie dla jednego wybranego.

| F | Prio | Zależy od | Kryteria akceptacji |
|---|---|---|---|
| **1. Teren** | P1 | etap 1 | 0 otwartych krawędzi poza brzegiem; droga ma ≤ 18° na 95% długości; ≥ 90% lądu bez krawędzi „trawa–skała” bez materiału przejściowego; rzeka kończy się w morzu albo jeziorze; ten sam wynik bajt w bajt przy tym samym ziarnie; kompilacja w grze |
| **2. Rozmieszczanie** | P1 | F1, biblioteka | 0 obiektów na drodze, w wodzie i w budynku; odstępy i nachylenia w przedziale p5–p95 z biblioteki; 0 pni wiszących nad gruntem; 3000 obiektów jako jedna rewizja |
| **3. Budynki i podziemia** | P1 | F1 | 100% zaplanowanych sektorów powstaje w kompilatorze; każde pomieszczenie osiągalne postacią w grze; co najmniej: dom, karczma, magazyn, wieża, mur z bramą, port, jaskinia, kopalnia, krypta |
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
| **Biblioteka** | P1 | – | indeks z 6 światów w ≤ 10 min na słabym komputerze; brak geometrii w wyniku (test); praca bez indeksu na wartościach domyślnych |

## Akceptacja 1.5

Stan 2026-12-29: druga próba ukończona, część techniczna spełniona ([E27](EXPERIMENTS.md)). Wygląd nie dorównuje jeszcze oryginałowi; od 2026-12-29 ocenia go zespół testujący (zrzuty obok oryginalnych lokacji i niezależni agenci), a nie właściciel.

Niezależny agent dostaje gotowy pakiet, dokumentację i jednozdaniowe zadanie. Warunki:

1. Powstaje nowa wyspa z portem, osadą, drogami, wnętrzami, lasem i podziemiami, bez ręcznego modelowania i bez kodu pisanego przez agenta poza poleceniami API.
2. Walidacja poziomów 1–3 bez błędów, ≥ 98% tras przechodnich w grze.
3. Świat działa w **zwykłej** instalacji Gothic II NK bez wtyczki ZenBridge: wczytanie, przejście głównej trasy, zapis i wczytanie gry.
4. Człowiek ocenia wygląd obok oryginalnych lokacji. Poprawna kompilacja nie zastępuje tej oceny.

## Świat demonstracyjny

[WorldBuilder Demo Island](DEMO_ISLAND.md) (ziarno 11) rozwija się razem z generatorem: po każdym etapie powstaje nowa wersja z tego samego ziarna, bez ręcznych poprawek. Przed premierą 1.5 musi spełnić warunki akceptacji powyżej, a właściciel ocenia ją spacerem. Potem wychodzi jako opcjonalny, samodzielny mod. Morze tylko poza lądem jest gotowe w generatorze 9 (E24). Najbliższe zadania z oceny demo-1: dziury w świecie, bogatsza architektura i otoczenie.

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
