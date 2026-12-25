// ZenBridge offline – wspólny interfejs poleceń (JSON). Backend natywny podłączy się
// pod ten sam kontrakt poleceń; nazwy i kody błędów są stabilnym API dla agentów.
#pragma once

#include "offline/asset_catalog.hh"
#include "offline/script_catalog.hh"
#include "offline/world_session.hh"

#include <nlohmann/json.hpp>

#include <array>
#include <cstdint>
#include <functional>
#include <optional>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace zenbridge::offline {

enum class ParamType { String, Number, Integer, Boolean, Vec3, Mat9, Object, Any };

struct ParamSpec {
	std::string name;
	ParamType type;
	bool required;
	std::string description;
};

class CommandApi;

/// Wartości parametrów po walidacji typów; udostępnia typowane odczyty.
class Params {
public:
	explicit Params(const nlohmann::json& object) : obj_(object) {}

	[[nodiscard]] bool has(const std::string& name) const { return obj_.contains(name); }
	[[nodiscard]] std::string str(const std::string& name) const { return obj_.at(name).get<std::string>(); }
	[[nodiscard]] std::optional<std::string> opt_str(const std::string& name) const {
		if (!has(name)) return std::nullopt;
		return str(name);
	}
	[[nodiscard]] bool boolean(const std::string& name, bool fallback) const {
		return has(name) ? obj_.at(name).get<bool>() : fallback;
	}
	[[nodiscard]] int64_t integer(const std::string& name, int64_t fallback) const {
		return has(name) ? obj_.at(name).get<int64_t>() : fallback;
	}
	[[nodiscard]] double number(const std::string& name) const { return obj_.at(name).get<double>(); }
	[[nodiscard]] double number(const std::string& name, double fallback) const { return has(name) ? obj_.at(name).get<double>() : fallback; }
	[[nodiscard]] std::array<float, 3> vec3(const std::string& name, std::array<float, 3> fallback) const {
		if (!has(name)) return fallback;
		const auto& a = obj_.at(name);
		return {a[0].get<float>(), a[1].get<float>(), a[2].get<float>()};
	}
	[[nodiscard]] std::optional<std::array<float, 9>> mat9(const std::string& name) const {
		if (!has(name)) return std::nullopt;
		const auto& a = obj_.at(name);
		std::array<float, 9> out {};
		for (size_t i = 0; i < 9; ++i) out[i] = a[i].get<float>();
		return out;
	}
	[[nodiscard]] const nlohmann::json& raw(const std::string& name) const { return obj_.at(name); }
	[[nodiscard]] nlohmann::json object_or_empty(const std::string& name) const {
		return has(name) ? obj_.at(name) : nlohmann::json::object();
	}

private:
	const nlohmann::json& obj_;
};

struct CommandSpec {
	std::string name;
	std::string description;
	std::vector<ParamSpec> params;
	bool requires_edit_session;
	bool experimental;
	std::function<nlohmann::json(CommandApi&, const Params&)> handler;
};

/// Interfejs poleceń: jedno żądanie JSON = {"command": "...", "params": {...}}.
class CommandApi {
public:
	CommandApi();

	/// Wykonuje żądanie i zawsze zwraca obiekt odpowiedzi (sukces lub błąd strukturalny).
	nlohmann::json execute(const nlohmann::json& request);
	/// Wykonanie bez końcowej sanityzacji tekstu (używane przez execute).
	nlohmann::json execute_unchecked(const nlohmann::json& request);

	/// Wykonuje żądanie zapisane jako jedna linia tekstu JSON.
	nlohmann::json execute_line(std::string_view line);

	/// Maszynowo czytelny wykaz poleceń.
	[[nodiscard]] nlohmann::json catalog() const;

	/// Program weryfikujący zapisy (domyślnie bieżący plik wykonywalny, jeśli to zenbridge-offline).
	void set_verifier_path(std::filesystem::path path) { verifier_ = std::move(path); }
	/// Limit czasu izolowanego odczytu przy open_world (domyślnie 120 s).
	void set_open_timeout_ms(unsigned ms) { open_timeout_ms_ = ms; }
	/// Limit pamięci (MB) procesów potomnych (sprawdzanie przy open_world i weryfikacja zapisu); 0 = bez limitu.
	/// Domyślnie z zmiennej środowiskowej ZENBRIDGE_CHILD_MEMORY_MB.
	void set_child_memory_limit_mb(unsigned mb) { child_memory_mb_ = mb; }
	/// Wymaga izolowanego odczytu przy open_world: brak weryfikatora blokuje otwarcie (domyślnie włączone w zenbridge-offline).
	void set_require_isolation(bool v) { require_isolation_ = v; }
	/// Limit rozmiaru otwieranego pliku świata (0 = bez limitu; domyślnie 1 GiB).
	void set_max_world_bytes(std::uintmax_t n) { max_world_bytes_ = n; }

	WorldSession& session(const Params& params);
	/// Uruchamia konstruktor instancji w VM; dat puste = pierwszy wczytany katalog zawierający instancję o tej nazwie.
	nlohmann::json run_script_instance(const std::string& name, const std::string& dat = "");
	/// I04: funkcje startowe skryptu w VM (proces potomny) z przechwytywaniem Wld_InsertNpc/Wld_InsertItem.
	nlohmann::json run_script_spawns(const std::vector<std::string>& functions, const std::string& dat = "");
	WorldSession& open_session(const std::filesystem::path& path, bool isolated_check = true);
	void close_session(const std::string& id);
	nlohmann::json run_batch(const nlohmann::json& commands, bool stop_on_error, bool atomic,
	                         const std::optional<std::string>& session_id, bool dry_run, bool single_undo = false);
	AssetCatalog& assets() { return assets_; }
	/// Wczytane katalogi skryptów (wiele plików .DAT jednocześnie: GOTHIC.DAT, PARTICLEFX.DAT, ...).
	[[nodiscard]] const std::vector<ScriptCatalog>& scripts() const { return scripts_; }
	/// Dodaje katalog; ponowne wczytanie tej samej ścieżki zastępuje poprzedni.
	void add_script(ScriptCatalog c);
	void clear_scripts() { scripts_.clear(); }
	[[nodiscard]] bool scripts_have_function(const std::string& name) const;
	[[nodiscard]] bool scripts_have_symbol(const std::string& name) const;
	[[nodiscard]] bool scripts_have_instance_of(const std::string& name, const std::string& class_name) const;
	[[nodiscard]] const std::vector<nlohmann::json>& journal() const { return journal_; }
	/// ZB-10: false, gdy dziennik zawiera zmiany, ktore pozniej cofnieto (undo/redo/rollback_edit).
	[[nodiscard]] bool journal_complete() const noexcept { return journal_complete_; }
	[[nodiscard]] const std::map<std::string, std::unique_ptr<WorldSession>>& session_map() const { return sessions_; }
	[[nodiscard]] const std::vector<CommandSpec>& commands() const { return commands_; }

private:
	std::vector<CommandSpec> commands_;
	std::map<std::string, std::unique_ptr<WorldSession>> sessions_;
	AssetCatalog assets_;
	std::vector<ScriptCatalog> scripts_;
	uint64_t next_session_ = 1;
	/// Losowy znacznik instancji; wchodzi do identyfikatorów sesji, by id z utraconego procesu roboczego nigdy nie trafiło w nową sesję.
	std::string epoch_ = make_epoch();
	static std::string make_epoch();
	[[nodiscard]] OfflineError unknown_session_error(const std::string& id) const;
	std::filesystem::path verifier_;
	std::vector<nlohmann::json> journal_;
	bool journal_complete_ = true;
	/// Rozmiar dziennika w chwili begin_edit sesji; rollback_edit usuwa wpisy tej sesji od tego miejsca.
	std::map<std::string, std::size_t> journal_edit_mark_;
	unsigned open_timeout_ms_ = 120000;
	unsigned child_memory_mb_ = 0;
	bool require_isolation_ = false;
	std::uintmax_t max_world_bytes_ = 1ull << 30;
};

} // namespace zenbridge::offline
