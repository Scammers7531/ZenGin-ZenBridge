# Architektura

[English version](ARCHITECTURE.en.md)

**Stan 1.0.0-rc.3:** program Python `src/app/` udostępnia jednolite API JSON, zarządza sesją i przekazuje operacje do backendu offline C++20/ZenKit (`src/offline/`) lub wtyczki Union x86 (`src/native/`) w kopii Gothic II. Własny kod MIT; aktualne szczegóły i ograniczenia: [APP.md](APP.md), [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md). Geometrię, BSP i oświetlenie kompiluje oryginalny silnik przez wtyczkę.

## Historyczna architektura i decyzje (2026-12-11)

Poniższe założenia i pytania zachowano dla historii; nie opisują bieżącego stanu implementacji.

**Status: kierunek hybrydowy wskazany przez właściciela 2026-12-11** ([DECISIONS.md](DECISIONS.md)). Dokładny podział odpowiedzialności i sposób uruchamiania natywnego środowiska edytora **nie są przesądzone** — zostaną ustalone na podstawie badań. Dowody: [ZenKit i światy](research/2026-12-11-zenkit-worlds.md), [przyczyny różnic zapisu, natywny zapis i Spacer.NET](research/2026-12-11-native-save-spacernet.md), [poprawki ZenKit i macierz funkcji](research/2026-12-11-zenkit-fixes-and-matrix.md).

## Cel nadrzędny

ZenBridge jest **edytorem światów Gothica dla agentów AI** — programowym odpowiednikiem Spacera: otwieranie, przeglądanie, tworzenie i edycja VObów, WayNet, kompilacja świata i światła, bezpieczny zapis **oraz graficzny podgląd 3D** sterowany programowo. Nie jest wyłącznie analizatorem plików ZEN ani narzędziem konsolowym. Zob. [PROJECT_VISION.md](PROJECT_VISION.md).

## Preferowana architektura hybrydowa (wizja 2026-12-11)

Elementy, z których składa się ZenBridge:

1. **Własny główny program ZenBridge** — jeden spójny program z perspektywy użytkownika i agenta.
2. **Własny jednolity interfejs poleceń** — jedyny punkt wejścia dla agenta. Agent **nie wybiera backendów**; ZenBridge sam kieruje operację do właściwego komponentu.
3. **Backend offline** na odpowiednio zweryfikowanym ZenKit — operacje bez uruchomionego silnika (odczyt, zapytania, walidacja, diff, raporty, zapis po weryfikacji).
4. **Backend natywny** na ZenGin i Union — operacje wymagające silnika (kompilacja świata i światła, geometria, zapis referencyjny, kontrola wczytania przez silnik).
5. **Zaadaptowane mechanizmy edytorskie Spacer.NET** — wykorzystane z atrybucją, **bez forka**.
6. **Graficzny podgląd świata renderowany przez silnik Gothica** — kamera, zrzuty ekranu, podświetlanie, granice obiektów, WayNet, podgląd zasobów; wszystko dostępne programowo.
7. **Warstwa bezpieczeństwa** — walidacja, kopie zapasowe, raporty zmian, wycofanie (zob. [SAFETY.md](SAFETY.md)).

Ponadto rozważane są Phoenix Studio, SpacerNET_Interface, Gothic API oraz doświadczenia DevBridge (np. protokół komunikacji z procesem gry) — po audycie.

## Otwarte pytania techniczne (do zbadania, nie przesądzać)

- Podział odpowiedzialności między backendem offline a natywnym dla każdej grupy operacji (wstępna macierz: [badanie](research/2026-12-11-zenkit-fixes-and-matrix.md)).
- Sposób uruchamiania natywnego środowiska: np. proces Spacer2.exe lub Gothic2.exe z pluginem Union, tryb okna/bez okna, osadzenie widoku w programie ZenBridge.
- Komunikacja głównego programu z procesem natywnym (x86) i synchronizacja stanu świata między backendami.
- Mechanizm programowej kamery i zrzutów ekranu w ZenGin; wizualizacja granic, WayNetu i podświetleń.
- Format interfejsu poleceń (CLI, serwer lokalny, schemat operacji) — z zachowaniem niezależności od dostawcy AI.
- Język, system budowania, licencja projektu.

## Dotychczasowe ustalenia techniczne (zachowane)

- **Odczyt przez ZenKit** (MIT) — potwierdzony na 6 pełnych światach G2/NK bez ostrzeżeń.
- **Zapis offline: ZenKit z poprawkami** — przyczyny różnic `World::save()` zlokalizowane; siedem poprawek w kopii badawczej zmniejszyło różnice do 63–235 linii zrzutu na świat; `dataRaw`, `originalPose` i część chunków pozostają otwarte. Najlepiej zgłosić poprawki upstream. **Własna bezstratna warstwa zapisu nie jest przesądzona**; rozważymy ją dopiero, gdy poprawiony ZenKit i zapis natywny okażą się niewystarczające.
- **Natywny backend ZenGin** — plugin Union ZenBridge (x86, w procesie Spacer2.exe 2.6) korzystający z funkcji silnika używanych przez Spacer.NET: `oCGame::LoadGame`/`SaveWorld`, `zCArchiverFactory` z `zARC_MODE_ASCII_PROPS`, `zCObject::CreateNewInstance`, `CompileWorld`, `GenerateStaticWorldLighting`. Wzorce z SpacerNET_Union (MIT) adaptujemy z atrybucją, bez forka. Ten sam proces jest naturalnym kandydatem do renderowania podglądu 3D (**hipoteza**, do zbadania).
- **Weryfikacja niezależna** — każdy zapis porównujemy niezależnym czytnikiem (prototyp `bsdump`) z oryginałem i planem zmian.
- Program główny nie musi być x86 tylko dlatego, że backend natywny nim jest.

## Odrzucone lub niezalecane

- **Sam `World::save()` ZenKit 1.3.0 bez poprawek** — wykazana utrata danych.
- **Własny silnik graficzny** — niezalecany; preferowane renderowanie przez ZenGin.
- **Fork Spacer.NET** — wykluczony. Wariant „zastępcza DLL interfejsu” sterująca niezmienionym pluginem jest możliwy, ale wiąże ZenBridge z wewnętrznym ABI konkretnej wersji Spacer.NET.
- **Narzędzie wyłącznie offline/konsolowe** jako produkt docelowy — niezgodne z wizją (brak podglądu 3D i funkcji wymagających silnika). Rdzeń offline pozostaje elementem hybrydy.

### Zastąpione założenia

- Wcześniejsza rekomendacja (2026-12-11, przed wizją) traktowała „plugin Union jako jedyny rdzeń” za niezalecany, a backend natywny jako dodatek. Nadal nie jest jedynym rdzeniem, ale jest **pełnoprawnym, wymaganym backendem**, bo podgląd 3D jest fundamentalny.
- Założenie „interfejs graficzny nie jest wczesnym priorytetem” zostało **zastąpione** — podgląd 3D jest wymaganiem fundamentalnym (nie dotyczy to odtwarzania pełnego GUI Spacera).

## Kryteria oceny

Poprawność dla wariantów ZEN Nocy Kruka; bezpieczny zapis, walidacja, kopia, wycofanie; zdolność do renderowania i programowego sterowania podglądem; prawa do ponownego użycia; przenośność; testowalność; jeden interfejs dla agenta; niezależność od DevBridge i dostawców AI.

## Otwarte decyzje właściciela

Szczegółowy podział komponentów, sposób uruchamiania środowiska natywnego, zgłaszanie poprawek do ZenKit, instalacja Union runtime w kopii testowej gry, język (C++20 naturalny przy ZenKit i Union), system budowania (CMake), licencja projektu.
