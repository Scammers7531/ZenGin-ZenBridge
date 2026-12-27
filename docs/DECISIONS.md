# Decision register

## Preparation-stage decisions and constraints

| Topic | Status | Record |
|---|---|---|
| Project identity | Set | ZenBridge is a new, independent project; it is not a fork. |
| Initial game target | Set as priority | Gothic II: Night of the Raven. Other versions may be considered later. |
| Agent/provider independence | Requirement | Do not require DevBridge, a particular agent, model provider, API key, or author account. |
| Initial architecture | Zastąpione 2026-12-11 | ~~Offline, native plugin, or hybrid remains undecided pending audit.~~ Właściciel wskazał kierunek hybrydowy — zob. wpis „Fundamentalna wizja projektu” poniżej; szczegóły nadal otwarte. |
| Language/build system | Open | No implementation language or build system is selected. |
| Project license | Set (2026-12-21) | Maintainer chose [MIT](../LICENSE) for ZenBridge's own code following review of documented dependencies (MIT, BSD-3-Clause, zlib). Third-party code and assets retain their respective licenses; see [notices](../THIRD_PARTY_NOTICES.md). |
| GUI priority | Zastąpione 2026-12-11 | ~~A classic graphical interface is not an early priority; a usable automation interface is the goal.~~ Podgląd 3D (renderowany przez ZenGin, sterowany programowo) jest wymaganiem fundamentalnym; odtworzenie pełnego GUI Spacera nie jest wymagane. Zob. poniżej. |

## Program integrujący – decyzja techniczna (2026-12-16)

W ramach zlecenia integracji (właściciel: „podejmuj samodzielnie zwykłe decyzje techniczne”) warstwa łącząca backendy jest programem w Pythonie 3 bez zależności zewnętrznych (`src/app/zenbridge/`), a GUI to lokalna strona WWW na tym samym interfejsie poleceń co agenci. Uzasadnienie: istniejący klient obu protokołów jest w Pythonie, Python jest już wymagany do budowy i testów, a klatka z silnika jest obrazem, który przeglądarka wyświetla bez dodatkowych bibliotek. Backend C++ i wtyczka pozostają bez zmiany architektury.

## Agent jest głównym użytkownikiem – decyzja właściciela (2026-12-16)

ZenBridge jest narzędziem przede wszystkim dla agentów AI. Wszystkie funkcje muszą być dostępne bezpośrednio przez jednolity interfejs programowy, bez klikania, rozpoznawania elementów GUI i symulowania myszy lub klawiatury. GUI służy do wizualizacji świata, obserwowania zmian i ręcznego debugowania; istniejące przyciski mogą zostać, ale rozwój interfejsu dla człowieka nie jest priorytetem. Konsekwencja dla nowych funkcji: najpierw polecenie API z testem, GUI co najwyżej je wywołuje.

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

## Nadrzędny cel: ukończenie ZenBridge 1.0 – decyzja właściciela (2026-12-13)

**Status: obowiązuje.** Nadrzędnym celem projektu jest ukończenie ZenBridge 1.0 zgodnie z kryterium z 2026-12-11. Zasady, zakres i kryteria zapisano w [GOAL.md](../GOAL.md) (wersja angielska: [GOAL.en.md](../GOAL.en.md)).

Konsekwencje:
- ukończenie etapu nie kończy zadania; agent przechodzi do kolejnych etapów samodzielnie;
- standardowe funkcje w zatwierdzonym zakresie nie wymagają osobnej zgody;
- pojedynczy bloker jest dokumentowany, a praca przechodzi do innych możliwych zadań;
- kryteriów 1.0 nie wolno obniżać, aby szybciej zakończyć projekt;
- limity dysku, bezpieczeństwo oryginałów, licencje i rzeczywiste ograniczenia środowiska obowiązują bez zmian.

Zastępuje w zakresie zatrzymywania prac między etapami wcześniejsze zapisy z [AGENTS.md](../AGENTS.md) i [PROJECT.md](../PROJECT.md) (usunięte z tych dokumentów); poprzednie decyzje pozostają w historii.

## Numeracja etapów 1–5 – decyzja właściciela (2026-12-13)

**Status: obowiązuje.** Etapy: 1 stabilizacja backendu offline; 2 obiekty (funkcje, klasy VObów, testy działania w grze); 3 podgląd świata dla agentów AI; 4 geometria i kompilacja (MeshAndBsp, b020, BSP i światło przez ZenGin); 5 praktyczne środowisko (interfejs dla agentów, zasoby, mody, spawn, pakiet przenośny). Starsza numeracja (np. „etap 11”, „etap 5 — akceptacja natywna”) jest historią rozwoju i nie obowiązuje. Szczegóły: [GOAL.md](../GOAL.md) sekcja 6.

## Domyślny format zapisu eksperymentalnego – BIN_SAFE (2026-12-13)

**Status: obowiązuje od zmiany kodu z tego dnia.** Domyślnym formatem `save_experimental` jest **BIN_SAFE** (`format = "binsafe"`), zgodnie z oryginalnymi światami. Wcześniej domyślnym był BINARY ZenKit (zgodnie z opisem w [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md) — ta sama wartość była zapisana w dokumentacji, więc nie była to rozbieżność kodu z dokumentacją, lecz wybór domyślny, który właściciel zakwestionował po niezależnej kontroli GitHuba). Format `binary` i `ascii` pozostają dostępne jawnie. Zmiana dotyczy wartości domyślnej w warstwie poleceń (`src/offline/command_api.cc`) oraz w sesji (`src/offline/world_session.hh`); test wymagający BINARY przekazuje format jawnie. Weryfikacja zmiany: kompilacja i testy offline (wynik w [CHANGELOG.md](../CHANGELOG.md)).

## Licencja projektu: MIT – decyzja właściciela (potwierdzona 2026-12-22)

**Status: obowiązuje.** Kod ZenBridge jest na licencji MIT ([LICENSE](../LICENSE)). Wcześniejsze dokumenty podawały „licencja nie wybrana”; ten wpis je zastępuje. Audyt 2026-12-22: wszystkie komponenty dołączane do paczki są na licencjach MIT, BSD-3-Clause, zlib albo PSF, zgodnych z MIT; ich teksty są w `third_party/licenses` i w paczce ([THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)).

## Evidence policy

Record future decisions with date, alternatives, evidence, consequences, and any license/compatibility assumptions. Distinguish requirements from hypotheses and implemented facts.
