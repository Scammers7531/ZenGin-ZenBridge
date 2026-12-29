# WorldBuilder: architektura (ZenBridge 1.5)

[English version](ARCHITECTURE.en.md) · [Wykonalność](FEASIBILITY.md) · [Roadmapa](ROADMAP.md) · [Eksperymenty](EXPERIMENTS.md)

**Status: w budowie.** Na tej gałęzi działa pierwsza część: dwanaście poleceń z rozdziału 6, jeden typ planu (`island`) i zakładka panelu. Reszta dokumentu to projekt. Próby są w [`research/worldbuilder`](../../research/worldbuilder). Fragmenty oznaczone [E*n*] mają dowód w [eksperymentach](EXPERIMENTS.md).

## 1. Zasady

1. **Generator nie dotyka świata.** Czyta świat i specyfikację, a zwraca *plan*: siatkę źródłową, listę operacji i raport. Świat zmienia jedno wspólne miejsce, istniejącymi poleceniami ZenBridge.
2. **Jeden edytor.** WorldBuilder nie ma własnego zapisu ZEN, podglądu ani kompilatora. Używa warsztatu geometrii, `changeset_apply`, `compile_geometry`, `refresh_preview` i `save_world`.
3. **Determinizm.** Ten sam program, specyfikacja, ziarno i zestaw zasobów dają ten sam plan. Losowość pochodzi wyłącznie z funkcji `hash(ziarno, współrzędne)`, nigdy z globalnego generatora ani kolejności wykonania.
4. **Lokalnie i bez obowiązkowych zależności.** Podstawowe algorytmy działają na samym Pythonie z biblioteki standardowej, jak reszta programu. Biblioteki natywne są opcjonalnym przyspieszeniem o tym samym wyniku.
5. **Dowód zamiast deklaracji.** Plan ma własną walidację, a wynik kompilacji jest porównywany z planem (np. każdy zaplanowany sektor musi powstać).
6. **Brak zasobów gry w repozytorium i wynikach.** Plan odwołuje się do tekstur i modeli po nazwie.

## 2. Przepływ

```text
 specyfikacja (JSON od agenta lub GUI)      biblioteka wiedzy (lokalny indeks reguł)
              │                                         │
              ▼                                         ▼
        ┌───────────┐   układ    ┌──────────────┐    plan     ┌────────────┐
        │  układ    ├───────────►│  generatory  ├────────────►│ walidacja  │
        │ (miejsca, │            │ teren, domy, │             │   planu    │
        │  sieć)    │            │ jaskinie, …  │             └─────┬──────┘
        └───────────┘            └──────────────┘        błędy ◄────┤
              ▲                                                     ▼
              │                                 ┌──────────────────────────────┐
              │ poprawki specyfikacji           │ zastosowanie: warsztat +     │
              │                                 │ changeset + kompilacja       │
        ┌─────┴──────┐   raport i klatki        │ = jedna rewizja, jedno undo  │
        │  ocena     │◄─────────────────────────┤                              │
        └────────────┘                          └──────────────────────────────┘
   silnik (observe, sektory, przejścia), opcjonalnie DevBridge, na końcu człowiek
```

## 3. Moduły

Docelowo pakiet `src/app/zenbridge/worldbuilder/`, dołączony do `Core` tak jak `GeometryCommands` i `EditingTools`.

| Moduł | Odpowiedzialność | Prototyp | Korzysta z istniejących |
|---|---|---|---|
| `spec` | schemat i wersja specyfikacji, wartości domyślne, błędy z podaną ścieżką pola | – | `errors`, `catalog` |
| `noise`, `field` | szum, pole wysokości, erozja | `noise.py`, `terrain.py` | – |
| `layout` | wybór miejsc, sieć dróg, działki, budżet | część `island.py` | `navigation_analysis` |
| `gen.terrain` | siatka terenu, materiały, drogi, rzeka, brzeg | `terrain.py`, `mesh.py` | warsztat geometrii |
| `gen.structure` | budynki, wnętrza, krypty, pomosty, ruiny na kompleksie komórek | `cells.py`, `building.py` | portale `P:` |
| `gen.cave` | jaskinie z pola odległości, wejście w stoku | `cave.py` | – |
| `gen.props` | modele obiektów, UV, 3DS/MRM | `props.py` | `geometry_export_3ds`, `asset_create_archive` |
| `gen.furnish`, `gen.scatter` | meble, roślinność, kamienie | `furnish.py`, `island.py` | `asset_info`, `changeset_apply` |
| `gen.nav` | WayNet, freepointy, trasy w pokojach | `nav.py` | `suggest_waypoints`, `waynet_analysis` |
| `rebuild` | otwory, dobudówki, zmiany istniejącej siatki | `rebuild.py` | `geometry_faces`, `bsp_summary` |
| `transplant` | fragmenty innych światów z zależnościami | `e8_transplant.py` | `copy_from_world`, `dependency_graph` |
| `variants` | zniszczenie, zarastanie, pora roku | `building.py` (`decay`) | – |
| `knowledge` | ekstrakcja reguł i zapytania do indeksu | `knowledge.py` | `export_mesh_obj`, `waynet_export` |
| `plan`, `apply` | model planu, transakcja, własność elementów, sidecar | `Plan` w `island.py` | `changeset_apply`, historia rewizji |
| `check` | walidacja planu i wyniku | część `island.py`, testy | `geometry_validate`, `diagnose_world` |
| `history` | różnice i selektywne przywracanie siatki | `diff.py` | `compare_with` |
| `playtest` | przejścia w silniku, adapter DevBridge | `e2_island.py` | `engine_hero_walk` |

Zależności idą w jedną stronę: `spec → layout → gen.* → plan → check → apply → playtest`. Generatory nie znają siebie nawzajem. Wspólne potrzeby (np. „jaskinia wymaga gruntu nad stropem”) zgłaszają jako **żądania** do układu, a układ dopasowuje teren, zanim powstanie siatka [E2].

## 4. Model danych

Jednostki, osie i orientacja ścian jak w warsztacie: centymetry, Y w górę, układ lewoskrętny, `facing` to strona widoczna.

### 4.1 Specyfikacja (`zenbridge-worldspec-1`)

Zamiar autora. Zapisuje ją agent albo GUI, jest małym czytelnym JSON-em i trafia do kontroli wersji moda.

```json
{
  "format": "zenbridge-worldspec-1",
  "seed": 11,
  "extent": {"radius": 15500, "sea_level": 0},
  "style": {"palette": "newworld", "library": "local"},
  "nodes": [
    {"id": "land",   "type": "terrain.island", "peak": 5200, "coast": {"cliffs": ["west"], "beaches": ["south"]}},
    {"id": "river",  "type": "terrain.river",  "from": "highest", "to": "sea"},
    {"id": "town",   "type": "settlement",     "houses": 6, "near": ["sea"], "avoid": ["river"]},
    {"id": "port",   "type": "structure.pier", "serves": "town"},
    {"id": "crypt",  "type": "dungeon",        "template": "chapel_crypt", "distance_from": {"town": [5000, 12000]}},
    {"id": "cave",   "type": "cave",           "rooms": 2},
    {"id": "roads",  "type": "road.network",   "connect": ["town", "port", "crypt", "cave"], "max_slope": 18},
    {"id": "forest", "type": "scatter",        "kind": "forest", "density": 0.55}
  ],
  "budget": {"faces": 40000, "objects": 6000}
}
```

### 4.2 Układ (`Layout`)

Rozstrzygnięte miejsca, zanim powstanie jakikolwiek trójkąt: pole wysokości, obszary z identyfikatorem węzła (`footprint`, poziom, obrót), graf dróg, żądania terenu (`flatten`, `raise_over`, `cut`). Układ jest tani, więc agent może obejrzeć kilka wariantów bez kompilacji.

### 4.3 Plan (`zenbridge-plan-1`)

| Część | Zawartość |
|---|---|
| `faces` | ściana: materiał, wierzchołki, UV, **właściciel** (`id` węzła specyfikacji) |
| `materials` | tekstura i właściwości wg `geometry_set_material` |
| `ops` | operacje `zenbridge-changeset-1`: obiekty, WayNet, krawędzie, każda z właścicielem |
| `sectors`, `portals` | oczekiwane sektory i pary, do porównania z wynikiem kompilatora |
| `routes` | trasy, które muszą być przechodnie, i miejsca użycia obiektów |
| `report` | liczby, budżet, problemy z kodem, właścicielem i pozycją |
| `provenance` | skrót specyfikacji, ziarno, wersja generatorów, skrót użytej biblioteki |

**Własność** jest podstawą przebudowy, wariantów i historii: „wygeneruj port od nowa” usuwa ściany i obiekty węzła `port`, a resztę zostawia.

### 4.4 Plik towarzyszący `<świat>.zbwb`

Skompilowany ZEN ma siatkę pociętą przez BSP i nie zawiera ani podziału na węzły, ani parametrów. Dlatego obok świata program zapisuje specyfikację, plan (siatka źródłowa skompresowana) i listę ręcznych poprawek. To ten sam wzorzec, co istniejące `.zbids.json` i `.light.json`. Gracz tego pliku nie potrzebuje. Bez niego świat nadal da się edytować, ale tylko jako zwykły ZEN.

Ręczna zmiana elementu generowanego oznacza go jako **odłączony**: ponowne generowanie go nie nadpisze, tylko zgłosi konflikt.

## 5. Kontrakt generatora

```python
class Generator(Protocol):
    type: str                      # "terrain.river"
    version: int                   # zmiana wyniku przy tym samym ziarnie = nowa wersja
    schema: dict                   # parametry w formacie używanym przez describe

    def requests(self, node, context) -> list[Request]: ...   # żądania wobec terenu i układu
    def generate(self, node, context) -> Fragment: ...        # ściany, operacje, sektory, trasy, problemy
```

`context` daje tylko odczyt: układ, pole wysokości, bibliotekę wiedzy, wymiary modeli, `rng(klucz)`. Reguły:

- generator nie wywołuje poleceń zmieniających świat i nie czyta zegara, plików ani zmiennych środowiska;
- wynik nie zależy od kolejności innych generatorów; wspólne miejsca rozstrzyga układ;
- czego nie dało się zrobić, trafia do `problems` z kodem, a nie do wyjątku (np. `furniture_does_not_fit`);
- każdy generator ma test szczelności, determinizmu i kontrolę ujemną.

Nowe generatory rejestruje się w tabeli typów. Wtyczki użytkownika z zewnętrznym kodem Pythona są poza zakresem 1.5, bo wymagają osobnego modelu zaufania.

## 6. Polecenia

Grupa `worldbuilder` w `describe`. Każde polecenie działa tak samo przez HTTP, `stdio`, CLI i GUI.

**Działają:** `wb_types`, `wb_plan`, `wb_plan_view` (mapa z góry), `wb_apply`, `wb_check`, `wb_playtest`, `wb_openings`, `wb_cut_opening` (okna i drzwi), `wb_fragment`, `wb_transplant` (budynek z innego świata), `library_build`, `library_query`. Pozostałe w tabeli to projekt, podobnie jak parametr `nodes` i pole `budget`. Dokładne parametry podaje `describe`.

| Polecenie | Działanie | Zmienia świat |
|---|---|---|
| `wb_types` | typy węzłów i schematy parametrów | nie |
| `wb_layout` | specyfikacja → układ, mapa PNG, problemy | nie |
| `wb_plan` | specyfikacja → plan, budżet, problemy; `nodes` ogranicza zakres | nie |
| `wb_plan_view` | podgląd planu bez kompilacji (mapa, przekrój, statystyka) | nie |
| `wb_apply` | plan → świat: siatka, obiekty, WayNet, kompilacja | **tak, jedna rewizja** |
| `wb_regenerate` | ponowne wygenerowanie wskazanych węzłów | tak, jedna rewizja |
| `wb_variant` | stan lokacji: `decay`, `overgrown`, `season` | tak, jedna rewizja |
| `wb_cut_opening`, `wb_add_storey`, `wb_add_cellar` | przebudowa istniejącego budynku | tak |
| `wb_brush` | pociągnięcie pędzla: wysokość, materiał, roślinność | warsztat, bez kompilacji |
| `wb_transplant` | fragment innego świata z zależnościami | tak |
| `wb_check` | kontrola świata i zgodności z planem | nie |
| `wb_diff`, `wb_restore` | różnice i przywracanie po węzłach lub kaflach | `wb_restore`: tak |
| `wb_playtest` | przejścia i interakcje w silniku lub przez DevBridge | nie |
| `library_build`, `library_query` | indeks reguł i zapytania | nie |

Przykład odpowiedzi `wb_plan`:

```json
{"ok": true, "result": {"plan": "plan:7f3a", "faces": 13828, "objects": 2320, "waypoints": 119, "sectors": 24,
  "budget": {"faces": 0.35, "objects": 0.39},
  "problems": [{"code": "cover_too_thin", "node": "cave", "severity": "error", "value": -38, "required": 30,
                "hint": "obniż jaskinię, przesuń ją albo zwiększ peak"}]}}
```

Plan z błędem o wadze `error` jest odrzucany przez `wb_apply`, zanim ruszy kompilacja. Duże plany zostają po stronie programu, a agent operuje identyfikatorem i zapytaniami.

## 7. Transakcje, undo i redo

**Sprawdzone [E2]:** `changeset_apply` dodaje ponad 2500 obiektów, punktów i krawędzi jako jedną rewizję, a `undo` i `redo` cofają i przywracają całość. `compile_geometry` podmienia siatkę jako drugą rewizję.

**Zrobione:** `wb_apply` tworzy jedną rewizję z siatki, obiektów i WayNetu, a dziennik odtwarza ją po awarii programu. Plik `.zbwb.json` obok zapisanego świata podaje specyfikację, wersję generatora i to, czy świat zmieniono po zastosowaniu planu. Kolejność:

1. sprawdź, czy plan powstał z bieżącej rewizji (`stale_plan`);
2. zbuduj warsztat i skompiluj siatkę **z obiektami planu w kopii świata**, bo oświetlenie potrzebuje nowych świateł;
3. dopiero po sukcesie podmień siatkę i zastosuj operacje w sesji jako jedną rewizję;
4. zapisz plan w historii obok rewizji, żeby `undo` przywracało też plik towarzyszący.

Błąd lub awaria gry przed krokiem 3 nie zmienia świata, tak jak dziś w `compile_geometry`. Odtwarzanie po awarii programu korzysta z istniejącego dziennika poleceń: plan jest wtedy plikiem wskazanym w dzienniku.

Historia warsztatu ma 20 kroków i kopiuje słowniki ścian. Dla pędzli to za mało i za drogo, dlatego pociągnięcie zapisuje tylko zmienione ściany (różnica w przód i wstecz).

## 8. Walidacja

| Poziom | Kiedy | Co sprawdza | Koszt |
|---|---|---|---|
| 1. Plan | przed kompilacją | szczelność, pary portali, grunt nad podziemiami, wejście mieszczące się w przekroju, przejścia w pokojach, budżet | sekundy |
| 2. Struktura | po kompilacji | sektory i portale zgodne z planem, zdegenerowane ściany, reguły Spacera, brakujące zasoby | sekundy |
| 3. Silnik | podgląd | klatki, widoczność, wysokość podłoża, przejścia postaci | minuty |
| 4. Rozgrywka | opcjonalnie DevBridge | nawigacja, interakcje, walka, wydajność | minuty–godziny |
| 5. Człowiek | na końcu | wygląd i klimat | – |

Każdy poziom złapał w eksperymentach coś, czego nie widział poprzedni [E2]: poziom 1 jaskinię wystającą nad teren, poziom 2 pole światła nieobecne w formacie, poziom 3 otwór na skrzyżowaniu dróg i teksturę ścieżki ułożoną w złą stronę. Pomijanie poziomów jest więc realnym ryzykiem, a nie oszczędnością.

## 9. Reguły silnika, które generatory muszą znać

| Reguła | Skutek pominięcia | Źródło |
|---|---|---|
| Punkt WayNet, start i spawn nie mogą leżeć dokładnie na wierzchołku siatki | postać spada pod teren | [E2] |
| Tekstury ścieżek mają pobocze na brzegach: U w poprzek drogi, V wzdłuż | droga w poprzeczne pasy | [E2] |
| Prostokąt wejścia musi mieścić się w przekroju jaskini | szpara, przez którą widać niebo | [E2] |
| Rozkaz dojścia kończy się 65–99 cm przed punktem | postać ścina zakręty i blokuje się na podestach i meblach | [E2] |
| Schody w górę do 30,5°, strop od 180 cm, przejście od 60 cm | piętra i podziemia niedostępne | [E5] |
| Dno jaskini musi być ciągłe w rozwidleniach, a droga kończyć się przed drzwiami | postać staje w połowie trasy | [E2] |
| `on` nie jest zapisywane dla świateł statycznych | `save_world` odrzuca świat | [E2] |
| Pomieszczenie musi stykać się krawędziami z portalem; T-złącza zamyka program | sektor nie powstaje, brak lightmap | 1.0, [E2] |
| Świat z jednym liściem BSP nie wczytuje się | awaria gry; program odmawia | 1.0 |
| `EV_TURNTOPOS` przy postaci zwróconej do celu blokuje kolejkę rozkazów | test przejść daje fałszywe porażki | [E5] |
| Kompilator silnika gubi po kilka ścian w większych światach; program dopisuje je do drzewa BSP | niewidoczna ściana, dziura w terenie | [E16] |
| Silnik nie miesza tekstur: granica materiałów to pas z teksturą przejściową | granica jak odcięta nożem | [E14] |
| Silnik nie rysuje terenu za mgłą; zasięg musi być większy niż wyspa i mniejszy niż odległość do końca morza | kawałki gór wiszące w powietrzu | [E26] |
| Raycast offline trafia w niewidzialne portale | fałszywe „zamurowane” okno | [E7] |

**Zrobione:** `rules.py` sprawdza w `wb_plan` te reguły, które widać w samym planie (10, m.in. punkt na wierzchołku, punkt bez podłogi, para portali, zbyt stromy odcinek, brak bryły, zasięg mgły). Złamana reguła jest problemem planu, więc `wb_apply` go nie przyjmie. Każda ma test z celowym uszkodzeniem; test pilnuje, żeby nowa reguła bez niego nie przeszła.

## 10. Biblioteka wiedzy

- **Źródło:** światy z instalacji użytkownika i opcjonalnie jego własne ZEN-y. Program sam je wypakowuje z VDF do pamięci podręcznej.
- **Wynik:** rozkłady i liczności (nachylenia i skala UV materiałów, sąsiedztwo materiałów, wymiary pomieszczeń i otworów, gęstość i zagłębienie roślin, współwystępowanie mebli, długości krawędzi WayNet). Ok. 30–40 KB na świat, bez geometrii i układu map [E1].
- **Dystrybucja:** repozytorium zawiera kod analizy i reguły domyślne napisane przez nas. Indeks liczony z plików gry powstaje lokalnie i jest odtwarzalny.
- **Użycie:** generator pyta o regułę (`library_query {"rule": "uv_scale", "material": "…"}`) i dostaje wartość ze źródłem i licznością próby. Bez indeksu używa wartości domyślnej i zaznacza to w raporcie.
- **Światy użytkownika z modów:** analiza lokalna jest dozwolona, a eksport indeksu poza komputer wymaga świadomej decyzji użytkownika.

## 11. GUI i pędzle

Panel ma kartę „WorldBuilder”: formularz, mapa planu, lista problemów, przyciski planowania, zastosowania, kontroli i przejść postaci. Przejścia od problemu do miejsca jeszcze nie ma.

Pędzel potrzebuje obrazu w ułamku sekundy, a kompilacja siatki trwa kilkadziesiąt sekund. Dlatego projekt rozdziela trzy rzeczy:

1. **wskazanie:** `pick` daje punkt świata pod kursorem;
2. **podgląd pociągnięcia:** nakładka 2D na klatce, docelowo ruch wierzchołków w siatce działającej gry (nowe polecenie wtyczki, **niesprawdzone**);
3. **utrwalenie:** po zakończeniu malowania jedna kompilacja i jedna rewizja.

## 12. DevBridge

Integracja jest adapterem w `playtest`, a nie zależnością. Bez DevBridge działają przejścia postaci z wtyczki ZenBridge. Z DevBridge (osobna instalacja gry, protokół plikowy JSON) dochodzą nawigacja z omijaniem przeszkód, użycie obiektów, dialogi, walka i pomiar czasu klatki. Adapter przyjmuje te same `routes` z planu i zwraca wynik w tym samym formacie, więc agent nie musi wiedzieć, który wykonawca pracował.

## 13. Dane i równoległość

- Dwa procesy programu nie mogą używać jednego `work_dir`: drugi kasowałby pierwszemu pliki sesji [E7]. **Zrobione:** program blokuje katalog (`workdir.py`), a drugi kończy się kodem 2 i błędem `work_dir_in_use` z numerem procesu, który go trzyma. Blokada znika także po zabiciu programu.
- Generowanie planu jest niezależne od gry i może działać w osobnym procesie. Kompilacje idą po kolei, bo kopia gry jest jedna.
- Pliki pośrednie mają stałe nazwy i znikają po użyciu, zgodnie z zasadami dysku w [AGENTS.md](../../AGENTS.md).

## 14. Decyzje właściciela

**2026-12-28:**

- **Push:** zgoda na regularny, zwykły push gałęzi `development/1.5-worldbuilder`. Bez zmian w `main` i w wydaniach 1.0.
- **Biblioteki:** opcjonalne biblioteki open source, w tym Manifold, są dopuszczone, jeśli użycie jest uzasadnione technicznie, licencja zgodna, a instalacja możliwie prosta.
- **Tekstury:** projekt może tworzyć własne tekstury, także proceduralne, w stylistyce Gothica: tekstury na CC0, generatory na MIT. Bez chronionych zasobów gry i ich przeróbek.
- **Kierunek:** pełna roadmapa. Poprawiać generatory, a nie pojedynczą wyspę, i sprawdzać je na nieużywanych wcześniej ziarnach.

Otwarte:

1. **Nazwa i rozszerzenie pliku towarzyszącego** oraz to, czy ma być domyślnie dołączany do kopii zapasowych moda.
