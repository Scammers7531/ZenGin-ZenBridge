# Badanie statyczne: pola surowe (dataRaw, originalPose) w ZenKit

Data: 2026-12-11. Zakres: analiza kodu ZenKit `b2fb9e19` (tylko odczyt). **Wszystkie ustalenia to test statyczny, nie sprawdzono ich na prawdziwych światach.**

## dataRaw (`VirtualObject::load/save`, `src/vobs/VirtualObject.cc`)

- Odczyt: `pack` = 1 → blok `dataRaw` o długości 74 B (G1) lub 83 B (G2) jest w pełni rozkładany na pola: bbox, pozycja, macierz obrotu, dwa słowa flag, `anim_strength` i `far_clip_scale` (tylko G2). Nazwy (preset, VOb, wizualizacja) idą osobno jako ciągi.
- Zapis: ZenKit domyślnie zapisuje formę spakowaną (`pack` = 1) i **składa dataRaw od nowa** z pól. Surowe bajty nie są przechowywane.
- Możliwe straty przy ponownym zapisie (hipoteza oparta na kodzie, do sprawdzenia na prawdziwych światach):
  1. Bit 15 słowa flag (G2) i bity ponad 7 (G1) nie są czytane, więc zostaną wyzerowane.
  2. `bias` jest maskowany do 5 bitów.
  3. Bit 3 („ma obiekt wizualizacji") zapisywany jest jako „wizualizacja istnieje i typ ≠ nieznany"; wcześniej wczytana wartość nie jest pamiętana.
  4. Bit 5 (menedżer zdarzeń) odczytywany tylko dla zapisów gry; zapisywany zawsze, gdy obiekt menedżera istnieje.
  5. Bit 6 (fizyka) zapisywany tylko, gdy istnieje `rigid_body` (G2).
- Konsekwencja dla ZenBridge: fingerprint obejmuje pola rozłożone, ale **nie** surowe bajty ani niezaużywane bity. Kontrola bitowa wymaga porównania `dataRaw` przed i po zapisie na prawdziwych światach (procedura w HANDOVER_OFFLINE_PL.md, zadania lokalne).

## originalPose (`src/vobs/Camera.cc`)

- 64 bajty (16 floatów) wczytywane jako `Mat4` i zapisywane z powrotem tym samym surowym blokiem — przy poprawnych danych bez straty (test statyczny).

## Inne surowe bloki

`guildTable` (SaveGame), `scriptVars`, `protection`, `flags`/`filterFlags` triggerów (1 bajt każdy), `keyframes` movera (7 floatów na klatkę) są czytane do struktur i zapisywane od nowa; bloki `blend`/`cinema`/`fovMorph` (Misc.cc:606–608) są **odrzucane przy odczycie** (`(void) r.read_raw`), więc zostaną utracone przy zapisie (test statyczny).

## Wnioski i kolejne kroki

- Zapis światów pozostaje eksperymentalny i domyślnie wyłączony.
- Zadanie lokalne (wymaga prawdziwych światów): porównać `dataRaw` oryginału i zapisu bajt po bajcie dla wszystkich VObów oraz zliczyć obiekty z ustawionymi bitami, które ZenKit pomija.

## Zapis w wariancie ASCII (2026-12-11, etap 7)

Początkowa próba zapisu z `ArchiveFormat::ASCII` dawała pliki, które ZenKit czytał błędnie (pakowane VObe: puste nazwy, zniekształcone macierze) lub wcale (niespakowane: `expected raw, got: rawFloat`). Przyczyny ustalone i naprawione łatką 0004 (**test statyczny + potwierdzone na świecie syntetycznym**):

1. `WriteArchiveAscii::write_raw`: bufor dwóch cyfr hex nie jest czyszczony między bajtami, więc bajt jednocyfrowy po bajcie dwucyfrowym zapisywał błędną drugą cyfrę (np. `1.0` → `1.00046`).
2. `write_mat3x3` pisał `rawFloat`, a `read_mat3x3` wymaga `raw` (hex bajtów macierzy transponowanej).
3. Niespakowany `VirtualObject::save` zapisywał nazwę wizualizacji z nieaktualnego pola `visual_name` i powtarzał wpisy `presetName`/`vobName`/`visual`.

Efekt: `save_experimental(format="ascii")` zapisuje VObe niespakowane (jak pliki Spacera), liczby są zaokrąglane do 6 miejsc (`%f`), więc weryfikacja używa tolerancji 1e-5. Test: `ASCII ZEN variant round-trips`. **Nie sprawdzono** na prawdziwych światach ani w grze/Spacerze — tryb pozostaje eksperymentalny. Pakowany zapis ASCII (`pack=1`) nadal nie jest używany.
