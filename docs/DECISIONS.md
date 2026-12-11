# Decision register

## Preparation-stage decisions and constraints

| Topic | Status | Record |
|---|---|---|
| Project identity | Set | ZenBridge is a new, independent project; it is not a fork. |
| Initial game target | Set as priority | Gothic II: Night of the Raven. Other versions may be considered later. |
| Agent/provider independence | Requirement | Do not require DevBridge, a particular agent, model provider, API key, or author account. |
| Initial architecture | Open | Offline, native plugin, or hybrid remains undecided pending audit. |
| Language/build system | Open | No implementation language or build system is selected. |
| Project license | Open | Do not add a license declaration until reference-code license audit and maintainer decision. Public visibility grants no reuse license. |
| GUI priority | Deferred | A classic graphical interface is not an early priority; a usable automation interface is the goal. |

## Język projektu – decyzja właściciela (2026-12-10)

Polski jest językiem podstawowym ZenBridge. Główna strona repozytorium (`README.md`) oraz nowa i aktualizowana dokumentacja mają być przygotowywane przede wszystkim po polsku. Angielski jest opcjonalnym tłumaczeniem (`README.en.md`); w przypadku rozbieżności obowiązuje wersja polska. Istniejące dokumenty angielskie będą dostosowywane stopniowo przy aktualizacjach.

## Środowisko programistyczne – decyzja właściciela (2026-12-11)

ZenBridge korzysta ze współdzielonego, systemowego toolchainu (Visual Studio Build Tools 2022 z MSVC x86/x64 i Windows SDK, CMake, Ninja, Git, PowerShell 7), który jest używany także przez DevBridge. Projekt nie przechowuje lokalnych kopii tych narzędzi i nie może zmieniać ich w sposób zagrażający DevBridge. Narzędzia są wykrywane automatycznie (`scripts/verify-toolchain.ps1`). Nie jest to wybór języka ani systemu budowania produktu — ta decyzja pozostaje otwarta.

Publiczna dokumentacja jest utrzymywana w parach PL (`*.md`) i EN (`*.en.md`); polska wersja `README.md` jest domyślną stroną repozytorium.

## Kierunek architektury – preferencja właściciela (2026-12-11)

Właściciel wskazał preferowany kierunek: samodzielny program działający niezależnie od uruchomionego Gothica, przeznaczony do obsługi przez agentów AI; w pierwszej kolejności zbadać ZenKit i nie tworzyć parsera ZEN od podstaw, jeśli istniejące rozwiązanie można bezpiecznie wykorzystać; nie zakładać x86. Wyniki badania i rekomendacja: [ARCHITECTURE.md](ARCHITECTURE.md). Ostateczny wybór architektury, języka, systemu budowania i licencji pozostaje otwarty.

## Evidence policy

Record future decisions with date, alternatives, evidence, consequences, and any license/compatibility assumptions. Distinguish requirements from hypotheses and implemented facts.
