// ZenBridge offline – katalog symboli skryptów Daedalus (plik .DAT, np. GOTHIC.DAT) przez ZenKit.
// Tylko odczyt symboli (bez maszyny wirtualnej): nazwy instancji, klasy, funkcje. Służy do sprawdzania referencji
// świata do skryptów (instancje przedmiotów/NPC, funkcje wyzwalaczy, efekty cząsteczkowe).
#pragma once

#include <nlohmann/json.hpp>

#include <filesystem>
#include <map>
#include <string>
#include <vector>

namespace zenbridge::offline {

struct ScriptSymbolInfo {
	std::string name;
	std::string type;        // CLASS, INSTANCE, FUNCTION, PROTOTYPE, INT, FLOAT, STRING, ...
	std::string parent;      // nazwa klasy (dla instancji) lub pusta
	bool member = false;
	bool constant = false;
};

class ScriptCatalog {
public:
	/// Wczytuje plik .DAT; wyjątek OfflineError przy błędzie (rozmiar, uszkodzenie).
	static ScriptCatalog load(const std::filesystem::path& path, std::uintmax_t max_bytes = 256ull << 20);

	[[nodiscard]] const std::filesystem::path& path() const { return path_; }
	[[nodiscard]] size_t size() const { return symbols_.size(); }
	[[nodiscard]] nlohmann::json summary() const;
	/// Wyszukiwanie: class_name (np. C_NPC) filtruje instancje tej klasy; type filtruje typ symbolu.
	[[nodiscard]] nlohmann::json find(const std::string& class_name, const std::string& type, const std::string& name_contains,
	                                  size_t limit, size_t offset) const;
	[[nodiscard]] bool has_instance_of(const std::string& name, const std::string& class_name) const;
	[[nodiscard]] bool has_function(const std::string& name) const;
	[[nodiscard]] bool has_symbol(const std::string& name) const;
	[[nodiscard]] bool has_instance(const std::string& name) const;

private:
	std::filesystem::path path_;
	std::vector<ScriptSymbolInfo> symbols_;
	std::map<std::string, size_t> by_name_; // nazwa wielkimi literami
};

/// Uruchamia konstruktor instancji skryptu w maszynie wirtualnej ZenKit (opaque instance, bez klas zarejestrowanych w C++)
/// i zwraca wartości wszystkich pól klasy: {name, class, fields:{POLE:wartość|[wartości]}}. Zewnętrzne funkcje silnika są
/// ignorowane (no-op), więc instancje zależne od ich wyników mogą mieć niepełne dane. WYMAGA zaufanego pliku .DAT; w CLI
/// wywoływane w procesie potomnym (limit czasu i pamięci).
nlohmann::json script_instance_fields(const std::filesystem::path& dat, const std::string& instance_name);

/// I04 (zakładka Spawn Spacera): uruchamia wskazane funkcje (np. STARTUP_NEWWORLD, INIT_*) w VM ZenKit i zapisuje wywołania
/// Wld_InsertNpc / Wld_InsertItem zamiast je wykonywać (jak hak Wld_InsertNpc w SpacerNET). Pozostałe funkcje zewnętrzne
/// są no-op. Wynik: {functions:[{name, ok, error?, calls}], points:[{point, npcs:[...], items:[...]}], total_npcs, total_items}.
/// Wymaga zaufanego .DAT; w CLI wywoływane w procesie potomnym (limit czasu i pamięci).
nlohmann::json script_collect_spawns(const std::filesystem::path& dat, const std::vector<std::string>& functions);

} // namespace zenbridge::offline
