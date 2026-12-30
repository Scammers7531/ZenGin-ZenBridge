# Zgodność

[English version](COMPATIBILITY.en.md)

Wersja 1.0.0-rc.2 — zakres opisany w [README.md](../README.md), [APP.md](APP.md) i [ograniczeniach](KNOWN_LIMITATIONS.md).

| Komponent | Stan |
|---|---|
| Gothic II: Noc Kruka 2.6 | Cel; edycję, zapis, ponowne otwarcie, kompilację geometrii i światła oraz natywny podgląd testowano na kopiach oryginalnych światów na komputerze deweloperskim. Nie sprawdzono wszystkich światów i klas. |
| Union 1.0m | Wymagany do natywnego podglądu i kompilacji; niepotrzebny do backendu offline. |
| Windows 10/11 | Pakiet z instalatorem, backend offline x64 i wtyczka x86. Sprawdzone na Windows 10 i na serwerze CI; na świeżym Windows 11 nie. |
| Linux | CI backendu offline (GCC, sanitizery); nie natywny podgląd. |
| G2MDK / SystemPack | Brak odrębnej gwarancji zgodności. |
| Gothic I / Gothic II klasyczny / inne wersje | Brak deklarowanego wsparcia. |

Udana kompilacja nie dowodzi zgodności z silnikiem. Zapis pozostaje eksperymentalny. Zapis świata moda sprawdzono na Archolos (ASCII); GO3 czeka na powtórny test.
