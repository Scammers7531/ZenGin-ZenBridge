// ZenBridge offline – niezależna kontrola, czy plik źródłowy ZEN został odczytany bez strat (audyt A-02).
#pragma once

#include <nlohmann/json.hpp>

#include <set>
#include <string>
#include <vector>

namespace zenbridge::offline {

/// Porównuje archiwum źródłowe z tym samym światem zapisanym od razu po wczytaniu (bez żadnej edycji), pole po polu na
/// surowych danych. Nie zna klas ani pól: czyta same znaczniki, nazwy kluczy, typy i wartości, więc wykrywa także to,
/// o czym ZenKit milczy (nieznane pole, pola w innej kolejności, zmienioną wartość, zgubiony obiekt).
///
/// `written` zawiera co najmniej jeden zapis w tym samym formacie; gdy podano kilka wariantów (VOby spakowane i
/// niespakowane), obiekt jest zgodny, jeśli zgadza się z którymkolwiek. Obiekty klas z `unknown_classes` (wraz
/// z poddrzewem) są pomijane: przenosi je osobny moduł (binsafe_raw). Sekcja MeshAndBsp jest pomijana, bo zapis zachowuje jej bajty.
///
/// Format BINARY nie zawiera nazw pól. Zgubione pole wykrywa w nim sam ZenKit (rozmiar obiektu), a wynik ma `method` = "object_sizes".
///
/// Gdy są nieznane klasy, liczniki `childsN` różnią się z definicji (ZenKit liczy tylko znane dzieci). Zamiast nich porównywana jest
/// liczba zachowanych dzieci każdego obiektu, więc zmiana hierarchii znanych obiektów nadal jest wykrywana.
nlohmann::json compare_archives(const std::string& source, const std::vector<std::string>& written, const std::set<std::string>& unknown_classes);

/// Niezależny dowód zachowania nieznanych danych: wszystkie bloki klas z `unknown_classes` (z poddrzewem, w kolejności pola, typy,
/// wartości, wersje i nazwy) oraz odwołania znanych obiektów do nich, w obu plikach. Pomija to, co zapis zmienia zgodnie z formatem:
/// numery obiektów i numer w nazwie licznika. Zwraca {ok, units, source_only, written_only}; działa dla ASCII i BIN_SAFE.
nlohmann::json compare_unknown_units(const std::string& source, const std::string& written, const std::set<std::string>& unknown_classes);

} // namespace zenbridge::offline
