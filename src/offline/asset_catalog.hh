// ZenBridge offline – katalog zasobów z archiwów VDF/MOD i katalogów (nad zenkit::Vfs).
#pragma once

#include <nlohmann/json.hpp>
#include <zenkit/MultiResolutionMesh.hh>
#include <zenkit/Texture.hh>
#include <zenkit/Vfs.hh>

#include <filesystem>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace zenbridge::offline {

/// Tekstura ZenGin -> nieskompresowany TGA 32-bit (BGRA, początek w lewym górnym rogu). Poziom mipmapy 0 = największy.
/// Własna konwersja palety P8 (as_rgba8 w ZenKit nie alokuje bufora dla P8).
[[nodiscard]] std::vector<std::uint8_t> texture_to_tga(const zenkit::Texture& texture, std::uint32_t mip_level);
/// Siatka wielorozdzielcza -> Wavefront OBJ (pozycje, normalne i UV z wedge'ów, grupy po materiałach).
[[nodiscard]] std::string mesh_to_obj(const zenkit::MultiResolutionMesh& mesh);

class AssetCatalog {
public:
	/// Montuje archiwum VDF/MOD (plik) albo katalog z zasobami (jego zawartość). Późniejsze montowania
	/// nadpisują nazwy z wcześniejszych (jak w grze: mody po bazowych VDF).
	nlohmann::json mount(const std::filesystem::path& path, int priority = 0);
	/// Zamontowane archiwa wraz z priorytetami (wyższy priorytet wygrywa; przy remisie późniejsze montowanie).
	[[nodiscard]] nlohmann::json mounts() const;
	/// Nazwy dostarczane przez więcej niż jedno archiwum: kto wygrywa, kto jest nadpisany, czy rozmiary się różnią.
	[[nodiscard]] nlohmann::json duplicates(size_t limit) const;
	/// Porównanie dwóch zamontowanych archiwów (indeksy z `mounts`): tylko w A, tylko w B, wspólne, różne rozmiary.
	[[nodiscard]] nlohmann::json compare_archives(size_t a, size_t b, size_t limit) const;
	/// Wypakowuje wybrane zasoby (contains/extension) do katalogu: tylko płaskie, bezpieczne nazwy, bez nadpisywania.
	[[nodiscard]] nlohmann::json extract(const std::string& contains, const std::string& extension,
	                                     const std::filesystem::path& directory, size_t max_files) const;
	/// Tekstury używane przez model/siatkę (MRM/MDM/MDL) i ich dostępność w katalogu.
	[[nodiscard]] nlohmann::json dependencies(const std::string& name) const;
	/// Miniatura tekstury (TGA, zmniejszenie uśrednianiem) do NOWEGO pliku.
	[[nodiscard]] nlohmann::json thumbnail(const std::string& name, std::uint32_t max_size,
	                                       const std::filesystem::path& output) const;
	/// Tworzy NOWE archiwum VDF z zawartości katalogu (mechanizm ZenKit Vfs::save); nie nadpisuje plików.
	[[nodiscard]] static nlohmann::json create_archive(const std::filesystem::path& source_dir,
	                                                   const std::filesystem::path& output, bool gothic1);

	[[nodiscard]] nlohmann::json stats() const;
	[[nodiscard]] nlohmann::json list(const std::string& contains, const std::string& extension, size_t limit,
	                                 size_t offset = 0) const;
	/// Rozmiar i, dla TEX/MRM/MDL, dane odczytane przez ZenKit (błąd odczytu zgłaszany w polu parse_error).
	[[nodiscard]] nlohmann::json info(const std::string& name) const;
	[[nodiscard]] bool has(const std::string& name) const;
	/// Zapisuje zasób do NOWEGO pliku: TEX -> TGA (mip_level), MRM -> OBJ, pozostałe: surowe bajty.
	[[nodiscard]] nlohmann::json export_asset(const std::string& name, const std::filesystem::path& output,
	                                          std::uint32_t mip_level) const;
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
		size_t mount = 0; // archiwum dostarczające zwycięską wersję
	};
	struct Mount {
		std::string path;
		int priority = 0;
		std::unique_ptr<zenkit::Vfs> vfs;
		std::vector<std::pair<std::string, const zenkit::VfsNode*>> files; // posortowane po nazwie (wielkie litery)
	};
	[[nodiscard]] const zenkit::VfsNode* node_in(size_t mount, const std::string& upper_name) const;
	void rebuild_index();
	[[nodiscard]] const Entry* find_entry(const std::string& upper_name) const;

	std::vector<Mount> mounts_;
	std::map<std::string, std::vector<size_t>> providers_; // nazwa -> archiwa rosnąco wg priorytetu
	std::vector<Entry> index_; // posortowane po nazwie
};

} // namespace zenbridge::offline
