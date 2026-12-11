# ZenGin ZenBridge — misja i kierunek projektu

[English version](PROJECT.en.md)

## Rola dokumentu

To dokument kierunkowy dla agentów AI i ludzi rozwijających ZenBridge. Każdy agent musi go przeczytać przed rozpoczęciem lub wznowieniem pracy (zob. [AGENTS.md](AGENTS.md)). Opisuje cel, granice i kryteria dojrzałości. **Nie jest harmonogramem wersji** — plan kierunkowy wymaga zatwierdzenia przez właściciela. W razie rozbieżności z innymi dokumentami pierwszeństwo mają decyzje właściciela zapisane w [docs/DECISIONS.md](docs/DECISIONS.md), a następnie ten dokument.

## Misja

ZenBridge ma być niezależnym narzędziem, które pozwala agentom AI **analizować, edytować i weryfikować światy ZenGin**, w szczególności pliki ZEN Gothic II: Noc Kruka. Docelowo ma dawać agentom możliwości porównywalne z edytorem Spacer, ale przez przewidywalny, udokumentowany i maszynowo czytelny interfejs, dostosowany do automatyzacji zamiast do pracy myszą.

## Docelowe zastosowania

- Inspekcja świata: struktura, hierarchia VObów, klasy i właściwości, WayNet, zasoby, warianty formatu.
- Wyszukiwanie i raportowanie: zapytania o obiekty, statystyki, wykrywanie błędów i niespójności.
- Kontrolowana edycja: dodawanie, usuwanie, przenoszenie i zmiana właściwości VObów, edycja WayNet i freepointów.
- Operacje masowe i powtarzalne, sterowane przez agenta, z pełnym raportem zmian.
- Porównywanie światów (diff) przed i po edycji.
- Walidacja świata pod kątem struktury i zgodności z wersją silnika.
- W przyszłości, opcjonalnie: współpraca z DevBridge przy sprawdzaniu zmian w uruchomionej grze.

## Granice projektu

- ZenBridge jest projektem niezależnym, a nie forkiem Spacer.NET, ZenKit ani innego edytora.
- Nie jest narzędziem do diagnostyki działającej gry — to zadanie DevBridge.
- Nie dystrybuuje plików gry, światów, modyfikacji ani zasobów chronionych prawem autorskim.
- Nie wymaga konkretnego dostawcy AI, modelu, konta, klucza API ani komputera autora.
- Klasyczny interfejs graficzny nie jest wczesnym priorytetem.
- Nie edytuje domyślnie oryginalnych instalacji ani światów użytkownika (zob. [bezpieczeństwo](docs/SAFETY.md)).

## Założenia technologiczne

Stan na 2026-12-11. **Architektura, język, system budowania i licencja nie są wybrane** — wymagają audytu i decyzji właściciela.

- Platforma docelowa użytkownika: Windows; pierwszy cel gry: Gothic II: Noc Kruka 2.6 z G2MDK 2.6/2.6a.
- Rozważane warianty: narzędzie offline czytające i zapisujące formaty bezpośrednio; natywny plugin ZenGin/Union; hybryda ze stabilnym interfejsem dla agentów i jednym lub kilkoma backendami. Kryteria opisuje [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- Dostępny i zweryfikowany jest współdzielony toolchain Windows x86/x64 (MSVC, Windows SDK, CMake, Ninja) — zob. [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md). Jego dostępność nie przesądza o wyborze C++.
- Interfejs dla agentów powinien być lokalny, deterministyczny, opisany schematem i niezależny od dostawcy AI.
- Ponowne użycie istniejących rozwiązań (np. ZenKit, Spacer.NET) jest dopuszczalne tylko po audycie technicznym i licencyjnym, z zachowaniem pochodzenia.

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

**Etap: przygotowanie zakończone, implementacja nie rozpoczęta.** Szczegóły: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

- Brak kodu ZenBridge, interfejsu poleceń, parsera i zapisu ZEN.
- Działa współdzielony toolchain x86 (zweryfikowany skryptem `scripts/verify-toolchain.ps1`).
- Istnieje bajtowo zgodna kopia testowa Gothic II 2.6, a pełne światy NK i G2 są wypakowane do `sandbox/worlds/` (SHA-256, pochodzenie).
- Zgromadzono lokalne kopie projektów referencyjnych i API silnika (bez audytu kodu).

## Potencjalny katalog przyszłych funkcjonalności

Wszystkie pozycje są **planami**, nie funkcjami. Szczegóły: [docs/FEATURES.md](docs/FEATURES.md).

1. Odczyt: otwieranie ZEN (ASCII/binarny/binsafe), rozpoznanie wariantu i wersji, eksport struktury do JSON.
2. Zapytania: wyszukiwanie VObów po klasie, nazwie, pozycji, właściwości; statystyki świata.
3. Walidacja: referencje, nazwy, WayNet, granice wartości, zgodność z wersją silnika.
4. Edycja VObów: dodawanie, usuwanie, kopiowanie, transformacje, właściwości, hierarchia.
5. WayNet i freepointy: tworzenie, łączenie, zmiana nazw, wykrywanie problemów nawigacyjnych.
6. Klasy specjalne: triggery, movery, światła, dźwięki, strefy, przedmioty, pojemniki, drzwi.
7. Bezpieczny zapis: kopia zapasowa, zapis do osobnego pliku, weryfikacja, diff, wycofanie.
8. Operacje masowe i transakcyjne, import i eksport fragmentów, scalanie światów.
9. Opisy możliwości i schematy dla agentów, raporty operacji.
10. Opcjonalna integracja z DevBridge.

## Wstępny kierunek rozwoju

Plan kierunkowy do zatwierdzenia przez właściciela; kolejność może się zmienić po audycie. Techniczny backlog: [docs/ROADMAP.md](docs/ROADMAP.md).

1. **Audyt** formatów i istniejących narzędzi (ZenKit, phoenix-studio, Spacer.NET, AST World Editor, Gothic/Union API), licencji i zależności; uzyskanie światów testowych z kopii gry.
2. **Decyzja architektoniczna** właściciela: offline / plugin / hybryda, język, system budowania, licencja.
3. **Odczyt i analiza bez zapisu** — pierwszy działający, testowalny etap.
4. **Walidacja i porównywanie światów.**
5. **Bezpieczna edycja** z kopiami zapasowymi, zapisem do osobnego pliku i weryfikacją.
6. **Rozszerzona edycja** i operacje masowe; potem dystrybucja i opcjonalna współpraca z DevBridge.

## Kryteria dojrzałości

| Poziom | Kryterium |
|---|---|
| 0 — przygotowanie | Środowisko, dokumentacja, kopia testowa, światy testowe, materiały referencyjne, audyt ZenKit. **Ukończony.** |
| 1 — analiza | Odczyt rzeczywistych światów G2 NK bez zapisu; wyniki porównane z niezależnym narzędziem; testy automatyczne na kopiach. |
| 2 — walidacja | Wykrywanie błędów struktury i zgodności; diff dwóch światów; udokumentowany interfejs dla agentów. |
| 3 — edycja | Zapis do osobnego pliku z kopią zapasową; zapis→odczyt zachowuje niezmienione dane; świat otwiera się w Spacerze i w grze na kopii testowej. |
| 4 — wydanie | Powtarzalny build, instalacja bez kompilatora, dokumentacja PL/EN, licencja wybrana, testy zgodności. |

Poziom uznaje się za osiągnięty tylko na podstawie udokumentowanych testów na rzeczywistych plikach. Udany build nie jest dowodem działania.

## Zasady ciągłości projektu

- Wyniki badań i decyzje zapisuj w repozytorium (docs/), a nie w pamięci agenta.
- Każda sesja kończy się aktualizacją [stanu projektu](docs/PROJECT_STATUS.md) i [historii zmian](CHANGELOG.md).
- Rozróżniaj hipotezy, testy statyczne i wyniki potwierdzone na rzeczywistych danych.
