# Badanie: przyczyny różnic zapisu ZenKit, natywny zapis ZenGin i Spacer.NET

[English summary](2026-12-11-native-save-spacernet.en.md) · Data: 2026-12-11 · Poprzednie badanie: [ZenKit i światy](2026-12-11-zenkit-worlds.md)

**Zakres:** analiza kodu źródłowego (tylko do odczytu) ZenKit 1.3.0 (`b2fb9e19`), SpacerNET_Union (`5b83682d`), SpacerNET_Interface (`d5dac5bb`) oraz nagłówków Gothic/Union API w `reference/`. Nie uruchamiano Gothica ani Spacera. Oznaczenia rzetelności zgodnie z [AGENTS.md](../../AGENTS.md): **potwierdzone** / **test statyczny** / **hipoteza**.

## 1. Wnioski w skrócie

1. Wszystkie różnice zapisu ZenKit z poprzedniego badania mają **konkretne, wskazane przyczyny w kodzie**. To kilkanaście lokalnych błędów (kilka do kilkudziesięciu linii każdy), a nie wada projektu biblioteki. **Test statyczny** + zgodność z pomiarami round-trip (**potwierdzone** na danych).
2. Prawdziwa utrata danych występuje w 5 miejscach: geometria wielokątów NK, bitpole `dataRaw` (bias/ambient/animMode), `colorAniList`, błędne nazwy kluczy (przy odczycie przez silnik) i pomijanie nieznanych klas VObów. Reszta to zmiany reprezentacji, numeracji i identyfikatorów.
3. **Własna bezstratna warstwa zapisu nie jest przesądzona.** Realna alternatywa: ZenKit + poprawki (najlepiej upstream) + weryfikacja niezależnym czytnikiem. Do operacji wymagających silnika (kompilacja BSP, światło, edycja geometrii) potrzebny jest natywny zapis ZenGin.
4. SpacerNET_Union ma kompletny, natywny mechanizm otwierania, edycji i zapisu światów. Opiera się na funkcjach silnika (`oCGame::LoadGame`, `oCGame::SaveWorld`, `zCArchiverFactory` z trybem `zARC_MODE_ASCII_PROPS`, `zCObject::CreateNewInstance`, `zCWorld::CompileWorld`, `GenerateStaticWorldLighting`). Udostępnia **181 funkcji eksportowanych** (`Extern_*`) i oczekuje **104 wywołań zwrotnych** od DLL interfejsu.
5. Najbardziej obiecujący kierunek dla „Spacera dla agentów” to architektura hybrydowa: **rdzeń offline (ZenKit) do odczytu, analizy, walidacji i prostych zmian VObów oraz natywny backend ZenGin (Union, x86) do kompilacji, światła i zapisu referencyjnego**. Backend można zbudować bez forka Spacer.NET (sekcja 5). Decyzja należy do właściciela.

## 2. Przyczyny różnic zapisu ZenKit (punkt 1 zadania)

Odczyt ZenKit czyta wpisy **pozycyjnie** i ignoruje nazwy kluczy. Silnik ZenGin w BIN_SAFE szuka wpisów **po nazwie**: `zCArchiverBinSafe::ResolveAndPosEntry(char const*)`, `stringHashMap`, flagi `warnEntryNotFound`/`warnWrongEntryOrder` w `zArchiver2.h` Gothic API. Wniosek: błędna nazwa klucza jest niewidoczna dla ZenKit, ale silnik najprawdopodobniej nie znajdzie wpisu i zostawi wartość domyślną (**hipoteza** oparta na teście statycznym nagłówków; wymaga testu w silniku).

| # | Objaw (z round-trip) | Przyczyna w kodzie ZenKit | Klasyfikacja |
|---|---|---|---|
| 1 | Geometria NK: indeksy wielokątów przesunięte od trójkąta 2619 (OLDWORLD), narastają z każdym zapisem | `Mesh::save` (`src/Mesh.cc`, gałąź G2) zapisuje `polygons.vertex_indices[poly.index_offset+i]`, czyli tablicę **po triangulacji**. `index_offset` wskazuje jednak na tablicę oryginalną `polygon_vertex_indices`. Od pierwszego wielokąta o więcej niż 3 wierzchołkach indeksy pochodzą z niewłaściwych miejsc. G1 używa właściwej tablicy. | **Rzeczywista utrata danych** (geometria) |
| 2 | `dataRaw` zCVob przekodowany; po ponownym odczycie zmienione `bias`/`ambient` (1 171 / 1 937 / 5 029 VObów) | `VirtualObject::save` (`src/vobs/VirtualObject.cc`): `bias` zapisany z przesunięciem `<<13` (odczyt `>>9`) i nachodzi na bit `ambient` (14); `anim_mode` zapisywany jako `(mode & 2) << 7`. W odczycie jest błąd priorytetu operatorów: `bit1 & 0b110000000u >> 7u`. | **Rzeczywista utrata danych** (bias, ambient, tryb animacji wizualizacji) |
| 3 | `colorAniList` z prefiksem „1 ”; po drugim zapisie fałszywy kolor `(1 1 1)` | `VLight::save` (`src/vobs/Light.cc`): ten sam `ostringstream` służy do `rangeAniScale` i `colorAniList`, a `os.clear()` czyści tylko flagi błędów, nie treść. Zawartość `rangeAniScale` trafia na początek `colorAniList`. | **Rzeczywista utrata danych** (animacja koloru świateł) |
| 4 | zCVobSound: 9 kluczy jako `sndVolume` | `VSound::save` (`src/vobs/Sound.cc`): wszystkie pola zapisane z kluczem `"sndVolume"` (kopiuj-wklej). Wartości i kolejność są poprawne. | Identyfikatory; dla silnika **prawdopodobna utrata** (hipoteza) |
| 5 | zCMover: `touchBlockerDamage`, `stayOpenTimeSec`, `moverLocked` jako `autoLinkEnabled` | `VMover::save` (`src/vobs/Trigger.cc`, l. 138–141) | j.w. |
| 6 | zCTriggerList: `numTargets` zamiast `numTarget` | `VTriggerList::save` (`src/vobs/Trigger.cc`, l. 222) | j.w. |
| 7 | `childsN` numerowane inaczej | `save_vob_tree` (`src/world/VobTree.cc`) zeruje licznik `n` dla każdego korzenia, więc numeracja jest lokalna zamiast globalnej. | Identyfikatory; skutek w silniku: hipoteza |
| 8 | Wersje obiektów wizualizacji `0` zamiast `64513` | Klasy wizualizacji (`zCProgMeshProto`, `zCDecal`, `zCMesh`, …) nie nadpisują `get_version_identifier`, więc działa domyślne `Object::get_version_identifier` → `0` (`src/Object.cc`). | Identyfikatory/wersjonowanie; skutek w silniku: hipoteza |
| 9 | Chunk B020 (materiały) +50 B, ostrzeżenie „1 bytes overflowed” | Materiały zapisywane przez osobne archiwum BINARY. `write_header()` wołane na końcu nadpisuje nagłówek o innej długości niż oryginał (data, użytkownik). | Serializacja; wymaga dalszego sprawdzenia, czy silnik czyta poprawnie |
| 10 | B026 (lightmapy) — inna kolejność tekstur | `std::unordered_map` w `Mesh::save`: kolejność współdzielonych tekstur zależy od skrótów wskaźników. Indeksy są spójne. | Kolejność/reprezentacja, bez utraty |
| 11 | B000 (data), nagłówek archiwum | Bieżąca data i zmienna `USER`/`USERNAME` | Reprezentacja, bez utraty |
| 12 | `bool 0xFFFFFFFF` → `1` | `WriteArchiveBinsafe::write_bool` normalizuje wartość | Reprezentacja, bez utraty |
| 13 | `zCCamTrj_KeyFrame` — nagłówek obiektu i `originalPose` | Inny opis obiektu (nazwa/wersja/indeks); `originalPose` zapisywany jako surowa macierz 4×4 z pamięci | Do zbadania (dotyczy kilku obiektów w NEWWORLD/ADDONWORLD) |
| 14 | Brak różnicy w danych, ale ryzyko dla modów | `parse_vob_tree` pomija nieznaną klasę **z całym poddrzewem**, a `skip_object` porzuca nieobsługiwane obiekty | **Rzeczywista utrata** dla światów z klasami modów; w światach G2 NK nie wystąpiła (potwierdzone liczbami obiektów) |
| 15 | — | `World::save` zapisuje `spawnFlags` przez `write_bool` (dotyczy tylko zapisów gry) | Poza zakresem światów edytora |

**Wniosek do punktu 1:** wszystkie błędy 1–9 da się poprawić lokalnie. Łatki są małe i mieszczą się w modelu MIT, nadają się do zgłoszenia upstream. Po poprawkach trzeba powtórzyć round-trip i porównać bsdump: oczekiwane różnice to tylko pozycje 10–12 (**hipoteza** do sprawdzenia).

## 3. Natywny mechanizm Spacer.NET (punkty 2–3)

SpacerNET_Union to plugin Union (C++, Win32/x86, `v140_xp`) ładowany do **Spacer2.exe 2.6 (mod)**. Sprawdza wersję pliku wykonywalnego w `CGameManager::Init_Spacer` (`Spacer_Init.cpp`). Frontend SpacerNET_Interface (C#, .NET 4.0, x86) ładuje się jako `SpacerUnionInterface.dll`. Własny kod pluginu: 89 plików, ok. 0,93 MB (bez nagłówków silnika).

| Funkcja | Pliki i funkcje SpacerNET_Union | Funkcje silnika ZenGin |
|---|---|---|
| Otwieranie świata | `World.cpp`: `SpacerApp::LoadWorld`, `WorldPreLoad`, `WorldAfterLoad`, `LoadMesh`, `MergeMesh`, `MergeZen` | `oCGame::LoadGame(-2, name)`, `zCWorld::LoadWorld(name, zWLD_LOAD_EDITOR_UNCOMPILED)`, `zCWorld::MergeVobSubtree(..., zWLD_LOAD_MERGE_ADD)` |
| Zapis świata | `World.cpp`: `SpacerApp::SaveWorld` → `HandleWorldBeforeSave` → `SaveFile` → `HandleWorldAfterSave` | `oCGame::SaveWorld(name, zWLD_SAVE_EDITOR_COMPILED / _UNCOMPILED, …)` |
| Zapis/odczyt poddrzewa VObów | `SpacerApp::SaveVobTree`, `OpenVobTree` | `zCWorld::SaveVobSubtree`, `MergeVobSubtree` |
| Edycja właściwości (ogólna, dla każdej klasy) | `SpacerApp.cpp`: `SelectObject` (odczyt), `ApplyProps` (zapis) | `zarcFactory->CreateArchiverWrite(zARC_MODE_ASCII_PROPS)` + `WriteObject(obj)` → tekst; `CreateArchiverRead(zCBuffer)` + `ReadObject(obj)` → obiekt |
| Tworzenie VObów | `CreateVobs.cpp` | `zCObject::CreateNewInstance(className)`, `zCWorld::AddVob`, `AddVobAsChild` |
| Usuwanie | `CreateVobs.cpp`: `RemoveVob`, `OnRemoveVob` | `zCWorld::RemoveVobSubtree`, `zCWayNet::DeleteWaypoint` |
| WayNet | `CreateVobs.cpp`, `Waynet.cpp` | `zfactory->CreateWaypoint`, `zCWayNet::InsertWaypoint`, połączenia przez `Extern_ConnectWP`/`DisconnectWP` |
| Kompilacja świata i światła | `World.cpp`: `DoCompileWorld`, `DoCompileLight`; `World_Compile.cpp`, `World_CompileLight.cpp` (haki poprawiające `MergeMesh`, `GetPolyNeighbours`, `MarkOccluderPolys`, `CalcVertexNormals`) | `zCWorld::CompileWorld(zBSP_MODE_INDOOR/OUTDOOR, …)`, `zCWorld::GenerateStaticWorldLighting(…)` |
| Mover, trigger, kamera, światła | `Trigger.cpp`, `CameraManager.cpp`, `SpacerApp.cpp` (presety świateł) | klasy silnika (`zCMover`, `zCCSCamera`, `zCVobLight`) |
| Automatyzacja | `Macros.cpp` (`MT_COMPILE_*`, `MT_SAVE_WORLD_BIN`, `MT_SAVE_MESH`, …) | j.w. |
| Interfejs C ↔ C# | `Export.cpp` (181 × `Extern_*`, parametry przez stos `Stack_Push*/Peek*`), `Export_Union_DLL.cpp` | — |

**Kluczowa obserwacja (test statyczny):** edycja właściwości w Spacerze nie wymaga kodu dla poszczególnych klas. Silnik serializuje obiekt do tekstu ASCII_PROPS (`nazwa=typ:wartość`) i wczytuje go z powrotem. Ten sam mechanizm może dawać agentom ogólne API „odczytaj/ustaw właściwości obiektu” dla wszystkich klas silnika, także klas modów zarejestrowanych w skryptach i pluginach.

Zapis natywny jest **referencyjną implementacją formatu** (silnik czyta to, co sam zapisuje). Nie gwarantuje jednak bajtowej zgodności z wejściem: `HandleWorldBeforeSave` może zmieniać nazwy na wielkie litery i usuwać wizualizacje LevelCompo zależnie od opcji. Silnik może też normalizować dane przy odczycie (**hipoteza**, test w silniku wymaga zgody).

## 4. Hybryda: ZenKit do odczytu, ZenGin do modyfikacji i zapisu (punkt 5)

| Warstwa | Odpowiedzialność | Uzasadnienie |
|---|---|---|
| Rdzeń offline (x64, ZenKit) | odczyt, indeks, zapytania, walidacja, diff, raporty dla agentów; plan zmian (JSON) | szybki (NEWWORLD 1,6 s), bez gry, testowalny w CI |
| Zapis offline (ZenKit z poprawkami) | proste zmiany VObów i WayNet bez zmiany geometrii | wystarczy po poprawkach z sekcji 2; weryfikacja bsdump |
| Backend silnikowy (x86, Union, Spacer2.exe) | wykonanie planu zmian, kompilacja BSP, światło, zapis referencyjny, walidacja „czy silnik to czyta” | jedyna pełna i wierna implementacja ZenGin |

Wymiana danych: rdzeń tworzy plan operacji (utwórz/usuń/przenieś VOb, ustaw właściwości w formacie ASCII_PROPS, połącz waypointy, kompiluj, zapisz). Backend go wykonuje i zwraca wynik. Rdzeń porównuje wynik z oczekiwaniem. Uwaga: wspólne identyfikatory VObów między ZenKit a silnikiem trzeba ustalić (np. ścieżka w drzewie + nazwa + pozycja); to otwarte zagadnienie projektowe.

## 5. Adaptacja bez forka Spacer.NET (punkt 4)

| Wariant | Opis | Za | Przeciw |
|---|---|---|---|
| A. Własny plugin Union ZenBridge | Niezależny plugin x86 wywołujący te same funkcje silnika co Spacer.NET (tabela w sekcji 3); wzorce z SpacerNET_Union zaadaptowane z zachowaniem licencji MIT | pełna kontrola, interfejs dla agentów (np. potok/JSON), brak zależności od GUI | trzeba odtworzyć logikę pomocniczą (przed/po zapisie, WayNet, kamera, poprawki kompilacji) |
| B. Zastępcza DLL interfejsu | ZenBridge dostarcza własne `SpacerUnionInterface.dll` (104 funkcje zwrotne, większość jako stuby) i steruje niezmienionym pluginem przez 181 `Extern_*` | ponowne użycie całego pluginu bez modyfikacji | ścisłe sprzężenie z wewnętrznym ABI danej wersji Spacer.NET, wymaga binarnych plików z wydania (`zwe_controller.dll`, `SpacerNET.patch`) |
| C. Fork Spacer.NET | — | — | wykluczony przez założenia projektu |

Wspólne wymagania A i B: Union runtime (niezainstalowany), proces x86 Spacer2.exe/Gothic2.exe w wersji 2.6, okno i renderer silnika. Automatyzacja bez okna nie jest sprawdzona (**hipoteza**: możliwa z ukrytym oknem).

## 6. Porównanie rozwiązań (punkt 6)

| Kryterium | ZenKit (obecnie) | ZenKit + poprawki | Własna warstwa zapisu | Natywny ZenGin (plugin A) | Hybryda (rdzeń ZenKit + plugin A) |
|---|---|---|---|---|---|
| Poprawność zapisu | niska (sekcja 2) | wysoka dla VObów/WayNet (hipoteza do testu) | wysoka, kopiuje niezmienione bajty (hipoteza) | referencyjna (hipoteza do testu w silniku) | najwyższa: silnik + niezależna weryfikacja |
| Kompletność (Spacer) | odczyt pełny; brak kompilacji, światła, klas modów | j.w. | tylko archiwum; brak kompilacji i światła | pełna: kompilacja, światło, klasy modów | pełna |
| Wydajność | bardzo dobra (sekundy) | bardzo dobra | bardzo dobra | ładowanie silnika: dziesiątki sekund (hipoteza) | szybkie zapytania, wolniejsze operacje silnikowe |
| Licencja | MIT | MIT (upstream) | własna | MIT (wzorce Spacer.NET), Union/Gothic API (zob. DEPENDENCIES), pliki gry tylko lokalnie | j.w. |
| Trudność | — | niska (kilkanaście poprawek) | wysoka (pełny model BIN_SAFE/ASCII/BINARY) | średnia–wysoka (x86, Union, debug w procesie) | średnia–wysoka |
| Zależność od gry | brak | brak | brak | wymagana instalacja gry i Spacer2.exe | tylko dla operacji silnikowych |

## 7. Ile kodu można ponownie wykorzystać (punkt 7)

- **ZenKit** (MIT): cały odczyt (archiwa, VOby, mesh, BSP, WayNet, VFS). Do zapisu: istniejące klasy zapisu archiwów i obiektów po kilkunastu poprawkach. Szacunek: 80–90% potrzebnego kodu formatu (**hipoteza** oparta na przeglądzie kodu).
- **SpacerNET_Union** (MIT): wzorce wywołań silnika z `World.cpp`, `CreateVobs.cpp`, `SpacerApp.cpp` (ASCII_PROPS), `Waynet.cpp`, `World_Compile*.cpp`. To kilka tysięcy linii logiki do zaadaptowania z atrybucją. Pozostała większość kodu (szacunkowo ~70%, **hipoteza** z przeglądu nazw i zawartości plików) dotyczy GUI, renderowania pomocniczego i interakcji myszą i nie jest potrzebna agentom.
- **Union/Gothic API**: kompletne deklaracje klas i adresów silnika G2 NK (2.6) — używane bez zmian.
- **Własny kod ZenBridge**: interfejs agentów (CLI/JSON, schemat operacji), warstwa planu zmian, weryfikacja (bsdump już istnieje jako prototyp), most rdzeń ↔ backend, testy.

## 8. Kompletność środowiska (punkt 8)

| Element | Stan | Dowód |
|---|---|---|
| C++20 x86/x64 (MSVC 14.44, CMake, Ninja) | gotowe | `scripts/verify-toolchain.ps1` — potwierdzone |
| ZenKit 1.3.0 (build badawczy x64) | gotowe | build i round-trip — potwierdzone |
| Światy testowe i narzędzia VDFS | gotowe | `sandbox/worlds/MANIFEST.json` |
| MSBuild 17 (Build Tools) | obecny | vswhere — test statyczny |
| .NET Framework 4.8 runtime | obecny | rejestr: 4.8.09221 |
| Pakiet docelowy .NET Framework 4.0 (do budowy SpacerNET_Interface) | **brak** | brak katalogu Reference Assemblies |
| Zestaw narzędzi `v140_xp` (SpacerNET_Union) | **brak**; możliwe przestawienie na v143 (hipoteza) | brak VS 14.0 |
| Union runtime | **brak** | — |
| Wydanie binarne Spacer.NET (`zwe_controller.dll`, `SpacerNET.patch`) | **brak** | — |
| Spacer2.exe 2.6 (mod), Gothic2.exe 2.6 (fix) | obecne w kopii testowej `game/System` | wersje plików — test statyczny |
| G2MDK | niezainstalowany (Spacer2.exe już jest) | — |

**Ocena:** środowisko jest **kompletne dla rdzenia offline** (odczyt, analiza, zapis ZenKit z poprawkami). Dla backendu natywnego jest **niekompletne**: brakuje Union runtime i ewentualnie wydania Spacer.NET do porównań. Pakiet .NET 4.0 i v140_xp są potrzebne tylko do budowy samego Spacer.NET, a nie ZenBridge. Instalacja tych elementów wymaga zgody właściciela.

## 9. Proponowane następne kroki (bez implementacji CLI)

1. Lokalne poprawki ZenKit (kopia w `build/research/`), ponowny round-trip i diff. Oczekiwane: różnice tylko w pozycjach 10–12 tabeli z sekcji 2.
2. Za zgodą właściciela: instalacja Union runtime w kopii testowej gry i test natywny: wczytanie oryginału i wyniku ZenKit w Spacer2.exe, zapis natywny, porównanie bsdump.
3. Decyzja właściciela o architekturze (hybryda vs. sam rdzeń offline) i o zgłoszeniu poprawek upstream do ZenKit.
