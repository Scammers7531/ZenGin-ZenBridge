# Test Union 1.0m + Spacer.NET 1.60 w izolowanej kopii gry (2026-12-11)

> Zrzuty ekranu wymienione w tym dokumencie zostały 2026-12-17 bezstratnie przekonwertowane z TGA na PNG; odwołania wskazują pliki PNG.

Status: **potwierdzone** (uruchomienie i otwarcie świata w edytorze), **test statyczny** (dalsze wnioski), **hipoteza** (zapis natywny nieprzetestowany).

## Co zostało zrobione

1. **Union 1.0m** pobrany z folderu Google Drive wskazanego przez GMC (strona `gothic-modding-community.github.io/gmc/zengin/union/`). Plik lokalny: `sandbox/union-release/Union-1.0m-installer.exe` (ignorowany przez Git), 17 734 346 B, SHA-256 `49a65f04e0cd7c40b8bc9a96682bec5ac43d554f6a40c973b7aefac581f50277`.
   - Instalator to program .NET (NSIS-podobny) z osadzonym archiwum; czyta w rejestrze ścieżki Steam i GOG. **Nie został uruchomiony** w oryginalnej instalacji. Osadzone archiwum nie dało się wypakować zwykłym zip; nie wykorzystano go.
2. **Pliki Union w kopii**: zamiast instalatora skopiowano z **testbedu DevBridge** (tylko odczyt, bez zmian w DevBridge) `System/shw32.dll` (1.0.0.0, 4 396 032 B), `System/Union.patch`, `System/vdfs32g.dll` (1.0.0.1), `Data/Union.vdf`, `System/VDFS.CFG`, `System/msvcp100.dll`, `System/msvcr100.dll`. Oryginały w kopii zapisane jako `*.orig`.
   - Zgodność wersji 1.0.0.0 z wymaganiem Spacer.NET 1.60 **nie została formalnie potwierdzona** (testbed nie zawiera informacji o wersji 1.0m). Działanie w teście sugeruje zgodność.
3. **Spacer.NET 1.60 (G2NR)** z wydania GitHub (SHA-256 zweryfikowany): `SPACERUNIONNET.DLL`, `SPACERUNIONINTERFACE.DLL`, `ZWE_CONTROLLER.DLL` w `System/Autorun/`, `SPACERNET.PATCH`, `spacer_net.ini`, `Data/ModVDF/SpacerNET.mod`.
4. Kopia testowa: `sandbox/engine-test/game` (ignorowana). Oryginalny `game/` nietknięty (`shw32.dll` oryginalny SHA-256 `750ABC37…`).

## Wyniki (potwierdzone)

- **Gothic2.exe + Union + Spacer.NET uruchamia się** w kopii; okno tytułowe `Spacer.NET (1.60)`, edytor pokazuje okna Objects, Properties, VobList, Sounds, Information, Macros.
- **Pierwsze uruchomienie** Union pokazuje komunikat o zmianie ustawień systemowych (DEP, skalowanie). Union zapisał wpisy zgodności w `HKCU\...\AppCompatFlags\Layers` dla exe **w kopii** (`HighDpiAware DisableNXShowUI`). Wpis został usunięty po testach. Wpis dla exe z DevBridge pozostał nietknięty.
- **Otwarcie świata**: Spacer.NET odmawia otwarcia pliku spoza `_WORK/DATA/` ("You are trying to load a file which is not in _WORK/DATA/"). Kopia świata `OLDWORLD_TEST_IN.ZEN` (15 054 355 B, SHA-256 `618B1F7D…`) umieszczona w `sandbox/engine-test/game/_WORK/DATA/Worlds/` została **otwarta** w edytorze (tytuł `Spacer.NET (1.60) OLDWORLD_TEST_IN.ZEN`). Wczytano 1770 dźwięków.
- **Brakujące pliki bez których Union nie startuje**: `VDFS.CFG` (bez niego proces zawieszał się przed oknem), `msvcr100.dll` i `msvcp100.dll` (bez nich komunikat „nie znaleziono MSVCR100.dll”).

## Wyniki (negatywne / nierozstrzygnięte)

- **Zapis (File > Save ZEN) nie został potwierdzony.** Próba wyboru pozycji menu przez klawiaturę nie otworzyła okna zapisu. Kliknięcie współrzędnych trafiło w przycisk zamknięcia okna i edytor przestał odpowiadać ("brak odpowiedzi") przy aktywnym wczytywaniu (CPU ~600%). Proces został zakończony; żaden plik świata nie został zapisany (sprawdzono daty modyfikacji i sumę kontrolną wejścia).
- Wpisy menu File w tej wersji: Reset world, Open ZEN, Open MESH, Merge ZEN, Merge MESH, Save ZEN, Save Vobs, Save MESH, Exit. Pozycje zapisu są wyszarzone, dopóki świat nie jest załadowany.
- Okno renderowania 3D pokazuje szary obszar; zrzut GDI nie przechwytuje renderu DirectX, więc nie potwierdzono renderowania ani kamery.

## Wnioski dla natywnego backendu (testy statyczne i obserwacje)

- Do uruchomienia Union + Spacer.NET potrzebny jest zestaw: `shw32.dll`, `Union.patch`, `vdfs32g.dll`, `Union.vdf`, `VDFS.CFG`, `msvcp100.dll`, `msvcr100.dll`, plus komponenty Spacer.NET w `System/Autorun/`.
- Edytor wymaga, aby świat był w `_WORK/DATA/`. Skrypty testowe muszą to uwzględniać.
- Operacja zapisu wymaga osobnej ścieżki testowej (nowy plik w `_WORK/DATA/Worlds/`), zanim będzie można porównać wynik z oryginałem.

## Ograniczenia

- Brak zgodności Union 1.0.0.0 z 1.0m nie została zweryfikowana dokumentem wersji.
- Instalator Union 1.0m nie został uruchomiony; pliki dostarczył testbed DevBridge.
- Nie testowano renderu 3D ani zapisu.

## Następne kroki

1. Zapis do nowego pliku w `_WORK/DATA/Worlds/` wykonać przez bezpieczne działanie w menu (np. klawiatura po ustawieniu fokusu lub zrzut przed kliknięciem), bez kliknięć w okno zamknięcia.
2. Porównać wynik z oryginałem (liczba VOB, struktura) i z odczytem ZenKit.
3. Zidentyfikować w `SPACERUNIONNET.DLL` / `shw32.dll` mechanizmy inicjalizacji wtyczki, zamiast zgadywać adresy hooków.

## Druga próba zapisu (2026-12-11, wieczór)

- Świeże uruchomienie kopii testowej; świat `OLDWORLD_TEST_IN.ZEN` otwarty ponownie z `_WORK/DATA/Worlds` (okno Otwieranie po chwili się pojawiło, nazwę pliku wpisano klawiaturą). Potwierdzone: tytuł okna `Spacer.NET (1.60) OLDWORLD_TEST_IN.ZEN`.
- Zapis przez klawiaturę: menu File otwarte, pozycje przechodzone strzałkami (wyłączone Merge są pomijane przy nawigacji, zaznaczenie sprawdzone zrzutami), wybrano **Save ZEN…**.
- **Wynik: negatywny.** Nie pojawiło się okno zapisu, edytor przestał odpowiadać ("brak odpowiedzi") z CPU ~330 s i nie zapisał żadnego pliku. Wejście (SHA-256 `618B1F7D…`) nie zmienione. Proces zakończony, brak procesów gry.
- Wniosek: Save ZEN w tej wersji Spacer.NET wiesza się w kopii, więc zapis natywny nie jest jeszcze potwierdzony. Kolejne kroki: zbadać przyczynę (np. brak wymaganych plików w `_WORK`, dialog zapisu poza ekranem), a dopiero potem wrócić do priorytetów 4–9.

## Diagnostyka zapisu (analiza kodu, test statyczny)

- Ścieżka menu Save ZEN w `reference/SpacerNET_Interface/.../Windows/MainForm.cs` (ok. linia 845–866): najpierw `SaveFileDialog`, potem `Imports.Stack_PushString(path)`, `Stack_PushInt(...)` i `Extern_SaveWorld(FilterIndex-1)`. Wywołanie jest **synchroniczne na wątku UI**.
- Druga ścieżka (ok. linia 1830–1839) wywołuje `Extern_SaveWorld(1)` bez okna wyboru pliku, na podstawie `filePath`.
- Po stronie silnika `reference/SpacerNET_Union/.../World.cpp` (`SpacerApp::SaveWorld`): pokazuje formularz ładowania (`ShowLoadingForm(3)`), `HandleWorldBeforeSave()`, wymaga skompilowanego świata (w przeciwnym razie `Message::Box("no compiled!")`), potem `SaveFile(...)`, `HandleWorldAfterSave()`, `CloseLoadingForm()`.
- `ShowLoadingForm` w `SpacerNET.cs` tworzy formularz i wywołuje `Show()` + `Application.DoEvents()` (nie `ShowDialog`).
- Hipoteza (nie potwierdzona): w moich próbach klawiatura trafiała w ścieżkę bez okna wyboru (lub bez pełnego stosu argumentów), a `SaveFile` lub `HandleWorldBeforeSave` działał długo i blokował wątek UI. Ani jedno, ani drugie nie zostało jeszcze zmierzone.

## Minimalny plugin Union ZenBridge (krok 1)

- Kod: `src/native/plugin/zenbridge_plugin.cc`, build 32-bit (`src/native/CMakeLists.txt`, wynik w `build/native/`, ignorowany).
- Test w izolowanej kopii: DLL w `System/Autorun/ZenBridgeNative.dll`. Union załadował go; plik `zenbridge-native.log` zawiera `DLL_PROCESS_ATTACH`. **Potwierdzone.**
- Proces testowy zamknięty; oryginalna gra nie ma pliku pluginu.
- Następny krok: inicjalizacja z użyciem mechanizmów Union/Spacer.NET (bez zgadywania adresów hooków).

## Krok 2: hak na CGameManager::Run (test, wynik negatywny)

- Plugin `src/native/plugin/zenbridge_plugin.cc` (wersja 2): Detours (MIT, z referencyjnego checkoutu, nie kopiowany do `src/`) zakłada hak na `CGameManager::Run` pod adresem `0x00425830` (adres z gothic-api, nieweryfikowany dla tej wersji exe). Plugin pobiera też polecenia z pliku `zenbridge-cmd.txt` na wątku silnika.
- Zbudowano 32-bit (`build/native/ZenBridgeNative.dll`, 24 576 B). Hak zainstalowany (log: `Run hook installed`).
- **Wynik:** pierwsze wywołanie haka z wątku silnika **nie pojawiło się** w ciągu ok. 3 minut obserwacji, mimo że edytor Spacer.NET działa i odpowiada. Nie wiadomo, czy Spacer.NET omija wejście funkcji, czy adres jest niepoprawny dla tej kompilacji. Nie zakładam tego bez weryfikacji.
- Proces zakończony, oryginalna gra nietknięta.
- Następny krok: nie zgadywać adresu. Zweryfikować adres przez sygnaturę bajtową i symbol z gothic-api oraz sprawdzić, jak Union/Spacer.NET zakładają własny hak (`HOOK ... AS(&CGameManager::Run, &CGameManager::Run_Spacer)` w `Spacer_Loop.cpp`), i użyć tego samego mechanizmu.

## Krok 3: weryfikacja adresu CGameManager::Run (test statyczny + obserwacja w procesie)

- Adresy z gothic-api (`Names.txt`, `oGameManager.h`) dla `CGameManager::Run` (`0x00425830`), `oGame::LoadGame` (`0x006C65A0`), `oGame::Render` (`0x006C86A0`) prowadzą do bajtów zgodnych z prologami funkcji MSVC (ramka SEH `6A FF 68 … 64 A1` dla Run i Render; `83 EC 08 53 55 56 57 8B D9` dla LoadGame, czyli thiscall z `this` w ECX). To tylko przesłanka (**test statyczny**), nie potwierdzenie wywołania.
- **Potwierdzone w procesie (obserwacja):** tuż przed `DetourAttach` pierwsze 5 bajtów na `0x425830` to już `E9 3B E2 0D 72` (JMP rel32), a w pliku exe są oryginalne `6A FF 68 …`. Oznacza to, że hak na `CGameManager::Run` został już założony przez Union/Spacer.NET, zanim nasz plugin wykonał `DllMain`. Nasz hak został nałożony na cudzy hak.
- Po naszym `DetourAttach` bajty zmieniły się na `E9 7B B8 1A 74`, czyli Detours zapisał nowy skok. Nasz `HookedRun` nie został jednak wywołany w ciągu ok. 3 minut (proces odpowiadał, potem zawieszał się na oknie edytora). Najbardziej prawdopodobna przyczyna: Union/Spacer.NET zakłada własny hak po naszym `DllMain` i nadpisuje wejście. To hipoteza do sprawdzenia.
- Wniosek: aby uniknąć konfliktu, hak powinien być zakładany w kolejności Union (np. przez API haków Union) albo jako łańcuch na aktualnym celu skoku (`0x725…` / `0x74…` w procesie), a nie przez surowe nadpisanie w `DllMain`.
- Procesy zamknięte; oryginalny `game/System/Gothic2.exe` ma nietknięte bajty na tym adresie.

## Krok 4: analiza mechanizmu hooków (DevBridge, SpacerNET_Union, Union API) i kontrola bez Spacer.NET

**Analiza (odczyt, bez zmian w DevBridge ani Spacer.NET):**
- DevBridge (`src/Plugin_g2a.cpp`, `src/Plugin.ipp`) nie hakuje `CGameManager::Run`. Używa `Union::CreateHook(SIGNATURE_OF(&oCGame::RenderBlit), ..., Union::HookType::Hook_Detours)` oraz analogicznie `zCMenu::HandleFrame`, `zCMenu::Render`, `zCCamera::Activate`. Pompa kolejki poleceń działa na wątku silnika wewnątrz hooków klatki (`pumpBridgeRuntime`). Kod jest w `namespace GOTHIC_NAMESPACE`, po `HOOKSPACE(Gothic_II_Addon, GetGameVersion() == Engine_G2A)`.
- Adresy nie są wpisywane ręcznie: `SIGNATURE_OF` bierze adres z rejestru `ZENGIN_REGISTER_METHOD` (gothic-api, `Signature/oGame.h`: `oCGame::RenderBlit` → `0x006CA910`, `zCMenu::HandleFrame` → `0x004DC1C0`).
- Union API (`union-api/Union/HookDetours.h`): `HookProviderDetours` trzyma listę haków na tym samym celu (`Prev`/`Next`), więc hak Union nie nadpisuje cudzego, tylko łańcuchuje się. To jest standardowy mechanizm zamiast ręcznego łańcuchowania.
- SpacerNET_Union (`Spacer_Loop.cpp`, `Spacer_Hooks.cpp`) też używa makra `HOOK ... AS(&klasa::fn, &hook)` przez Union, nie surowego Detours w `DllMain`.

**Kontrola (Union bez Spacer.NET):**
- Komponenty Spacer.NET przeniesione z kopii testowej do `sandbox/spacer-parked/` (nie usunięte).
- Bez Spacer.NET wpis `CGameManager::Run` (`0x00425830`) jest **nietknięty** przed `DllMain` naszego pluginu (`6A FF 68 F6 91 7E 00 64`). Wcześniejszy skok `E9` pochodził więc od Spacer.NET. **Potwierdzone.**
- Union bez naszego pluginu uruchamia grę do okna `Gothic II - 2.6 (fix)` po ok. 4 minutach (wcześniejsze „zawieszenie” na ekranie Union Splash to wolny start, nie błąd pluginu). **Potwierdzone.**

**Implementacja (v4):**
- `src/native/plugin/zenbridge_plugin.cc` przepisany na `Union::CreateHook` + `SIGNATURE_OF(&oCGame::RenderBlit)`, bez surowych adresów i łatania bajtów. `src/native/CMakeLists.txt` buduje z `reference/apis/union-api` (`union_api_lib`, x86) i `reference/apis/gothic-api` (G2A). Oba są w ignorowanym checkoutcie, nie kopiowane do `src/`.
- **Skompilowane:** tak, 32-bit, `build/native4/ZenBridgeNative.dll` (59 392 B, machine 014C). Błędy kompilacji (brak `namespace GOTHIC_NAMESPACE`) naprawione.
- **Potwierdzone w silniku:** Union załadował plugin v4 (`DLL_PROCESS_ATTACH`). Hak `RenderBlit` nie został jeszcze wywołany, bo gra zatrzymała się w menu, a `oCGame::RenderBlit` działa dopiero w świecie.

**Blokada (udokumentowana):** test haka klatki wymaga uruchomienia świata w grze. Nawigacja w menu głównym (klawiatura) nie została zweryfikowana w tej sesji: okno gry nie było na pierwszym planie. Następny krok: wejść do świata w menu (wybór „Nowa gra” klawiaturą, z zrzutem przed potwierdzeniem) i sprawdzić log `RenderBlit frames=…`.
- Procesy testowe zamknięte; oryginalna gra i DevBridge nietknięte.

## Krok 5: hooki menu (zCMenu::HandleFrame, zCMenu::Render), test bez Spacer.NET (wynik: nie potwierdzono)

- Plugin v5 (`src/native/plugin/zenbridge_plugin.cc`) dodaje `Union::CreateHook` na `zCMenu::HandleFrame` (sygnatura `0x004DC1C0`) i `zCMenu::Render` (`0x004DDC20`), z logowaniem pierwszego wywołania. Mechanizm jak w DevBridge. Skompilowany x86, 0 błędów.
- Test w kopii bez Spacer.NET: Union załadował plugin (`DLL_PROCESS_ATTACH`), okno gry `Gothic II - 2.6 (fix)` pojawiło się. **Przez ok. 5 minut nie pojawił się żaden wpis z hooków menu** (ani `zCMenu::HandleFrame`, ani `zCMenu::Render`).
- Możliwe przyczyny (nieweryfikowane): gra stała na ekranie intro lub na ekranie startowym, który nie używa tych metod w tej ścieżce; hak nie został zastosowany; wywołanie idzie inną drogą. Bez zrzutu ekranu (DirectX nie jest przechwytywany przez GDI) nie da się rozstrzygnąć, w którym stanie jest gra.
- Blokada: potrzebna diagnostyka stanu gry przed rozgrywką (np. hook na zdarzenie intro lub bezpieczny odczyt globalnego stanu menu). Procesy zamknięte; oryginalna gra nietknięta.

## Krok 6: diagnostyka aktywności hooków (wynik: hooki włączone, brak wywołań w menu)

- Wersja silnika: bajty w `Gothic2.exe` pod `+0x1000` zgadzają się z `bytecodeForG2A` z gothic-api (`C7 05 14 1E 8C 00 FF FF FF FF C3`). `GetGameVersion()` zwraca `Engine_G2A`, więc warunek `HOOKSPACE` jest spełniony (**potwierdzone**, odczyt pliku).
- Union `HookSpace` jest aktywny podczas tworzenia haków: log `HookSpace active=1` (**potwierdzone** w procesie).
- `Union::CreateHook` włącza detour od razu (`Hook.h`); brak wpisów o błędzie włączenia, więc haki są założone.
- Hak `CGameManager::InitScreen_Menu` (`0x00426210`) i hak `zCMenu::HandleFrame`/`Render` nie zalogowały wywołania w ciągu ok. 5 minut. `RenderBlit` nie został wywołany (oczekiwane poza światem).
- Kopia testowa ma `playLogoVideos=0`, więc logo nie blokują startu.
- Wniosek: haki są aktywne, ale gra nie wchodzi w te ścieżki w obserwowanym czasie. Nie wiem, na jakim ekranie stoi gra. Potrzebny jest sposób odczytu stanu bez zrzutu GDI (DirectX): np. log z pętli wątku pluginu, który odczytuje stan globalny (`ogame`, `gameMan`) i zapisuje go co kilka sekund.
- Procesy zamknięte; oryginalna gra nietknięta.

## Krok 7: wątek odczytu stanu (wynik: brak logu, przyczyna nieznana)

- Dodano do pluginu wątek `StateReadoutThread` (co 5 s loguje `gameMan`, `ogame` i liczniki hooków). Kompilacja x86 bez błędów.
- Test w kopii bez Spacer.NET: okno przeszło przez „Union Splash” do `Gothic II - 2.6 (fix)` po ok. 4–5 minutach, ale **w logu nie pojawiła się ani jedna linia stanu** (tylko `HookSpace active=1` i `DLL_PROCESS_ATTACH`). Proces nie zakończył się, nie zgłosił błędu.
- Możliwe przyczyny (nie sprawdzone): wątek nie został uruchomiony przez loader lock przy `DllMain`; `Sleep` nie wróciło; zapis do logu z wątku nie działa. Najbliższe sprawdzenie: utworzenie wątku poza `DllMain` (np. po wejściu do hooka) albo log w `DllMain` przed `CreateThread`, z kodem błędu.
- Procesy zamknięte; oryginalna gra nietknięta.

## Krok 8: start wątku odczytu (wynik: wątek działa, brak linii stanu)

- `CreateThread` w `DllMain` zwraca poprawny uchwyt (log `CreateThread handle=…`). Wpis `err=183` to stary kod błędu z wcześniejszych wywołań, nie błąd utworzenia wątku.
- **Potwierdzone w procesie:** wątek wszedł do funkcji (`state readout thread entered`), ale przez kilkanaście sekund po wejściu nie zapisał ani jednej linii `state gameMan=…`. Gra w tym czasie odpowiadała i doszła do okna `Gothic II - 2.6 (fix)`.
- Hipoteza do sprawdzenia: wątek blokuje się w bibliotece C (`sprintf_s`/`fopen`), np. na blokadzie CRT trzymanej przez inny wątek. Następny krok: zapis przez WinAPI (`CreateFileA`/`WriteFile`) zamiast CRT w wątku odczytu oraz log bez `sprintf_s`.
- Procesy zamknięte; oryginalna gra nietknięta.

## Krok 9: log przez WinAPI (wynik: wątek działa, nadal brak linii stanu)

- Zapis logu zmieniono na WinAPI (`CreateFileA`/`WriteFile`), bez CRT. Wpisy `CreateThread` i `state readout thread entered` pojawiają się poprawnie.
- **Potwierdzone w procesie:** mimo zapisu przez WinAPI wątek nie zapisał linii `state gameMan=…` w ciągu kilkudziesięciu sekund. Hipoteza o blokadzie CRT jest odrzucona.
- Pozostaje: wątek nie dochodzi do pętli `Sleep`/zapisu, albo `Sleep` nie wraca, np. przez zatrzymanie wątku przez loader albo przez silnik. Do sprawdzenia: wątek utworzony dopiero po pierwszym wywołaniu hooka (wewnątrz gry), a nie w `DllMain`.
- Procesy zamknięte; oryginalna gra nietknięta.

## Krok 10: wątek uruchamiany z hooka (wynik: żaden hook silnika nie został wywołany)

- Wątek odczytu przeniesiono z `DllMain` do `EnsureReadoutThread()`, wywoływanego przez hooki `InitScreen_Menu`, `zCMenu::HandleFrame`, `zCMenu::Render` i `oCGame::RenderBlit`.
- Test w kopii bez Spacer.NET: okno `Gothic II - 2.6 (fix)` działa i odpowiada, ale **w logu nie ma ani jednego wpisu z hooków**, także wpisu `readout thread started from hook`. Wątek nie został uruchomiony, bo żaden hook nie został wywołany.
- Wniosek (potwierdzone w procesie): w ~5 minutach testu gra nie wywołuje `CGameManager::InitScreen_Menu`, `zCMenu::HandleFrame`, `zCMenu::Render` ani `oCGame::RenderBlit`. Wcześniejsza hipoteza o zablokowanym wątku jest nieaktualna, bo wątek w ogóle nie startował.
- Możliwe przyczyny: adresy z gothic-api nie odpowiadają tej wersji exe, mimo zgodnego bajtu wersji; hook jest założony na funkcję, której gra w tym stanie nie wywołuje; gra stoi w pętli przed wejściem do menu. Najbliższe rozstrzygnięcie: sprawdzić, czy `Union` zapisuje błędy zastosowania hooka i czy adresy zaczynają się od oczekiwanych bajtów prologu (np. `CGameManager::InitScreen_Menu` na `0x00426210`), przez odczyt bajtów z pamięci procesu, a nie z pliku.
- Procesy zamknięte; oryginalna gra nietknięta.

## Krok 11: kontrola DevBridge i przyczyna braku wpisów (wynik: poprawka wcześniejszych wniosków)

### Kontrola DevBridge w tym samym środowisku (bez ZenBridge i Spacer.NET)

- Środowisko: ta sama kopia testowa (`sandbox/engine-test/game`), `Gothic2.exe` (SHA-256 `0655B481…`) i `shw32.dll` (`78D9312F…`) identyczne z testbedem DevBridge. Do Autorun skopiowano `ZenGinDevBridge.dll` (hash zgodny z testbedem) i config; plugin ZenBridge przeniesiono do `sandbox/zb-holding/`, nie usunięto. Testbed DevBridge nietknięty.
- **Potwierdzone:** `plugin-heartbeat.json` z `hook_ready` i PID gry (heartbeat zapisuje `pumpBridgeRuntime`, wywoływany z hooków DevBridge).
- **Potwierdzone (bajty w procesie):** w działającym procesie DevBridge `oCGame::RenderBlit` (`0x006CA910`), `zCMenu::HandleFrame` (`0x004DC1C0`) i `zCMenu::Render` (`0x004DDC20`) zaczynają się od `E9` (skok założony przez Union). Oryginalny plik ma tam prolog `8B 0D 08 2F 98 00 …` (RenderBlit).
- Porównanie konfiguracji: źródła `union-api` i `gothic-api` w DevBridge (`third_party/`) i w ZenBridge (`reference/apis/`) są identyczne poza metadanymi `.git`. Różnica: DevBridge kompiluje z `MultiThreaded` (statyczny CRT), nasz plugin domyślnie z `/MD`. Nie wiadomo, czy to ma znaczenie; do rozstrzygnięcia, jeśli problem wróci.
- Niezależny zrzut okna (`PrintWindow`, pełna zawartość) jest **czarny**: obraz DirectX nie trafia do takiego zrzutu. Stanu menu/świata nie da się tym potwierdzić.

### Poprawka: wcześniejsze wnioski z kroków 5–10 były błędne

- Przyczyną braku wpisów była **ścieżka logu**: plugin zapisywał `zenbridge-native.log` względem katalogu roboczego procesu. Gothic zmienia katalog roboczy po starcie, więc wpisy trafiały do `game\zenbridge-native.log`, a nie do `System\`. Czytano tylko `System\`.
- **Potwierdzone** w pliku `game\zenbridge-native.log` (poprzednie przebiegi): `first zCMenu::HandleFrame (menu stage)`, `first zCMenu::Render (menu stage)`, `first engine-thread call of CGameManager::Run`, wpisy `state gameMan=… ogame=…` z rosnącymi licznikami i wpisy wątku odczytu (`state readout thread entered`).
- **Potwierdzone** w czystym przebiegu z poprawioną ścieżką (absolutna, obok DLL, `System\zenbridge-native.log`): `HookSpace active=1`, `DLL_PROCESS_ATTACH`, `readout thread started from hook`, `first zCMenu::HandleFrame`, `first zCMenu::Render`, a potem linie stanu. `gameMan=0135FBE4`, `ogame` niezerowe, `menuHandleFrame` rośnie o ok. 480 na 5 s, czyli gra wykonuje pętlę menu.
- **Potwierdzone** w procesie ZenBridge: bajty pod `oCGame::RenderBlit`, `zCMenu::HandleFrame`, `zCMenu::Render` i `CGameManager::InitScreen_Menu` (`0x00426210`) to skoki `E9`, a cel skoku leży w `ZENBRIDGENATIVE.DLL` (zakres `0x72A70000`–`0x72A84000`). Hooki są założone poprawnie.
- Wniosek: **hooki działają**. Kroki 5–10 (brak wywołań, brak wątku, brak linii stanu, hipoteza CRT) wynikały z czytania złego pliku logu. Poprzednie wnioski należy traktować jako nieaktualne.
- Nie wiadomo jeszcze (test statyczny / hipoteza), czy gra jest w menu głównym czy w świecie. `ogame` jest niezerowe, `RenderBlit` nie został wywołany w czystym przebiegu (licznik `renderBlit=0`), więc świat nie jest renderowany w tym przebiegu. Potwierdzenie wymagałoby odczytu `ogame->GetGameWorld()` z wątku pluginu.
- Procesy zamknięte; oryginalna gra i DevBridge nietknięte.

## Krok 12: kolejka poleceń na wątku silnika (priorytety 1–2, test)

- Wątek pomocniczy usunięto. Polecenia są sprawdzane w hookach `zCMenu::HandleFrame` i `oCGame::RenderBlit` (wątek silnika), co najwyżej co 200 ms. Plik polecenia: `System\zenbridge-command.txt`; odpowiedź: `System\zenbridge-response.json`. Kompilacja x86: 0 błędów w plugin, ostrzeżenia tylko z nagłówków Union.
- **Potwierdzone w czystym przebiegu** (kopia testowa, bez Spacer.NET i DevBridge):
  - `ping` → `{"ok":true,"command":"ping","engine_thread":true}`
  - `state` → `gameMan=0135FBE4`, `ogame=14419C30`, `world=1444CE88` (niezerowy), `menu_frames=314`, `render_frames=0`.
- Co to znaczy: polecenia wykonują się na wątku silnika. Wskaźnik świata jest niezerowy, ale `render_frames=0`, więc `RenderBlit` nie działa jeszcze w tym stanie. Czy świat jest faktycznie wczytany, nie jest jeszcze potwierdzone (wymagałoby sprawdzenia nazwy świata lub liczby VObów na wątku silnika).
- Następne: priorytet 2 (dokładny odczyt stanu: nazwa świata, status wczytania), priorytet 3 (otwieranie i zamykanie świata z kolejki).
- Procesy zamknięte; oryginalna gra i DevBridge nietknięte.

## Krok 13: programowe otwieranie świata przez kolejkę (priorytet 3, test)

- Dodano polecenie `open <plik>` wykonywane na wątku silnika: `zoptions->ChangeDir(DIR_WORLD)`, potem `ogame->LoadGame(-2, nazwa)`, tak jak `SpacerApp::LoadWorld` w `SpacerNET_Union/World.cpp` (linie 536–559). Dodano też ochronę przed ponownym wejściem (ładowanie świata wywołuje ponownie `RenderBlit`). Odczyt nazwy świata: `oCWorld::GetWorldName()`.
- **Potwierdzone w czystym przebiegu** (kopia testowa, bez Spacer.NET i DevBridge):
  - przed: `world_name=""`, wskaźnik świata `14475C90`, `render_frames=0`;
  - `open OLDWORLD_TEST_IN.ZEN` → `{"ok":true,"loaded_world":"OLDWORLD_TEST_IN"}`;
  - po: `world_name="OLDWORLD_TEST_IN"`, wskaźnik świata `14475C90` (ten sam obiekt; ładowanie użyło istniejącego obiektu `zCWorld`).
- **Nie potwierdzone:** `render_frames` nadal `0` po otwarciu, czyli `oCGame::RenderBlit` nie jest wywoływane w tej fazie menu/ładowania. To blokuje zrzut renderera (priorytet 6) i wymaga osobnego wyjaśnienia (np. sprawdzenie, czy gra po wczytaniu świata przechodzi do pętli gry, czy zrzut z `RenderBlit` wymaga wejścia do gry).
- Nie sprawdzono jeszcze, czy załadowany świat ma VObyy (lista VObów to priorytet 4).
- Procesy zamknięte; oryginalna gra i DevBridge nietknięte. Plik testowy: kopia `OLDWORLD_TEST_IN.ZEN` w `sandbox/engine-test/game/_WORK/DATA/Worlds` (nie został zapisany ani zmieniony).

## Krok 14: render po otwarciu świata (blokada priorytetu 6 częściowo rozwiązana)

- Przyczyna braku `RenderBlit` (krok 13): SpacerNET_Union (`Spacer_Loop.cpp`, ok. linii 110–125) wywołuje `gameSession->Render()` i `RenderBlit()` tylko gdy są: sesja gry, świat, **kamera** (`ogame->GetCamera()`) i świat skompilowany. Brakowało kamery w stanie po `open`.
- Dodano do `state` wskaźnik kamery i polecenie `render` (ta sama ochrona: świat i kamera; wywołanie `Render()` i `RenderBlit()` na wątku silnika).
- **Potwierdzone w czystym przebiegu:** `open OLDWORLD_TEST_IN.ZEN` → `world_name=OLDWORLD_TEST_IN`; `state` → `camera=1382B020` (niezerowa); `render` → `{"ok":true,"rendered":true,"render_frames":1}`. Hook `oCGame::RenderBlit` zliczył wywołanie, więc render przez kolejkę działa.
- **Nie potwierdzone:** rzeczywisty obraz. Zrzut `PrintWindow` po renderze jest czarny, tak jak wcześniej. Czarny zrzut nie dowodzi, że świat się nie narysował, bo DirectX nie trafia do tego zrzutu. Do potwierdzenia potrzebny jest zrzut z bufora DirectX (np. hook na prezentację klatki albo odczyt z tylnego bufora przez mechanizm silnika).
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 15: prawdziwy zrzut z bufora DirectX (wynik: zrzut działa; ekran świata nie potwierdzony)

- Polecenie `shot <plik>` (engine thread): `zrenderer->Vid_GetFrontBufferCopy()` → `ConvertToNewFormat(BGRA_8888)` → zapis TGA. Ta sama metoda co `capturePendingScreenshot` w DevBridge (`src/Diagnostics.ipp:2065`).
- **Potwierdzone (plik z gry):** `zenbridge-shots\after-open-frame.tga` ma 7 056 018 B = 18 B nagłówek + 1680×1050×4 B. Po konwersji do PNG widać **ekran główny gry** („Noc Kruka”, „Union 1.0m”). Zrzut DirectX działa, zwykły `PrintWindow` był czarny z powodu DirectX.
- Menu zamyka się w `close_menu`: `Leave()` wywołane 8 razy, wskaźnik aktywnego menu bez zmian (`27C7E9B8`), ale zrzut po tym pokazuje scenę bez nakładki menu.
- **Nie potwierdzone:** czy ta scena to wczytany świat `OLDWORLD_TEST_IN`, czy tło menu. Tło jest takie samo jak na ekranie menu (ta sama skała i te same trzy postacie), więc najprawdopodobniej to tło menu, a świat nie jest renderowany. Rozstrzygnięcie wymaga sprawdzenia, czy kamera należy do świata (np. przesunięcie kamery albo odczyt VOba znanego z pliku).
- Następne kroki: (1) ustalić, co zamyka menu w silniku bez zmiany aktywnego menu (DevBridge też nie ma tu gotowego mechanizmu, `Lifecycle.ipp:100` tylko czyta `GetActive`), (2) potwierdzić, czy kamera pokazuje świat, (3) dopiero potem lista VObów i kamera.
- Procesy zamknięte; oryginalna gra i DevBridge nietknięte.

## Krok 16: obraz świata przy wyłączonym menu (wynik: świat wczytany i renderowany, ale menu nadal na obrazie)

- Wczytanie świata potwierdzone (`world_name=OLDWORLD_TEST_IN`, kamera niezerowa). Zrzut DirectX działa (krok 15).
- `drop_menu` (wyczyszczenie `zCMenu::activeList`, 1 wpis): po chwili menu znów jest na obrazie, bo gra ponownie je dodaje.
- `suppress_menu on` (pomijanie `zCMenu::HandleFrame` i `zCMenu::Render` z hooków; świat renderowany z hooka przez `Render()` + `RenderBlit()`, jak w pętli SpacerNET_Union): `state` pokazuje `render_frames=518` (silnik wykonuje renderowanie świata co klatkę). **Zrzut nadal pokazuje menu** („Noc Kruka”).
- Wniosek: menu nie jest rysowane tylko przez `zCMenu::Render`. Jest też częścią widoku ekranu (`screen`, `zCView*`, adres `0x00AB6468`). Spacer.NET usuwa widoki ze `screen` (`screen->RemoveItem(view)`, `Spacer_Loop.cpp` ok. linii 1333). To kolejny kandydat do sprawdzenia: usunąć z `screen` widoki menu.
- Procesy zamknięte; oryginalna gra i DevBridge nietknięte.

## Krok 17: usunięcie widoków menu ze `screen` (wynik: menu zniknęło z obrazu; świat nie potwierdzony)

- Dodano polecenie `remove_menu_views`: dla każdego zarejestrowanego `zCMenu` (`zCMenu::menuList`, tu 5 menu) wywołanie `screen->RemoveItem` na `m_pWindow`, `m_pInnerWindow` i `m_pViewInfo` (usunięto 3 widoki), tak jak Spacer.NET robi `screen->RemoveItem(view)`.
- Test (czysty przebieg): `open OLDWORLD_TEST_IN.ZEN` → świat wczytany; `remove_menu_views` → `menus=5, removed=3`; `suppress_menu on`; `state` → `render_frames=1807`, `camera` niezerowa.
- **Potwierdzone:** na zrzucie DirectX (`after-views-removed.png`, 1680×1050) **nie ma już nakładki menu**. Widać trójwymiarową scenę.
- **Nie potwierdzone:** czy ta scena to wczytany świat `OLDWORLD_TEST_IN`, czy tło menu. Scena jest identyczna z tłem na ekranie menu (ta sama skała i te same trzy postacie). Do rozstrzygnięcia: porównać z geometrią świata (np. przesunąć kamerę, odczytać znany VOb z pliku) albo wczytać inny świat i porównać obraz.
- Procesy zamknięte; oryginalna gra i DevBridge nietknięte.

## Krok 18: lista VObów i przesunięcie kamery (wynik: lista potwierdzona; przesunięcie kamery bez widocznego efektu)

- Dodano `list_vobs`: przejście drzewa `globalVobTree` (`firstChild`/`next`) na wątku silnika; wynik zapisywany do `System\zenbridge-vobs.txt` (nr, nazwa presetu, pozycja świata).
- **Potwierdzone:** `list_vobs` → `total=8107` VObów w `OLDWORLD_TEST_IN`. Pierwsze pozycje: `(-259.8, 397.6, 0)`, `(0, 247.7, 0)`, `(20365, 7824.3, -39650)`.
- Dodano `camera_move x y z`: `SetPositionWorld` na `zCCamera::connectedVob`. Pierwszy build zwracał `[f,f,f]` (`wsprintfA` nie obsługuje `%f`); poprawiono na `snprintf`.
- **Potwierdzone:** `camera_move` zwraca `ok:true`, ale **zrzut przed i po przesunięciu jest identyczny** (hash SHA-256 taki sam; zero pikseli różniących się o więcej niż 8). Kamera nie zmienia renderowanego obrazu.
- Hipoteza (do sprawdzenia): silnik używa macierzy transformacji kamery (`zCCamera::SetTransform` / `Activate`), a nie pozycji `connectedVob` w tej ścieżce, albo obraz to nadal tło menu, które nie zależy od kamery. Następny krok: wywołać `Activate()` lub ustawić macierz widoku po przesunięciu; porównać z plikiem bez menu i z innym światem.
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 19: przesunięcie kamery z `Activate()` i przesunięcie VOba (wynik: silnik przyjmuje zmiany; obraz się nie zmienia)

- `camera_move` wywołuje `zCCamera::Activate()` po `SetPositionWorld` na `connectedVob`. Test: kamera przesunięta do `(20365, 7824, -39650)` (VOb nr 3), `before=(-259.8, 397.7, 0)`, `after=(20365, 7824, -39650)`. **Potwierdzone:** pozycja VOba kamery zmienia się w silniku.
- `vob_move 1 -259.8 2400 0`: **potwierdzone:** pozycja VOba nr 1 zmieniona w silniku (`after=(-259.8, 2400, 0)`).
- Zrzuty DirectX: `cam-a`, `cam-b` (po kamerze), `vob-b` (po VObie) mają **identyczny hash SHA-256 (3ED34F95…)** i zero różniących się pikseli. Ten sam hash jak `before-move` z kroku 18.
- Wniosek: przy wyłączonym menu obraz na zrzucie **nie zależy od pozycji kamery ani VObów**. Obraz nadal jest statyczny. Hipoteza: to tło menu (widok w `screen`, którego nie usuwa `remove_menu_views`), a świat nie jest rysowany do bufora, który czyta `Vid_GetFrontBufferCopy`. Nie potwierdzone.
- Następny krok: policzyć i usunąć wszystkie widoki w `screen` (przez `zCView::GetItem`, `RemoveItem`), potem zrzut. Jeśli obraz zniknie, sprawdzić, co rysuje świat (kolejność `Render` / `RenderBlit`, bufor docelowy).
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 20: widoki `screen` i obraz świata (wynik: **świat wczytany i renderowany, potwierdzone na zrzucie**)

- Dodano `screen_views` (lista dzieci `screen->childs`, zapis do `System\zenbridge-screen.txt`) i `screen_clear` (`screen->RemoveItem` na wszystkich dzieciach).
- Lista przed czyszczeniem: 4 widoki: dwa pełnoekranowe (8187×8184) i dwa małe (98×94).
- **Potwierdzone:** po `screen_clear` (`removed=4, left=0`) zrzut DirectX pokazuje **wczytany świat `OLDWORLD_TEST_IN`**: kamienne budynki, ulica, postać gracza na drewnianej platformie. Zmiana względem poprzedniego obrazu: ok. 1,4 mln z 1,76 mln pikseli. To koryguje kroki 16–19: statyczny obraz był **nakładką pełnoekranowych widoków `screen`**, a nie tłem świata.
- Kamera: `camera_move` z `Activate()` do `(20385.6, 1997.3, -24899)` (VOb 4). **Potwierdzone:** pozycja VOba kamery się zmienia. Obraz zmienia się tylko nieznacznie (118 tys. pikseli: chmury, dym). Widok nadal jest ustawiony na gracza. Hipoteza: kamera gry jest przypięta do gracza (tryb gry, nie tryb swobodnej kamery edytora); `connectedVob` nie steruje widokiem w tym trybie. Do sprawdzenia: tryb kamery w `oCGame` / `zCCamera` i jak Spacer.NET przełącza kamerę edytora.
- Nie zrobiono w tym kroku: dodawania i usuwania VObów (wymaga API tworzenia zCVob i usuwania z drzewa; osobny krok).
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 21: aktywna kamera renderowania (wynik: sterowanie kamerą wpływa na obraz; przyczyna: inny obiekt kamery)

- `camera_pos` wykazał: `zCCamera::activeCam` **nie jest** `ogame->GetCamera()` przed ruchem; `activeCam->connectedVob` ma pozycję (0,0,0). Dlatego przesuwanie VOba kamery gry nie zmieniało obrazu: renderowanie szło przez inną kamerę.
- Po `camera_move` (z `Activate()`) `activeCam` **staje się** kamerą gry, a jej pozycja to pozycja ustawiona (`active_is_game_cam=true`, `active_pos=(20385.6, 1997.3, -24899)`). Odczyt po 2 s: pozycja utrzymana (gra jej nie cofa).
- Zrzut po tej zmianie (`cc-c.png`) **różni się od poprzedniego o 1,33 mln pikseli**: obraz to **biała plansza** (brak widocznej geometrii w tym miejscu). Potwierdzone: kamera steruje obrazem. Nie potwierdzone: czy biel to brak geometrii w tym punkcie, czy błąd renderowania; do sprawdzenia w punkcie z geometrią (np. przy VObie z pozycją w pobliżu gracza).
- Wniosek dla edytora: sterowanie kamerą wymaga `Activate()` po ustawieniu VOba (tak jak w `camera_move`). Spacer.NET działa na `zCCamera::activeCam` (`AB_Debug.cpp`), co jest zgodne.
- Nie zrobiono: dodawanie i usuwanie VObów (osobny krok).
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 22: test w punkcie startowym z geometrią oraz dodawanie i usuwanie VOba (wynik: liczba VObów potwierdzona; obraz biały)

- Zmiana zdania względem kroku 21: po `camera_move` do punktu startowego gracza `(-200, 255.2, 0)` (gdzie wcześniej było widać miasto) zrzut jest **biały**. Biel nie zależy więc od punktu, tylko od aktywacji kamery gry (`Activate()` → `activeCam` = kamera gry). Stara kamera (renderująca miasto) przestaje być aktywna. Hipoteza: kamera gry nie ma poprawnej macierzy widoku / projekcji lub nie jest używana przez `Render` w tym trybie. Nie potwierdzone.
- **Potwierdzone (stan silnika):** `vob_add 0 1500 0` → `total_before=8107, total_after=8108`. `list_vobs` → 8108. `vob_remove_added` → `total_before=8108, total_after=8107`. `list_vobs` → 8107. Dodany VOb nie ma wizualu, więc nie jest widoczny na zrzucie; potwierdzona jest tylko zmiana liczby obiektów w drzewie.
- Dodanie: `zCVob::_CreateNewInstance()` + `zCWorld::AddVob` + `SetPositionWorld`. Usuwanie: `zCVob::RemoveVobFromWorld()` (tylko VOby dodane przez plugin).
- Nie zrobione: edycja istniejących VObów innych niż przesunięcie (obrót, usuwanie cudzych VObów), zapis świata, widoczność dodanego VOba (wymaga wizualu).
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 23: macierze kamer (wynik: macierz widoku kamery gry jest poprawna; biały obraz ma inną przyczynę)

- Polecenie `camera_matrix` zapisuje `camMatrix` aktywnej kamery i kamery gry do `System\zenbridge-camera.txt`.
- Przed ruchem (po czyszczeniu `screen`): `activeCam` = **null**, `camMatrix` kamery gry = macierz jednostkowa (kamera nie została jeszcze obliczona).
- Po `camera_move` (z `Activate()`): `activeCam` = kamera gry (ten sam wskaźnik, `138A2018`); `camMatrix` = macierz widoku: rotacja (0 0 -1 / 0 1 0 / 1 0 0) i translacja `(-24899, -1997.3, -20385.6)`, czyli minus pozycja kamery. **Potwierdzone:** macierz widoku kamery gry jest aktualizowana po przesunięciu VOba.
- Wniosek: biały obraz nie wynika z błędnej macierzy widoku. Pozostają: projekcja / viewport (`vpData`) kamery gry albo ścieżka renderowania, która nie rysuje świata przy tej kamerze. Hipoteza, nie potwierdzone.
- Porównanie ze Spacer.NET: jego ruch kamery (`Camera.cpp:82`) przesuwa `ogame->GetCamera()->connectedVob` bez wywołania `Activate()` (`Activate` jest tylko w rysowaniu debugowym). Spacer.NET zakłada więc, że kamera gry jest już aktywna. W naszym przebiegu kamera gry nie była aktywna po wczytaniu (`activeCam` = null lub inna kamera), więc trzeba ją aktywować, a to daje biały obraz.
- Nie zrobione w tym kroku: obrót VOba, zapis świata i ponowne otwarcie (wymagają kopii zapasowej i sprawdzenia sumą kontrolną; osobny etap).
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 24: viewport, daleka płaszczyzna, obrót VOba (wynik: obrót potwierdzony; biały obraz nadal bez wyjaśnienia)

- `camera_matrix` pokazuje viewport kamery gry: `xmin=0 ymin=0 xdim=1680 ydim=1050`, poprawny. `vobFarClipZ` było **0** (co teoretycznie obcinałoby całą geometrię).
- Test: `camera_farclip 20000` (przed=0, po=20000), zrzut: **nadal biały**. Daleka płaszczyzna nie jest jedyną przyczyną.
- **Potwierdzone:** `vob_rotate 1 0 0 1` zmienia wektor „at” VOba nr 1 z (0.91, -0.41, 0) na (1, 0, 0).
- Wnioski: viewport i macierz widoku kamery gry są poprawne; daleka płaszczyzna 0 nie była jedyną przyczyną bieli. Pozostaje hipoteza: ścieżka renderowania świata nie korzysta z tej kamery, gdy jest aktywna (sprawdzić kolejność `Render`/`RenderBlit` i tryb kamery w `oCGame`), albo dodatkowy parametr projekcji. Nie potwierdzone.
- Nie zrobione: zapis świata i ponowne otwarcie (wymaga kopii, sumy kontrolnej i osobnego pliku), VOb z wizualem (wymaga źródła modelu).
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 25: zapis świata do osobnego pliku i ponowne otwarcie (wynik: zapis i ponowne otwarcie działają; liczba VObów o 1 większa niż oczekiwano; wynik nie jest jeszcze zweryfikowany strukturalnie)

- Kopia zapasowa wejścia: `sandbox\backups\OLDWORLD_TEST_IN.before-save.ZEN`, SHA-256 `618B1F7D…` zgodny z oryginałem w kopii testowej. Po teście wejście ma ten sam hash: **wejście nie zmienione**.
- Dodano `save_world <nazwa>`: `zoptions->ChangeDir(DIR_WORLD)` i `oCGame::SaveWorld(nazwa, zWLD_SAVE_EDITOR_UNCOMPILED, 0, 0)`, jak w SpacerNET_Union (`World.cpp`, `SAVE_ZEN_UC`).
- Przebieg (czysty, kopia testowa): `open OLDWORLD_TEST_IN` → `vob_add 1234.5 1500 -777` (8107 → 8108) → `save_world TEST_SAVE_CHK.ZEN` → plik `_WORK\DATA\Worlds\TEST_SAVE_CHK.ZEN` (6 121 106 bajtów, SHA-256 `141D3F63…`) → `open TEST_SAVE_CHK` (ładuje się) → `list_vobs`.
- **Potwierdzone:** plik powstał w osobnym pliku; świat się ponownie otwiera; oznaczony VOb jest na liście (`1234.5 1500.0 -777.0`).
- **Niezgodność:** po ponownym otwarciu liczba VObów = **8109**, oczekiwano 8108. Przyczyna nieznana (możliwe: zapis lub wczytanie dodaje jeden obiekt, np. kamerę lub waypoint; do sprawdzenia przez porównanie list przed i po).
- **Różnica rozmiaru:** wejście 15 054 355 bajtów, wyjście 6 121 106 bajtów. Wyjście to uncompiled (bez skompilowanej geometrii BSP), wejście prawdopodobnie skompilowane. Nie porównano jeszcze struktury (nagłówek, liczba VObów w pliku, WayNet).
- Po ponownym otwarciu `render_frames=0` (świat nie był renderowany w tej sekwencji), więc brak obrazu nie jest tu wynikiem.
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 26: rozbieżność liczby VObów przy zapisie (wynik: zapis bez zmian zwiększa liczbę o 1; źródło: zamiana VObów w pobliżu startu)

- Wejście `OLDWORLD_TEST_IN` bez zmian: `list_vobs` = 8107. `save_world CMP_CHK.ZEN` → `open CMP_CHK.ZEN` → `list_vobs` = **8108**. Zatem sam zapis i ponowne wczytanie dodają jeden obiekt; to nie wynika z `vob_add`.
- Porównanie list (po pozycji, bez indeksu): przed zapisem jest VOb (0, 255.2, 0), którego nie ma po ponownym otwarciu; po ponownym otwarciu są dwa nowe VOby: (-200, 150, 0) i (0, 150, 0). Różnica netto +1.
- Hipoteza: zapis/wczytanie zamienia VOby w okolicy punktu startowego gracza (może to być obiekt gracza, kamera lub punkty startowe). Nie potwierdzone; trzeba sprawdzić klasy tych VObów (typ zCVob / zCVobSpot / zCVobStartpoint) przed i po zapisie.
- Wniosek: zapis natywny **nie jest jeszcze round-trip**: liczba i rodzaj VObów zmieniają się przy zapisie. Przed uznaniem zapisu za poprawny trzeba to wyjaśnić.
- Plik wyjściowy `TEST_SAVE_CHK.ZEN` jest w `_WORK\DATA\Worlds` kopii testowej. Format wyjściowy: ASCII (`zCArchiverGeneric`); wejście: `BIN_SAFE`. Nie porównano jeszcze struktury (WayNet, sektory).
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 27: usunięcie VOba kamery przed zapisem (jak SpacerNET_Union) (wynik: liczba VObów zgodna z wejściem; dwa VOby przy starcie nadal zmienione)

- Zgodnie z `World.cpp` (`HandleWorldBeforeSave` / `HandleWorldAfterSave`) Spacer usuwa `camera->connectedVob` z świata przed zapisem i dodaje go z powrotem po zapisie. Dodano to do `save_world` (`zCWorld::RemoveVob`, `AddVob`).
- Wynik: `open OLDWORLD_TEST_IN` → 8107; `save_world CAM2_CHK.ZEN` (`camera_vob_removed=true`) → `open CAM2_CHK` → `list_vobs` = **8107**. **Potwierdzone:** liczba VObów zgodna z wejściem (wcześniej 8108).
- Różnice po pozycjach: przed zapisem są (-200, 255.2, 0) i (0, 255.2, 0); po ponownym otwarciu są (-200, 150, 0) i (0, 150, 0). Dwa VOby przy punkcie startowym zmieniły wysokość o 105.2. Nie potwierdzone, co to za obiekty (hipoteza: obiekty gracza/bohatera, które silnik przy zapisie/wczytaniu ustawia na wysokości podłoża).
- Następny krok: wypisać nazwę klasy każdego z tych VObów przed zapisem (nazwa klasy z `GetClassDef()`), aby potwierdzić, czy to obiekty gracza/kamery.
- Stan zapisu: **nie zakończony** (dwa VOby zmieniają pozycję). Nie uznaję zapisu za poprawny.
- Nie zrobione w tej rundzie: VOb z wizualem i biały obraz.
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 28: klasy VObów przy punkcie startowym (wynik: znane klasy; zmienione obiekty to kamera i NPC gracza)

- `list_vobs` zapisuje teraz klasę każdego VOba (`_GetClassDef()->className`). Wejście `OLDWORLD_TEST_IN`, 8107 VObów. **Potwierdzone:**
  - nr 1: `(-200.0, 255.2, 0.0)` klasa **zCVob** (VOb kamery gry, `connectedVob`);
  - nr 2: `(0.0, 255.2, 0.0)` klasa **oCNpc** (prawdopodobnie postać gracza / bohatera).
- Po zapisie i ponownym otwarciu (krok 27) pojawiają się obiekty na wysokości 150 w tych samych miejscach x, z. Hipoteza: `oCNpc` (bohater) jest zapisywany w pliku z inną pozycją lub wczytywany na podłożu; zapisany VOb kamery jest dodawany ponownie z innym położeniem. Nie potwierdzone.
- Różnica do Spacer.NET: Spacer zapisuje w trybie edytora bez sesji gry, więc nie ma bohatera. Nasz zapis działa w sesji gry, gdzie bohater jest w świecie. Wniosek: przed zapisem należy usunąć z świata bohatera (tak jak kamerę) albo zapisywać bez sesji gry. To wymaga ustalenia, jak odnaleźć obiekt gracza (np. `ogame->GetPlayer`), i nie jest jeszcze zrobione.
- Stan zapisu: **nie zakończony** (dwa VOby przy starcie zmieniają położenie).
- Nie zrobione w tej rundzie: VOb z wizualem i biały obraz.
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 29: test usunięcia gracza przy zapisie, VOb z wizualem, biały obraz (wynik: gracz nie jest przyczyną; VOb z wizualem ustawiony w silniku; obraz nadal biały)

- `save_world_nohero NH3_CHK.ZEN` (usunięte: kamera i `oCNpc::player`) → ponowne otwarcie → `list_vobs` 8107. Różnice: **identyczne** jak w kroku 27 (dwa VOby przy starcie: (-200, 255.2, 0) i (0, 255.2, 0) → (-200, 150, 0) i (0, 150, 0)). **Wniosek:** usunięcie gracza nie zmienia wyniku; obiekt gracza nie jest przyczyną zmiany wysokości.
- `vob_add_visual 1500 260 -800 6617` (wizual VOba nr 6617, drzwi `oCMobDoor`): **potwierdzone w silniku:** `visual_set=true`, `visual_shared=true` (wskaźnik wizualu identyczny), liczba VObów 8108 → 8109. Próba z VOb nr 1 (`zCVob` kamery) dała `visual_set=false`, bo nie ma wizualu.
- Zrzut: **biały** (`vis-door.png`). Obecność dodanego VOba na obrazie **nie jest potwierdzona**: obraz jest biały także przed dodaniem.
- Biały obraz: po aktywacji kamery gry (`camera_move` z `Activate()`) obraz jest biały (potwierdzone wielokrotnie, kroki 21–24). Przed aktywacją (kamera gry nieaktywna) świat był widoczny (krok 20). Parametry zbadane bez zmiany wyniku: macierz widoku (poprawna), viewport 1680×1050 (poprawny), daleka płaszczyzna 0 → 20000 (bez zmiany). Pozostaje: ścieżka renderowania, która nie rysuje świata przy aktywnej kamerze gry.
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 30: przesunięcie aktywnej kamery bez Activate() (wynik: biel zależy od tego, która kamera jest aktywna; nie udało się przesunąć renderującej kamery)

- Dodano `active_move x y z`: przesuwa `connectedVob` obiektu `zCCamera::activeCam` bez wywołania `Activate()` (jak `CameraMoving` w SpacerNET_Union, `Camera.cpp:82`).
- Test (czysty przebieg, po `screen_clear`): w tym przebiegu `activeCam` **był już kamerą gry** (`active_is_game=true`), więc test nie rozróżnia obu kamer. `active_move` zwrócił `after=(20385.6, 1997.3, -24899)`, ale `camera_pos` po chwili pokazał **-259.8, 397.7, 0** (pozycja cofnięta). Gra przywraca pozycję VOba kamery w tym trybie.
- Zrzuty `act-a` i `act-b`: **białe** (kamera gry aktywna).
- Porównanie z wcześniejszymi wynikami: obraz miasta (krok 20, `scr-after`) powstał, gdy `activeCam` **nie był** kamerą gry (w tym przebiegu `camera_pos` pokazał `active_is_game=false`, `active_pos=(0,0,0)`). Wniosek: świat jest rysowany przez inną kamerę niż kamera gry; kamera gry daje biały obraz. To potwierdzone tylko porównaniem przebiegów, nie bezpośrednim testem.
- Następny krok: w stanie, gdy `activeCam` ≠ kamera gry, ustawić macierz widoku tej kamery przez `zCCamera::SetTransform` (zamiast VOba), i porównać zrzuty.
- Procesy zamknięte; oryginał i DevBridge nietknięte.

## Krok 31: porównanie z plikiem wejściowym (offline) i kopia macierzy kamery (wynik: wysokości nie da się porównać bez transformacji; biel nie zależy od aktywnej kamery)

- **Offline (`sandbox/eq9gdp-fc8`, `zenbridge-offline.exe`, tryb `--worker`, potwierdzone):** `open_world` na `OLDWORLD_TEST_IN.ZEN` daje `vob_count=7971`, a silnik liczy 8107. Różnica 136 sugeruje, że część obiektów (w tym start-point) jest dodawana przez grę przy wczytaniu, a nie zapisana w pliku. **Hipoteza, nie potwierdzone.**
- `find_vobs type=oCNpc`: 0 wyników w pliku wejściowym. Oczekiwane, jeśli bohater jest dodawany w czasie wczytania.
- `find_near` / `find_vobs` zwracają pozycje **lokalne** dzieci (względem `parent_id`), a silnik podaje pozycje **światowe** (`GetPositionWorld`). Bez przeliczenia transformacji rodzica nie da się porównać wysokości 150 z 255,2. Porównanie wymaga dodania przeliczenia lub innego źródła.
- Dodano `active_copy_matrix`: kopiuje `camMatrix` kamery gry do `zCCamera::activeCam` przez `SetTransform(zCAM_TRAFO_VIEW, ...)`, bez `Activate()` i bez ruchu VOba.
- Przebieg: `camera_pos` przed zrzutem: `active_is_game_cam=false` (aktywna kamera to inna). Zrzut `mx-a`: **biały**. Następnie `active_copy_matrix` zwrócił `same_camera=true`, czyli aktywna kamera stała się kamerą gry między poleceniami (prawdopodobnie przez renderowanie w trakcie zrzutu). `camera_pos` po tym: `active_is_game_cam=true`. Zrzut `mx-b`: **biały**.
- **Wniosek:** biały obraz występuje **także wtedy, gdy aktywna kamera nie była kamerą gry** (`mx-a`). Hipoteza z kroku 30 (że biel zależy wyłącznie od tego, która kamera jest aktywna) **nie została potwierdzona**. Przyczyna pozostaje otwarta. Kolejny krok: sprawdzić, czy w stanie z `screen_clear` przed zrzutem świat był widoczny (krok 20 miał obraz miasta, tu nie); porównać kolejność `screen_clear` i pierwszego zrzutu.
- Procesy gry zamknięte; oryginał i DevBridge nietknięte.

## Krok 32: pozycje światowe z offline (częściowo; wynik: w pliku nie ma VOba na pozycjach startowych)

- `get_object` offline zwraca `bbox` we współrzędnych światowych (potwierdzone dla `vob:64`, potomka `vob:63`). Pozycja `position` jest lokalna względem rodzica. Korzeń `vob:1` ma rotację jednostkową i pozycję (0,0,0).
- Przeliczono bboxy **3915 z 7971** VObów (proces zatrzymany; pełne przeliczenie zajęłoby ponad godzinę przy ok. 1 obiekcie/s). Dla pozycji (-200, 150, 0), (0, 150, 0), (-200, 255.2, 0), (0, 255.2, 0) trafienia to tylko korzenie poziomu (`vob:1`, `vob:1278`) o ogromnych bboxach. **Potwierdzone (częściowo):** w zebranej części nie ma VOba z bboxem obejmującym pozycje startowe.
- Wniosek: dwa VOby startowe (zCVob kamery i oCNpc gracza) nie są zapisane w pliku wejściowym. Zgadza się to z różnicą 7971 (plik) vs 8107 (silnik). **Hipoteza:** gra dodaje je przy wczytaniu. Pełne potwierdzenie wymaga przeliczenia pozostałych 4056 VObów.
- Nie zrobione w tej rundzie: odtworzenie kolejności zrzutu z kroku 20, ASCII_PROPS, właściwości VObów.
- Procesy: worker offline zatrzymany; gra nie była uruchomiona. Oryginał i DevBridge nietknięte.

## Krok 33: wyszukiwanie tekstowe oCNpc i ASCII_PROPS (wynik: brak oCNpc w plikach; ASCII_PROPS to inny tryb niż zapis świata)

- Wyszukiwanie ciągu `oCNpc` (grep, pliki binarne): **0 trafień** w `OLDWORLD_TEST_IN.ZEN` (wejście, BIN_SAFE), `NH3_CHK.ZEN` i `TEST_SAVE_CHK.ZEN` (wyjścia ASCII). Dla porównania `zCVob` występuje we wszystkich. **Potwierdzone tekstowo:** klasa NPC nie jest zapisana w żadnym z plików, więc gracz nie jest częścią zapisu. Wniosek zgodny z krokami 31–32: gracz jest dodawany przy wczytaniu. (Liczby wystąpień `zCVob` w pliku binarnym są przybliżone, nie służą do porównań.)
- `ASCII_PROPS` w SpacerNET_Union (`reference/SpacerNET_Union/SpacerNET_Union`, `Export.cpp`, `MatManager.cpp`, `Search.cpp`, `SpacerApp.cpp`): używany przy eksporcie, zapisie materiałów i wyszukiwaniu, **nie** przy zapisie świata. Zapis świata w Spacerze (`World.cpp`) korzysta z trybu `zWLD_SAVE_EDITOR_UNCOMPILED` i zapisuje ASCII zwykłym archiwizatorem. **Potwierdzone (test statyczny):** różnica trybów. Przeniesienie `ASCII_PROPS` do ZenBridge nie jest potrzebne do zapisu świata; byłoby potrzebne do właściwości VObów i wyszukiwania, czego nie zrobiono.
- Nie zrobione: odtworzenie kolejności zrzutu z kroku 20 (wymaga uruchomienia gry).

## Krok 34: odtworzenie kolejności zrzutu z kroku 20 (wynik: nieudane; zrzut biały)

- Przebieg: start gry, `open OLDWORLD_TEST_IN.ZEN` (ok), `screen_clear` (removed=5, left=0), `shot r20.png`. Bez poleceń kamery. **Potwierdzone:** zrzut **biały**.
- Wniosek: sama kolejność `open` → `screen_clear` → zrzut nie daje obrazu świata. Obraz miasta z kroku 20 powstał przy innej kolejności poleceń, której nie udało się odtworzyć z zapisów w tej rundzie. Nie ustalono, które polecenie tam było (prawdopodobnie `suppress_menu on` lub `drop_menu` przed `screen_clear`). **Nie potwierdzone.**
- Port `ASCII_PROPS` do odczytu/zapisu właściwości VObów: **nie zrobiony** w tej rundzie. Wymaga osobnej implementacji i testu z kopią świata, z kopią zapasową i sumą kontrolną.
- Procesy gry zamknięte; oryginał i DevBridge nietknięte.

## Krok 35: odtworzenie obrazu miasta z kroku 20 (wynik: **potwierdzone**; kolejność: `open` → `suppress_menu on` → `screen_views` → `screen_clear` → zrzut)

- Przebieg: `open OLDWORLD_TEST_IN.ZEN` (ok), `suppress_menu on` (ok), `screen_views` (children=5), `screen_clear` (removed=5, left=0), zrzut `r20b.png`.
- **Potwierdzone na zrzucie:** świat `OLDWORLD_TEST_IN` z kamiennymi budynkami, ulicą i **postacią gracza** na drewnianej platformie. Obraz zgodny z krokiem 20.
- Różnica względem kroku 34 (biały obraz): dodanie `suppress_menu on` przed czyszczeniem widoków. Bez tego menu i widoki zostają, a `screen_clear` nie odsłania świata. Potwierdzone porównaniem dwóch przebiegów.
- Wniosek dla białego obrazu: po aktywacji kamery gry biel pojawia się także przy tej kolejności (krok 30–31), więc problem biały jest odrębny od problemu menu.
- Postać gracza widoczna na zrzucie potwierdza, że gracz jest dodawany przy wczytaniu (zgodnie z krokami 31–33).
- Procesy gry zamknięte; oryginał i DevBridge nietknięte.

## Krok 36: ruch kamery przy poprawnej kolejności (wynik: **świat widoczny po ruchu kamery**; biały obraz wynikał z kolejności menu, nie z kamery)

- Przebieg: `open` → `suppress_menu on` → `screen_clear` → zrzut `cm-a` → `camera_move -200 300 -400` (przed: -259.8, 397.7, 0) → zrzut `cm-b` → `vob_add_visual -200 270 -700 6617` → `list_vobs` (total=8108) → zrzut `cm-c`.
- **Potwierdzone na zrzutach:** `cm-a`, `cm-b` i `cm-c` pokazują świat z postacią gracza. Po `camera_move` z `Activate()` obraz **nie jest biały**; widok się zmienia (widać inne ujęcie chmur i budynków, `cm-b` i `cm-c` różnią się od `cm-a`).
- **Wniosek:** biały obraz w krokach 21–34 wynikał z kolejności menu (brak `suppress_menu on`), a nie z aktywacji kamery gry. To koryguje wnioski z kroków 30–31, które przypisywały biel kamerze. Korekta: **potwierdzone** dla tej kolejności.
- **VOb dodany (8108) z wizualem drzwi**, ale **na zrzucie nie widać go wyraźnie**. Pozycja (-200, 270, -700) może być poza polem widzenia kamery (kamera w (-200, 300, -400) patrzy w innym kierunku). **Nie potwierdzone**: widoczność VOba wymaga kamery skierowanej na jego pozycję.
- Procesy gry zamknięte; oryginał i DevBridge nietknięte.

## Krok 37: macierz kamery i umieszczenie VOba przed kamerą (wynik: częściowo; kierunek patrzenia niejednoznaczny; NEWWORLD.ZEN i ASCII_PROPS nie zrobione)

- Po `open` → `suppress_menu on` → `screen_clear` → `camera_move -200 300 -400`: `camera_matrix` (aktywna = kamera gry). Macierz (wiersze): row0 (-0, -0, -1, -0.004), row1 (0.124, 0.992, -0, -362.481), row2 (0.992, -0.124, -0, 307.002). Viewport 1680×1050. **Potwierdzone** (odczyt z silnika).
- **Niejednoznaczne:** który wiersz/kolumna jest wektorem patrzenia. Kandydaci: (0,0,-1) albo (0.992,-0.124,0). Nie rozstrzygnięto bez testu. Umieszczenie VOba 400 jednostek przed kamerą wymaga tego rozstrzygnięcia.
- **Nie zrobione:** NEWWORLD.ZEN (w kopii testowej jest tylko OLDWORLD_TEST_IN.ZEN; zbiorcze milestone wymaga pliku, którego nie ma), port ASCII_PROPS (nie zaczęty).
- Procesy gry zamknięte; oryginał i DevBridge nietknięte.

## Krok 38: VOb przed kamerą (wynik: **potwierdzone na zrzucie**; kierunek patrzenia = wektor at zCVob kamery)

- Dodano `vob_in_front <odległość> <indeks>`: VOb z wizualem obiektu `<indeks>`, umieszczony `<odległość>` jednostek wzdłuż `zCVob::GetAtVectorWorld()` kamery gry (`reference/apis/gothic-api/ZenGin/Gothic_II_Addon/API/zVob.h:265`).
- Kompilacja: **potwierdzona** (DLL przebudowany 18:02, 0 błędów).
- Odczyt z silnika: at = (0.992, -0.124, 0). Pozycja VOba (137.1, 348.2, 0) = pozycja VOba kamery (-259.8, 397.7, 0) + 400 · at. Wskazuje to, że `camera_move` do (-200, 300, -400) **nie utrzymał się** — pozycja kamery wróciła do (-259.8, 397.7, 0) (zgodnie z krokiem 30). Kandydat (0, 0, -1) z kroku 37 **odrzucony**: at to (0.992, -0.124, 0).
- Zrzut `front.png`: **potwierdzone**: w kadrze widać metalową ramę z wizualem drzwi (VOb 6617) przed postacią, nad ulicą, na pozycji kamery w świecie.
- Nie zrobione: NEWWORLD.ZEN (wyszukiwanie w `sandbox/worlds/extracted-gothicvdfs` nie znalazło pliku), port ASCII_PROPS.
- Procesy gry zamknięte; oryginał i DevBridge nietknięte.
