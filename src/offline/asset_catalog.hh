// ZenBridge offline – katalog zasobów z archiwów VDF/MOD i katalogów (nad zenkit::Vfs).
#pragma once

#include <nlohmann/json.hpp>
#include <zenkit/Vfs.hh>

#include <filesystem>
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace zenbridge::offline {

class AssetCatalog {
public:
	/// Montuje archiwum VDF/MOD (plik) albo katalog z zasobami (jego zawartość). Późniejsze montowania
	/// nadpisują nazwy z wcześniejszych (jak w grze: mody po bazowych VDF).
	nlohmann::json mount(const std::filesystem::path& path);

	[[nodiscard]] nlohmann::json stats() const;
	[[nodiscard]] nlohmann::json list(const std::string& contains, const std::string& extension, size_t limit) const;
	/// Rozmiar i, dla TEX/MRM/MDL, dane odczytane przez ZenKit (błąd odczytu zgłaszany w polu parse_error).
	[[nodiscard]] nlohmann::json info(const std::string& name) const;
	/// Możliwe nazwy plików zasobu dla nazwy wizualizacji (heurystyka rozszerzeń) i informacja, który istnieje.
	[[nodiscard]] nlohmann::json resolve_visual(const std::string& visual) const;
	/// Sprawdza listę wizualizacji (nazwa -> liczba użyć) względem katalogu.
	[[nodiscard]] nlohmann::json check_visuals(const std::map<std::string, size_t>& visuals, size_t limit) const;

	[[nodiscard]] bool empty() const { return index_.empty(); }
	[[nodiscard]] static std::vector<std::string> candidates_for(const std::string& visual);

private:
	struct Entry {
		std::string name; // wielkie litery
		const zenkit::VfsNode* node;
	};
	void rebuild_index();
	[[nodiscard]] const Entry* find_entry(const std::string& upper_name) const;

	zenkit::Vfs vfs_;
	std::vector<std::string> mounted_;
	std::vector<Entry> index_; // posortowane po nazwie
};

} // namespace zenbridge::offline
