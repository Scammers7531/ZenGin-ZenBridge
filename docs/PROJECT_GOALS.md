# Cele i zasady projektu

Kierunek nadrzędny: [PROJECT_VISION.md](PROJECT_VISION.md) (decyzja właściciela z 2026-12-11).

## Cel główny

Zbudować **niezależny, publiczny edytor światów Gothica dla agentów AI** — programowy odpowiednik Spacera, z graficznym podglądem 3D renderowanym przez silnik ZenGin i jednym, jednolitym interfejsem poleceń. Pierwszy cel gry: Gothic II: Noc Kruka.

## Cele szczegółowe

1. **Integracja istniejących narzędzi.** Pierwsza główna wersja integruje możliwie szeroki zakres funkcjonalności SpacerNET_Union, SpacerNET_Interface, ZenKit, Phoenix Studio, Union API, Gothic API, natywnych funkcji ZenGina oraz doświadczeń DevBridge — po audycie technicznym i licencyjnym. Nie implementujemy od podstaw tego, co już istnieje w sprawdzonej, zgodnej licencyjnie postaci.
2. **Podgląd 3D jako wymaganie fundamentalne.** Renderowanie świata, programowa kamera, zrzuty ekranu, podświetlanie, granice obiektów, WayNet i freepointy, podgląd modeli, obserwowanie zmian, stan edytora i historia operacji.
3. **Pełna dostępność programowa.** Każda istotna operacja — także kamera, zaznaczanie i zrzuty ekranu — dostępna bez klikania; dane ustrukturyzowane dla agentów bez analizy obrazu.
4. **Jeden spójny program.** Własna architektura, interfejs, logika integracji i wersjonowanie; agent nie wybiera backendów.
5. **Bezpieczeństwo i weryfikowalność.** Integralność świata, kopie zapasowe, walidacja, raporty zmian i możliwość wycofania są wymaganiami pierwszoplanowymi (zob. [SAFETY.md](SAFETY.md)).
6. **Przenośność.** Powtarzalna konfiguracja środowiska użytkownika i dewelopera; brak zależności od komputera autora.

## Zakres pierwszej głównej wersji (1.0)

Wersja 1.0 to **pełnoprawny edytor świata dla agentów AI**: otwieranie i zapis światów, wyszukiwanie i edycja VObów, WayNet i freepointy, klasy specjalne, kompilacja świata i światła tam, gdzie wymaga tego silnik, podgląd 3D z programową kamerą i zrzutami ekranu, walidacja, bezpieczny zapis i raporty — możliwie przez integrację istniejących rozwiązań.

- Wewnętrzne wersje rozwojowe mogą zawierać część funkcji; **nie należy ich mylić z zakresem 1.0**.
- **Sam odczyt i analiza plików ZEN nie realizują głównego celu projektu** — są jedynie elementem podstawy.
- Autorskie możliwości ZenBridge powstaną po przygotowaniu solidnej podstawy funkcjonalnej.

## Środowisko użytkownika

Założenie dla przyszłego wydania: Gothic II: Noc Kruka 2.6, pełny G2MDK 2.6 i aktualizacja 2.6a. Ponieważ preferowany jest natywny backend i renderowanie przez ZenGin, Union jest prawdopodobnym wymaganiem; sposób dostarczenia pozostaje do rozstrzygnięcia po badaniach. To wymagania planowane, nie potwierdzenie istniejącej funkcji.

## Zasady

- Polski jest podstawowym językiem; angielskie tłumaczenia są opcjonalne.
- Korzystaj z istniejących rozwiązań, gdy są odpowiednie technicznie i prawnie; zachowuj pochodzenie i licencje.
- Nie przedstawiaj planowanych możliwości jako dostępnych.
- Domyślnie nie zmieniaj plików użytkownika ani oryginalnej instalacji gry.
- Nie wymagaj DevBridge, konkretnego agenta, dostawcy AI, konta, klucza API ani ścieżki autora.
- Szczegóły implementacyjne (podział odpowiedzialności, sposób uruchamiania środowiska natywnego, język, system budowania, licencja) ustalamy na podstawie badań i decyzji właściciela.

## Bieżący etap

Trwają badania techniczne prowadzone zgodnie z wizją z 2026-12-11. Nie implementuj funkcji edytora, prototypu pluginu ani zapisu ZEN w produkcie, dopóki właściciel nie rozpocznie tego etapu. Prace badawcze na kopiach (`build/research`, `sandbox/`, `research/`) są dozwolone.
