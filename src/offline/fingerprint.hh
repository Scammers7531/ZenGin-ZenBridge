// ZenBridge offline – odcisk świata (fingerprint): szczegółowy, porównywalny opis zawartości
// świata używany do weryfikacji zapisu. Liczba VObów i waypointów nie wystarcza, więc odcisk
// obejmuje każdy VOb (typ, nazwa, transformacja, wizualizacja, flagi), WayNet, siatkę i BSP.
#pragma once

#include <zenkit/World.hh>

#include <nlohmann/json.hpp>

#include <cstddef>

namespace zenbridge::offline {

/// Zwraca odcisk świata. Wynik jest deterministyczny i nadaje się do porównania przez diff_fingerprints.
[[nodiscard]] nlohmann::json world_fingerprint(const zenkit::World& world);

/// Zwraca listę różnic (puste = identyczne), ograniczoną do max_items wpisów.
[[nodiscard]] nlohmann::json diff_fingerprints(const nlohmann::json& expected,
                                               const nlohmann::json& actual,
                                               size_t max_items = 50, double float_tolerance = 0.0);
/// Zostawia w odcisku tylko tyle visualCamAlign, ile mieści zapis BIN_SAFE i BINARY: dwa bity, na których trzyma je też silnik. Spacer zapisuje
/// w ASCII -2 (FULL) i -1, a po zapisie do BIN_SAFE wracają 2 i 3: to te same bity. Nie używać dla ASCII, gdzie wartość ma zostać dokładnie taka sama.
void keep_stored_bits(nlohmann::json& fingerprint);

/// float_tolerance > 0: liczby porównywane z tolerancją względną/bezwzględną (np. po zapisie tekstowym ASCII, który zaokrągla do 6 miejsc).

} // namespace zenbridge::offline
