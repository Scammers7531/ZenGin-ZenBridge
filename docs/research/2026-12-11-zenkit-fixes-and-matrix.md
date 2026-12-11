# Badanie: poprawki zapisu ZenKit, 180 eksportów i 104 wywołania UI, macierz funkcjonalności

[English summary](2026-12-11-zenkit-fixes-and-matrix.en.md) · Data: 2026-12-11
Poprzednie części: [ZenKit i światy](2026-12-11-zenkit-worlds.md), [przyczyny i natywny zapis](2026-12-11-native-save-spacernet.md)

**Oznaczenia:** **potwierdzone** (wynik na danych, z procedurą) · **test statyczny** (kod, nagłówki) · **hipoteza** (bez testu).

**Stan wykonania:** poprawki ZenKit w kopii badawczej i pełny round-trip na 6 światach (potwierdzone). Instalacja Union runtime i testy w silniku **nie zostały wykonane**; wymagają decyzji właściciela (sekcja 7).

## 1. Poprawki zapisu ZenKit (kopia badawcza)

Oryginał `reference/ZenKit` pozostał nietknięty. Zmiany są w `build/research/zenkit-src` i w pliku łatki [`research/zenkit-probe/zenkit-write-fixes.patch`](../../research/zenkit-probe/zenkit-write-fixes.patch) (12 plików; zawiera też łatkę `strftime` dla MSVC).

| # | Przyczyna (z [poprzedniej części](2026-12-11-native-save-spacernet.md)) | Poprawka | Plik |
|---|---|---|---|
| 1 | Geometria NK: indeksy wielokątów z tablicy po triangulacji | `Mesh::save` zapisuje `polygon_vertex_indices` i `polygon_feature_indices` (jak G1) | `src/Mesh.cc` |
| 2 | Bitpole `dataRaw` zCVob: zła kolejność operatorów przy odczycie, złe przesunięcia przy zapisie | odczyt `(bit1 & mask) >> 7`; zapis `anim_mode & 3 << 7`, `bias << 9` | `src/vobs/VirtualObject.cc` |
| 3 | `colorAniList`: `ostringstream::clear()` nie czyści treści | `os.str(std::string{})` przed ponownym użyciem | `src/vobs/Light.cc` |
| 4 | Błędne klucze: zCVobSound (`sndVolume`) | przywrócone nazwy pól z komentarzy odczytu | `src/vobs/Sound.cc` |
| 5 | Błędne klucze: zCMover (`autoLinkEnabled`), `numTargets` | `touchBlockerDamage`, `stayOpenTimeSec`, `moverLocked`, `numTarget` | `src/vobs/Trigger.cc` |
| 6 | `childsN` zerowane dla każdego korzenia | jeden licznik globalny, start 1 (`childs0` = liczba korzeni); nowa funkcja `save_vob_forest` | `src/world/VobTree.cc`, `src/World.cc`, `include/zenkit/world/VobTree.hh` |
| 7 | Wersje obiektów wizualizacji = 0 zamiast 64513 (G2) | `get_version_identifier` dla `VisualMesh`, `VisualMultiResolutionMesh`, `VisualDecal` | `src/vobs/VirtualObject.cc`, nagłówek |

Łatka nie zmienia odczytu poza bitpolem i nie zmienia formatu archiwum. Wersje G1 dla pozycji 7 nie były sprawdzane (zwracają jak dotąd 0).

## 2. Wyniki round-trip po poprawkach

Procedura: `research/zenkit-probe/run-roundtrip.ps1` dla 6 światów (BIN_SAFE). Wejście zweryfikowane SHA-256 przed i po. Wyniki w `logs/zenkit-probe-fixed/`, wyjścia w `sandbox/worlds/roundtrip-fixed/` (nie publikować). Porównanie niezależnym czytnikiem `bsdump` (wpisy, pliki MeshAndBsp). Liczba różniących się linii zrzutu:

| Świat | Wejście [B] | Wyjście [B] | Różniące się linie (przed) | Różniące się linie (po) | Pozostałe klucze |
|---|---|---|---|---|---|
| NK OLDWORLD | 15 054 355 | 15 054 432 | 15 158 | **63** | locked 51, moveable 5, colorAniList 2, chunki |
| NK ADDONWORLD | 45 228 300 | 45 228 518 | 20 249 | **73** | locked 48, colorAniList 16, originalPose 2 |
| NK NEWWORLD | 75 387 729 | 75 387 880 | 43 148 | **235** | locked 131, dataRaw 49, originalPose 23, kamera 23 |
| G2 OLDWORLD | 14 939 081 | 14 939 160 | nie mierzono | **63** | locked 51, moveable 5, colorAniList 2 |
| G2 NEWWORLD | 68 734 339 | 68 734 454 | nie mierzono | **219** | locked 124, dataRaw 49, kamera 20, originalPose 20 |
| G2 DRAGONISLAND | 17 136 793 | 17 136 850 | nie mierzono | **110** | originalPose 34, kamera 34, locked 19, dataRaw 14, focusOverride 4 |

Wszystkie 6 światów: odczyt bez błędów; 0 ostrzeżeń; liczba VObów, hierarchia, WayNet (punkty i krawędzie), wierzchołki, cechy, indeksy wielokątów, materiały, lightmapy i BSP zgodne z oryginałem (**potwierdzone**, sekcja PASS w logach).

### Klasyfikacja pozostałych różnic

| Klucz / obszar | Liczba | Klasyfikacja | Uzasadnienie |
|---|---|---|---|
| `locked`, `moveable`, `focusOverride` (bool) | do 131 | **reprezentacja** | oryginał `4294967295` (0xFFFFFFFF), zapis `1`. Silnik traktuje wartość niezerową jako prawdę (**hipoteza**, do sprawdzenia w silniku) |
| `colorAniList` | do 16 | **reprezentacja** | oryginał zapisuje skalę szarości (`192 215 181`), ZenKit zapisuje krotki RGB `(192 192 192)`; wartości te same (**potwierdzone** po odczycie) |
| Chunk B000 (data), B020 (materiały), B026 (lightmapy kolejność), RAW MeshAndBsp | po 1 | **reprezentacja / do wyjaśnienia** | B000 to data i użytkownik. B020 jest dłuższy o ok. 58 B (nagłówek archiwum BINARY), co daje ostrzeżenie `1 bytes overflowed in section b020` przy ponownym odczycie. B026 zmienia kolejność współdzielonych tekstur (`unordered_map`) |
| Chunk C000 (BSP) | po 1 | **do wyjaśnienia** | ta sama długość, inny skrót; zawartość nie była rozbierana |
| `dataRaw` (zCVob, packed) | 14–49 | **otwarte, możliwa utrata** | po poprawce bitpola nadal różnią się rekordy. Wymaga porównania bajtów 83-bajtowego rekordu (nie zrobione) |
| `originalPose` i nagłówek `zCCamTrj_KeyFrame` | 20–34 | **otwarte** | różnica wersji obiektu w nagłówku (np. 31489 vs 52224) i zawartości macierzy; wymaga sprawdzenia w G2 |
| Pass 2 ≠ pass 1 | wszystkie | **otwarte** | flaga `pass2_identical_to_pass1_dump` = false. Prawdopodobnie te same pozycje co wyżej; nie sprawdzone pozycja po pozycji |

**Wniosek:** rzeczywiste utraty z poprzedniego badania (geometria NK, bitpole zCVob dla `bias`/`ambient`/`animMode`, `colorAniList`, błędne klucze, numeracja `childsN`, wersje wizualizacji) zostały naprawione dla wszystkich 6 światów **z wyjątkiem** `dataRaw` i pozycji kamery, które pozostają otwarte. Po poprawkach zapis jest **bliski** bezstratnemu; nie jest jeszcze dowiedziony jako bezstratny.

## 3. Pięć przyczyn, które nie zostały naprawione

1. `dataRaw` (rekordy packed) — do zbadania bajt po bajcie.
2. Pozycja kamery `originalPose` i wersja nagłówka `zCCamTrj_KeyFrame`.
3. Bool `0xFFFFFFFF` → `1` (reprezentacja; wymaga testu w silniku).
4. Ostrzeżenie `b020` i zmiana długości nagłówka archiwum materiałów.
5. Brak potwierdzenia w silniku: żaden z zapisów nie został otwarty w Spacerze ani w grze.

## 4. 180 eksportów SpacerNET_Union (`Extern_*`)

Liczba: **180** wg ponownego zliczenia wzorcem `__declspec(dllexport)` w `Export.cpp` (wcześniej podano 181; różnica wynika z innego wzorca). Pogrupowanie po funkcji (**test statyczny**):

| Grupa | Liczba | Co robi | Zakres dla ZenBridge |
|---|---|---|---|
| Edycja VObów (właściwości, tworzenie, rodzic, BBox) | 26 | `ApplyProps`, `CreateItem`, `RemoveVob`, `MakeGlobalParent`, `SetBBox`… | **rdzeń**: odpowiednik w planie zmian + natywny backend dla klas bez schematu |
| Mover i kamera (klucze, odtwarzanie) | 32 | `SetToKeyPos`, `InsertNewSplineKey`, `CameraRun`, `SetTime`… | offline: model danych i edycja kluczy; natywnie: odtwarzanie i podgląd |
| Zaznaczanie i przesuwanie (multi-select, undo) | 21 | `MoveSelectedVobs`, `UndoSelectionMove`, filtry | **nie dla agentów** w tej postaci; zastąpi plan operacji z cofaniem |
| Materiały i filtry | 16 | `FillMat*`, `MatFilter*`, `SetUV_Settings`, `UV_FindErrors` | offline: odczyt i raport; natywnie: poprawki UV |
| Ustawienia, klawisze, tłumaczenia | 12 | `GetSetting*`, `SetSetting*`, `GetIniKey` | **nie** (konfiguracja GUI) |
| Stan okna, diagnostyka | 12 | `PrintRed`, `Exit`, `IsGothic_1`, `RenderSelectedVob` | **nie** (GUI i diagnostyka) |
| Efekty cząsteczkowe (PFX) | 12 | `CreatePFX`, `RenderPFX`, `PfxEditor*` | odczyt offline; edycja natywnie w razie potrzeby |
| Wyszukiwanie vobów | 9 | `SearchVobs`, `PrepareSearchEntry`, `GetClassFields` | **tak**: wyszukiwanie po schemacie klas (offline) |
| Światła (presety) | 9 | `Light_AddPreset`, `Light_ApplyChanges`… | offline: dane presetów; kompilacja światła natywnie |
| Otwieranie/zapis/scalanie świata | 15 | `LoadWorld`, `SaveWorld`, `MergeZen`, `SaveVobTree`… | **rdzeń** zapisu; natywny zapis jako weryfikacja |
| Kompilacja BSP i światła | 6 | `CompileWorld`, `ComplileLight`, `AnalyseWaynet` | **natywnie** (wymaga silnika) |
| Waynet | 4 | `CreateWaypoint`, `ConnectWP`, `DisconnectWP` | **tak**: graf offline, zapis przez ZenKit |
| Dźwięk i muzyka | 6 | `PlaySound`, `PlayMusic`, `StopAllSounds` | nie (odtwarzanie) |
| Makra | 3 | `RunMacrosCmd`, `AddMacrosCmd` | wzorzec dla CLI (scenariusze) |
| Spawn NPC | 5 | `Spawn_*` | natywnie; offline tylko odczyt |

## 5. 104 wywołania zwrotne interfejsu C# (`GetProcAddress`)

Kierunek: plugin C++ **wywołuje** te funkcje z DLL interfejsu (`SpacerUnionInterface.dll`). Nie są to funkcje edycji. Grupy (**test statyczny**):

| Grupa | Liczba | Znaczenie dla ZenBridge |
|---|---|---|
| Listy i drzewa (wypełnianie, sortowanie, katalogi klas) | 55 | do pominięcia: ZenBridge nie ma GUI |
| Okna, pasek postępu, menu, dialogi, komunikaty | 32 | do pominięcia; `GetConfirmWindowYesNo` i ostrzeżenia VDF mogą wymagać stubów (bezobsługowe) |
| Kamera, mover i trigger (formularze kluczy) | 24 | do pominięcia; odpowiedniki w modelu danych |

**Wniosek:** z 104 wywołań zwrotnych ZenBridge potrzebuje **0 funkcji UI**. Wystarczy plugin z własnym kanałem (np. JSON przez plik lub pipe), a wywołania `GetProcAddress` zastąpić pustymi stubami albo pominąć w gałęzi bezgłowej. Ta teza wymaga testu w silniku (sekcja 7).

## 6. Mechanizm ASCII_PROPS jako uniwersalny interfejs edycji

- **Odczyt (potwierdzone w kodzie):** `SpacerApp::SelectObject` tworzy `zCArchiver` przez `zarcFactory->CreateArchiverWrite(zARC_MODE_ASCII_PROPS, FALSE, 0)`, wywołuje `WriteObject(object)` i przekazuje tekst do UI (`SetProperties` → `AddProps`).
- **Zapis (potwierdzone w kodzie):** `SpacerApp::ApplyProps` tworzy `CreateArchiverRead(&zCBuffer, 0)` i wywołuje `ReadObject(current_object)`. Obsługiwane są VOby, materiały (`matSelectedInTree`) i wybrana klasa.
- **Format linii (test statyczny w ZenKit, `WriteArchiveAscii::write_entry`):** `nazwa=typ:wartość`, np. `locked=bool:1`. Typy: `int`, `float`, `bool`, `string`, `enum`, `vec3`, `raw` i obiekty zagnieżdżone z nagłówkiem `[% klasa wersja indeks]`.
- **Zaleta dla agentów:** jeden mechanizm dla każdej klasy silnika, także zarejestrowanej przez mody. Nie trzeba pisać kodu per klasa.
- **Ograniczenia (hipotezy do testu):**
  - Silnik zapisuje tylko pola, które klasa deklaruje w `Archive` (nie pola modów niezarejestrowane).
  - `ReadObject` może nadpisać pola niewidoczne w tekście (np. wskaźniki i pola runtime), więc zmiana musi być walidowana po wczytaniu.
  - Zmiana pozycji i nazwy wymaga osobnej ścieżki (Spacer robi `HandleVobTranslation` i przepisuje nazwę), bo sama właściwość nie aktualizuje struktur przestrzennych (**test statyczny**: `ApplyProps`, gałąź `posChanged`).
- **Wniosek:** ASCII_PROPS nadaje się na **uniwersalny interfejs odczytu właściwości** dla agentów (przez natywny backend). Dla zapisu offline te same nazwy pól mogą być mapowane w ZenKit, ale tylko dla klas z modelem (ZenKit obejmuje G2 i NK).

## 7. Decyzja: instalacja Union runtime i testy w silniku (punkty 3–4 zlecenia)

**Stan: nie wykonano.** Ustalenia po weryfikacji źródeł (**test statyczny**):

- **Union API** (`reference/apis/union-api`, BSD-3, Gratt & Union Team): to **kod źródłowy** (C++17, CMake). Nie ma w repozytorium gotowej biblioteki DLL ani loadera.
- Do zbudowania potrzebne są **podmoduły z GitHub**: Detours (Microsoft), zlib, ogg, vorbis. Każdy wymaga zgody na pobranie (źródło, rozmiar, licencja).
- **Gothic API** (BSD-3) jest użyteczne bez zmian, ale wykonanie Union w grze wymaga zgodnego `Gothic2.exe` 2.6 (`game/System/Gothic2.exe`, potwierdzona wersja 2.6 (fix)).
- **SpacerNET_Union** wymaga `v140_xp` (brak w systemie) i plików z wydania binarnego (`zwe_controller.dll`, `SpacerNET.patch`), dostępnych tylko z SpacerNET.mod.
- **Zgodnie z zleceniem** (punkt 9) nie instalujemy starych zestawów kompilatora tylko po to, by zbudować cały Spacer.NET.

**Propozycja:** zbudować minimalny test harness na Union API (x86, istniejący MSVC 14.44 i CMake, bez `v140_xp`), który tylko wczytuje świat przez `oCGame::LoadGame` i zapisuje go przez `SaveWorld`. Wymaga to zgody na pobranie czterech podmodułów z GitHub i wykonania testu w `game/` (kopia testowa, z kopią zapasową) z uruchomieniem `Gothic2.exe`. Dopiero wtedy da się zmierzyć, czy silnik czyta wynik ZenKit bez zmian i czy wynik natywny jest bajtowo zgodny.

## 8. Podział operacji: backend offline, natywny, oba

| Operacja | Offline (ZenKit + ZenBridge) | Natywnie (Union, x86) | Uwagi |
|---|---|---|---|
| Odczyt, struktura, zapytania, statystyki | ✔ | – | zalecane offline |
| Walidacja referencji, WayNet, hierarchii | ✔ | ✔ | natywnie jako weryfikacja |
| Diff dwóch światów | ✔ | – | bsdump i rozszerzenie |
| Edycja właściwości znanych klas | ✔ (po poprawkach) | ✔ | ZenKit dla G2/NK |
| Edycja właściwości dowolnej klasy | – | ✔ (ASCII_PROPS) | jedyna droga dla modów |
| Tworzenie/usuwanie VObów | ✔ (model) | ✔ (silnik ustawia domyślne) | różnice domyślnych wartości do sprawdzenia |
| Kompilacja BSP | – | ✔ | wymaga silnika |
| Oświetlenie (`GenerateStaticWorldLighting`) | – | ✔ | wymaga silnika |
| Zapis ZEN | ✔ (po poprawkach, bez gwarancji) | ✔ (referencyjny) | oba, porównane diffem |
| Podgląd, odtwarzanie kamery | – | ✔ | poza zakresem agentów |
| Wyszukiwanie, filtry, raporty | ✔ | – | |
| Analiza VFS i zasobów | ✔ (ZenKit VFS, GothicVDFS) | ✔ (VDFS silnika) | |

## 9. Plan pierwszej głównej wersji ZenBridge (bez implementacji)

Cel: **ZenBridge v1** jako CLI dla agentów AI, które czyta, waliduje, edytuje i zapisuje światy ZEN (NK/G2), z backendem natywnym dla operacji wymagających silnika. Bez GUI. Zgodnie z zleceniem nie zaczynamy implementacji przed zatwierdzeniem.

| Milestone | Zawartość | Kryterium odbioru |
|---|---|---|
| M0 — decyzje | zatwierdzenie architektury (hybryda), licencja, język, zgoda na Union runtime | pisemna decyzja właściciela |
| M1 — rdzeń offline (odczyt) | CLI x64, JSON, odczyt ZenKit, zapytania, schemat VObów | 6/6 światów; wynik zgodny z bsdump |
| M2 — zapis offline | poprawki ZenKit upstream lub łatka, round-trip, diff | diff = tylko pozycje zaakceptowane w sekcji 2 |
| M3 — backend natywny (minimalny) | harness Union: LoadGame, SaveWorld, ApplyProps (ASCII_PROPS) | test w grze na kopii, wynik = oryginał + zmiany |
| M4 — plan zmian | operacje (utwórz, usuń, przenieś, ustaw właściwość, połącz WayNet), walidacja, cofanie | scenariusze testowe z oczekiwanym diffem |
| M5 — kompilacja i światło | wywołania `CompileWorld` i `GenerateStaticWorldLighting` przez backend | porównanie z Spacerem na tej samej kopii |
| M6 — stabilizacja | dokumentacja, testy regresji, licencje (THIRD_PARTY_NOTICES) | przegląd i zgoda właściciela |

Ryzyka: poprawki ZenKit mogą być niewystarczające (pozycje z sekcji 3); silnik może normalizować dane; integracja z grą wymaga x86; testy w grze wymagają zgody na uruchamianie Gothica.

## 10. Macierz funkcjonalności istniejących projektów

Dla każdej funkcji: najlepsza dostępna implementacja, źródło, zależności, licencja, integracja i metoda testowania.

| Funkcja | Najlepsza implementacja | Źródło w `reference/` | Zależności | Licencja | Integracja | Test |
|---|---|---|---|---|---|---|
| Odczyt ZEN BIN_SAFE/ASCII/BINARY | ZenKit | `ZenKit` | libsquish | MIT | biblioteka C++ | 6 światów, bsdump |
| Zapis ZEN offline | ZenKit po poprawkach (łatka) | `ZenKit` + `zenkit-write-fixes.patch` | j.w. | MIT | j.w. | round-trip, diff |
| Niezależny czytnik i diff | bsdump (prototyp ZenBridge) | `research/zenkit-probe` | brak | własny | narzędzie | porównanie z ZenKit |
| VFS (VDF) | ZenKit VFS / GothicVDFS | `tools/local` (lokalnie) | – | MIT / BSD-3 | biblioteka lub CLI | SHA-256 przed i po |
| Zapis referencyjny i kompilacja | Spacer.NET / Union (natywny) | `SpacerNET_Union`, `UnionProject` (brak licencji) | Union, x86 | MIT (Spacer.NET); UnionProject bez licencji | plugin | test w grze |
| Edycja właściwości (ogólna) | ASCII_PROPS (silnik) | `SpacerNET_Union/SpacerApp.cpp` | Union | MIT (wzorce) | plugin | odczyt/zapis w grze |
| Nagłówki klas silnika | Gothic API | `apis/gothic-api` | – | BSD-3 | nagłówki | kompilacja |
| Framework pluginów | Union API | `apis/union-api` | Detours, zlib, ogg, vorbis | BSD-3 | biblioteka | build i test w grze |
| Edytor GUI | Spacer.NET | `SpacerNET_Interface` | .NET 4.0, x86 | MIT | – | nie dotyczy agentów |
| Edytor pojedynczych zasobów | Phoenix Studio | `phoenix-studio` | CLI11, fmt | BSD-3 / MIT-podobna | do sprawdzenia | do sprawdzenia |
| Edytor AST World Editor | – | `AST-World-Editor` | – | **brak licencji** | – | nie używać |

## 11. Otwarte pytania do właściciela

1. Czy zatwierdzić instalację Union runtime przez zbudowanie `union-api` z czterema podmodułami z GitHub (potrzebna zgoda na pobranie każdego, z podaniem źródła i rozmiaru)?
2. Czy zgadzasz się na uruchomienie `game/System/Gothic2.exe` w kopii testowej w celu testu natywnego zapisu (wymaga kopii zapasowej `game/`)?
3. Czy poprawki ZenKit mają być zgłoszone upstream (wymaga zgody na publiczne PR w cudzym repozytorium)?
