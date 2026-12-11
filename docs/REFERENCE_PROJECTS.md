# Projekty referencyjne

To materiały badawcze, a nie zatwierdzone zależności. Lokalne kopie w `reference/` są wyłączone z Git i nie kopiowano ich kodu do `src/`. Zależności submodułowe Phoenix Studio zostały pobrane do przypiętych rewizji. Nie należy traktować tego jako decyzji o użyciu tych projektów w ZenBridge.

| Projekt | Źródło i rewizja | Zakres | Licencja / stan |
|---|---|---|---|
| SpacerNET_Union | [postm1/SpacerNET_Union](https://github.com/postm1/SpacerNET_Union), 5b83682d65c322ad6478383aed7670026f9ba881 | Backend/plugin C++ Union dla Spacer.NET i Gothic II. | MIT w katalogu głównym; osobno sprawdzić zależności i zasoby. |
| SpacerNET_Interface | [postm1/SpacerNET_Interface](https://github.com/postm1/SpacerNET_Interface), d5dac5bbf858b69cb69c82be35c41a27e4d5f08e | Frontend C# komunikujący się z backendem. | MIT w katalogu głównym; sprawdzić zależności. |
| ZenKit | [GothicKit/ZenKit](https://github.com/GothicKit/ZenKit), b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89 | Parsery i struktury danych formatów ZenGin. | MIT w katalogu; przed użyciem sprawdzić rewizję i zależności. |
| AST World Editor | [Siemekk/AST-World-Editor](https://github.com/Siemekk/AST-World-Editor), dfb5e3aeeb841cc2cf0245fa0dfd3f4aa974ca05 | Eksperymentalny edytor/plugin C++ dla Gothic I/II. | Brak licencji w katalogu głównym; nie zakładać zgody na użycie. |
| Phoenix Studio | [GothicKit/phoenix-studio](https://github.com/GothicKit/phoenix-studio), 016bef00bcb1717eee8882b5990efce9129cd186 | Narzędzia CLI do inspekcji i konwersji plików Gothica; używa ZenKit. | MIT w katalogu; sprawdzić zależności i dane. |
| UnionProject | [Gratt-5r2/UnionProject](https://github.com/Gratt-5r2/UnionProject), 4ae1fc51bd962e72ed2a0b1d3da92084517db996 | Szablon pluginu Union; nie jest oficjalnym SDK. | Brak licencji w katalogu głównym; nie zakładać zgody na użycie. |

## API używane przez DevBridge

Konfiguracja DevBridge wskazuje publiczne submoduły: [union-api](https://gitlab.com/union-framework/union-api.git), commit `167c5573653a8d89c1fee01865b1ac4502935e3f`, oraz [gothic-api](https://github.com/gothicuef/gothic-api.git), commit `6e554b0acb199c9544037fb7136e07fad44a2fc4`. Niezależne lokalne kopie tych rewizji i podmoduły Union API pobrano do ignorowanego `reference/apis/`. Obie główne kopie zawierają licencję BSD 3-Clause. To materiały do dalszej oceny, a nie zatwierdzone zależności ZenBridge; przed użyciem i dystrybucją trzeba osobno ocenić licencje wszystkich podmodułów. Nie kopiowano kodu do `src/`.

## Dostępność materiałów (audyt 2026-12-11)

| Materiał | Stan | Lokalizacja |
|---|---|---|
| Pliki świata ZEN (pełne światy) | wypakowane 2026-12-11 (GothicVDFS 2.6), SHA-256 w `MANIFEST.json` | `sandbox/worlds/` (źródło: `game/Data/Worlds*.vdf`) |
| Przykładowe ZEN | 3 presety (nie światy) | `game/_work/Data/Presets` |
| Dokumentacja formatów ZenGin | dostępna (archiwa ZenGin, VDF, typy danych, klasy VObów) | `reference/ZenKit/docs/engine` |
| Gothic II SDK / G2MDK | instalatory 2.6 i 2.6a, niezainstalowane | `reference/installers/` |
| Nagłówki API silnika | Gothic API (G1/G2) | `reference/apis/gothic-api` |
| Framework pluginów | Union API z podmodułami | `reference/apis/union-api` |
| Spacer | Spacer2.exe 2.6 (nieuruchamiany) | `game/System/` |
| Istniejące edytory | Spacer.NET (Union + C#), AST World Editor (bez licencji) | `reference/` |
| Narzędzia odczytu/zapisu | ZenKit 1.3.0 zbudowany i przetestowany (odczyt OK, zapis stratny); phoenix-studio niezbudowane | `reference/`, `build/research/` |

Wszystkie kopie w `reference/` mają czyste drzewo robocze na przypiętych rewizjach. Podmoduły phoenix-studio i Union API są pobrane; w ZenKit brakuje zadeklarowanego `vendor/mio`.

## Union SDK i zasady audytu

Dokumentacja GMC opisuje społecznościowe SDK pluginów ZenGin. Nie ustalono źródła ani praw do redystrybucji konkretnych plików SDK. UnionProject jest tylko szablonem. Nie zainstalowano SDK ani runtime Union.

Metadane repozytorium, README i odznaki licencji są wstępnymi sygnałami. Audyt musi objąć pliki, submoduły, historię, zależności i prawa do dystrybucji. Brak licencji oznacza zakaz kopiowania, modyfikacji i redystrybucji. Żaden projekt referencyjny nie jest obecną zależnością ZenBridge.
