// ZenBridge – import samodzielnego modelu 3D (Wavefront OBJ) do nowego pliku MSH (zCMesh) przez ZenKit.
// Nie dotyka geometrii skompilowanego świata. Wynik jest weryfikowany odczytem własnym (ZenKit), NIE w silniku gry:
// czy Gothic II załaduje taki MSH jako wizualizację VOb, jest hipotezą do sprawdzenia na prawdziwej grze.
#pragma once

#include <nlohmann/json.hpp>

#include <filesystem>
#include <string>
#include <vector>

namespace zenbridge::offline {

struct ObjImportParams {
	float scale = 1.0f;            // mnożnik współrzędnych (OBJ w metrach -> jednostki Gothica to centymetry: 100)
	bool z_up = false;             // OBJ z osią Z do góry (Blender): (x,y,z) -> (x,z,-y)
	bool flip_v = true;            // OBJ ma V od dołu, Gothic od góry
	bool flip_winding = false;     // odwrócenie kolejności wierzchołków wielokątów
	bool center_xz = false;        // przesuń środek XZ do 0 i najniższy punkt Y do 0
	std::string default_texture;   // tekstura, gdy brak mapowania materiału (puste = NAZWA_MATERIAŁU.TGA)
	nlohmann::json textures = nlohmann::json::object(); // {nazwa materiału OBJ: "PLIK.TGA"}
	std::string mesh_name;         // nazwa siatki w pliku (domyślnie nazwa pliku wynikowego bez rozszerzenia)
};

/// Wczytuje OBJ (v, vt, vn, f, usemtl; wielokąty trójkątowane wachlarzem), buduje zenkit::Mesh i zapisuje do nowego pliku MSH.
/// Odmawia nadpisania i zapisu w miejscu wejścia; po zapisie wczytuje plik i porównuje liczności oraz geometrię.
/// Limity: plik <= 64 MB, <= 500000 wierzchołków, <= 1000000 trójkątów.
nlohmann::json import_obj_to_msh(const std::filesystem::path& obj, const std::filesystem::path& output, const ObjImportParams& params);

} // namespace zenbridge::offline

namespace zenbridge::offline {

/// Generuje prosty model proceduralny (pudełko/podłoga/platforma, ściana z otworem, schody, rampa, walec/kolumna) do NOWEGO pliku OBJ
/// (wierzchołki, UV w skali świata, normalne, jeden materiał), a opcjonalnie od razu do MSH (import_obj_to_msh).
/// spec: {shape, ...wymiary w jednostkach docelowych (domyślnie cm), material?, uv_scale?}. Kształty:
///   box|floor|platform {size:[x,y,z]}; wall {length,height,thickness, opening?:{offset,width,height}};
///   stairs {steps,width,step_height,step_depth}; ramp {width,length,height}; cylinder {radius,height,segments?}.
/// Podstawa kształtu leży na Y=0 i jest wyśrodkowana w XZ (schody/rampa rosną wzdłuż +Z). Zgodność z silnikiem: hipoteza.
nlohmann::json generate_model(const nlohmann::json& spec, const std::filesystem::path& obj_out, const std::filesystem::path& msh_out);

/// Wczytuje plik MSH czytnikiem ZenKit i zwraca komunikaty bledow poziomu ERROR (np. nadwyzka bajtow w sekcji).
/// Pusta lista oznacza brak zgloszonych bledow odczytu. Nie zmienia pliku.
std::vector<std::string> msh_read_errors(const std::filesystem::path& msh);

} // namespace zenbridge::offline
