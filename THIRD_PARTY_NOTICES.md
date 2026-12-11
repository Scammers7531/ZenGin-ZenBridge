# Third-party notices / Informacje o komponentach stron trzecich

**PL:** Publiczne drzewo źródeł ZenBridge nie zawiera obecnie kodu ani bibliotek stron trzecich. Lokalne kopie źródeł w ignorowanym katalogu `reference/` służą wyłącznie do badań i nie są częścią repozytorium. Wykaz narzędzi, materiałów referencyjnych i wstępnie zidentyfikowanych licencji: [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md). Informacje o zatwierdzonej zależności muszą zostać dodane tutaj, zanim zostanie ona dołączona do ZenBridge. Licencja ZenBridge nie została wybrana.

**EN:** No third-party source code or library is currently incorporated into ZenBridge's public source tree. Locally downloaded source checkouts are kept under the ignored `reference/` directory for research only. See [docs/DEPENDENCIES.en.md](docs/DEPENDENCIES.en.md) for tools, reference material and preliminary license identification. Notices for an approved dependency must be added here before it is included. ZenBridge's own license has not been selected.

## Komponenty używane przez `src/offline/` (dodano 2026-12-11)

- **ZenKit** — MIT, © GothicKit Contributors; rewizja `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89`, pobierana przez `scripts/fetch-zenkit.sh` do `reference/ZenKit` (nie jest kopiowana do repozytorium). Łatki `patches/zenkit/` są pochodnymi pracami ZenKit; licencja: `patches/zenkit/LICENSE-ZenKit.md`.
- **nlohmann/json** — v3.11.3, commit `9cca280a4d0ccf0c08f47a99aa71d1b0e52f8d03`, MIT; pobierany przez CMake FetchContent.
- **doctest** — MIT; używany z podmodułu ZenKit `vendor/doctest` (tylko do testów).

Źródło: pliki licencji w tych repozytoriach. Brak kodu z projektów bez licencji.
- **Phoenix Studio** — MIT, © 2022 Luis Michaelis; rewizja `016bef00bcb1717eee8882b5990efce9129cd186` (pobrana tymczasowo poza repozytorium do analizy). **Nie skopiowano z niego kodu.** Przeanalizowano narzędzia `ztex` (tekstura → TGA), `zmodel`, `zdump`, `zvdfs`; zasoby ZenBridge (`asset_export`, `asset_info`) zaimplementowano samodzielnie na ZenKit. Jeśli w przyszłości kod zostanie przeniesiony, trzeba dołączyć jego licencję MIT.

