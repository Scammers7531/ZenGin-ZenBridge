# Wizja projektu ZenBridge

**Obowiązujący kierunek rozwoju — decyzja właściciela z 2026-12-11** (zob. [DECISIONS.md](DECISIONS.md)). Dokument opisuje cel docelowy, a nie istniejące funkcje. Stan faktyczny: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Czym jest ZenBridge

ZenBridge jest **niezależnym, publicznym edytorem światów Gothica, zaprojektowanym przede wszystkim z myślą o agentach sztucznej inteligencji**.

Jest odpowiednikiem klasycznego Spacera, w którym podstawowym sposobem wykonywania operacji są **polecenia programowe**, a nie ręczna obsługa myszą i klawiaturą. Pierwszym celem jest Gothic II: Noc Kruka.

Z perspektywy użytkownika ZenBridge jest **jednym spójnym programem**, niezależnie od liczby komponentów wykorzystywanych wewnętrznie.

## Czym ZenBridge nie jest

- Nie jest wyłącznie parserem plików ZEN.
- Nie jest wyłącznie narzędziem konsolowym do analizy światów.
- Nie jest kolejną wersją ZenKit.
- Nie jest forkiem Spacer.NET.
- Nie jest rozszerzeniem DevBridge.
- Nie jest narzędziem uzależnionym od konkretnego agenta AI, modelu ani dostawcy.

## Wykorzystanie istniejących rozwiązań

Podstawowym celem pierwszej głównej wersji jest **zintegrowanie możliwie szerokiego zakresu funkcjonalności istniejących narzędzi modderskich** i przystosowanie ich do pracy agentów AI. Rozważane źródła:

- SpacerNET_Union i SpacerNET_Interface,
- ZenKit,
- Phoenix Studio,
- Union API i Gothic API,
- natywne funkcje silnika ZenGin,
- doświadczenia i wybrane mechanizmy DevBridge.

Nie implementujemy od podstaw funkcjonalności, dla których istnieją sprawdzone i zgodne licencyjnie rozwiązania. Każde ponowne użycie wymaga audytu technicznego i licencyjnego oraz zachowania pochodzenia (zob. [REFERENCE_PROJECTS.md](REFERENCE_PROJECTS.md), [DEPENDENCIES.md](DEPENDENCIES.md)).

ZenBridge ma **własną architekturę, jednolity interfejs, własną logikę integracji i własne wersjonowanie**. Wykorzystane komponenty są szczegółem wewnętrznym.

## Graficzny podgląd świata — wymaganie fundamentalne

ZenBridge ma graficzne środowisko edycji, w którym można obserwować świat Gothica i zmiany wprowadzane przez agenta. **Podgląd 3D jest fundamentalnym wymaganiem projektu, a nie opcjonalnym dodatkiem.**

Preferowane jest renderowanie świata **oryginalnym silnikiem ZenGin**, zamiast tworzenia własnego silnika graficznego.

Docelowe możliwości środowiska graficznego:

- renderowanie świata 3D;
- programowe sterowanie kamerą i swobodne jej przemieszczanie;
- ustawianie kamery na wskazanym obiekcie lub współrzędnych;
- zrzuty ekranu na żądanie;
- podświetlanie wskazanych obiektów i wizualizacja ich granic;
- wizualizacja WayNetu i freepointów;
- podgląd modeli i zasobów;
- obserwowanie zmian wykonywanych przez agenta;
- informacje o wybranych obiektach, historia operacji, błędy i stan edytora.

Odtworzenie całego klasycznego interfejsu Spacera nie jest wymagane. Ręczne sterowanie edytorem jest funkcjonalnością dodatkową, a nie podstawowym celem.

## Obsługa przez agentów AI

Każda istotna funkcjonalność — także kamera, podgląd, zaznaczanie i zrzuty ekranu — jest dostępna programowo, bez klikania w interfejs. Agent otrzymuje zarówno obraz, jak i dane ustrukturyzowane. Agenci bez analizy obrazu muszą móc wykonywać podstawowe operacje wyłącznie na danych. Szczegóły: [AI_USAGE.md](AI_USAGE.md).

## Kierunek architektury

Preferowana jest **architektura hybrydowa** z jednym interfejsem dla agenta; agent nie wybiera backendów. Szczegóły i otwarte pytania: [ARCHITECTURE.md](ARCHITECTURE.md).

## Pierwsza główna wersja

Pierwsza główna wersja (1.0) ma być **pełnoprawnym edytorem świata dla agentów AI**, integrującym możliwie szeroki zakres funkcjonalności istniejących narzędzi, wraz z podglądem 3D. Wewnętrzne wersje rozwojowe mogą zawierać część funkcji, ale nie są tym zakresem. **Sam odczyt i analiza plików ZEN nie realizują głównego celu projektu.** Autorskie możliwości ZenBridge powstaną po zbudowaniu solidnej podstawy. **Kryterium wydania 1.0:** pełna równoważność funkcjonalna ze Spacerem II dla Gothic II Noc Kruka (bez odtwarzania GUI), z dostępem programowym dla agentów; ocena według [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md). Zob. [PROJECT_GOALS.md](PROJECT_GOALS.md) i [ROADMAP.md](ROADMAP.md).

## Relacja z DevBridge

DevBridge pomaga agentowi testować działającą grę; ZenBridge pozwala agentowi tworzyć i edytować jej świat. ZenBridge może korzystać z doświadczeń i wybranych mechanizmów DevBridge (po audycie), ale nie jest jego rozszerzeniem i nie wymaga go do działania. Zob. [DEVBRIDGE_REFERENCE.md](DEVBRIDGE_REFERENCE.md).

## Stan obecny

Etap badań i przygotowania. Żadna funkcja edytora nie jest zaimplementowana ani zweryfikowana.
