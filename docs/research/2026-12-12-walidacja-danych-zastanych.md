# Walidacja danych zastanych a nowe edycje (etap 11)

Źródło: raporty agenta lokalnego (`docs/research/2026-12-12-acceptance-noc-kruka.md`, commit 578aaba na gałęzi agenta). **Potwierdzone** (raport): trzy oryginalne światy Noc Kruka otwierają się poprawnie, ale niezmodyfikowany zapis był blokowany: OLDWORLD 58 błędów (57 macierzy + 1 krawędź własna), ADDONWORLD 235, NEWWORLD 211.

## Przyczyna
**Test statyczny:** `validate` stosowała do danych zastanych tolerancję przeznaczoną dla nowych wartości (ortogonalność 1e-3). Przyczyna samego odchylenia (~2,5e-3) w oryginalnych plikach jest **nieustalona**; hipotezy: zaokrąglenia edytora, skala w macierzy. Rozkład na prawdziwych danych jest nieznany, więc progi są hipotezą.

## Zasady
- Dane zastane: błąd tylko dla macierzy uszkodzonej (NaN/Inf, długość kolumny poza (0,01; 100), |det| < 1e-6). Odchylenie > 1e-3 to `informational.rotation_drift` (liczba, `max_deviation`, przykłady).
- Nowe dane (`add_object`): ścisłe 1e-3.
- Edycja istniejącego obiektu: zapisywana jest wartość wyjściowa odchylenia; wynik nie może jej przekroczyć o więcej niż 1e-4 (obiekt zdrowy musi zostać ≤ 1e-3). Test 1200 kolejnych obrotów nie przekracza granicy — kolejne edycje nie pogarszają macierzy.
- Macierze oryginalnych obiektów nie są normalizowane przy otwarciu ani zapisie.
- Puste nazwy i `show_visual` bez wizualizacji: informacja, nie ostrzeżenie. Krawędź WayNetu do samej siebie: ostrzeżenie (`waynet_self_edge`); duplikat krawędzi: `waynet_duplicate_edge`. Żadne z nich nie blokuje zapisu.
- Brakujące zasoby w raporcie: ADDONWORLD 121 braków wskazuje na niezamontowane archiwa dodatku (hipoteza) → `asset_mount_game`; braki `C_PARTICLEFX` na załadowanie tylko GOTHIC.DAT (hipoteza) → `script_load_dir`.

## Prośba do agenta testującego
Ponownie uruchomić skrypty akceptacyjne na paczce o podanej rewizji i przekazać `informational.rotation_drift.max_deviation` dla trzech światów (do dostrojenia progów) oraz wynik zapisu niezmodyfikowanego świata do nowego pliku.
