# Daedalus w ZenKit i zachowanie nieznanych klas (etap 8)

Status oznaczeń: **potwierdzone** (test syntetyczny w repozytorium), **test statyczny** (czytanie kodu ZenKit), **hipoteza** (wymaga prawdziwych danych).

## 1. Daedalus

ZenKit zawiera `DaedalusScript` (odczyt `.DAT`), `DaedalusVm` (maszyna wirtualna, wywołania funkcji i konstruktorów instancji) oraz `addon/daedalus.hh` z gotowymi strukturami `IItem`, `INpc`, `IParticleEffect`, `ISpell` i innymi (test statyczny).

Zaimplementowane (potwierdzone testami na syntetycznym `.DAT`):
- `script_load`, `script_find`: katalog symboli (klasy, instancje wg klasy, funkcje) bez uruchamiania kodu. Przed parsowaniem sprawdzany jest rozmiar i liczba symboli.
- `check_world_scripts`: referencje świata do skryptów (`instance` przedmiotów, `npc_instance`, `start_ai_state`, funkcje wyzwalaczy i obiektów interaktywnych, `pfx_name`, wizualizacje `.PFX`) porównane z katalogiem.
- `script_instance`: uruchamia konstruktor instancji w VM ZenKit jako *opaque instance* (działa dla dowolnej klasy, także modów, bez rejestrowania pól w C++) i zwraca wartości pól. Wykonanie jest w procesie potomnym (limit czasu i pamięci), funkcje zewnętrzne silnika są no-op. Nieskończona pętla w skrypcie kończy się błędem `script_vm_error`.

Wnioski:
- **Odczyt definicji PFX** (odpowiednik edytora PFX Spacera w trybie podglądu) jest wykonalny: `script_instance` na instancji `C_PARTICLEFX` zwraca wszystkie pola efektu. Edycja polega na zmianie tekstu skryptów `.d` i kompilacji (poza zakresem offline); można generować tekst instancji z pól (do zrobienia).
- Instancje przedmiotów i NPC dają listy do `Spawn_*` ale same listy odpowiedzi (`Spawn_Collect`) są logiką skryptów wywoływaną przez silnik; uruchomienie wymaga zewnętrznych funkcji silnika (`Wld_*`, `Npc_*`), które jako no-op dają niepełne wyniki. Spawn pozostaje **zablokowany** (B), ale walidacja referencji i odczyt instancji są dostępne.
- Ograniczenie: konstruktory zależne od wyniku funkcji zewnętrznych (np. warunki `if (Npc_...)`) mogą dać pola niezgodne z silnikiem — traktować wyniki jako **hipotezę** do czasu porównania z prawdziwym `GOTHIC.DAT` (zadanie dla agenta lokalnego).

## 2. Nieznane klasy VOb i surowe dane archiwum

Stan: `ReadArchive::read_object` (ZenKit) dla nieznanej klasy loguje „Unknown object type", nie tworzy obiektu, nie wpisuje go do pamięci podręcznej i **pomija** obiekt razem z poddrzewem (`skip_object`). Konsekwencje (test statyczny): (1) obiekty giną przy zapisie, (2) odwołania `§` do pominiętego obiektu stają się „Unresolved reference". ZenBridge wykrywa to (`summary.unknown_classes`) i odmawia zapisu (`unknown_classes_would_be_lost`), chyba że `allow_class_loss=true`.

Możliwy projekt zachowania (nie wdrożony, **hipoteza**):
1. Łatka ZenKit 0006: `ReadArchive` zapamiętuje dla każdego pominiętego obiektu przedział bajtów w strumieniu (`tell()` przed `read_object_begin` i po `skip_object`), nazwę klasy, wersję, indeks obiektu i miejsce w rodzicu (rodzic + pozycja wśród dzieci).
2. Przy zapisie binarnym do tego samego formatu obiekt wstawiany jest jako surowe bajty. Konieczne: przenumerowanie indeksów obiektów wewnątrz surowego fragmentu (nagłówki zawierają rosnące indeksy; zapis nadaje własne), oraz obsługa odwołań `§` poza fragmentem.
3. Zapis ASCII wymaga skopiowania tekstu sekcji (prostsze, bo numery są w tekście, lecz też wymaga przenumerowania).
Ryzyka: odwołania krzyżowe, zmiana liczby obiektów przy edycji, wersje archiwów. Weryfikacja możliwa tylko na prawdziwych modach (B). Rekomendacja: wdrożyć dopiero z prawdziwym światem moda; do tego czasu odmowa zapisu jest bezpiecznym zachowaniem.
