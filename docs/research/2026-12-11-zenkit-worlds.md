# Badanie: światy testowe Gothic II i ZenKit (2026-12-11)

[English version](2026-12-11-zenkit-worlds.en.md)

Raport z ostatniego etapu przygotowawczego. Rozróżnienie: **potwierdzone** = wynik testu na rzeczywistych plikach; **test statyczny** = analiza kodu lub dokumentacji; **hipoteza** = niezweryfikowane.

## 1. Światy testowe

**Narzędzie:** GothicVDFS 2.6 (mod), autor Nico Bendlin, licencja BSD 3-Clause, pobrany ze strony autora (`http://www.bendlins.de/nico/gothic2/GothicVDFS.zip`, wskazanej przez dokumentację GMC). SHA-256 `GothicVDFS.exe`: `DB383973D0F7D198F971767D330D42D4042CBC9C8186B43D85A19AAC3D286A20`. Plik nie jest podpisany. Wersja z mirrora GothicII/tools to starsza 1.6.2 i nie była używana. Wybrano GothicVDFS, bo ma CLI (`/X <wolumin> <katalog>`) i wypakowuje bez instalacji MDK.

**Źródło:** `game/Data/Worlds.vdf` (SHA-256 `C1CC280A…3BD601`) i `game/Data/Worlds_Addon.vdf` (`09074C4C…CD57BC`). Sumy przed i po wypakowaniu są identyczne (`logs/worlds-vdf-sha256-before.txt`, `-after.txt`) — **potwierdzone**, że archiwa nie zostały zmienione.

**Wynik:** `sandbox/worlds/extracted-gothicvdfs/` (tylko do odczytu, atrybut read-only), pochodzenie i SHA-256 w `sandbox/worlds/MANIFEST.json`. Razem 236 492 073 B.

| Świat | Wolumin | Wariant | Rozmiar [B] | SHA-256 (początek) |
|---|---|---|---|---|
| NEWWORLD.ZEN | Worlds_Addon | Noc Kruka (31.7.2003) | 75 387 729 | B4DAC867… |
| OLDWORLD.ZEN | Worlds_Addon | Noc Kruka (25.7.2003) | 15 054 355 | 618B1F7D… |
| ADDONWORLD.ZEN | Worlds_Addon | Noc Kruka (31.7.2003) | 45 228 300 | DDED2A85… |
| NEWWORLD.ZEN | Worlds | G2 klasyczny (6.11.2002) | 68 734 339 | 95FE75F8… |
| OLDWORLD.ZEN | Worlds | G2 klasyczny (3.11.2002) | 14 939 081 | 78BDB81E… |
| DRAGONISLAND.ZEN | Worlds | G2 (6.11.2002; brak wersji w Addon) | 17 136 793 | 9381639E… |
| FIRETREE_LAMP/LAMP1/MEDIUM, ITLSTORCHBURNING | Worlds | małe ASCII (prefaby) | 2–4 KB | zob. MANIFEST |

Wszystkie pełne światy to archiwa `zCArchiverBinSafe` (BIN_SAFE, bs_version 2); małe pliki to ASCII. Gra ładuje wersje z `Worlds_Addon.vdf` (nowszy znacznik czasu), więc dla Nocy Kruka miarodajne są światy NK.

## 2. Odczyt przez ZenKit — potwierdzone

ZenKit 1.3.0, commit `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` (MIT), zbudowany x64 (MSVC 14.44) z kopii w `build/research/zenkit-src`. `reference/` pozostało nietknięte. Prototyp: `research/zenkit-probe/` (`zkprobe` + niezależny czytnik `bsdump`).

| Świat (NK) | Czas odczytu | VObów | Głęb. | Waypointy / krawędzie | Wierzchołki | Wielokąty (trójkąty) | Materiały | Lightmapy | Węzły BSP | Sektory |
|---|---|---|---|---|---|---|---|---|---|---|
| NEWWORLD | 1,6 s | 23 288 | 5 | 2959 / 3402 | 260 696 | 473 502 | 1400 | 10 034 | 11 510 | 154 |
| OLDWORLD | 0,4 s | 7 971 | 6 | 1408 / 1771 | 48 332 | 87 963 | 543 | 800 | 6 158 | 38 |
| ADDONWORLD | 0,9 s | 10 134 | 6 | 1510 / 1712 | 178 074 | 331 888 | 898 | 8 123 | 7 698 | 74 |
| DRAGONISLAND | 0,3 s | 2 261 | 4 | 315 / 375 | 48 528 | 93 002 | 441 | 4 143 | 1 576 | 40 |

Wszystkie 6 pełnych światów (3 NK + 3 G2 klasyczne) wczytały się **bez ostrzeżeń i błędów ZenKit**. Liczby VObów według klas zgadzają się z niezależnym `bsdump` (np. NK NEWWORLD: 2331 `oCItem`, 3401 `zCVobLight`, 56 `zCMover`, 2959 `zCWaypoint`). Odczyt obejmuje geometrię i BSP (`MeshAndBsp`), pełną hierarchię VObów, WayNet, movery, triggery, światła, dźwięki, strefy i moby.

## 3. Zapis przez ZenKit (`World::save`) — potwierdzone, z wynikiem negatywnym

Procedura: odczyt → zapis bez zmian do **nowego** pliku w `sandbox/worlds/roundtrip/` → ponowny odczyt → porównanie modeli (zkprobe) → porównanie wszystkich wpisów archiwum niezależnym `bsdump` → drugi przebieg (wynik → wynik2). Sumy wejścia przed i po każdym teście były identyczne.

**Usterka blokująca na Windows:** zapis kończył się awarią procesu `0xC0000409`. Przyczyna (test statyczny + potwierdzenie po poprawce): `strftime` z formatem GNU `%-d.%-m.%Y` w `ArchiveAscii/Binary/Binsafe.cc`, którego MSVC nie obsługuje. W kopii badawczej zastosowano łatkę `%#d.%#m.%Y` (`research/zenkit-probe/zenkit-msvc-strftime.patch`). ZenKit zapisuje też nazwę użytkownika Windows (`USERNAME`) do nagłówka — prywatność; w testach podstawiono neutralną nazwę.

**Wyniki po łatce (BinSafe):**

| Świat NK | Rozmiar wej. → wyj. | Różniące się wpisy (bsdump) | Model po odczycie (zkprobe) |
|---|---|---|---|
| OLDWORLD | 15 054 355 → 15 009 127 | 15 158 / 88 244 | FAIL: indeksy wielokątów, `bias`/`ambient` 1171 VObów |
| ADDONWORLD | 45 228 300 → 45 072 701 | 20 249 / 115 658 | FAIL: indeksy wielokątów, `bias`/`ambient` 1937 VObów |
| NEWWORLD | 75 387 729 → 75 028 588 | 43 148 / 270 331 | FAIL: indeksy wielokątów, `bias`/`ambient` 5029 VObów |

Zachowane bez zmian (zkprobe): liczba i hierarchia VObów, nazwy, pozycje, bbox, rotacje, wizualizacje, WayNet (punkty i krawędzie), wierzchołki, cechy wierzchołków, materiały, liczba lightmap, cały BSP (węzły, liście, sektory, light points).

**Wykryte zmiany i utrata danych:**

1. **Błędne nazwy kluczy** — `zCVobSound`: 9 pól (`sndMode`, `sndRadius`, `sndConeAngle`…) zapisanych pod nazwą `sndVolume`; `zCMover`: `stayOpenTimeSec`, `moverLocked`, `touchBlockerDamage` jako `autoLinkEnabled`; `zCTriggerList`: `numTargets` zamiast oryginalnego `numTarget`. Dotyczy np. 540 dźwięków i 56 moverów w NEWWORLD. Wartości są w kolejności, ale silnik może szukać kluczy po nazwie (hipoteza do sprawdzenia w Spacerze).
2. **Packed zCVob (`dataRaw`)** — przekodowany dla 4298–12 856 VObów na świat; po ponownym odczycie zmienia się `bias` i `ambient`.
3. **`colorAniList` świateł** — dopisywany prefiks `1 `; w drugim przebiegu dochodzi fałszywy kolor `(1 1 1)`. Uszkodzenie narasta przy każdym zapisie.
4. **Wersje obiektów wizualizacji** — `zCProgMeshProto`, `zCDecal`, `zCMesh` zapisywane z wersją `0` zamiast `64513`.
5. **Geometria** — chunki `B020` (materiały, +50 B, ostrzeżenie „1 bytes overflowed in section b020” przy ponownym odczycie), `B026` (lightmapy) i `B050` (wielokąty) różnią się; listy indeksów wierzchołków i cech trójkątów przesuwają się od pewnego trójkąta i dryfują z każdym zapisem.
6. **Numeracja `childsN`** — przesunięta o jeden względem oryginału (ZenKit zaczyna od `childs0`).
7. Normalizacja `bool` 0xFFFFFFFF → 1 (`locked`, `moveable`) — prawdopodobnie nieszkodliwa.
8. **Brak idempotencji** — drugi zapis różni się od pierwszego (321 wierszy w OLDWORLD).

**Wniosek:** odczyt ZenKit jest wiarygodny na tych danych; **zapis ZenKit w obecnej wersji nie jest bezpieczny** dla pełnych światów Gothic II — zmienia dane bez zgłoszenia błędu. Pomyślne zakończenie zapisu nie jest dowodem integralności. Nie sprawdzano wyników w silniku (Spacer/gra) — wymaga osobnej zgody.

## 4. Analiza ZenKit (test statyczny)

| Zagadnienie | Stan w ZenKit 1.3.0 |
|---|---|
| Pełne skompilowane światy G2 | Odczyt: tak (potwierdzone). Zapis: tak, ale stratny (wyżej). |
| VOby i klasy | ok. 40 klas VObów G1/G2 z polami; nieznana klasa jest **pomijana razem z całym poddrzewem** (`parse_vob_tree`) — przy zapisie znika. |
| Hierarchia | Drzewo `children`, zachowana przy odczycie. |
| WayNet | Punkty i krawędzie; round-trip zgodny. |
| Movery, triggery | Odczyt pełny; zapis z błędnymi kluczami (mover, triggerList). |
| Geometria i BSP | Odczyt `MeshAndBsp`; zapis przebudowuje chunki — brak bitowej zgodności, przesunięcia indeksów. Brak kompilacji świata (BSP, światło). |
| Nieznane dane | Nie są przechowywane: nieobsłużone obiekty są pomijane (`skip_object`), nieznane pola nie są zachowywane. |
| Warianty archiwów | Odczyt ASCII, BINARY, BINSAFE; zapis wszystkich trzech (zapis zweryfikowano tylko dla BINSAFE). Zip VDF (Union) opcjonalnie. |
| `World::save()` | Brak trybu zachowania oryginalnych bajtów; header z bieżącą datą i nazwą użytkownika; crash na MSVC bez łatki; zapis nie raportuje strat. |
| Platforma | Czysty C++20, CMake; działa jako x64 — nie wymaga x86 ani uruchomionego silnika. |
| Licencja | MIT; zależności: libsquish (MIT), doctest (MIT, tylko testy), opcjonalnie miniz (MIT). Zgodne z dowolną licencją ZenBridge przy zachowaniu informacji o prawach autorskich. |

## 5. Porównanie podejść

| Kryterium | ZenKit (offline) | Natywny ZenGin przez Union API (plugin) | Spacer.NET |
|---|---|---|---|
| Niezależność od uruchomionego Gothica | tak | nie — działa w procesie Gothic2/Spacer2 | nie — plugin Spacera |
| Architektura | dowolna (x64) | x86 (proces 32-bit silnika) | x86 + .NET Framework 4.0 |
| Zgodność zapisu | obecnie stratny | wierny formatowi z definicji (serializacja silnika) — hipoteza do potwierdzenia | jak silnik (używa Spacera) |
| Kompilacja świata, światła, BSP | brak | dostępna w silniku | dostępna |
| Automatyzacja przez agenta | łatwa (CLI/JSON) | możliwa (jak DevBridge), wymaga uruchomienia silnika | GUI; brak interfejsu dla agentów |
| Zależności / licencje | MIT | Union API BSD-3; Gothic API BSD-3; runtime Union; Spacer2.exe z G2MDK (EULA) | MIT, ale wymaga plików tylko z wydania binarnego (`zwe_controller.dll`, `SpacerNET.patch`, własne `vdfs32g.lib`) |
| Testowalność w CI | wysoka | niska | niska |

## 6. Rekomendacja architektury (do decyzji właściciela)

**Samodzielny program offline (x64, CLI/JSON dla agentów) z ZenKit jako warstwą odczytu**, oraz **własną, bezstratną warstwą zapisu na poziomie archiwum** zamiast `World::save()`:

- Analiza, zapytania, walidacja i diff — na ZenKit (odczyt potwierdzony).
- Zapis — „chirurgiczny”: niezmienione części (w tym blok `MeshAndBsp` i niezmienione VOby) kopiowane bajt w bajt; ponownie serializowane tylko zmienione obiekty, z kluczami i wersjami jak w oryginale. Niezależny czytnik (rozwinięty `bsdump`) służy do diffu i weryfikacji.
- Poprawki znalezionych błędów można zgłosić do ZenKit (MIT) — korzyść dla obu projektów, ale ZenBridge nie powinien zależeć od ich przyjęcia.
- **Opcjonalny backend silnikowy** (Union, x86) dopiero dla operacji, których offline nie da się wykonać wiernie (kompilacja świata/światła, edycja geometrii) i jako złoty wzorzec weryfikacji — nie jako zależność rdzenia.
- ZenBridge **nie musi być x86**; x86 dotyczy tylko ewentualnego backendu w procesie silnika.

Uzasadnienie: spełnia preferencję właściciela (program niezależny od uruchomionej gry), nie tworzy parsera od zera (ZenKit), a jednocześnie omija wykazane straty zapisu ZenKit.

## 7. Weryfikacja w silniku — proponowany zakres (wymaga zgody)

1. Osobna kopia gry w `sandbox/` (nie `game/`), bez zmian w oryginale.
2. Spacer2.exe: otwarcie oryginału i pliku round-trip (ZenKit) — porównanie logu zSpy, liczby VObów, wizualnej poprawności geometrii i świateł.
3. Gothic2.exe: start gry na świecie round-trip (np. przez `.ini` kopii), krótka kontrola dźwięków, moverów, świateł.
4. Zapis świata przez Spacer i porównanie `bsdump` z oryginałem (czy silnik sam zachowuje dane bitowo).

## 8. Odtwarzanie

```powershell
pwsh -File research/zenkit-probe/run-roundtrip.ps1 -World <ścieżka ZEN w sandbox> -Name NK_OLDWORLD
```

Budowa prototypu i ZenKit: zob. `research/zenkit-probe/README.md`. Raporty: `logs/zenkit-probe/` (lokalne, niepublikowane).
