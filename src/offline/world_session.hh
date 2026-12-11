// ZenBridge offline – sesja świata: odczyt przez ZenKit, identyfikatory VObów,
// zapytania, operacje edycji ze sesją i raportem zmian oraz zapis eksperymentalny.
#pragma once

#include "offline/errors.hh"

#include <zenkit/World.hh>
#include <zenkit/vobs/VirtualObject.hh>

#include <nlohmann/json.hpp>

#include <array>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <unordered_map>
#include <vector>

namespace zenbridge::offline {

/// Jeden wpis raportu zmian.
struct ChangeRecord {
	std::string operation;
	std::string target;
	std::string field;
	nlohmann::json before;
	nlohmann::json after;

	[[nodiscard]] nlohmann::json to_json() const;
};

/// Sesja jednego świata. Źródło jest tylko do odczytu; zmiany dotyczą pamięci.
class WorldSession {
public:
	/// Otwiera świat ZEN (tylko odczyt pliku). Rzuca OfflineError przy błędzie.
	static std::unique_ptr<WorldSession> open(std::string session_id, const std::filesystem::path& path);

	[[nodiscard]] const std::string& id() const noexcept { return id_; }
	[[nodiscard]] const std::filesystem::path& source() const noexcept { return source_; }
	[[nodiscard]] bool in_edit() const noexcept { return edit_active_; }

	// --- Zapytania (dozwolone zawsze) ---
	[[nodiscard]] nlohmann::json summary() const;
	[[nodiscard]] nlohmann::json find_vobs(std::optional<std::string> name_contains,
	                                       std::optional<std::string> type,
	                                       std::optional<std::string> visual_contains,
	                                       size_t limit) const;
	[[nodiscard]] nlohmann::json hierarchy(std::optional<std::string> root_id, int max_depth) const;
	[[nodiscard]] nlohmann::json get_object(const std::string& id) const;
	[[nodiscard]] nlohmann::json waynet_summary() const;
	[[nodiscard]] nlohmann::json list_waypoints(bool main_list_only, size_t limit) const;
	/// Freepointy (VOby zCVobSpot, zwykle FP_*) oraz raport do potwierdzenia interpretacji na prawdziwych danych.
	[[nodiscard]] nlohmann::json list_freepoints(size_t limit) const;
	[[nodiscard]] nlohmann::json freepoint_report() const;
	[[nodiscard]] nlohmann::json list_properties(const std::string& id) const;
	[[nodiscard]] nlohmann::json materials() const;
	[[nodiscard]] nlohmann::json geometry_summary() const;
	[[nodiscard]] nlohmann::json validate() const;

	// --- Sesja edycji ---
	nlohmann::json begin_edit();
	nlohmann::json commit_edit();
	nlohmann::json rollback_edit();
	[[nodiscard]] nlohmann::json changes() const;

	// --- Operacje edycji (wymagają aktywnej sesji edycji) ---
	nlohmann::json set_property(const std::string& id, const std::string& field, const nlohmann::json& value);
	nlohmann::json move_object(const std::string& id, const std::array<float, 3>& value, bool relative);
	nlohmann::json rotate_object(const std::string& id, const std::array<float, 3>& axis, double degrees);
	nlohmann::json add_object(const std::string& type,
	                          const std::string& name,
	                          const std::array<float, 3>& position,
	                          const std::optional<std::array<float, 9>>& rotation,
	                          const std::optional<std::string>& visual,
	                          const std::optional<std::string>& parent_id,
	                          const nlohmann::json& properties = nlohmann::json::object());

	// --- WayNet (punkty identyfikowane unikalną nazwą) ---
	nlohmann::json add_waypoint(const std::string& name, const std::array<float, 3>& position,
	                            const std::array<float, 3>& direction, bool in_main_list);
	nlohmann::json remove_waypoint(const std::string& name, bool remove_edges);
	nlohmann::json set_waypoint(const std::string& name, const std::string& field, const nlohmann::json& value);
	nlohmann::json connect_waypoints(const std::string& a, const std::string& b);
	nlohmann::json disconnect_waypoints(const std::string& a, const std::string& b);
	nlohmann::json remove_object(const std::string& id, bool recursive);
	nlohmann::json duplicate_object(const std::string& id, const std::array<float, 3>& offset);

	// --- Zapis (EKSPERYMENTALNY, domyślnie wyłączony w interfejsie) ---
	nlohmann::json save_experimental(const std::filesystem::path& output);

	/// Program używany do weryfikacji zapisu w osobnym procesie (zenbridge-offline --fingerprint).
	void set_verifier(std::filesystem::path exe, unsigned timeout_ms = 120000,
	                  std::vector<std::string> args = {"--fingerprint"}) {
		verifier_ = std::move(exe);
		verify_timeout_ms_ = timeout_ms;
		verifier_args_ = std::move(args);
	}

	/// Odcisk świata z pliku (wywoływany w procesie weryfikującym).
	static nlohmann::json fingerprint_file(const std::filesystem::path& path);

	// --- Porównanie (tylko odczyt obu plików) ---
	static nlohmann::json compare(const std::filesystem::path& a, const std::filesystem::path& b);

private:
	WorldSession() = default;

	static std::unique_ptr<zenkit::World> load_world(const std::filesystem::path& path, zenkit::GameVersion& version);
	void reindex();
	void assign_ids_from_scratch();
	[[nodiscard]] const zenkit::VirtualObject& object(const std::string& id) const;
	[[nodiscard]] std::shared_ptr<zenkit::VirtualObject> shared_object(const std::string& id) const;
	[[nodiscard]] std::string id_of(const zenkit::VirtualObject* obj) const;
	[[nodiscard]] nlohmann::json vob_json(const zenkit::VirtualObject& obj, bool detailed) const;
	void require_edit(const char* operation) const;
	void record(ChangeRecord change);
	std::string allocate_id();
	std::shared_ptr<zenkit::VirtualObject> deep_clone(const zenkit::VirtualObject& src);
	void visit(const std::function<void(const zenkit::VirtualObject&, const zenkit::VirtualObject*, int)>& fn) const;

	/// Miejsce obiektu w drzewie (rodzic lub null dla korzenia i indeks wśród rodzeństwa).
	struct Slot {
		std::shared_ptr<zenkit::VirtualObject> parent;
		size_t index = 0;
	};
	Slot detach(const std::shared_ptr<zenkit::VirtualObject>& obj);
	void attach(const std::shared_ptr<zenkit::VirtualObject>& obj, const Slot& slot);
	/// Zapamiętuje edytowalne pola obiektu i zwraca cofnięcie (używane przez set_property/move/rotate).
	void push_field_undo(const std::shared_ptr<zenkit::VirtualObject>& obj);
	[[nodiscard]] std::shared_ptr<zenkit::WayPoint> find_waypoint(const std::string& name) const;
	[[nodiscard]] std::ptrdiff_t find_edge(const zenkit::WayPoint* a, const zenkit::WayPoint* b) const;

	std::string id_;
	std::filesystem::path source_;
	zenkit::GameVersion version_ = zenkit::GameVersion::GOTHIC_2;
	std::unique_ptr<zenkit::World> world_;
	// Trzyma żywe referencje do każdego obiektu zindeksowanego w sesji, aby adres wskaźnika
	// (klucz id_of_) nie mógł zostać ponownie użyty przez nowy obiekt.
	std::vector<std::shared_ptr<zenkit::VirtualObject>> retained_;
	std::unordered_map<const zenkit::VirtualObject*, std::string> id_of_;
	std::map<std::string, std::shared_ptr<zenkit::VirtualObject>> by_id_;
	std::unordered_map<const zenkit::VirtualObject*, const zenkit::VirtualObject*> parent_of_;
	uint64_t next_id_ = 1;
	std::filesystem::path verifier_;
	unsigned verify_timeout_ms_ = 120000;
	std::vector<std::string> verifier_args_ = {"--fingerprint"};
	bool edit_active_ = false;
	// Operacje odwrotne bieżącej sesji edycji (wykonywane od końca przy rollback_edit).
	std::vector<std::function<void()>> undo_;
	std::vector<ChangeRecord> changes_;
};

} // namespace zenbridge::offline
