# Znane ograniczenia i otwarte problemy

Stan na 2026-12-11.

- ZenBridge nie ma implementacji; wszystkie funkcje edytora są planowane.
- Warianty ZEN, zakres istniejących parserów i zapisu, ograniczenia silnika i kryteria poprawności nie zostały jeszcze zbadane.
- Pełne światy ZEN nie są dostępne w zestawie testowym; `_work` zawiera tylko trzy presety, a światy są w archiwach VDF.
- G2MDK 2.6/2.6a nie jest zainstalowany; instalacja wymaga podniesienia uprawnień (UAC) i zgody właściciela.
- Brak narzędzia GothicVDFS i 7-Zip; Python, Clang i .NET SDK nie są zainstalowane (obecnie niewymagane).
- Projekty referencyjne nie przeszły pełnego audytu kodu, zależności i licencji. AST World Editor i UnionProject nie mają licencji — nie wolno ich kodu używać ani redystrybuować.
- Podmoduł `vendor/mio` ZenKit jest zadeklarowany, ale niepobrany; kompletność zależności ZenKit do budowania nie jest potwierdzona.
- Kopia gry zawiera SystemPack; Union nie został wykryty.
- Systemowy Windows SDK to 10.0.22621; DevBridge budował wcześniej z 10.0.26100. Różnica nie ma znaczenia, dopóki ZenBridge nie wybierze toolchainu.
- Brak mechanizmów dystrybucji, instalacji, autodetekcji gry, aktualizacji, kopii zapasowych i cofania zmian.
- Licencja projektu nie jest wybrana; publiczna widoczność repozytorium nie daje prawa do ponownego użycia kodu.
