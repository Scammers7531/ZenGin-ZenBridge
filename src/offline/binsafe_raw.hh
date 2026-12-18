// ZenBridge offline – zachowanie obiektów klas nieznanych ZenKit przy zapisie BIN_SAFE (G-07).
#pragma once

#include <nlohmann/json.hpp>

#include <filesystem>
#include <set>
#include <string>

namespace zenbridge::offline {

/// Przenosi bajt w bajt obiekty klas, których ZenKit nie zna, z pliku źródłowego BIN_SAFE do pliku
/// `written` zapisanego przez ZenKit z tego samego świata (bez tych obiektów).
///
/// Jednostką jest obiekt nieznanej klasy wraz z potomkami. W spłaszczonym drzewie VOb-ów (`VobTree`)
/// VOb jest płasko w ciele, po nim stoi wpis `childsN` z liczbą dzieci, a dzieci idą rekurencyjnie;
/// ZenKit pomija całe takie poddrzewo, więc jednostka obejmuje też te dzieci.
///
/// Wymagania (inaczej rzucany jest OfflineError z kodem `unknown_objects_not_preserved`, a `written`
/// pozostaje nietknięty):
///  - źródło i zapis są w formacie BIN_SAFE;
///  - sekwencja znaczników i kluczy znanych elementów zapisu jest identyczna z oryginałem bez
///    jednostek (czyli świat nie zmienił struktury w sesji);
///  - po złożeniu pliku ponownie odczytana struktura zgadza się z oczekiwaną, a bajty jednostek
///    (wartości, klucze, klasy, nazwy, wersje, referencje) są identyczne z oryginałem.
///
/// Wartości liczników `childsN` znanych rodziców są przepisywane z oryginału, bo ZenKit liczy tylko
/// znane dzieci.
///
/// Zwraca podsumowanie: liczbę jednostek, obiektów nieznanych klas (per klasa), liczbę zachowanych
/// obiektów w jednostkach i liczbę przepisanych liczników.
/// Przy zmienionej strukturze (dodane lub usunięte znane VOby) jednostki w VobTree są dopasowywane po
/// identyfikatorach: `source_ids` to identyfikatory znanych VOb-ów źródła w kolejności preorder (jak w pliku),
/// `written_ids` to identyfikatory VOb-ów zapisu w kolejności preorder. Jednostka trafia po poprzednim zachowanym
/// rodzeństwie, a liczniki childsN są numerowane tak jak w zapisie ZenKit. Gdy jednostka stoi pod usuniętym
/// VOb-em albo są referencje do jednostek spoza VobTree, zapis jest odrzucany z kodem `unknown_objects_not_preserved`.
nlohmann::json preserve_unknown_objects(const std::filesystem::path& source,
                                        const std::filesystem::path& written,
                                        const std::set<std::string>& unknown_classes,
                                        const std::vector<std::string>& source_ids,
                                        const std::vector<std::string>& written_ids);

} // namespace zenbridge::offline
