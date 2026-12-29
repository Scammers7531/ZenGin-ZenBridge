# Łatki ZenKit (badawcze)

Łatki przygotowane przez ZenBridge podczas badań zapisu światów (2026-12-11). **Nie są kodem produktu** i nie zostały zgłoszone do projektu ZenKit. Opis błędów i wyników: [docs/research/2026-12-11-zenkit-fixes-and-matrix.md](../../docs/research/2026-12-11-zenkit-fixes-and-matrix.md).

## Baza

| Pole | Wartość |
|---|---|
| Repozytorium | https://github.com/GothicKit/ZenKit |
| Commit bazowy | `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` (gałąź `main`, 2026-11-29, `project(ZenKit VERSION 1.3.0)`) |
| Licencja ZenKit | MIT, © 2021-2024 GothicKit Contributors — kopia: [LICENSE-ZenKit.md](LICENSE-ZenKit.md) |

Łatki są pracą pochodną ZenKit i podlegają licencji MIT ZenKit (zachowaj plik licencji przy redystrybucji).

## Pliki

| Plik | Zakres | SHA-256 |
|---|---|---|
| `0001-build-msvc-use-MSVC-compatible-strftime-day-month-fo.patch` | `strftime("%-d…")` nie działa w MSVC; pod `_MSC_VER` użyto `%#d` (3 pliki `src/archive/Archive*.cc`). Bez tego zapis na Windows/MSVC nie działa. | `d9285c3f4e8af2210d077623317684ba23953290b397b15934d3a274d0144a31` |
| `0002-fix-write-correct-ZEN-world-write-defects-found-by-Z.patch` | 7 poprawek zapisu: indeksy wielokątów (`Mesh.cc`), globalna numeracja obiektów (`save_vob_forest`), bitpole `zCVob` (`anim_mode`, `bias`), wersje wizualizacji G2 (64513), klucze `zCVobSound`/`zCMover`/`numTarget`, czyszczenie `colorAniList` (9 plików). | `eea681e11874d26d585e364c8608e3679719b68bc253de0b620b082ad853183f` |
| `0003-fix-bsp-tolerate-empty-BSP-trees-and-validate-leaf-p.patch` | `BspTree::load`: pusty BSP (`node_count == 0`) nie jest już odczytywany jako jeden węzeł z losowym zakresem wielokątów; zakresy liści są walidowane (`ParserError` zamiast odczytu poza zakresem). Błąd potwierdzony pod ASan; test regresyjny w `tests/offline`. | `72ff4e1ecdb3546ef21f68edf71f9c2cd5ecb84e6945417973eece627e2988c5` |
| `0004-fix-archive-make-ASCII-world-writing-readable-by-ZenK.patch` | Zapis ASCII: `write_raw` używał nieczyszczonej drugiej cyfry hex dla bajtów jednocyfrowych (uszkadzał każdy wpis `raw`), `write_mat3x3` pisał `rawFloat` zamiast `raw` oczekiwanego przez czytnik, niespakowany `VirtualObject::save` zapisywał nazwę wizualizacji z nieaktualnego pola i powtarzał wpisy nazw. Test regresyjny: `ASCII ZEN variant round-trips`. | `25b5861a03f7e6b4fe8c3fa88b7d8ed1b52bfa142bd25612e41bd77822e4573d` |
| `0005-fix-write-write-zCCamTrj_KeyFrame-originalPose-transp.patch` | `VCameraTrajectoryFrame::save` zapisywał `originalPose` bez transpozycji, mimo że `Read::read_mat4` transponuje przy odczycie; każdy odczyt+zapis świata transponował `originalPose` klatek kamer. Potwierdzone testem `cutscene cameras` (odcisk). | `4b27d02a4c735cf1b9f52aa71e0c3948a3cc7c103a56af85bec5dba8794ba748` |
| `0013-fix-stream-memory-reads-and-writes-never-copy-outsid.patch` | `ReadMemory::read` i `WriteStatic::write` (`src/Stream.cc`): zakres liczony sumą `_m_position + len` mógł się przepełnić (kopiowanie poza bufor), a zerowa długość trafiała do `memcpy` z pustym wskaźnikiem (UBSan). Zakres liczony odejmowaniem, zero bajtów zwracane przed `memcpy`. Test regresyjny w `tests/offline` (ZB-21); UBSan potwierdzany w CI Linux. Łatki 0006–0012 nie są jeszcze w tej tabeli. | `91ac181edd8c088979418d563448f6249eca14c12dba6770ab794fc98d34fc91` |
| `0014-fix-archive-ASCII-writer-stores-byte-and-word-values.patch` | `WriteArchiveAscii::write_byte` i `write_word` zapisywały etykiety `byte`/`word`, a czytnik ASCII (`read_byte`, `read_word`) i prawdziwe pliki ASCII używają `int`; świat z takimi polami nie przechodził własnej weryfikacji. Test regresyjny w `tests/offline` (ZB-13). | `72d795f3e509032ce5d7edc95e251ea21146f0bf25b4be3ea01ba255970aebaa` |
| `0015-fix-archive-objects-keep-the-version-identifier-they.patch` | Obiekty zachowują identyfikator wersji z pliku (wcześniej zawsze 52224 dla G2) i nieinterpretowane bity `dataRaw` (G2: bit 7, zob. łatka 0018; G1: bit 7). Zapis niezmienionego świata nie zmienia już wersji obiektów. Test regresyjny w `tests/offline` (ZB-27), tylko MSVC; nie porównano z plikiem gry. | `2d8c16f83031121e9f4eab170586fcc3a54cea2deaf6aaaf06930f43a21a1a19` |
| `0016-fix-archive-binary-header-reader-skips-only-the-empt.patch` | `ReadArchiveBinary::read_header` pomijał wszystkie znaki `\n` po `END`, więc zjadał początek danych binarnych: siatka świata z 10, 266, 522… materiałami (najmłodszy bajt licznika `0x0A`) była nieczytelna. Pomijany jest jeden pusty wiersz. Test regresyjny w `tests/offline`. | `b3e6edaf1add180e0d69632e0f4fcc2d0ac1ef1a2a5d206c19d3235742c56c82` |
| `0017-fix-vobs-oCNpc-and-oCAIHuman-store-only-the-instance.patch` | `oCNpc` w świecie (poza zapisem gry): silnik zapisuje tylko `npcInstance`, a `oCAIHuman` bez pól. ZenKit pisał i czytał zawsze układ z zapisu gry: światy z takim NPC kończyły działanie gry, a światy zapisane przez silnik z NPC nie dawały się wczytać. Potwierdzone w grze (`scripts/app/scenario_npc_zen.py`). Drzewo po 17 łatkach: `21f0597098305df16422bac91a54aaf547b8f098`. |
| `0018-fix-vobs-packed-zCVob-has-a-padding-bit-before-visualAniMode.patch` | Upakowane pola `zCVob` w G2: przed `visualAniMode` jest nieużywany bit 7, więc `anim_mode` to bity 8–9, `bias` 10–14, `ambient` 15. ZenKit czytał i zapisywał te trzy pola o jeden bit za nisko: wartości w programie były błędne, a zmiana trafiała do gry jako inna (np. `anim_mode=1, bias=3, ambient=true` dawało w silniku 2, 17, 0). Potwierdzone bajtami trzech oryginalnych światów i odczytem z silnika (`scripts/app/scenario_engine_fields.py`), test regresyjny w `tests/offline`. Drzewo po 18 łatkach: `39929cc0dd7b2344d40380492bfa56eec4541ae5`. | `59f419301e0def130da28eb2acdde47785b530e3425d9d77ed3e1b72864f3092` |
| `0019-fix-vobs-unpacked-zCVob-stores-empty-visual-and-ai-o.patch` | Niespakowany `zCVob` (świat ASCII) nie ma znaczników, czy po polach stoją obiekty `visual` i `ai`, więc czytnik zawsze czyta oba. Zapis pomijał brakujące, przez co każdy taki VOb odczytywał się z błędem „Expected object, got entry”. Brakujący obiekt jest teraz zapisywany jako pusty, tak jak w oryginalnych plikach ASCII. Wykryte niezależnym porównaniem surowych pól (`source_audit`, audyt A-02), test w `tests/offline`. Drzewo po 19 łatkach: `9b9ca32c10729e6e67999ec141ba8035e7e9bf03`. | `c352f7aa3333a0b9de8098943325416b034fcd5c717a63cf81e5fa56cf57e625` |
| `0020-fix-world-damaged-mesh-sections-and-truncated-archiv.patch` | Odczyt uszkodzonych plików kończy się błędem zamiast nieskończonej pętli: szukanie końca siatki w `MeshAndBsp` szło za dowolnym rozmiarem sekcji, a szukanie końca obiektu trwało po końcu pliku. ZenBridge przerywał to dopiero limitem czasu (120 s). Test w `tests/offline/test_damaged_worlds.py`. Drzewo po 20 łatkach: `29e539dabb22a7fa184124ae243df793e2666ce8`. | `0781ebac24ce985e3190be7bcf3505c8035dfec597c83f8bfd70fe56b708da1d` |
| `0021-fix-vobs-enum-fields-of-an-unpacked-zCVob-keep-their.patch` | `visualCamAlign` i `visualAniMode` niespakowanego `zCVob` zachowują surową wartość. Silnik trzyma `visualCamAlign` na dwóch bitach ze znakiem i zapisuje -2 (FULL) oraz -1; 8-bitowy typ zamieniał -1 na 255 (test RC1 na GO3, `docs/RC1_GO3_REPORT.md`). Test w `tests/offline/test_raw_values.py`. Drzewo po 21 łatkach: `6c80946f323b38fcf3353d2243a4f89b0930487e`. | `02b57ee6b4b7e6773a76c9e8d95894cbdee68d9577e003aaae4c654ac3cded1b` |
| `0022-fix-world-the-root-object-keeps-the-version-it-was-r.patch` | Korzeń `oCWorld` zachowuje wersję z pliku (36865 zamiast stałej 64513), a wersja 0 przestaje oznaczać „nieznana” (test RC1 na GO3). Test jak wyżej. Drzewo po 22 łatkach: `0acdc11e71cfe0b12631ebe882f636c6d30a651b`. | `95e4c93e55b9936e4898abcbcff42e3b67cb0ee39276a925401c37f5ab6eed5b` |

Pliki mają końce linii LF i są oznaczone w `.gitattributes` jako `-text`, aby Git na Windows ich nie konwertował.

## Jak nałożyć

```sh
git clone https://github.com/GothicKit/ZenKit.git zenkit-src
cd zenkit-src
git checkout b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89
git -c core.autocrlf=false checkout -- .   # tylko gdy globalnie core.autocrlf=true
git am /ścieżka/do/ZenBridge/patches/zenkit/*.patch
# albo bez commitów: git apply /ścieżka/do/ZenBridge/patches/zenkit/*.patch
```

Na Windows przy `core.autocrlf=true` sklonuj z `git -c core.autocrlf=false clone …`, inaczej kontekst łatek (LF) nie pasuje do plików z CRLF.

## Weryfikacja (2026-12-11)

- **Potwierdzone:** łatki 0001–0002 nakładają się poleceniem `git am` na czysty klon `b2fb9e1`; wynikowe drzewo (`git rev-parse HEAD^{tree}` = `4920380078d4e39198e0085006792595e9e0bcd3`) jest identyczne z kopią badawczą `build/research/zenkit-src` (lokalną, nieopublikowaną), na której wykonano round-trip 6 światów.
- **Potwierdzone (na lokalnych danych gry):** po łatkach round-trip 6 światów G2/NK — liczba VObów, hierarchia, WayNet, geometria, materiały, lightmapy i BSP zgodne; pozostają różnice `dataRaw`, `originalPose`, reprezentacja bool i chunki B020/C000 (szczegóły w badaniu).
- **Niesprawdzone:** budowa na Linux/GCC/Clang, testy jednostkowe ZenKit po łatkach, wczytanie zapisanych światów w Spacerze lub grze.

## Wcześniejsze wersje

`research/zenkit-probe/zenkit-msvc-strftime.patch` i `research/zenkit-probe/zenkit-write-fixes.patch` to pierwotne łatki z badania (format `diff -ruN`, końce linii CRLF, ścieżki względne Windows). Zachowano je dla historii; **nie nakładają się czysto** przez `git apply`. Używaj łatek z tego katalogu.

- **Potwierdzone (2026-12-11, `scripts/fetch-zenkit.sh`, świeży klon):** po pięciu łatkach drzewo to `0cb8b4092f1dde4823edccbcae9adfdd2c146f59` (po czterech: `b4d030e7803611ef7b898907a39c5aac39ef9bda`). Wcześniej: wszystkie 3 łatki nakładają się na czysty klon; drzewo po trzech łatkach to `704de1a0794ee6b08a283613e730a88d785389eb` (po 0001–0002: `4920380078d4e39198e0085006792595e9e0bcd3`).
- **Łatka 0006 (2026-12-12):** `alphaFunc` materiału był zapisywany jako bool (`static_cast<bool>`), więc wartości ≥2 (np. BLEND) wracały jako 1. Zapis jako enum. Drzewo po sześciu łatkach: `56d5cd5269ef157d50a51270275f48873ea16008`.
