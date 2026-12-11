// ZenBridge offline – nazwy typów VObów ZenGin (mapowanie na zenkit::VirtualObjectType).
#pragma once

#include <zenkit/vobs/VirtualObject.hh>

#include <optional>
#include <string>
#include <string_view>

namespace zenbridge::offline {

/// Zwraca nazwę ZenGin typu VOb (np. "zCVob", "oCMobDoor"); "unknown" dla nieznanych.
[[nodiscard]] std::string_view vob_type_name(zenkit::VirtualObjectType type);

/// Odwrotne mapowanie nazwy na typ; std::nullopt gdy nazwa nieznana.
[[nodiscard]] std::optional<zenkit::VirtualObjectType> vob_type_from_name(std::string_view name);

/// Typy, które interfejs pozwala tworzyć. Pozostałe wymagają danych podrzędnych,
/// których nie odtwarzamy bez testów w grze.
[[nodiscard]] bool vob_type_is_creatable(zenkit::VirtualObjectType type);

} // namespace zenbridge::offline
