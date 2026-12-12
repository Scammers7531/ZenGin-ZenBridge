#include "offline/model_import.hh"

#include "offline/errors.hh"

#include <zenkit/Mesh.hh>
#include <zenkit/Stream.hh>

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <map>
#include <sstream>
#include <tuple>

namespace zenbridge::offline {

using nlohmann::json;

namespace {
std::string upper(std::string s) {
	for (auto& c : s) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
	return s;
}

bool parse_floats(std::istringstream& in, float* out, int n) {
	for (int i = 0; i < n; ++i) {
		std::string tok;
		if (!(in >> tok)) return false;
		char* end = nullptr;
		out[i] = std::strtof(tok.c_str(), &end);
		if (end == tok.c_str() || !std::isfinite(out[i])) return false;
	}
	return true;
}
} // namespace

json import_obj_to_msh(const std::filesystem::path& obj, const std::filesystem::path& output, const ObjImportParams& p) {
	std::error_code ec;
	if (!std::isfinite(p.scale) || !(p.scale > 0)) throw OfflineError("invalid_params", "scale musi być > 0 i skończone");
	if (!std::filesystem::is_regular_file(obj, ec)) throw OfflineError("file_not_found", "brak pliku OBJ", {{"path", obj.string()}});
	if (std::filesystem::file_size(obj, ec) > 64ull * 1024 * 1024) throw OfflineError("file_too_large", "plik OBJ większy niż 64 MB");
	if (std::filesystem::exists(output, ec)) throw OfflineError("output_exists", "plik wynikowy już istnieje; import nie nadpisuje plików", {{"output", output.string()}});
	if (std::filesystem::weakly_canonical(output, ec) == std::filesystem::weakly_canonical(obj, ec)) throw OfflineError("output_is_source", "wynik nie może być plikiem wejściowym");

	std::ifstream in(obj, std::ios::binary);
	if (!in) throw OfflineError("read_failed", "nie można otworzyć pliku OBJ");
	std::vector<zenkit::Vec3> pos;
	std::vector<zenkit::Vec2> uv;
	std::vector<zenkit::Vec3> nrm;
	struct Corner { long v, t, n; };
	struct Face { std::vector<Corner> c; size_t material; };
	std::vector<Face> faces;
	std::vector<std::string> mat_names {"DEFAULT"};
	std::map<std::string, size_t> mat_index {{"DEFAULT", 0}};
	size_t cur_mat = 0, line_no = 0;
	size_t tris = 0;
	std::string line;
	while (std::getline(in, line)) {
		++line_no;
		if (!line.empty() && line.back() == '\r') line.pop_back();
		std::istringstream ls(line);
		std::string tag;
		if (!(ls >> tag) || tag[0] == '#') continue;
		auto fail = [&](const char* what) { return OfflineError("invalid_obj", what, {{"line", line_no}}); };
		if (tag == "v") {
			float f[3];
			if (!parse_floats(ls, f, 3)) throw fail("błędny wierzchołek");
			if (pos.size() >= 500000) throw OfflineError("model_too_large", "więcej niż 500000 wierzchołków");
			pos.push_back({f[0], f[1], f[2]});
		} else if (tag == "vt") {
			float f[2];
			if (!parse_floats(ls, f, 2)) throw fail("błędne UV");
			uv.push_back({f[0], f[1]});
		} else if (tag == "vn") {
			float f[3];
			if (!parse_floats(ls, f, 3)) throw fail("błędna normalna");
			nrm.push_back({f[0], f[1], f[2]});
		} else if (tag == "usemtl") {
			std::string name;
			ls >> name;
			if (name.empty()) name = "DEFAULT";
			auto [it, inserted] = mat_index.emplace(name, mat_names.size());
			if (inserted) mat_names.push_back(name);
			cur_mat = it->second;
		} else if (tag == "f") {
			Face f;
			f.material = cur_mat;
			std::string tok;
			while (ls >> tok) {
				Corner c {0, 0, 0};
				char* end = nullptr;
				const char* s = tok.c_str();
				c.v = std::strtol(s, &end, 10);
				if (end == s) throw fail("błędny indeks wierzchołka");
				if (*end == '/') {
					s = end + 1;
					if (*s != '/') { c.t = std::strtol(s, &end, 10); if (end == s) throw fail("błędny indeks UV"); } else end = const_cast<char*>(s);
					if (*end == '/') { s = end + 1; c.n = std::strtol(s, &end, 10); if (end == s) throw fail("błędny indeks normalnej"); }
				}
				if (*end != '\0') throw fail("nieoczekiwane znaki w ściance");
				// Indeksy względne (ujemne) i bezwzględne (1-based).
				auto fix = [&](long i, size_t count, const char* what) -> long {
					long r = i < 0 ? static_cast<long>(count) + i : i - 1;
					if (i != 0 && (r < 0 || r >= static_cast<long>(count))) throw OfflineError("invalid_obj", std::string("indeks poza zakresem: ") + what, {{"line", line_no}});
					return i == 0 ? -1 : r;
				};
				c.v = fix(c.v, pos.size(), "v");
				if (c.v < 0) throw fail("indeks wierzchołka nie może być 0");
				c.t = fix(c.t, uv.size(), "vt");
				c.n = fix(c.n, nrm.size(), "vn");
				f.c.push_back(c);
			}
			if (f.c.size() < 3) throw fail("ścianka ma mniej niż 3 wierzchołki");
			tris += f.c.size() - 2;
			if (tris > 1000000) throw OfflineError("model_too_large", "więcej niż 1000000 trójkątów");
			faces.push_back(std::move(f));
		}
	}
	if (pos.empty() || faces.empty()) throw OfflineError("invalid_obj", "OBJ nie zawiera geometrii");

	// Transformacja: oś, skala, wyśrodkowanie.
	for (auto& v : pos) {
		float x = v.x, y = v.y, z = v.z;
		if (p.z_up) { y = v.z; z = -v.y; }
		v = {x * p.scale, y * p.scale, z * p.scale};
	}
	auto xf_n = [&](zenkit::Vec3 n) {
		if (p.z_up) n = {n.x, n.z, -n.y};
		return n;
	};
	if (p.center_xz) {
		float minx = 1e30f, maxx = -1e30f, minz = 1e30f, maxz = -1e30f, miny = 1e30f;
		for (auto const& v : pos) { minx = std::min(minx, v.x); maxx = std::max(maxx, v.x); minz = std::min(minz, v.z); maxz = std::max(maxz, v.z); miny = std::min(miny, v.y); }
		for (auto& v : pos) v = {v.x - (minx + maxx) / 2, v.y - miny, v.z - (minz + maxz) / 2};
	}

	zenkit::Mesh mesh;
	mesh.name = p.mesh_name.empty() ? output.stem().string() : p.mesh_name;
	mesh.vertices = pos;
	for (auto const& n : mat_names) {
		zenkit::Material m;
		m.name = upper(n);
		auto it = p.textures.find(n);
		m.texture = it != p.textures.end() && it->is_string() ? it->get<std::string>() : (p.default_texture.empty() ? upper(n) + ".TGA" : p.default_texture);
		m.color = {255, 255, 255, 255};
		mesh.materials.push_back(std::move(m));
	}
	std::map<std::tuple<long, long, long>, uint32_t> feature_of; // (v,t,n) -> cecha
	size_t skipped_degenerate = 0;
	auto feature = [&](const Corner& c, const zenkit::Vec3& face_normal) {
		auto key = std::make_tuple(c.v, c.t, c.n);
		auto it = feature_of.find(key);
		if (it != feature_of.end()) return it->second;
		zenkit::VertexFeature f {};
		f.texture = c.t >= 0 ? zenkit::Vec2 {uv[static_cast<size_t>(c.t)].x, p.flip_v ? 1.0f - uv[static_cast<size_t>(c.t)].y : uv[static_cast<size_t>(c.t)].y} : zenkit::Vec2 {0, 0};
		f.light = 0xFFFFFFFFu;
		f.normal = c.n >= 0 ? xf_n(nrm[static_cast<size_t>(c.n)]) : face_normal;
		uint32_t idx = static_cast<uint32_t>(mesh.features.size());
		mesh.features.push_back(f);
		feature_of[key] = idx;
		return idx;
	};
	for (auto const& f : faces) {
		// Wachlarz trójkątów od pierwszego wierzchołka.
		for (size_t k = 1; k + 1 < f.c.size(); ++k) {
			Corner tri[3] = {f.c[0], f.c[k], f.c[k + 1]};
			if (p.flip_winding) std::swap(tri[1], tri[2]);
			auto const& a = pos[static_cast<size_t>(tri[0].v)];
			auto const& b = pos[static_cast<size_t>(tri[1].v)];
			auto const& c = pos[static_cast<size_t>(tri[2].v)];
			double e1[3] = {b.x - double(a.x), b.y - double(a.y), b.z - double(a.z)};
			double e2[3] = {c.x - double(a.x), c.y - double(a.y), c.z - double(a.z)};
			double n[3] = {e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]};
			double len = std::sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
			if (!(len > 1e-12)) { ++skipped_degenerate; continue; }
			zenkit::Vec3 fn(static_cast<float>(n[0] / len), static_cast<float>(n[1] / len), static_cast<float>(n[2] / len));
			zenkit::Polygon poly {};
			poly.material = static_cast<uint32_t>(f.material);
			poly.lightmap = -1;
			poly.index_offset = mesh.polygon_vertex_indices.size();
			poly.index_count = 3;
			poly.plane_normal = fn;
			poly.plane_distance = static_cast<float>(fn.x * a.x + fn.y * a.y + fn.z * a.z);
			for (auto const& cc : tri) {
				mesh.polygon_vertex_indices.push_back(static_cast<uint32_t>(cc.v));
				mesh.polygon_feature_indices.push_back(feature(cc, fn));
			}
			mesh.geometry.push_back(poly);
		}
	}
	if (mesh.geometry.empty()) throw OfflineError("invalid_obj", "wszystkie ścianki są zdegenerowane");
	zenkit::Vec3 lo = pos.front(), hi = pos.front();
	for (auto const& v : pos) { lo = {std::min(lo.x, v.x), std::min(lo.y, v.y), std::min(lo.z, v.z)}; hi = {std::max(hi.x, v.x), std::max(hi.y, v.y), std::max(hi.z, v.z)}; }
	mesh.bbox.min = lo;
	mesh.bbox.max = hi;

	try {
		auto w = zenkit::Write::to(output);
		mesh.save(w.get(), zenkit::GameVersion::GOTHIC_2);
	} catch (std::exception const& e) {
		std::filesystem::remove(output, ec);
		throw OfflineError("write_failed", std::string("zapis MSH nie powiódł się: ") + e.what());
	}
	// Weryfikacja odczytem własnym (ZenKit).
	try {
		zenkit::Mesh back;
		auto r = zenkit::Read::from(output);
		back.load(r.get(), false);
		bool same = back.vertices.size() == mesh.vertices.size() && back.geometry.size() == mesh.geometry.size() && back.features.size() == mesh.features.size() &&
		            back.materials.size() == mesh.materials.size() && back.polygon_vertex_indices == mesh.polygon_vertex_indices;
		for (size_t i = 0; same && i < mesh.vertices.size(); ++i) same = back.vertices[i].x == mesh.vertices[i].x && back.vertices[i].y == mesh.vertices[i].y && back.vertices[i].z == mesh.vertices[i].z;
		if (!same) throw std::runtime_error("odczytana siatka różni się od zapisanej");
	} catch (std::exception const& e) {
		std::filesystem::remove(output, ec);
		throw OfflineError("verification_failed", std::string("weryfikacja zapisanego MSH nie powiodła się; plik usunięto: ") + e.what());
	}
	return json {{"output", output.string()}, {"vertices", mesh.vertices.size()}, {"triangles", mesh.geometry.size()}, {"features", mesh.features.size()},
	             {"materials", mat_names}, {"skipped_degenerate_triangles", skipped_degenerate},
	             {"bbox", {{"min", {lo.x, lo.y, lo.z}}, {"max", {hi.x, hi.y, hi.z}}}},
	             {"status", "eksperymentalne: zweryfikowano tylko odczytem ZenKit; ładowanie przez silnik gry jest hipotezą (nie sprawdzono)"}};
}

} // namespace zenbridge::offline
