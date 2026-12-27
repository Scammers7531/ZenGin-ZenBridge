# ZenGin ZenBridge — misja i kierunek projektu

[English version](PROJECT.en.md)

## Rola dokumentu

To dokument kierunkowy dla agentów AI i ludzi rozwijających ZenBridge. Każdy agent musi go przeczytać przed rozpoczęciem lub wznowieniem pracy (zob. [AGENTS.md](AGENTS.md)). Opisuje cel, granice i kryteria dojrzałości. **Nie jest harmonogramem wersji** — plan kierunkowy wymaga zatwierdzenia przez właściciela. W razie rozbieżności z innymi dokumentami pierwszeństwo mają decyzje właściciela zapisane w [docs/DECISIONS.md](docs/DECISIONS.md), a następnie ten dokument.

## Misja

ZenBridge jest **niezależnym, publicznym edytorem światów Gothica, zaprojektowanym przede wszystkim z myślą o agentach AI** — odpowiednikiem klasycznego Spacera, w którym operacje wykonuje się poleceniami programowymi zamiast myszą i klawiaturą. Pierwszy cel: Gothic II: Noc Kruka. Ma graficzny podgląd świata 3D (preferencyjnie renderowany przez ZenGin) sterowany programowo i jednolity interfejs, za którym integruje istniejące narzędzia modderskie. Dla użytkownika jest jednym spójnym programem. Obowiązująca wizja (decyzja właściciela z 2026-12-11): [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md).

## Docelowe zastosowania

- Graficzny podgląd 3D: programowa kamera, zrzuty ekranu, podświetlanie, granice obiektów, WayNet i freepointy, obserwowanie zmian agenta.
- Inspekcja świata: struktura, hierarchia VObów, klasy i właściwości, WayNet, zasoby, warianty formatu.
- Wyszukiwanie i raportowanie: zapytania o obiekty, statystyki, wykrywanie błędów i niespójności.
- Kontrolowana edycja: dodawanie, usuwanie, przenoszenie i zmiana właściwości VObów, edycja WayNet i freepointów.
- Operacje masowe i powtarzalne, sterowane przez agenta, z pełnym raportem zmian.
- Porównywanie światów (diff) przed i po edycji.
- Walidacja świata pod kątem struktury i zgodności z wersją silnika.
- W przyszłości, opcjonalnie: współpraca z DevBridge przy sprawdzaniu zmian w uruchomionej grze.

## Granice projektu

- ZenBridge jest projektem niezależnym, a nie forkiem Spacer.NET, ZenKit ani innego edytora; nie jest też rozszerzeniem DevBridge.
- Nie jest wyłącznie parserem ZEN ani wyłącznie narzędziem konsolowym do analizy światów.
- Nie jest narzędziem do diagnostyki działającej gry — to zadanie DevBridge.
- Nie dystrybuuje plików gry, światów, modyfikacji ani zasobów chronionych prawem autorskim.
- Nie wymaga konkretnego dostawcy AI, modelu, konta, klucza API ani komputera autora.
- Podgląd 3D jest wymaganiem fundamentalnym; odtworzenie całego klasycznego interfejsu Spacera nie jest wymagane, a ręczna obsługa jest funkcją dodatkową. *(Zastępuje wcześniejsze „Klasyczny interfejs graficzny nie jest wczesnym priorytetem” — decyzja z 2026-12-11.)*
- Nie edytuje domyślnie oryginalnych instalacji ani światów użytkownika (zob. [bezpieczeństwo](docs/SAFETY.md)).

## Założenia technologiczne

Stan na 2026-12-11. **Preferowany kierunek: architektura hybrydowa** (decyzja właściciela). Szczegóły architektury, język, system budowania i licencja nie były wtedy wybrane. Licencja to obecnie MIT ([LICENSE](LICENSE)).

- Platforma docelowa użytkownika: Windows; pierwszy cel gry: Gothic II: Noc Kruka 2.6 z G2MDK 2.6/2.6a.
- Hybryda: własny program główny i jednolity interfejs poleceń; backend offline (zweryfikowany ZenKit); backend natywny (ZenGin + Union); zaadaptowane mechanizmy Spacer.NET; podgląd 3D renderowany przez silnik Gothica; warstwa bezpieczeństwa. Agent nie wybiera backendów. Podział odpowiedzialności i sposób uruchamiania środowiska natywnego — do ustalenia w badaniach. Zob. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- Dostępny i zweryfikowany jest współdzielony toolchain Windows x86/x64 (MSVC, Windows SDK, CMake, Ninja) — zob. [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md). Jego dostępność nie przesądza o wyborze C++.
- Interfejs dla agentów powinien być lokalny, deterministyczny, opisany schematem i niezależny od dostawcy AI.
- Integracja istniejących rozwiązań (SpacerNET_Union, SpacerNET_Interface, ZenKit, Phoenix Studio, Union API, Gothic API, ZenGin, doświadczenia DevBridge) jest podstawowym celem pierwszej głównej wersji — po audycie technicznym i licencyjnym, z zachowaniem pochodzenia. Nie implementujemy od podstaw tego, co już istnieje.

## Podział odpowiedzialności: agent AI a ZenBridge

| Agent AI | ZenBridge |
|---|---|
| Rozumie zadanie użytkownika, planuje zmiany, wybiera operacje. | Udostępnia jawne, udokumentowane operacje odczytu i zapisu. |
| Decyduje, czy wynik spełnia cel projektowy lub fabularny. | Gwarantuje poprawność techniczną: walidację, spójność formatu, kopie zapasowe. |
| Interpretuje raporty i proponuje poprawki. | Zwraca strukturalne raporty: co zmieniono, co pominięto, co jest niepoprawne. |
| Uzyskuje zgodę użytkownika na zmiany. | Domyślnie pracuje bez zapisu; zapis wymaga jawnego celu i trybu. |
| Nie modyfikuje plików świata z pominięciem ZenBridge. | Nie podejmuje decyzji projektowych za agenta ani użytkownika. |

## Relacja z DevBridge

- **DevBridge** — diagnostyka i testowanie działającej gry (plugin Union, protokół plików JSON).
- **ZenBridge** — analiza i edycja światów gry.

Oba projekty mogą się w przyszłości uzupełniać (np. ZenBridge zmienia świat, DevBridge sprawdza go w grze), ale **żaden nie może być bezwzględnie zależny od drugiego**. ZenBridge nie kopiuje kodu DevBridge i nie modyfikuje jego repozytorium ani testbedu. Współdzielone są wyłącznie systemowe narzędzia programistyczne. Wnioski z DevBridge opisuje [docs/DEVBRIDGE_REFERENCE.md](docs/DEVBRIDGE_REFERENCE.md).

## Aktualny stan projektu

**Etap: wersja [1.0.0-rc.1](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1) (kandydat do wydania, nie stabilne 1.0).** ZenBridge jest działającym programem do edycji światów Gothic II Noc Kruka dla agentów AI. Przed stabilnym 1.0 został praktyczny test na kopii moda GO3 i decyzja właściciela. Jak zacząć: [README.md](README.md). Stan szczegółowy: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md), ograniczenia: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md), zgodność ze Spacerem II: [docs/SPACER_PARITY_MATRIX.md](docs/SPACER_PARITY_MATRIX.md).

## Potencjalny katalog przyszłych funkcjonalności

Katalog opisuje zakres docelowy. Co z niego działa dzisiaj, podaje [macierz zgodności](docs/SPACER_PARITY_MATRIX.md). Szczegóły: [docs/FEATURES.md](docs/FEATURES.md).

1. Odczyt: otwieranie ZEN (ASCII/binarny/binsafe), rozpoznanie wariantu i wersji, eksport struktury do JSON.
2. Zapytania: wyszukiwanie VObów po klasie, nazwie, pozycji, właściwości; statystyki świata.
3. Walidacja: referencje, nazwy, WayNet, granice wartości, zgodność z wersją silnika.
4. Edycja VObów: dodawanie, usuwanie, kopiowanie, transformacje, właściwości, hierarchia.
5. WayNet i freepointy: tworzenie, łączenie, zmiana nazw, wykrywanie problemów nawigacyjnych.
6. Klasy specjalne: triggery, movery, światła, dźwięki, strefy, przedmioty, pojemniki, drzwi.
7. Bezpieczny zapis: kopia zapasowa, zapis do osobnego pliku, weryfikacja, diff, wycofanie.
8. Operacje masowe i transakcyjne, import i eksport fragmentów, scalanie światów.
9. Opisy możliwości i schematy dla agentów, raporty operacji.
10. Podgląd 3D: renderowanie przez ZenGin, kamera, zrzuty ekranu, podświetlanie, granice, WayNet, podgląd zasobów, historia operacji i stan edytora — wszystko programowo.
11. Dane przestrzenne dla agentów: geometria, odległości, kolizje, powierzchnia pod obiektem; kompilacja świata i światła.
12. Opcjonalna integracja z DevBridge.

## Wstępny kierunek rozwoju

**Obowiązujący cel i etapy: [GOAL.md](GOAL.md)** (decyzja właściciela z 2026-12-13: ukończenie ZenBridge 1.0; etapy 1–5). Poniższy plan kierunkowy z 2026-12-11 jest historią decyzji i pozostaje jako uzupełnienie; w razie sprzeczności obowiązuje GOAL.md. Techniczna kolejka zadań: [docs/ROADMAP.md](docs/ROADMAP.md).

1. **Badania** formatów i istniejących narzędzi (ZenKit, Phoenix Studio, SpacerNET_Union/Interface, AST World Editor, Gothic/Union API), licencji i zależności oraz renderowania i programowej kamery w ZenGin.
2. **Decyzja właściciela** o szczegółach hybrydy: podział komponentów, uruchamianie środowiska natywnego, język, system budowania, licencja.
3. **Fundament**: program główny, jednolity interfejs, backend offline (odczyt, zapytania, walidacja, diff) i natywny (wczytanie świata, podgląd 3D, kamera, zrzuty ekranu). To wewnętrzne wersje rozwojowe — sam odczyt i analiza ZEN nie realizują celu projektu.
4. **Bezpieczna edycja** z kopiami zapasowymi, zapisem do osobnego pliku, weryfikacją i podglądem zmian.
5. **Pełny zakres 1.0**: pełnoprawny edytor świata dla agentów AI; potem autorskie funkcje i opcjonalna współpraca z DevBridge.

## Kryteria dojrzałości

| Poziom | Kryterium |
|---|---|
| 0 — przygotowanie | Środowisko, dokumentacja, kopia testowa, światy testowe, materiały referencyjne, audyt ZenKit. **Ukończony.** |
| 1 — analiza | Odczyt rzeczywistych światów G2 NK bez zapisu; wyniki porównane z niezależnym narzędziem; testy automatyczne na kopiach. |
| 2 — walidacja | Wykrywanie błędów struktury i zgodności; diff dwóch światów; udokumentowany interfejs dla agentów. |
| 3 — edycja | Zapis do osobnego pliku z kopią zapasową; zapis→odczyt zachowuje niezmienione dane; świat otwiera się w Spacerze i w grze na kopii testowej. |
| 4 — wydanie 1.0 | Pełnoprawny edytor dla agentów AI z podglądem 3D i programową kamerą; scenariusz referencyjny z [docs/AI_USAGE.md](docs/AI_USAGE.md) wykonany bez ręcznej obsługi; powtarzalny build, instalacja bez kompilatora, dokumentacja PL/EN, licencja wybrana, testy zgodności. |

Poziomy 1–3 opisują wewnętrzne etapy rozwojowe, a nie zakres pierwszej głównej wersji. Kryteria poziomu 4 są uszczegółowione w [GOAL.md](GOAL.md) (sekcja 4): równoważność funkcjonalna z oryginalnym Spacerem II dla Gothic II Noc Kruka, bezpieczeństwo zapisu, dokumentacja, przenośność.

Ukończenie pojedynczego poziomu lub etapu nie kończy pracy: zgodnie z GOAL.md agent przechodzi do kolejnych etapów, aż do spełnienia kryteriów wydania 1.0.

Poziom uznaje się za osiągnięty tylko na podstawie udokumentowanych testów na rzeczywistych plikach. Udany build nie jest dowodem działania.

## Zasady ciągłości projektu

- Wyniki badań i decyzje zapisuj w repozytorium (docs/), a nie w pamięci agenta.
- Każda sesja kończy się aktualizacją [stanu projektu](docs/PROJECT_STATUS.md) i [historii zmian](CHANGELOG.md).
- Rozróżniaj hipotezy, testy statyczne i wyniki potwierdzone na rzeczywistych danych.
