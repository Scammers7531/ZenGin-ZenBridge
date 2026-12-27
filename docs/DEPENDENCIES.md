# Zależności, materiały referencyjne i licencje

> **Stan 2026-12-22:** licencja ZenBridge to MIT. Audyt komponentów dołączanych do paczki jest zakończony: [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). Microsoft Detours jest na licencji MIT. Tekst poniżej jest historyczny.

[English version](DEPENDENCIES.en.md)

Stan 2026-12-12: backend offline używa ZenKit (MIT, rewizja `b2fb9e19` + 20 łatek `patches/zenkit/`, stan 2026-12-25) i nlohmann/json 3.11.3 (MIT) — pełny wykaz rewizji i licencji: [HANDOVER_PL.md](HANDOVER_PL.md) §7; pakiet Windows dołącza ich źródła. Poniższy tekst z 2026-12-11: **ZenBridge nie miał wówczas żadnej zatwierdzonej zależności produktu** i nie dołączał kodu stron trzecich. Od 2026-12-21 własny kod ZenBridge jest objęty [licencją MIT](../LICENSE). Identyfikacja licencji poniżej jest wstępna (plik licencji w katalogu głównym, nagłówek); pełny audyt — łącznie z historią, zasobami i warunkami dystrybucji — należy do etapu audytu.

## Narzędzia programistyczne (systemowe, współdzielone)

Nie są dystrybuowane z ZenBridge. Każdy deweloper instaluje je samodzielnie z oficjalnych źródeł.

| Narzędzie | Wersja | Przeznaczenie | Licencja |
|---|---|---|---|
| Visual Studio Build Tools 2022 (MSVC 14.44, Windows SDK 10.0.22621) | 17.14.46 | kompilator i nagłówki Windows x86/x64 | licencja Microsoft Build Tools (zaakceptowana przez właściciela jako twórca indywidualny); redystrybucja tylko wg warunków Microsoft |
| CMake | 3.31.9 | konfiguracja budowania | BSD 3-Clause |
| Ninja | 1.12.1 (z Build Tools) | wykonywanie budowania | Apache 2.0 |
| Git | 2.56.1 | kontrola wersji | GPL v2 |
| PowerShell | 7.7.1 | skrypty | MIT |

## Narzędzia badawcze (lokalne, `tools/local/`, ignorowane)

| Narzędzie | Wersja / źródło | Przeznaczenie | Licencja |
|---|---|---|---|
| GothicVDFS | 2.6 (mod), Nico Bendlin; `http://www.bendlins.de/nico/gothic2/GothicVDFS.zip`; SHA-256 exe `DB383973D0F7D198F971767D330D42D4042CBC9C8186B43D85A19AAC3D286A20`; niepodpisany | wypakowanie światów z VDF (CLI `/X`) | BSD 3-Clause (ReadMe.txt); format VDFS © TRIACOM |
| ZenKit (kopia badawcza w `build/research/zenkit-src`) | 1.3.0, `b2fb9e1`, z łatką MSVC `strftime` | odczyt i test zapisu światów | MIT |

**Ocena ZenKit jako przyszłej zależności:** odczyt — kandydat zalecany; zapis `World::save()` — nieprzydatny bez poprawek (zob. [badanie](research/2026-12-11-zenkit-worlds.md)). Ostateczne zatwierdzenie należy do właściciela.

## Zasoby gry (lokalne, niepublikowane)

| Zasób | Lokalizacja | Warunki |
|---|---|---|
| Gothic II: Noc Kruka 2.6 PL (kopia testowa) | `game/` | własność wydawcy; wyłącznie do lokalnych testów, zakaz publikacji |
| G2MDK 2.6 i 2.6a (instalatory) | `reference/installers/` | EULA MDK (zaakceptowana przez właściciela); nie redystrybuować |
| Mody w `game/launcher/` | `game/launcher/` | materiały stron trzecich; nie używać w testach i nie publikować |

## Projekty referencyjne (lokalne, ignorowane przez Git)

Szczegóły i rewizje: [REFERENCE_PROJECTS.md](REFERENCE_PROJECTS.md), [REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json). Wszystkie kopie są czyste (`git status` bez zmian).

| Projekt | Zakres istotny dla ZenBridge | Licencja (wstępnie) |
|---|---|---|
| ZenKit | biblioteka C++ odczytu formatów ZenGin, w tym ZEN i VDF (zakres zapisu do sprawdzenia w audycie); dokumentacja formatów w `docs/engine` | MIT |
| phoenix-studio | narzędzia CLI (zdump, zvdfs, …) na starszej bibliotece phoenix | MIT |
| SpacerNET_Union + SpacerNET_Interface | istniejący edytor świata Spacer.NET (backend C++ Union + frontend C#) | MIT |
| AST World Editor | eksperymentalny edytor/plugin | **brak licencji — nie używać** |
| UnionProject | szablon pluginu Union | **brak licencji — nie używać** |
| Gothic API (`reference/apis/gothic-api`) | nagłówki klas silnika ZenGin dla G1/G2 | BSD 3-Clause |
| Union API (`reference/apis/union-api`) | framework pluginów Union | BSD 3-Clause |

### Podmoduły (wstępna identyfikacja plików licencji)

| Podmoduł | Licencja (wstępnie) |
|---|---|
| phoenix-studio: CLI11 | BSD 3-Clause (plik LICENSE) |
| phoenix-studio: fmt | MIT-podobna (LICENSE.rst) |
| phoenix-studio: nlohmann/json | MIT |
| phoenix-studio: phoenix | MIT |
| phoenix-studio: stb | MIT lub public domain (do wyboru) |
| phoenix: doctest, mio, libsquish | MIT |
| phoenix: glm | MIT / Happy Bunny (copying.txt) |
| ZenKit: doctest, libsquish | MIT; podmoduł `vendor/mio` zadeklarowany, ale niepobrany |
| Union API: Detours | plik LICENSE.md (Microsoft) — typ do potwierdzenia |
| Union API: zlib | zlib |
| Union API: ogg, vorbis | BSD 3-Clause (Xiph.org) |

## Zasady

- Brak licencji oznacza brak zgody na użycie, modyfikację i redystrybucję.
- Przed dołączeniem zależności: audyt licencji i podmodułów, decyzja właściciela, wpis w `THIRD_PARTY_NOTICES.md` i w tym dokumencie, przypięta rewizja.
- Kodu referencyjnego nie kopiuje się do `src/` na etapie przygotowania i audytu.
