#include "offline/model_import.hh"

#include "offline/errors.hh"

#include <zenkit/Logger.hh>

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

void rtrim(std::string& s) {
	while (!s.empty() && (s.back() == ' ' || s.back() == '\t' || s.back() == '\r')) s.pop_back();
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
	std::vector<std::string> mtl_files;  // ZB-20: nazwy z linii mtllib (wzgledem katalogu OBJ)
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
		} else if (tag == "mtllib") {
			std::string name;
			std::getline(ls >> std::ws, name);
			rtrim(name);
			if (!name.empty()) mtl_files.push_back(name);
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
	// ZB-20: tekstury z pliku MTL obok OBJ (map_Kd). Z linii map_Kd bierzemy ostatni token (nazwa pliku; opcje sa przed nim).
	std::map<std::string, std::string> mtl_textures;
	for (auto const& mf : mtl_files) {
		std::ifstream mtlin(obj.parent_path() / mf);
		if (!mtlin) continue;
		std::string cur, ml;
		while (std::getline(mtlin, ml)) {
			if (!ml.empty() && ml.back() == '\r') ml.pop_back();
			std::istringstream ms(ml);
			std::string mtag;
			if (!(ms >> mtag) || mtag[0] == '#') continue;
			if (mtag == "newmtl") {
				cur.clear();
				std::getline(ms >> std::ws, cur);
				rtrim(cur);
			} else if (mtag == "map_Kd" && !cur.empty()) {
				std::string rest, tok, last;
				std::getline(ms, rest);
				std::istringstream rs(rest);
				while (rs >> tok) last = tok;
				auto cut = last.find_last_of("/\\");
				if (cut != std::string::npos) last = last.substr(cut + 1);
				if (!last.empty()) mtl_textures[cur] = upper(last);
			}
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
	json texture_sources = json::array();
	for (auto const& n : mat_names) {
		zenkit::Material m;
		m.name = upper(n);
		auto it = p.textures.find(n);
		std::string source = "default";
		if (it != p.textures.end() && it->is_string()) {
			m.texture = it->get<std::string>();
			source = "textures";
		} else if (auto mt = mtl_textures.find(n); mt != mtl_textures.end()) {
			m.texture = mt->second;
			source = "mtl";
		} else {
			m.texture = p.default_texture.empty() ? upper(n) + ".TGA" : p.default_texture;
		}
		texture_sources.push_back({{"material", n}, {"texture", m.texture}, {"source", source}});
		m.color = {255, 255, 255, 255};
		mesh.materials.push_back(std::move(m));
	}
	// ZB-29: klucz cechy (v,t,n); bez vn dodatkowo zaokraglona normalna trojkata, wiec wierzcholek nie dzieli cechy
	// z innej, prostopadlej sciany (bez tego dostawal jej normalna).
	std::map<std::tuple<long, long, long, long, long, long>, uint32_t> feature_of;
	size_t skipped_degenerate = 0;
	auto feature = [&](const Corner& c, const zenkit::Vec3& face_normal) {
		auto key = c.n >= 0
		    ? std::make_tuple(c.v, c.t, c.n, 0L, 0L, 0L)
		    : std::make_tuple(c.v, c.t, -1L, std::lround(face_normal.x * 1e5f), std::lround(face_normal.y * 1e5f), std::lround(face_normal.z * 1e5f));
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
	// Weryfikacja odczytem własnym (ZenKit). ZenKit zglasza blad odczytu (np. "N bytes overflowed in section ..."),
	// gdy zapisana sekcja nie zgadza sie z tym, czego czytnik oczekuje. Taki plik nie jest zweryfikowany (ZB-11).
	std::vector<std::string> read_errors;
	struct ReadLogGuard {
		explicit ReadLogGuard(std::vector<std::string>* sink) {
			zenkit::Logger::set(zenkit::LogLevel::WARNING, [sink](zenkit::LogLevel lvl, char const*, char const* msg) {
				if (lvl == zenkit::LogLevel::ERROR) sink->push_back(msg ? msg : "");
			});
		}
		~ReadLogGuard() { zenkit::Logger::set_default(zenkit::LogLevel::ERROR); }
	} read_guard(&read_errors);
	try {
		zenkit::Mesh back;
		auto r = zenkit::Read::from(output);
		back.load(r.get(), false);
		bool same = back.vertices.size() == mesh.vertices.size() && back.geometry.size() == mesh.geometry.size() && back.features.size() == mesh.features.size() &&
		            back.materials.size() == mesh.materials.size() && back.polygon_vertex_indices == mesh.polygon_vertex_indices;
		for (size_t i = 0; same && i < mesh.vertices.size(); ++i) same = back.vertices[i].x == mesh.vertices[i].x && back.vertices[i].y == mesh.vertices[i].y && back.vertices[i].z == mesh.vertices[i].z;
		if (!read_errors.empty()) throw std::runtime_error("ZenKit zglosil blad odczytu zapisanego MSH: " + read_errors.front());
		if (!same) throw std::runtime_error("odczytana siatka różni się od zapisanej");
	} catch (std::exception const& e) {
		std::filesystem::remove(output, ec);
		throw OfflineError("verification_failed", std::string("weryfikacja zapisanego MSH nie powiodła się; plik usunięto: ") + e.what());
	}
	return json {{"output", output.string()}, {"vertices", mesh.vertices.size()}, {"triangles", mesh.geometry.size()}, {"features", mesh.features.size()},
	             {"materials", mat_names}, {"texture_sources", texture_sources}, {"skipped_degenerate_triangles", skipped_degenerate},
	             {"bbox", {{"min", {lo.x, lo.y, lo.z}}, {"max", {hi.x, hi.y, hi.z}}}},
	             {"status", "plik zweryfikowany odczytem ZenKit; gra czyta MSH w efektach cząsteczkowych (shpMesh_S), a zwykły obiekt świata potrzebuje MRM"}};
}

} // namespace zenbridge::offline

namespace zenbridge::offline {

namespace {
struct Builder {
	std::ostringstream v, vt, vn, f;
	size_t nv = 0, nt = 0, nn = 0, tris = 0;
	float uv_scale = 100.0f;
	double lo[3] = {1e30, 1e30, 1e30}, hi[3] = {-1e30, -1e30, -1e30};
	// Czworokąt a,b,c,d w kolejności przeciwnej do ruchu wskazówek patrząc z zewnątrz (normalna n).
	void quad(const double a[3], const double b[3], const double c[3], const double d[3], const double n[3], int ua, int ub) {
		const double* p[4] = {a, b, c, d};
		for (auto* q : p) for (int i = 0; i < 3; ++i) { lo[i] = std::min(lo[i], q[i]); hi[i] = std::max(hi[i], q[i]); }
		vn << "vn " << n[0] << ' ' << n[1] << ' ' << n[2] << '\n';
		++nn;
		for (auto* q : p) {
			v << "v " << q[0] << ' ' << q[1] << ' ' << q[2] << '\n';
			vt << "vt " << q[ua] / uv_scale << ' ' << q[ub] / uv_scale << '\n';
		}
		f << "f";
		for (size_t i = 0; i < 4; ++i) f << ' ' << nv + i + 1 << '/' << nt + i + 1 << '/' << nn;
		f << '\n';
		nv += 4; nt += 4; tris += 2;
	}
	void box(double x0, double y0, double z0, double x1, double y1, double z1) {
		double p[8][3] = {{x0, y0, z0}, {x1, y0, z0}, {x1, y1, z0}, {x0, y1, z0}, {x0, y0, z1}, {x1, y0, z1}, {x1, y1, z1}, {x0, y1, z1}};
		double nz0[3] = {0, 0, -1}, nz1[3] = {0, 0, 1}, nx0[3] = {-1, 0, 0}, nx1[3] = {1, 0, 0}, ny0[3] = {0, -1, 0}, ny1[3] = {0, 1, 0};
		quad(p[0], p[3], p[2], p[1], nz0, 0, 1); // -Z
		quad(p[4], p[5], p[6], p[7], nz1, 0, 1); // +Z
		quad(p[0], p[4], p[7], p[3], nx0, 2, 1); // -X
		quad(p[1], p[2], p[6], p[5], nx1, 2, 1); // +X
		quad(p[0], p[1], p[5], p[4], ny0, 0, 2); // -Y
		quad(p[3], p[7], p[6], p[2], ny1, 0, 2); // +Y
	}
};

double num(const json& s, const char* k, double def, bool required = false) {
	if (!s.contains(k)) {
		if (required) throw OfflineError("invalid_params", std::string("brak parametru ") + k);
		return def;
	}
	if (!s[k].is_number() || !std::isfinite(s[k].get<double>())) throw OfflineError("invalid_params", std::string(k) + " musi być liczbą");
	return s[k].get<double>();
}
double pos(const json& s, const char* k, double def, bool required = false) {
	double x = num(s, k, def, required);
	if (!(x > 0) || x > 1.0e6) throw OfflineError("invalid_params", std::string(k) + " musi być w zakresie (0, 1e6]");
	return x;
}
} // namespace

json generate_model(const json& spec, const std::filesystem::path& obj_out, const std::filesystem::path& msh_out) {
	if (!spec.is_object() || !spec.contains("shape") || !spec["shape"].is_string()) throw OfflineError("invalid_params", "spec.shape jest wymagane");
	auto shape = spec["shape"].get<std::string>();
	std::error_code ec;
	if (std::filesystem::exists(obj_out, ec)) throw OfflineError("output_exists", "plik OBJ już istnieje; nie nadpisujemy", {{"output", obj_out.string()}});
	if (!msh_out.empty() && std::filesystem::exists(msh_out, ec)) throw OfflineError("output_exists", "plik MSH już istnieje; nie nadpisujemy", {{"output", msh_out.string()}});
	Builder b;
	b.uv_scale = static_cast<float>(pos(spec, "uv_scale", 100.0));
	std::string material = spec.value("material", std::string("WALL"));
	if (material.empty() || material.size() > 60 || material.find_first_of(" \t\r\n") != std::string::npos) throw OfflineError("invalid_params", "material: 1..60 znaków bez spacji");
	if (shape == "box" || shape == "floor" || shape == "platform") {
		if (!spec.contains("size") || !spec["size"].is_array() || spec["size"].size() != 3) throw OfflineError("invalid_params", "size: [x,y,z]");
		double sx = spec["size"][0].get<double>(), sy = spec["size"][1].get<double>(), sz = spec["size"][2].get<double>();
		for (double d : {sx, sy, sz}) if (!(d > 0) || d > 1.0e6 || !std::isfinite(d)) throw OfflineError("invalid_params", "size: wymiary w (0, 1e6]");
		b.box(-sx / 2, 0, -sz / 2, sx / 2, sy, sz / 2);
	} else if (shape == "wall") {
		double len = pos(spec, "length", 0, true), h = pos(spec, "height", 0, true), th = pos(spec, "thickness", 0, true);
		if (spec.contains("opening")) {
			auto const& o = spec["opening"];
			double off = num(o, "offset", 0), w = pos(o, "width", 0, true), oh = pos(o, "height", 0, true);
			double x0 = -len / 2 + off, x1 = x0 + w;
			if (x0 < -len / 2 || x1 > len / 2 || oh > h) throw OfflineError("invalid_params", "otwór wykracza poza ścianę");
			if (x0 > -len / 2) b.box(-len / 2, 0, -th / 2, x0, h, th / 2);
			if (x1 < len / 2) b.box(x1, 0, -th / 2, len / 2, h, th / 2);
			if (oh < h) b.box(x0, oh, -th / 2, x1, h, th / 2);
		} else {
			b.box(-len / 2, 0, -th / 2, len / 2, h, th / 2);
		}
	} else if (shape == "stairs") {
		double steps = pos(spec, "steps", 0, true), w = pos(spec, "width", 0, true), sh = pos(spec, "step_height", 0, true), sd = pos(spec, "step_depth", 0, true);
		if (steps != std::floor(steps) || steps > 200) throw OfflineError("invalid_params", "steps: liczba całkowita 1..200");
		for (int i = 0; i < static_cast<int>(steps); ++i) b.box(-w / 2, 0, i * sd, w / 2, (i + 1) * sh, (i + 1) * sd);
	} else if (shape == "ramp") {
		double w = pos(spec, "width", 0, true), len = pos(spec, "length", 0, true), h = pos(spec, "height", 0, true);
		double A[3] = {-w / 2, 0, 0}, B[3] = {w / 2, 0, 0}, C[3] = {w / 2, 0, len}, D[3] = {-w / 2, 0, len};
		double At[3] = {-w / 2, h, len}, Bt[3] = {w / 2, h, len};
		double ln = std::sqrt(h * h + len * len);
		double slope_n[3] = {0, len / ln, -h / ln}, back[3] = {0, 0, 1}, down[3] = {0, -1, 0}, left[3] = {-1, 0, 0}, right[3] = {1, 0, 0};
		b.quad(A, B, C, D, down, 0, 2);
		b.quad(D, C, Bt, At, back, 0, 1);
		b.quad(A, At, Bt, B, slope_n, 0, 2); // pochyła powierzchnia
		// trójkątne boki jako zdegenerowane czworokąty (powtórzony wierzchołek) są pomijane przez import (zdegenerowane trójkąty)
		b.quad(A, D, At, At, left, 2, 1);
		b.quad(B, Bt, C, C, right, 2, 1);
	} else if (shape == "cylinder") {
		double r = pos(spec, "radius", 0, true), h = pos(spec, "height", 0, true);
		double segd = num(spec, "segments", 12);
		if (segd != std::floor(segd) || segd < 3 || segd > 128) throw OfflineError("invalid_params", "segments: 3..128");
		int seg = static_cast<int>(segd);
		for (int i = 0; i < seg; ++i) {
			double a0 = 2 * 3.14159265358979323846 * i / seg, a1 = 2 * 3.14159265358979323846 * (i + 1) / seg;
			double p0[3] = {r * std::cos(a0), 0, r * std::sin(a0)}, p1[3] = {r * std::cos(a1), 0, r * std::sin(a1)};
			double q0[3] = {p0[0], h, p0[2]}, q1[3] = {p1[0], h, p1[2]};
			double am = (a0 + a1) / 2, n[3] = {std::cos(am), 0, std::sin(am)}, up[3] = {0, 1, 0}, dn[3] = {0, -1, 0};
			double c0[3] = {0, 0, 0}, c1[3] = {0, h, 0};
			b.quad(p1, p0, q0, q1, n, 0, 1);
			b.quad(c1, q0, q1, q1, up, 0, 2); // wachlarz górny jako zdegenerowany czworokąt (trójkąt)
			b.quad(c0, p1, p0, p0, dn, 0, 2);
		}
	} else {
		throw OfflineError("invalid_params", "shape: box | floor | platform | wall | stairs | ramp | cylinder", {{"shape", shape}});
	}
	{
		std::ofstream out(obj_out, std::ios::binary);
		if (!out) throw OfflineError("write_failed", "nie można utworzyć pliku OBJ", {{"output", obj_out.string()}});
		out.imbue(std::locale::classic());
		out << "# ZenBridge: model proceduralny (" << shape << "), jednostki: jak w spec\nusemtl " << material << '\n'
		    << b.v.str() << b.vt.str() << b.vn.str() << b.f.str();
		out.close();
		if (!out) { std::filesystem::remove(obj_out, ec); throw OfflineError("write_failed", "zapis OBJ nie powiódł się"); }
	}
	json result {{"shape", shape}, {"obj", obj_out.string()}, {"vertices", b.nv}, {"triangles", b.tris},
	             {"bbox", {{"min", {b.lo[0], b.lo[1], b.lo[2]}}, {"max", {b.hi[0], b.hi[1], b.hi[2]}}}}, {"material", material},
	             {"note", "podstawa na Y=0, środek XZ w 0; schody/rampa rosną wzdłuż +Z; zgodność z silnikiem Gothica niezweryfikowana (hipoteza)"}};
	if (!msh_out.empty()) {
		ObjImportParams ip;
		ip.flip_v = false; // UV generowane już w układzie Gothica? (hipoteza): bez odwracania V
		ip.default_texture = spec.value("texture", std::string());
		try {
			result["msh"] = import_obj_to_msh(obj_out, msh_out, ip);
		} catch (...) {
			std::filesystem::remove(obj_out, ec);
			throw;
		}
	}
	return result;
}

std::vector<std::string> msh_read_errors(const std::filesystem::path& msh) {
	std::vector<std::string> errors;
	struct Guard {
		explicit Guard(std::vector<std::string>* sink) {
			zenkit::Logger::set(zenkit::LogLevel::WARNING, [sink](zenkit::LogLevel lvl, char const*, char const* msg) {
				if (lvl == zenkit::LogLevel::ERROR) sink->push_back(msg ? msg : "");
			});
		}
		~Guard() { zenkit::Logger::set_default(zenkit::LogLevel::ERROR); }
	} guard(&errors);
	try {
		zenkit::Mesh mesh;
		auto r = zenkit::Read::from(msh);
		mesh.load(r.get(), false);
	} catch (std::exception const& e) {
		errors.push_back(std::string("wyjatek odczytu: ") + e.what());
	}
	return errors;
}

} // namespace zenbridge::offline
