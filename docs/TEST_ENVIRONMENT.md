# Lokalne środowisko testowe

## Kopia gry

Ignorowany przez Git katalog game/ zawiera kopię testową Gothic II: Noc Kruka 2.6 PL. Porównanie z oryginałem potwierdziło zgodność bajt po bajcie: 435 plików i 3 993 244 597 bajtów. Metadane wskazują Gothic2.exe 2.6 (fix) i Spacer2.exe 2.6 (mod). Oryginał nie został zmieniony ani uruchomiony.

Kopia zawiera SystemPack oraz archiwa Worlds.vdf i Worlds_Addon.vdf. Katalog _work/Data/Presets zawiera DialogCams.zen, Lensflare.zen i LIGHTPRESETS.ZEN; to presety, nie pełne światy źródłowe. Pełnych światów nie wypakowano.

## G2MDK

Do ignorowanego reference/installers/ pobrano instalatory G2MDK 2.6 i aktualizacji 2.6a z repozytorium GitHub GothicII/tools, rewizja 9ced374e729bb0bf276742c39f6b4335993be05f. Odczytane wersje to 2.6 i 2.6a. Pliki nie mają podpisu Authenticode. Hash pliku 2.6 odpowiada obiektowi GitHub; potwierdza to zgodność z obiektem w repozytorium, nie tożsamość wydawcy ani bezpieczeństwo binarium.

Instalacja G2MDK nie została ukończona. Nie potwierdzono zainstalowania G2MDK ani aktualizacji 2.6a. Nie potwierdzono narzędzia GothicVDFS. W konsekwencji pełne światy ZEN pozostają niedostępne w zestawie testowym.

## Testy

Nie uruchomiono Gothica ani Spacera. Nie otwierano świata w Spacerze. CMake 4.5.1 skonfigurował projekt bez języka i wygenerował build Ninja; cel niestandardowy wyświetlił „CMake-Ninja test passed”. To potwierdza działanie CMake i Ninja, ale nie kompilację C++. MSVC i Windows SDK są niedostępne. Przyszłe eksperymenty wykonuj na dodatkowych kopiach światów; oryginalne światy, kopie robocze i wyniki muszą być rozdzielone.
