# Znane ograniczenia i otwarte problemy

Stan na 2026-12-11.

- ZenBridge nie ma implementacji produktu; wszystkie funkcje edytora są planowane.
- **Zapis ZenKit 1.3.0 (`World::save()`) jest stratny** dla pełnych światów G2/NK: błędne nazwy kluczy (dźwięki, movery, triggerList), przekodowane packed zCVob (`bias`, `ambient`), uszkodzone `colorAniList`, wersje wizualizacji = 0, dryf indeksów wielokątów, brak idempotencji. Na MSVC zapis bez łatki kończy się awarią (`strftime %-d`). ZenKit zapisuje nazwę użytkownika Windows w nagłówku.
- Przyczyny różnic zapisu ZenKit są zlokalizowane w kodzie (zob. [badanie](research/2026-12-11-native-save-spacernet.md)); poprawki nie zostały jeszcze wykonane ani przetestowane.
- Natywny backend ZenGin (Union) wymaga Union runtime, który nie jest zainstalowany; budowa samego Spacer.NET wymagałaby pakietu .NET Framework 4.0 i zestawu `v140_xp` (oba nieobecne).
- Skutki błędnych nazw kluczy BIN_SAFE dla silnika (odczyt po nazwie) to hipoteza — niesprawdzona w Spacerze/grze.
- ZenKit pomija nieznane klasy VObów razem z poddrzewem i nie zachowuje nieznanych pól — ryzyko dla światów z modów.
- ZenKit nie kompiluje świata (BSP, oświetlenie); edycja geometrii offline nie jest możliwa bez dodatkowej pracy lub backendu silnikowego.
- Wyników zapisu nie sprawdzono w Spacerze ani w grze (wymaga zgody właściciela).
- Zapis ZenKit w ASCII/BINARY nie był testowany; testowano tylko BIN_SAFE.
- G2MDK 2.6/2.6a nie jest zainstalowany (niepotrzebny do wypakowania światów; może być potrzebny do testów w Spacerze).
- Projekty referencyjne nie przeszły pełnego audytu kodu i licencji. AST World Editor i UnionProject nie mają licencji — nie wolno ich kodu używać ani redystrybuować. Spacer.NET wymaga plików dostępnych tylko w wydaniu binarnym.
- Systemowy Windows SDK to 10.0.22621; DevBridge budował wcześniej z 10.0.26100 — bez znaczenia, dopóki ZenBridge nie wybierze toolchainu.
- Brak mechanizmów dystrybucji, instalacji, autodetekcji gry, aktualizacji, kopii zapasowych i cofania zmian.
- Licencja projektu nie jest wybrana; publiczna widoczność repozytorium nie daje prawa do ponownego użycia kodu.
