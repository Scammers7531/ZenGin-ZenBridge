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

## Zapis w wariancie ASCII (wynik negatywny, 2026-12-11)

Próba zapisu świata z `ArchiveFormat::ASCII` przez ZenKit, weryfikowana tym samym mechanizmem co zapis binarny (ponowny odczyt w procesie potomnym i porównanie odcisków), dała:
- z domyślnym `pack=1`: plik daje się odczytać, ale odcisk się różni (nazwy VObów puste, macierze obrotu zniekształcone, np. 1.00046 zamiast 1.0) — **potwierdzone** na syntetycznym świecie;
- z `pack=0` (`VirtualObject::enable_packed_save(false)`): proces potomny kończy się kodem 2, czyli ZenKit nie odczytuje własnego pliku — **potwierdzone** na tym samym świecie.

Wniosek: zapis ASCII przez ZenKit nie jest wiarygodny w tej wersji; nie dodano go do interfejsu. Przyczyny nie ustalono (hipoteza: różnice obsługi bloku `dataRaw`/typów w czytniku i pisarzu ASCII ZenKit). Wariant ASCII należy badać na prawdziwych światach (Spacer zapisuje ASCII, więc to zadanie lokalne/natywne).
