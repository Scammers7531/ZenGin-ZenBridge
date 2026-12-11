// ZenBridge offline – analiza grafu WayNet (czysta matematyka grafów; to nie jest nawigacja silnika ZenGin).
#pragma once

#include <nlohmann/json.hpp>
#include <zenkit/world/WayNet.hh>

#include <array>
#include <string>

namespace zenbridge::offline {

/// Duplikaty nazw, krawędzie błędne (puste, pętle, powtórzone, spoza listy punktów, zerowej długości),
/// punkty izolowane i spójne składowe.
[[nodiscard]] nlohmann::json analyze_waynet(const zenkit::WayNet& net, size_t limit);

/// k najbliższych punktów do pozycji (opcjonalnie w promieniu max_distance < 0 = bez limitu).
[[nodiscard]] nlohmann::json nearest_waypoints(const zenkit::WayNet& net, const std::array<float, 3>& pos, size_t k,
                                               float max_distance);

/// Najkrótsza ścieżka po krawędziach (Dijkstra, długość euklidesowa). Nazwy punktów muszą istnieć.
[[nodiscard]] nlohmann::json waypoint_path(const zenkit::WayNet& net, const std::string& from, const std::string& to);

/// Punkty osiągalne z `from` (BFS) wraz z liczbą i listą ograniczoną do limit.
[[nodiscard]] nlohmann::json waypoint_reachable(const zenkit::WayNet& net, const std::string& from, size_t limit);

/// Dane do wizualizacji (węzły i krawędzie z długościami) — przeznaczone dla przyszłego podglądu 3D.
[[nodiscard]] nlohmann::json export_waynet(const zenkit::WayNet& net);

} // namespace zenbridge::offline
