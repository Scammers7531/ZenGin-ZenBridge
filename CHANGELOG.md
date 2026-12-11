# Historia zmian

[English version](CHANGELOG.en.md)

Zmiany projektu zapisujemy tutaj. Nie opublikowano jeszcze wydania.

## Niewydane — etap przygotowawczy

### 2026-12-11 — dokończenie przygotowania środowiska
- Dodano dokumenty kierunkowe [PROJECT.md](PROJECT.md) / [PROJECT.en.md](PROJECT.en.md) oraz rozbudowano [AGENTS.md](AGENTS.md) (+ [AGENTS.en.md](AGENTS.en.md)): procedura startu i wznawiania, zachowywanie wyników, badanie open source, bezpieczeństwo światów, rozróżnianie hipotez i wyników potwierdzonych, zakaz publikacji bez zgody.
- Angielskie README przemianowano na `README.en.md` (konwencja `*.en.md`).
- Dodano dokumentację zależności i licencji (`docs/DEPENDENCIES*.md`), wersje EN środowiska, testów, bezpieczeństwa i backlogu; ROADMAP przepisano po polsku.
- Zapisano wymagania bezpiecznej edycji światów (`docs/SAFETY*.md`) jako wymagania projektowe.
- Dodano `scripts/verify-toolchain.ps1` — automatyczne wykrywanie i test współdzielonego toolchainu x86. Test przeszedł: VS Build Tools 17.14.46, MSVC 14.44.35207, Windows SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1.
- Opisano strukturę środowiska, konfigurację, przenoszenie i kopię zapasową (`docs/ENVIRONMENT*.md`).
- Lokalne kopie CMake 4.5.1/Ninja 1.13.2, ich archiwa, bootstrapper i układ offline Build Tools (1,57 GiB) przeniesiono poza projekt do `ZenBridge - DO USUNIĘCIA` z manifestem; zastępują je narzędzia systemowe.
- Zachowano i włączono do dokumentacji wcześniejsze niezacommitowane wyniki (audyt toolchainu DevBridge, próba instalacji Build Tools i G2MDK, pobranie Gothic/Union API).

### 2026-12-10 — przygotowanie projektu
- Ustalono polski jako podstawowy język projektu.
- Przygotowano lokalną kopię Gothica i kopie projektów referencyjnych, wyłączone z Git.
- Rozdzielono wymagania użytkownika wydania i dewelopera.
- Opublikowano publiczne repozytorium (dokumentacja przygotowawcza).
- Architektura, system budowania i licencja pozostają nierozstrzygnięte.
