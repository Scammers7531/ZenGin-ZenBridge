// ZenBridge offline – typy VObów ZenGin: nazwy, fabryka i klonowanie z zachowaniem klasy ZenKit.
#pragma once

#include <zenkit/vobs/VirtualObject.hh>

#include <memory>
#include <optional>
#include <string>
#include <string_view>

namespace zenbridge::offline {

/// Nazwa ZenGin typu VOb (np. "zCVob", "oCMobDoor"); "unknown" dla nieznanych.
[[nodiscard]] std::string_view vob_type_name(zenkit::VirtualObjectType type);

/// Odwrotne mapowanie nazwy na typ; std::nullopt gdy nazwa nieznana.
[[nodiscard]] std::optional<zenkit::VirtualObjectType> vob_type_from_name(std::string_view name);

/// Rzeczywisty typ obiektu. ZenKit ustawia pole `VirtualObject::type` tylko przy odczycie z archiwum,
/// a przy zapisie o klasie decyduje typ dynamiczny, więc źródłem prawdy jest get_object_type().
[[nodiscard]] zenkit::VirtualObjectType vob_type_of(const zenkit::VirtualObject& obj);

/// Czy obiekt jest danej klasy albo klasy od niej pochodnej (dziedziczenie klas ZenKit odpowiada silnikowi).
[[nodiscard]] bool vob_is_kind_of(const zenkit::VirtualObject& obj, zenkit::VirtualObjectType base);

/// Czy interfejs pozwala tworzyć ten typ (zweryfikowane testem zapisu i odczytu).
[[nodiscard]] bool vob_type_is_creatable(zenkit::VirtualObjectType type);

/// Tworzy obiekt właściwej podklasy ZenKit (zerowo zainicjowany) z ustawionym polem `type`.
/// Zwraca nullptr dla typów nieobsługiwanych.
[[nodiscard]] std::shared_ptr<zenkit::VirtualObject> create_vob(zenkit::VirtualObjectType type);

/// Płytka kopia obiektu z zachowaniem klasy ZenKit (dzieci i wizualizacja nie są kopiowane głęboko).
[[nodiscard]] std::shared_ptr<zenkit::VirtualObject> clone_vob_shallow(const zenkit::VirtualObject& src);

/// Kopiuje wspólne pola VOba (bez typu i dzieci) z `from` do `to`; używane przy zmianie klasy (G-17).
void copy_vob_base(const zenkit::VirtualObject& from, zenkit::VirtualObject& to);

} // namespace zenbridge::offline
