# Próba testu natywnego w silniku (Gothic II NotR 2.6) — wynik: nieudana, z przyczyną

Data: 2026-12-11 · Zakres: ograniczony czasowo, tylko kopia `sandbox/engine-test/game`. Oryginalna gra nie była zmieniana.

**Wynik: nie udało się wczytać ani zapisać świata.** Test nie doszedł do wywołania `oCGame::LoadGame`. Poniżej co się udało i co nie.

## Co zrobiono

| Krok | Wynik | Dowód |
|---|---|---|
| Kopia zapasowa `game/` do `sandbox/engine-test/game` | udana | 3 992 244 824 B, takie same jak w `game/`; SHA-256 `Gothic2.exe` zgodny (0655B481…) |
| Weryfikacja oryginału po teście | oryginał nietknięty | `game/System/Gothic2.exe` i `game/Data/Worlds_Addon.vdf` (09074C4C…) zgodne z hashami z poprzednich logów |
| Weryfikacja wersji `Gothic2.exe` | zgodna z NotR 2.6 | pole w offsecie 0x168 = 0x3D4318, to samo, co sprawdza SpacerNET_Init (test statyczny) |
| Build Union API (x86, out-of-tree) | udany | `UnionAPI.dll` (PE 0x14C), `reference/` bez zmian |
| Plugin `native_test.dll` (x86, MT) | zbudowany | `research/engine-test/native_test.cc`; hook `oCGame::Render` (0x006C86A0) przez Detours |
| Injector `inject.exe` | zadziałał | uruchomił `Gothic2.exe` w kopii, `LoadLibraryW` zwrócił uchwyt modułu |
| Hook zainstalowany | tak | w logu: `DLL attached`, `hook installed` |
| Pierwsze wywołanie `Render` | **nie zaobserwowane** | w logu brak `first Render call seen` przez ok. 3 min (dwa przebiegi) |
| Wczytanie OLDWORLD (`LoadGame`) | **nie wykonane** | brak wpisu `LoadGame ... calling` |
| Zapis (`SaveWorld`) | **nie wykonane** | brak wpisu `SaveWorld ... calling` |

Stan procesu gry: w pierwszym przebiegu „responding = True”, w drugim „responding = False”. Oba zakończone zabiciem procesu, który uruchomiliśmy.

## Dlaczego to się nie udało (hipotezy, nie potwierdzone)

1. **Hook nie trafił w pętlę klatek.** Adres `oCGame::Render` z nagłówków gothic-api może nie być wywoływany w stanie intro/menu albo silnik renderuje inną ścieżką. To jest najbardziej prawdopodobna przyczyna.
2. **Gra utknęła w filmie intro** (`binkw32.dll`), zanim doszło do renderowania świata. Brak parametru pomijającego intro w tym teście.
3. Możliwy konflikt Detours z uruchomieniem gry (wstrzyknięcie przez zdalny wątek tuż po starcie).

## Czego nie wiemy

- Czy `LoadGame(-2, "OLDWORLD_TEST_IN.ZEN")` działa w tej wersji (wzorzec z Spacera, niepotwierdzony).
- Czy zapis natywny jest bajtowo zgodny z wejściem (nie doszliśmy do zapisu).
- Czy silnik akceptuje plik świata podany jako luźny plik w `Data/Worlds` (założenie, niesprawdzone).

## Druga próba (ta sama sesja, ten sam limit)

- Hook przeniesiony z oCGame::Render na CGameManager::Run (0x00425830, z gothic-api, główna pętla gry).
- Wynik: DLL załadowana i hook zainstalowany, ale **ani jedno wywołanie Run nie zostało zaobserwowane** (brak wpisu `first CGameManager::Run call seen`). Gra w tym czasie raz była, raz nie była odpowiadająca.
- Wniosek: gra nie doszła do głównej pętli w czasie testu. Najbardziej prawdopodobna przyczyna to blokada w filmie intro (`binkw32.dll`), co potwierdzałoby brak odpowiedzi okna. To nadal hipoteza.
- Nie próbowano trzeciego podejścia (np. parametru pomijającego filmy), zgodnie z limitem.
- Proces gry został zatrzymany (tylko proces uruchomiony przez test). Pliki w game/ nieruszone (hash Gothic2.exe i Worlds_Addon.vdf zgodne).

## Trzecia próba (pominięcie filmów intro, ten sam limit czasu)

- Pominięcie filmów: w kopii sandbox/engine-test/game/System/Gothic.ini ustawiono playLogoVideos=0 (w pliku gry jest opis: „if set to 0 no intro logo videos will be played”; to potwierdza sam plik, a nie testem). Oryginalny game/System/Gothic.ini nietknięty (SHA-256 zgodny z poprzednim sprawdzeniem).
- Hook: CGameManager::Run (0x00425830), ta sama DLL co w drugiej próbie.
- Wynik: DLL załadowana, hook zainstalowany, **nadal brak ani jednego wywołania Run** przez ok. 3 minuty. Gra odpowiadała (esponding=True), zużycie CPU było niskie i prawie stałe (ok. 12–13 s), więc proces był bezczynny, a nie zajęty.
- Wniosek: wyłączenie filmów nie wystarczyło. Blokada jest gdzie indziej (np. w inicjalizacji przed pętlą Run, w oknie startowym albo w oczekiwaniu na coś). Przyczyna nieustalona.
- Limit czasu wykorzystany; proces testowy zatrzymany. Hashe Gothic2.exe, Worlds_Addon.vdf i Gothic.ini w game/ zgodne z oryginałem.
## Następny krok (do decyzji)

Hook na funkcję wywoływaną w każdej klatce gry, która działa też w menu i intro (do ustalenia w `gothic-api`), oraz uruchomienie gry z pominięciem filmów. Każde podejście wymaga kolejnego uruchomienia gry w kopii testowej z zgodą właściciela.

## Pliki

- `research/engine-test/native_test.cc`, `research/engine-test/inject.cc` (prototypy badawcze, nie część produktu).
- Log próby: `engine-test-log.txt` w katalogu roboczym gry w kopii testowej (lokalny, nie publikować). Plugin z trzech prób był zbudowany ze ścieżką bezwzględną; w repozytorium zapisano ścieżkę względną, bez ścieżek maszyny.
- Stan `reference/apis/union-api` nie zmieniony (0 zmian w drzewie).
