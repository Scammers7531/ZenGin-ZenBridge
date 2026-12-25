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
nlohmann::json compare_archives(const std::string& source, const std::vector<std::string>& written, const std::set<std::string>& unknown_classes);

} // namespace zenbridge::offline
