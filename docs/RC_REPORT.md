# Raport gotowości ZenBridge 1.0 RC

[English version](RC_REPORT.en.md)

Stan: 2026-12-22, gałąź `claude/project-thread-yuynq2`. To **kandydat**, nie wydanie: nie ma tagu, wydania na GitHubie ani scalenia do `main`. Oznaczenia dowodów: **[gra]** — prawdziwy Gothic II NK na kopii testowej; **[pakiet]** — prawdziwy backend offline bez gry; **[test]** — testy jednostkowe.

## 1. Ocena

Kandydat jest gotowy do niezależnego audytu kodu i do testu praktycznego na kopii GO3. Nie jest gotowy do wydania 1.0: otwarte punkty są w sekcji 4, a dwa z nich wymagają decyzji właściciela.

## 2. Co zostało domknięte w etapie RC

| Pozycja | Wynik | Dowód |
|---|---|---|
| A05 zapis bez siatki (`save_world uncompiled`) | działa | `scenario_uncompiled_indoor.py` 25/25 **[gra]** |
| A13 kompilacja `mode=indoor` | działa; sektory indoor nie mają nazw | jw. |
| F05 `STATIC_LIGHT_NO_PORTAL` | zgodna z silnikiem dla 2750/2750 świateł statycznych NEWWORLD; na małych światach różnica opisana w sekcji 4 | `diag_light_sectors.py` 19/19 **[gra]** |
| I04 zakładka Spawn, `spawnlist_spacernet.txt` | działa; na `STARTUP_NEWWORLD` zbiera spawn ze skryptów gry | `suite_scripts.py` **[pakiet]**, GUI |
| I06 `oCNpc` w ZEN | działa; wcześniejsza „blokada silnika” była błędem postaci zapisu | `scenario_npc_zen.py` 21/21 **[gra]** |
| H16 zapis PFX (`script_patch_dat`) | działa bez kompilatora Daedalus, z ograniczeniami z sekcji 4 | `scenario_pfx_dat.py` 12/12 **[gra]** |
| G-14 czas, deszcz, renderowanie, zasięg | powtórzone | 15/15, 14/14, 13/13, 9/9 **[gra]** |
| G-18 podgląd PFX | powtórzone | 22/22 **[gra]** |
| P2 trwałość kompilacji regionalnej | potwierdzona | 216/216 i 291/291 **[gra]** |
| Skutki poleceń API w silniku | potwierdzone | `scenario_api_engine.py` 40/40 i 15/15 **[gra]** |
| GUI | audyt wszystkich zakładek, trzy znalezione błędy naprawione | [GUI_AUDIT.md](GUI_AUDIT.md) |

## 3. Regresja na kodzie kandydata

@@REGRESJA@@

## 4. Otwarte ograniczenia

1. **G-10, granice regionu.** Róg na granicy regionu, który dzieli cechę z rogiem wewnątrz, może zachować stary kolor albo przejąć kolor wnętrza. Kompilacja regionu nie jest szybsza od pełnej. To nie jest pełne spełnienie pierwotnego kryterium, tylko udokumentowana granica.
2. **F05.** Reguła ocenia liść BSP w pozycji światła, silnik pierwszy liść obiektu. Na domu testowym silnik zgłosił dwa światła więcej niż reguła.
3. **`script_patch_dat`** zmienia tylko pola przypisane w konstruktorze instancji stałą, której nie używa nic innego. W pozostałych przypadkach odmawia. Nowe efekty wymagają kompilatora Daedalus.
4. **`oCNpc`:** w świecie zapisuje się tylko instancja. Zachowania NPC w dłuższej rozgrywce nie sprawdzano.
5. **F09 (kontroler nieba) i H13 (presety kamer dialogowych)** nie są zrobione. Czekają na decyzję właściciela, czy należą do 1.0.
6. **Klasy nieznane ZenKit:** zapis takiego świata jest odrzucany, a nie zachowuje danych.
7. **Zapis nie jest zgodny z oryginałem bajt w bajt.** Zgodność jest strukturalna i sprawdzana przy każdym zapisie.
8. **Union** nie jest w pakiecie (licencja); instalator bierze go z plików użytkownika. Licencja samego ZenBridge nie jest wybrana.
9. **Testy w grze nie działają w CI.** CI obejmuje backend offline i testy statyczne na Linuksie (także ASan/UBSan) i Windows.
10. Pozostałe ograniczenia: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Pakiet

@@PAKIET@@

## 6. Instrukcja dla niezależnego audytora

1. **Kod i budowa.** `scripts/fetch-zenkit.sh` pobiera ZenKit w ustalonej rewizji, nakłada 17 łatek i sprawdza sumę drzewa. Potem `cmake -S . -B build` i `ctest` (szczegóły: [ENVIRONMENT.md](ENVIRONMENT.md)).
2. **Od czego zacząć przegląd.** Zapis: `src/offline/world_session.cc` (weryfikacja i odcisk świata). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Wtyczka: `src/native/plugin/zenbridge_plugin.cc`. Łatki formatu: `patches/zenkit/`.
3. **Testy bez gry.** `build\tools-python\python.exe -I scripts\app\suite_<nazwa>.py` dla `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`. Zasady i wyrocznie: [API_TESTS.md](API_TESTS.md).
4. **Testy w grze.** Wymagają kopii testowej (`scripts/native/New-NativeTestGame.ps1`). Uruchamiaj po jednym scenariuszu naraz. Każdy zapisuje `result.json` i przywraca wtyczkę oraz `Gothic.ini`.
5. **Szukanie fałszywych zaliczeń.** Najwięcej historii mają diagnostyki G-10: `region_compare.py`, `diag_region_polygons.py` i ich testy `tests/app/test_region_*.py`. Każdy scenariusz powinien mieć kontrolę, która zawodzi po cofnięciu zmiany.
6. **Pakiet.** `scripts/check-portable-isolated.py <zip>` rozpakowuje go do ścieżki z polskimi znakami i sprawdza sumy, brak plików gry, stdio, HTTP i GUI.
7. **Test na GO3** wykonuj wyłącznie na kopii. ZenBridge zapisuje do nowego pliku, ale kopia chroni przed błędem obsługi.
