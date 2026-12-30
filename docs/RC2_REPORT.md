# Raport kandydata 1.0.0-rc.2

[English version](RC2_REPORT.en.md)

Data: 2026-12-30. RC2 usuwa błędy znalezione podczas próby publicznego RC1 na modzie GO3 i w drugim audycie. Oznaczenia: **[gra]** prawdziwy Gothic II NK na kopii testowej, **[pakiet]** prawdziwy program offline bez gry, **[test]** test automatyczny.

**Nie potwierdzamy jeszcze zgodności z GO3.** Oryginalnego świata nie mieliśmy. Błędy odtworzyliśmy na świecie podobnej wielkości i na modzie Archolos, który miał te same dwie różnice. Lista kroków do powtórzenia na GO3: [RC1_GO3_REPORT.md](RC1_GO3_REPORT.md#do-powtórzenia-na-oryginalnym-go3).

## Co się zmieniło

Pełna lista: [CHANGELOG.md](../CHANGELOG.md). Najważniejsze dla pracy na modach:

- światy ze Spacera zapisują się bez zmiany `visualCamAlign` i wersji `oCWorld`;
- zwykłe zamknięcie nie kasuje plików potrzebnych do odzyskania sesji;
- bardzo duże światy nie dają już uszkodzonego pliku BIN_SAFE;
- `changeset_apply` odrzuca błędny zestaw w całości, przed pierwszą zmianą;
- piksele zgadzają się z obrazem także na ekranie bez ustawionej rozdzielczości.

Kontrola integralności nie została osłabiona.

## Testy

| Test | Wynik |
|---|---|
| Regresja w grze, 53 pozycje (`scripts/app/regression.py`) | 45 zaliczonych od razu, 7 po poprawkach, 1 nie należała do tej listy, zob. niżej |
| Testy offline i programu **[test]** | 180/180 przypadków offline, 244 testy programu |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, pakiet Windows | zielone dla commita wydania |
| Próba zapisu modów: świat jak GO3, źródło i dwa zapisy porównane przez sam silnik **[gra]** | 23/23 |
| OLDWORLD, NEWWORLD, ADDONWORLD: zapis BIN_SAFE i ASCII bez zmian **[pakiet]** | 0 różnic |
| Archolos: zapis ASCII i ponowne otwarcie **[pakiet]** | 0 różnic; BIN_SAFE odmawia (`format_limit`) |
| Paczka w izolacji | 22/22 |
| Paczka: prawdziwa instalacja, gra, edycja, zapis **[gra]** | 20/20; oryginalna gra nietknięta |

Regresja trwała od 2026-12-29 19:37 do 2026-12-30 04:32 na commicie `ae1583c`. Backend offline i wtyczka są w paczce te same co w regresji. Po niej zmieniły się: przeliczanie pikseli w `engine_backend.py`, skrypty testowe i dokumentacja; powtórzono wszystkie nieudane pozycje oraz te, które używają pikseli.

### Pozycje nieudane za pierwszym razem

| Test | Wynik | Przyczyna |
|---|---|---|
| `scenario_agent.py` | 65/68 | **błąd programu:** ekran bez trybu 1600×900, piksele liczone dla złego rozmiaru; naprawione |
| `scenario_view_range.py` | 8/9 | ten sam błąd |
| `scenario_geometry.py` (dom, OLDWORLD, zasłony) | 96/99 | ten sam błąd; potem jeszcze błąd pomiaru ściany z rzadkich próbek |
| `scenario_mesh_edits.py` | 67/71 | błąd testu: silnik sam przełącza mieszanie portali; powtórzono część OLDWORLD (37/37), część NEWWORLD przeszła od razu |
| `scenario_g20_external_3ds.py` | 14/17 | błąd testu: postać stawiana dokładnie na wspólnej krawędzi trójkątów, przez którą silnik ją przepuszcza ([ograniczenia](KNOWN_LIMITATIONS.md)); identyczny plik i RC1 zachowują się tak samo |
| `scenario_editing_tools.py` | 62/63 | błąd testu: za mało próbek na wolnym komputerze |
| `scenario_bsp_repair.py` | 0/1 | błąd testu: nazwa świata zajęta przez poprzedni przebieg; potem 8/8 |
| `suite_effects.py` | nie ruszył | nie należy do tej listy; działa w `ctest` |

## Znane ograniczenia

[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md). Najważniejsze: zapis światów jest eksperymentalny, więc pracuj na kopiach; światy Velaya i Złote Wrota nadal się nie zapisują (program odmawia i nie zmienia pliku); światy powyżej ok. 65 tysięcy obiektów tylko w ASCII; nie testowano na świeżym Windows 11.
