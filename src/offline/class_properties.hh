// ZenBridge offline – typowane właściwości klas specjalnych VObów (światła, dźwięki, triggery, MOB-y, strefy...).
// Deskryptory wskazują bezpośrednio pola struktur ZenKit, więc nie powstaje równoległy model danych.
#pragma once

#include <zenkit/vobs/VirtualObject.hh>

#include <nlohmann/json.hpp>

#include <functional>
#include <string>
#include <string_view>
#include <vector>

namespace zenbridge::offline {

enum class PropKind { Bool, Int, Float, String, Json };

struct ClassProperty {
	std::string name;
	PropKind kind;
	std::string owner_class;
	std::function<bool(const zenkit::VirtualObject&)> applies;
	std::function<nlohmann::json(const zenkit::VirtualObject&)> get;
	/// Waliduje wartość i zapisuje; rzuca OfflineError("invalid_params") przy błędzie.
	std::function<void(zenkit::VirtualObject&, const nlohmann::json&)> set;
};

[[nodiscard]] const char* prop_kind_name(PropKind kind);

/// oCNpc w świecie: silnik zapisuje tylko npcInstance, resztę pól ustawia skrypt. Rzuca OfflineError dla pól, które przepadłyby przy zapisie,
/// oraz dla pustej instancji.
void require_world_npc_field(const zenkit::VirtualObject& obj, std::string_view field, const nlohmann::json& value);

/// Właściwości dostępne dla klasy dynamicznej obiektu (wraz z klasami bazowymi).
[[nodiscard]] std::vector<const ClassProperty*> class_properties_for(const zenkit::VirtualObject& obj);

/// Nazwy właściwości, które obiekt `from` ma, a obiekt `to` (inna klasa) nie ma (G-17: konwersja klasy).
[[nodiscard]] std::vector<std::string> lost_class_properties(const zenkit::VirtualObject& from, const zenkit::VirtualObject& to);

[[nodiscard]] const ClassProperty* find_class_property(const zenkit::VirtualObject& obj, std::string_view name);

/// Niepusty opis, gdy wartość właściwości NIE zostanie zapisana do pliku ZEN w bieżącym stanie obiektu
/// (np. prędkość movera bez klatek kluczowych). Odciski świata pomijają takie właściwości.
[[nodiscard]] std::string property_persistence_note(const zenkit::VirtualObject& obj, std::string_view name);

} // namespace zenbridge::offline
