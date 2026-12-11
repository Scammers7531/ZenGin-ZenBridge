# Decision register

## Preparation-stage decisions and constraints

| Topic | Status | Record |
|---|---|---|
| Project identity | Set | ZenBridge is a new, independent project; it is not a fork. |
| Initial game target | Set as priority | Gothic II: Night of the Raven. Other versions may be considered later. |
| Agent/provider independence | Requirement | Do not require DevBridge, a particular agent, model provider, API key, or author account. |
| Initial architecture | Zastąpione 2026-12-11 | ~~Offline, native plugin, or hybrid remains undecided pending audit.~~ Właściciel wskazał kierunek hybrydowy — zob. wpis „Fundamentalna wizja projektu” poniżej; szczegóły nadal otwarte. |
| Language/build system | Open | No implementation language or build system is selected. |
| Project license | Open | Do not add a license declaration until reference-code license audit and maintainer decision. Public visibility grants no reuse license. |
| GUI priority | Zastąpione 2026-12-11 | ~~A classic graphical interface is not an early priority; a usable automation interface is the goal.~~ Podgląd 3D (renderowany przez ZenGin, sterowany programowo) jest wymaganiem fundamentalnym; odtworzenie pełnego GUI Spacera nie jest wymagane. Zob. poniżej. |

## Język projektu – decyzja właściciela (2026-12-10)

Polski jest językiem podstawowym ZenBridge. Główna strona repozytorium (`README.md`) oraz nowa i aktualizowana dokumentacja mają być przygotowywane przede wszystkim po polsku. Angielski jest opcjonalnym tłumaczeniem (`README.en.md`); w przypadku rozbieżności obowiązuje wersja polska. Istniejące dokumenty angielskie będą dostosowywane stopniowo przy aktualizacjach.

## Środowisko programistyczne – decyzja właściciela (2026-12-11)

ZenBridge korzysta ze współdzielonego, systemowego toolchainu (Visual Studio Build Tools 2022 z MSVC x86/x64 i Windows SDK, CMake, Ninja, Git, PowerShell 7), który jest używany także przez DevBridge. Projekt nie przechowuje lokalnych kopii tych narzędzi i nie może zmieniać ich w sposób zagrażający DevBridge. Narzędzia są wykrywane automatycznie (`scripts/verify-toolchain.ps1`). Nie jest to wybór języka ani systemu budowania produktu — ta decyzja pozostaje otwarta.

Publiczna dokumentacja jest utrzymywana w parach PL (`*.md`) i EN (`*.en.md`); polska wersja `README.md` jest domyślną stroną repozytorium.

## Kierunek architektury – preferencja właściciela (2026-12-11)

Właściciel wskazał preferowany kierunek: samodzielny program działający niezależnie od uruchomionego Gothica, przeznaczony do obsługi przez agentów AI; w pierwszej kolejności zbadać ZenKit i nie tworzyć parsera ZEN od podstaw, jeśli istniejące rozwiązanie można bezpiecznie wykorzystać; nie zakładać x86. Wyniki badania i rekomendacja: [ARCHITECTURE.md](ARCHITECTURE.md). Ostateczny wybór architektury, języka, systemu budowania i licencji pozostaje otwarty.

*Częściowo zastąpione 2026-12-11 wpisem „Fundamentalna wizja projektu”: samodzielny program niezależny od uruchomionego Gothica pozostaje aktualny jako program główny i backend offline, ale natywny backend ZenGin z podglądem 3D jest wymagany. Zalecenia „zbadać najpierw ZenKit” i „nie zakładać x86 dla programu głównego” pozostają w mocy.*

## Fundamentalna wizja projektu – decyzja właściciela (2026-12-11)

**Status: obowiązuje.** Pełny opis: [PROJECT_VISION.md](PROJECT_VISION.md).

1. **Tożsamość.** ZenBridge jest niezależnym, publicznym edytorem światów Gothica, zaprojektowanym przede wszystkim dla agentów AI — odpowiednikiem Spacera sterowanym poleceniami programowymi. Nie jest wyłącznie parserem ZEN, wyłącznie narzędziem konsolowym, kolejną wersją ZenKit, forkiem Spacer.NET, rozszerzeniem DevBridge ani narzędziem zależnym od konkretnego agenta AI. Dla użytkownika jest jednym spójnym programem.
2. **Istniejące rozwiązania.** Pierwsza główna wersja integruje możliwie szeroką funkcjonalność istniejących narzędzi: SpacerNET_Union, SpacerNET_Interface, ZenKit, Phoenix Studio, Union API, Gothic API, natywnych funkcji ZenGina oraz doświadczeń i wybranych mechanizmów DevBridge. Nie implementujemy od podstaw tego, co istnieje w sprawdzonej i zgodnej licencyjnie postaci. ZenBridge ma własną architekturę, jednolity interfejs, logikę integracji i wersjonowanie.
3. **Podgląd 3D** jest wymaganiem fundamentalnym. Preferowane renderowanie oryginalnym silnikiem ZenGin, nie własnym silnikiem. Pełne GUI Spacera nie jest wymagane; ręczna obsługa jest dodatkiem.
4. **Dostępność programowa.** Każda istotna funkcja (także kamera, podgląd, zaznaczanie, zrzuty ekranu) dostępna bez klikania. Agent otrzymuje obraz i dane ustrukturyzowane; podstawowe operacje muszą działać bez analizy obrazu.
5. **Architektura hybrydowa (preferowana):** własny program główny, jednolity interfejs poleceń, backend offline na zweryfikowanym ZenKit, backend natywny na ZenGin i Union, zaadaptowane mechanizmy Spacer.NET, podgląd renderowany przez silnik Gothica, warstwa bezpieczeństwa, walidacji, kopii i raportowania. Agent nie wybiera backendów. Podział odpowiedzialności i sposób uruchamiania środowiska natywnego zostaną ustalone na podstawie badań; szczegóły implementacyjne nie są przesądzone.
6. **Scenariusz referencyjny:** umieszczenie trzech skrzyń obok magazynu w porcie Khorinis w pełni programowo (zob. [AI_USAGE.md](AI_USAGE.md)).
7. **Zakres 1.0:** pełnoprawny edytor świata dla agentów AI. Wewnętrzne wersje rozwojowe nie są zakresem 1.0. Sam odczyt i analiza ZEN nie realizują głównego celu. Autorskie funkcje — po zbudowaniu solidnej podstawy.

**Zastępuje:** pozycje „Initial architecture” i „GUI priority” w tabeli powyżej; zdanie „Klasyczny interfejs graficzny nie jest wczesnym priorytetem” w [PROJECT.md](../PROJECT.md); zdanie „A graphical interface is not an early priority” w dawnej wersji PROJECT_VISION.md; traktowanie etapu „analiza bez zapisu” jako pierwszego celu produktu (obecnie jest to element fundamentu, nie cel). Wcześniejsze wyniki badań pozostają ważne.

**Konsekwencje:** badania obejmują renderowanie i programową kamerę w ZenGin, sposób uruchamiania środowiska natywnego oraz audyt SpacerNET_Interface, Phoenix Studio i Gothic API. Implementacja nie została rozpoczęta.

## Kryterium wydania 1.0 – decyzja właściciela (2026-12-11)

**Status: obowiązuje.** Wydanie 1.0 wymaga **pełnej równoważności funkcjonalnej z oryginalnym Spacerem II dla Gothic II Noc Kruka**, przy czym wszystkie istotne funkcje edytorskie muszą być dostępne programowo dla agentów AI. Nie odtwarzamy klasycznego interfejsu graficznego Spacera, tylko jego pełne możliwości edytorskie. Gotowość do 1.0 oceniamy według [macierzy zgodności ze Spacerem II](SPACER_PARITY_MATRIX.md). Decyzja nie przerywa bieżących prac implementacyjnych. Uściślenie 2026-12-11: macierz opiera się na eksportach SpacerNET_Union (test statyczny); zgodność z samym Spacerem II to hipoteza do zweryfikowania.

## Evidence policy

Record future decisions with date, alternatives, evidence, consequences, and any license/compatibility assumptions. Distinguish requirements from hypotheses and implemented facts.
