# Third-party notices / Informacje o komponentach stron trzecich

**PL:** Publiczne drzewo źródeł ZenBridge nie zawiera bibliotek stron trzecich; jedynym materiałem pochodnym są łatki do ZenKit w `patches/` i `research/` (MIT). Lokalne kopie źródeł w ignorowanym katalogu `reference/` służą wyłącznie do badań i nie są częścią repozytorium. Wykaz narzędzi, materiałów referencyjnych i wstępnie zidentyfikowanych licencji: [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md). Informacje o zatwierdzonej zależności muszą zostać dodane tutaj, zanim zostanie ona dołączona do ZenBridge. Własny kod ZenBridge jest dostępny na [licencji MIT](LICENSE) od 2026-12-21; komponenty i zasoby stron trzecich zachowują własne warunki.

**EN:** No third-party library is incorporated into ZenBridge's public source tree; the only derivative material is the set of ZenKit patches in `patches/` and `research/` (MIT). Locally downloaded source checkouts are kept under the ignored `reference/` directory for research only. See [docs/DEPENDENCIES.en.md](docs/DEPENDENCIES.en.md) for tools, reference material and preliminary license identification. Notices for an approved dependency must be added here before it is included. ZenBridge's own code is available under the [MIT license](LICENSE) as of 2026-12-21; third-party components and assets retain their own terms.

## Komponenty używane przez `src/offline/` (dodano 2026-12-11)

- **ZenKit** — MIT, © GothicKit Contributors; rewizja `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89`, pobierana przez `scripts/fetch-zenkit.sh` do `reference/ZenKit` (nie jest kopiowana do repozytorium). Logo ZenKit (`assets/logo.svg`) ma odrębną licencję CC BY-NC 4.0 i nie jest objęte MIT; nie należy go włączać do komercyjnych dystrybucji bez odrębnej zgody. / The ZenKit logo has a separate CC BY-NC 4.0 license and is not covered by MIT; do not include it in commercial distributions without separate permission. Łatki `patches/zenkit/` są pochodnymi pracami ZenKit; licencja: `patches/zenkit/LICENSE-ZenKit.md`.
- **nlohmann/json** — v3.11.3, commit `9cca280a4d0ccf0c08f47a99aa71d1b0e52f8d03`, MIT; pobierany przez CMake FetchContent.
- **doctest** — MIT; używany z podmodułu ZenKit `vendor/doctest` (tylko do testów).

Źródło: pliki licencji w tych repozytoriach. Brak kodu z projektów bez licencji.
- **Phoenix Studio** — MIT, © 2022 Luis Michaelis; rewizja `016bef00bcb1717eee8882b5990efce9129cd186` (pobrana tymczasowo poza repozytorium do analizy). **Nie skopiowano z niego kodu.** Przeanalizowano narzędzia `ztex` (tekstura → TGA), `zmodel`, `zdump`, `zvdfs`; zasoby ZenBridge (`asset_export`, `asset_info`) zaimplementowano samodzielnie na ZenKit. Jeśli w przyszłości kod zostanie przeniesiony, trzeba dołączyć jego licencję MIT.

## Komponenty używane przez `src/native/` (dodano 2026-12-16)

Potrzebne tylko do zbudowania wtyczki. Nie są częścią repozytorium: użytkownik pobiera je sam w przypiętych rewizjach (README, „Jak zacząć”, etap B), a zbudowana wtyczka jest z nimi zlinkowana. ZenBridge nie publikuje zbudowanej wtyczki; kto ją rozpowszechnia, musi dołączyć noty licencyjne tych projektów.

- **Union API** — BSD-3-Clause, `gitlab.com/union-framework/union-api`, rewizja `167c5573653a8d89c1fee01865b1ac4502935e3f`; jej podmoduły mają własne licencje (m.in. Microsoft Detours — MIT, zlib — zlib, libogg — BSD-3-Clause).
- **Gothic API** — BSD-3-Clause, `gitlab.com/union-framework/gothic-api`, rewizja `6e554b0acb199c9544037fb7136e07fad44a2fc4`.

## Zrzuty ekranu w `docs/images/`

Zrzuty przedstawiają działający ZenBridge. Widoczna w nich grafika Gothic II należy do jej właścicieli praw i jest pokazana wyłącznie w celu ilustracji działania narzędzia.
