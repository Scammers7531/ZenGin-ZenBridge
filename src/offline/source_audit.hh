// ZenBridge offline – niezależna kontrola, czy plik źródłowy ZEN został odczytany bez strat (audyt A-02).
#pragma once

#include <nlohmann/json.hpp>

#include <filesystem>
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

/// BIN_SAFE numeruje nazwy pól 16 bitami, a każdy obiekt ma własną nazwę licznika dzieci (childsN). Powyżej tej liczby numery się
/// powtarzają i nazwy wskazują na inne pola, choć ZenKit, który nazw nie sprawdza, czyta taki plik bez błędu.
constexpr std::size_t kBinsafeNameLimit = 65536;
/// Liczba nazw w tabeli pliku BIN_SAFE; 0 dla pozostałych formatów.
std::size_t binsafe_names(const std::filesystem::path& path);

/// Drugi odczyt pliku ASCII albo BIN_SAFE, niezależny od ZenKit: znaczniki, tabela nazw i drzewo VobTree. Rzuca wyjątek, gdy plik jest wadliwy.
void require_readable_archive(const std::string& archive);

/// Niezależny dowód zachowania nieznanych danych: wszystkie bloki klas z `unknown_classes` (z poddrzewem, w kolejności pola, typy,
/// wartości, wersje i nazwy) oraz odwołania znanych obiektów do nich, w obu plikach. Pomija to, co zapis zmienia zgodnie z formatem:
/// numery obiektów i numer w nazwie licznika. Zwraca {ok, units, source_only, written_only}; działa dla ASCII i BIN_SAFE.
nlohmann::json compare_unknown_units(const std::string& source, const std::string& written, const std::set<std::string>& unknown_classes);

/// Zmiana surowej wartości w bloku nieznanej klasy. Obiekt to numer z list_unknown_objects, a pole wskazuje nazwa i numer wystąpienia.
struct UnknownEdit {
	std::size_t object = 0;
	std::string field;
	std::size_t occurrence = 0;
	std::string value; // bajty wartości w BIN_SAFE, z długością przed tekstem i danymi surowymi
};

/// Obiekty w blokach nieznanych klas pliku BIN_SAFE, z polami i wartościami odczytanymi bez znajomości klasy.
nlohmann::json list_unknown_objects(const std::string& archive, const std::set<std::string>& unknown_classes);

/// Zamienia wartość JSON na zmiany bajtów, z kontrolą typu zapisanego w pliku. Pole "position" przesuwa także bryłę otaczającą.
std::vector<UnknownEdit> encode_unknown_edit(const std::string& archive, const std::set<std::string>& unknown_classes, std::size_t object, const std::string& field,
                                             std::size_t occurrence, const nlohmann::json& value);

/// Kopia archiwum BIN_SAFE z podanymi zmianami. Reszta pliku zostaje bajt w bajt, poza przesunięciem tabeli kluczy w nagłówku.
std::string apply_unknown_edits(const std::string& archive, const std::set<std::string>& unknown_classes, const std::vector<UnknownEdit>& edits);

} // namespace zenbridge::offline
